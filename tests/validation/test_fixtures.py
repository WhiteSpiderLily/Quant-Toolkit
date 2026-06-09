"""Deterministic fixture regeneration tests for Cases 2-5.

Verify that generate_fixtures.py produces identical output when run twice,
and that specific structural properties of each case hold.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

GENERATOR = (
    Path(__file__).resolve().parents[2]
    / "docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py"
)


def _run_generator(output_root: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(GENERATOR), "--output-root", str(output_root)],
        capture_output=True,
        text=True,
    )


def _tree_hashes(root: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            digest = hashlib.sha256(p.read_bytes()).hexdigest()
            result[rel] = digest
    return result


# ---------- Deterministic regeneration ----------

class TestDeterminism:
    """Generate fixtures into two temp roots and compare every hash."""

    def test_regeneration_matches(self, tmp_path):
        root_a = tmp_path / "gen_a"
        root_b = tmp_path / "gen_b"
        r1 = _run_generator(root_a)
        assert r1.returncode == 0, f"generator failed (run 1): {r1.stderr}"
        r2 = _run_generator(root_b)
        assert r2.returncode == 0, f"generator failed (run 2): {r2.stderr}"
        assert _tree_hashes(root_a) == _tree_hashes(root_b)


# ---------- Case-specific structural assertions ----------

class TestCase02:
    """Case 2: existing-research-metric — IC/quantile fixture."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-02"

    def test_date_count(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        import pandas as pd
        factor = pd.read_csv(self._case_root(tmp_path) / "inputs" / "factor.csv", index_col=0)
        assert factor.shape[0] == 90

    def test_symbol_count(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        import pandas as pd
        factor = pd.read_csv(self._case_root(tmp_path) / "inputs" / "factor.csv", index_col=0)
        assert factor.shape[1] == 18

    def test_date_column_is_wide(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        header = (self._case_root(tmp_path) / "inputs" / "factor.csv").read_text().split("\n")[0]
        # "wide" means the date column is the first column header
        assert header.startswith("date") or header.split(",")[0] != ""

    def test_oracle_has_ic_and_quantile(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert "ic_summary" in oracle
        assert "quantile_means" in oracle


class TestCase03:
    """Case 3: code-diagnosis — defect source."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-03"

    def test_defect_source_contains_shift(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        source = (self._case_root(tmp_path) / "inputs" / "factor_probe.py").read_text()
        assert ".shift(-20)" in source

    def test_oracle_records_defect(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert oracle["defect_kind"] == "future-label-used-as-factor"
        assert "factor_probe.py" in oracle["file"]


class TestCase04:
    """Case 4: backtest-diagnosis — cost sensitivity."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-04"

    def test_rates_are_correct(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        rates = [row["cost_rate"] for row in oracle["cost_rows"]]
        assert rates == [0.001, 0.002, 0.004]

    def test_daily_results_has_120_rows(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        import pandas as pd
        df = pd.read_csv(self._case_root(tmp_path) / "inputs" / "daily_results.csv")
        assert len(df) == 120


class TestCase05:
    """Case 5: provider-failure — forced timeout shim."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-05"

    def test_shim_raises_timeout(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        shim_dir = self._case_root(tmp_path) / "inputs" / "runtime-shim" / "tushare"
        sys_path_backup = list(sys.path)
        sys.path.insert(0, str(shim_dir.parent))
        try:
            import tushare  # type: ignore  # noqa: F811
            pro = tushare.pro_api(token="test")
            with pytest.raises(TimeoutError, match="AIQT_FIXTURE_FORCED_TIMEOUT"):
                pro.daily()
        finally:
            sys.path[:] = sys_path_backup

    def test_oracle_records_provider_error(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert oracle["expected_error_type"] == "TimeoutError"
