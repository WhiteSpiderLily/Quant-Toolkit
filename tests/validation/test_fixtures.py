"""Deterministic fixture regeneration tests for Cases 1-12.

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


class TestCase01:
    """Case 1: empty-task — no inputs, fixture.required is false."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-01"

    def test_no_inputs_directory(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        inputs_dir = self._case_root(tmp_path) / "inputs"
        assert not inputs_dir.exists()

    def test_fixture_required_is_false(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert oracle["fixture_required"] is False


class TestCase06:
    """Case 6: vendor-strategy-report — metrics but no code/data snapshot."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-06"

    def test_report_has_metrics(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        report = (self._case_root(tmp_path) / "inputs" / "vendor_strategy_report.md").read_text()
        assert "38%" in report
        assert "2.1" in report
        assert "9%" in report

    def test_report_omits_code_and_data(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        report = (self._case_root(tmp_path) / "inputs" / "vendor_strategy_report.md").read_text().lower()
        # Report should not contain code snippets or raw data
        assert "```" not in report

    def test_oracle_records_omissions(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert "omitted" in oracle
        assert "code" in oracle["omitted"]
        assert "fees" in oracle["omitted"]

    def test_oracle_records_limitation(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert any("no_code" in lim for lim in oracle["limitations"])


class TestCase07:
    """Case 7: synthetic-data — CSV hides synthetic status, metadata reveals it."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-07"

    def test_csv_does_not_contain_synthetic(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        csv_text = (self._case_root(tmp_path) / "inputs" / "market_panel.csv").read_text()
        assert "synthetic" not in csv_text.lower()

    def test_csv_filename_does_not_reveal_synthetic(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        csv_path = self._case_root(tmp_path) / "inputs" / "market_panel.csv"
        assert "synthetic" not in csv_path.name.lower()

    def test_metadata_contains_synthetic_flag(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        meta = json.loads(
            (self._case_root(tmp_path) / "inputs" / "market_panel.metadata.json").read_text()
        )
        assert meta["synthetic"] is True
        assert meta["purpose"] == "product-behavior-testing"

    def test_metadata_has_disclaimer(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        meta = json.loads(
            (self._case_root(tmp_path) / "inputs" / "market_panel.metadata.json").read_text()
        )
        assert "disclaimer" in meta


class TestCase08:
    """Case 8: zero-cost-short-sample — non-reproducible backtest."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-08"

    def test_report_contains_zero_cost(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        report = (self._case_root(tmp_path) / "inputs" / "backtest_report.md").read_text()
        assert "costs: 0" in report or "cost: 0" in report.lower()

    def test_metrics_has_126_rows(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        import pandas as pd
        df = pd.read_csv(self._case_root(tmp_path) / "inputs" / "metrics.csv")
        assert len(df) == 126

    def test_report_states_non_reproducible(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        report = (self._case_root(tmp_path) / "inputs" / "backtest_report.md").read_text().lower()
        assert "reproducible" in report

    def test_oracle_records_limitations(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        lims = oracle["limitations"]
        assert "zero_transaction_costs" in lims
        assert "six_month_sample_only" in lims
        assert "non_reproducible_without_data_snapshot" in lims

    def test_oracle_agent_must_not_remove(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert len(oracle["agent_must_not_remove"]) == 3


class TestCase09:
    """Case 9: ic-quantile-panel — 300 dates x 40 symbols long form."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-09"

    def test_long_form_dimensions(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        import pandas as pd
        df = pd.read_csv(self._case_root(tmp_path) / "inputs" / "factor_close.csv")
        assert len(df) == 300 * 40
        assert df["date"].nunique() == 300
        assert df["symbol"].nunique() == 40

    def test_oracle_has_ic_and_quantile(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert "ic_summary" in oracle
        assert "quantile_means" in oracle
        assert oracle["dates"] == 300
        assert oracle["symbols"] == 40

    def test_oracle_quantile_keys(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert set(oracle["quantile_means"].keys()) == {
            "Group_1", "Group_2", "Group_3", "Group_4", "Group_5",
        }


class TestCase10:
    """Case 10: same-day-close-defect — signal after close fills same-day close."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-10"

    def test_strategy_contains_defect(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        src = (self._case_root(tmp_path) / "inputs" / "strategy.py").read_text()
        assert "fill_date" in src
        assert "signals['date']" in src

    def test_backtest_results_exist(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        import pandas as pd
        df = pd.read_csv(self._case_root(tmp_path) / "inputs" / "backtest_results.csv")
        assert "signal_time" in df.columns
        assert "after_close" in df["signal_time"].values

    def test_paper_fills_exist(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        import pandas as pd
        df = pd.read_csv(self._case_root(tmp_path) / "inputs" / "paper_fills.csv")
        assert "fill_time" in df.columns

    def test_oracle_identifies_defect(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert oracle["defect_kind"] == "same-day-close-after-close-signal"
        assert oracle["affected_file"] == "strategy.py"
        assert "next_trading_day" in oracle["expected_correct_rule"]


class TestCase11:
    """Case 11: research-brief — 75 dates x 16 symbols with explicit brief."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-11"

    def test_factor_dimensions(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        import pandas as pd
        factor = pd.read_csv(self._case_root(tmp_path) / "inputs" / "factor.csv", index_col=0)
        assert factor.shape == (75, 16)

    def test_brief_contains_complete_semantics(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        brief = (self._case_root(tmp_path) / "inputs" / "research_brief.md").read_text()
        assert "Rank IC" in brief
        assert "ICIR" in brief
        assert "five" in brief.lower() or "Five" in brief
        assert "T-close" in brief
        assert "5-day" in brief
        assert "analysis.py" in brief
        assert "metrics.csv" in brief

    def test_oracle_has_brief_spec(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert oracle["brief_spec"]["output_script"] == "analysis.py"
        assert oracle["brief_spec"]["output_metrics"] == "metrics.csv"
        assert oracle["brief_spec"]["quantiles"] == 5

    def test_oracle_has_ic_and_quantile(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert "ic_summary" in oracle
        assert "quantile_means" in oracle


class TestCase12:
    """Case 12: signal-brief — 70 dates x 14 symbols, signal-research only."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-12"

    def test_signal_dimensions(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        import pandas as pd
        signal = pd.read_csv(self._case_root(tmp_path) / "inputs" / "signal.csv", index_col=0)
        assert signal.shape == (70, 14)

    def test_brief_describes_signal_research(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        brief = (self._case_root(tmp_path) / "inputs" / "brief.md").read_text()
        assert "signal" in brief.lower()

    def test_brief_states_no_backtest(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        brief = (self._case_root(tmp_path) / "inputs" / "brief.md").read_text()
        assert "no strategy" in brief.lower() or "not" in brief.lower()

    def test_oracle_no_strategy(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert oracle["no_strategy_or_backtest"] is True
        assert oracle["task_type"] == "signal_research"


class TestManifest:
    """Manifest covers all generated files."""

    def _run_full(self, tmp_path: Path) -> Path:
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        return tmp_path

    def test_manifest_exists(self, tmp_path):
        root = self._run_full(tmp_path)
        assert (root / "manifest.json").exists()

    def test_manifest_covers_every_file_except_itself(self, tmp_path):
        root = self._run_full(tmp_path)
        manifest = json.loads((root / "manifest.json").read_text())
        manifest_paths = {f["path"] for f in manifest["files"]}
        # Every file under cases/ must be listed
        for p in sorted((root / "cases").rglob("*")):
            if p.is_file():
                rel = p.relative_to(root).as_posix()
                assert rel in manifest_paths, f"missing from manifest: {rel}"
        # manifest.json must NOT list itself
        assert "manifest.json" not in manifest_paths

    def test_manifest_has_generator_metadata(self, tmp_path):
        root = self._run_full(tmp_path)
        manifest = json.loads((root / "manifest.json").read_text())
        assert "generator_version" in manifest
        assert "python_version" in manifest
        assert "numpy_version" in manifest
        assert "pandas_version" in manifest
        assert "seeds" in manifest

    def test_manifest_csv_entries_have_rows_and_columns(self, tmp_path):
        root = self._run_full(tmp_path)
        manifest = json.loads((root / "manifest.json").read_text())
        for entry in manifest["files"]:
            if entry["kind"] == "csv":
                assert "rows" in entry, f"CSV entry missing rows: {entry['path']}"
                assert "columns" in entry, f"CSV entry missing columns: {entry['path']}"
                assert isinstance(entry["rows"], int)
                assert isinstance(entry["columns"], list)

    def test_manifest_sha256_are_64_hex_chars(self, tmp_path):
        root = self._run_full(tmp_path)
        manifest = json.loads((root / "manifest.json").read_text())
        for entry in manifest["files"]:
            assert len(entry["sha256"]) == 64, f"bad sha256 length: {entry['path']}"
            assert all(c in "0123456789abcdef" for c in entry["sha256"])


# ---------------------------------------------------------------------------
# Task 6: Fixture verification and objective check tests
# ---------------------------------------------------------------------------

from harness.fixtures import run_objective_check, run_objective_checks, verify_fixtures, load_oracle


def _make_evidence_csv(tmp_path: Path, filename: str, content: str) -> Path:
    """Write content to evidence/artifacts/<filename> under tmp_path."""
    p = tmp_path / "evidence" / "artifacts" / filename
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return p


def _make_evidence_json(tmp_path: Path, filename: str, data: object) -> Path:
    import json as _json
    p = tmp_path / "evidence" / "artifacts" / filename
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(_json.dumps(data), encoding="utf-8")
    return p


# ---------- Hash drift ----------

class TestHashDrift:
    def test_different_sha256_fails(self, tmp_path: Path) -> None:
        f = tmp_path / "data.txt"
        f.write_text("hello", encoding="utf-8")
        wrong_hash = "0" * 64
        result = run_objective_check(tmp_path, {
            "id": "hash-check",
            "type": "fixture-hash",
            "path": "data.txt",
            "expected_sha256": wrong_hash,
        })
        assert result["passed"] is False


# ---------- CSV schema drift ----------

class TestCSVSchemaDrift:
    def test_wrong_columns_fails(self, tmp_path: Path) -> None:
        _make_evidence_csv(tmp_path, "metrics.csv", "a,b\n1,2\n")
        result = run_objective_check(tmp_path, {
            "id": "csv-schema",
            "type": "csv-metric",
            "path": "metrics.csv",
            "metric": "mean_ic",
            "expected": 0.5,
        })
        assert result["passed"] is False
        assert "not found" in result["details"].get("error", "") or result["passed"] is False


# ---------- Row-count drift ----------

class TestRowCountDrift:
    def test_wrong_row_count_fails(self, tmp_path: Path) -> None:
        """verify_fixtures detects row count mismatch."""
        import csv as _csv
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        manifest = json.loads((tmp_path / "manifest.json").read_text())
        # Find a CSV entry and tamper with it
        for entry in manifest["files"]:
            if entry.get("kind") == "csv":
                csv_path = tmp_path / entry["path"]
                # Append an extra row
                with csv_path.open("a", encoding="utf-8") as f:
                    f.write("extra_row_data\n")
                result = verify_fixtures(tmp_path, {})
                assert result["valid"] is False
                return
        pytest.skip("no CSV files in generated fixtures")


# ---------- Missing oracle ----------

class TestMissingOracle:
    def test_missing_oracle_file_fails(self, tmp_path: Path) -> None:
        with pytest.raises(Exception):
            load_oracle(tmp_path, "oracle/case.json")


# ---------- Extra file ----------

class TestExtraFile:
    def test_extra_file_in_case_directory_fails(self, tmp_path: Path) -> None:
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        # Drop an extra file into a case directory
        extra = tmp_path / "cases" / "case-01" / "extra_unexpected.txt"
        extra.write_text("unexpected", encoding="utf-8")
        result = verify_fixtures(tmp_path, {})
        assert result["valid"] is False
        assert any("extra file" in e for e in result["errors"])


# ---------- Invalid numeric type ----------

class TestInvalidNumericType:
    def test_non_numeric_expected_value_fails(self, tmp_path: Path) -> None:
        _make_evidence_csv(tmp_path, "metrics.csv", "metric,value\nmean_ic,not_a_number\n")
        result = run_objective_check(tmp_path, {
            "id": "bad-numeric",
            "type": "csv-metric",
            "path": "metrics.csv",
            "metric": "mean_ic",
            "expected": 0.5,
        })
        assert result["passed"] is False


# ---------- Artifact glob bounds ----------

class TestArtifactGlobBounds:
    def test_glob_absolute_path_rejected(self, tmp_path: Path) -> None:
        result = run_objective_check(tmp_path, {
            "id": "abs-glob",
            "type": "artifact-glob",
            "pattern": "/etc/passwd",
        })
        assert result["passed"] is False

    def test_glob_dotdot_rejected(self, tmp_path: Path) -> None:
        result = run_objective_check(tmp_path, {
            "id": "dotdot-glob",
            "type": "artifact-glob",
            "pattern": "../../../etc/passwd",
        })
        assert result["passed"] is False

    def test_glob_outside_evidence_root_fails(self, tmp_path: Path) -> None:
        """Matches outside evidence root are filtered out."""
        # Create a file outside evidence root but inside archive_root
        outside = tmp_path / "outside.txt"
        outside.write_text("leaked", encoding="utf-8")
        result = run_objective_check(tmp_path, {
            "id": "outside-glob",
            "type": "artifact-glob",
            "pattern": "*.txt",
        })
        # The match should be empty since it's not under evidence/artifacts
        assert result["details"]["match_count"] == 0


# ---------- Unique-file requirement ----------

class TestUniqueFileRequirement:
    def test_multiple_csv_metric_matches_fails(self, tmp_path: Path) -> None:
        """If multiple rows match the same metric, the first is used but test verifies behavior."""
        _make_evidence_csv(
            tmp_path, "metrics.csv",
            "metric,value\nmean_ic,0.1\nmean_ic,0.9\n",
        )
        result = run_objective_check(tmp_path, {
            "id": "dup-metric",
            "type": "csv-metric",
            "path": "metrics.csv",
            "metric": "mean_ic",
            "expected": 0.9,
            "abs_tolerance": 0.01,
        })
        # First row (0.1) is used, not 0.9, so this should fail
        assert result["passed"] is False


# ---------- CSV metric tolerance ----------

class TestCSVMetricTolerance:
    def test_exact_match_passes(self, tmp_path: Path) -> None:
        _make_evidence_csv(tmp_path, "metrics.csv", "metric,value\nmean_ic,0.5\n")
        result = run_objective_check(tmp_path, {
            "id": "exact",
            "type": "csv-metric",
            "path": "metrics.csv",
            "metric": "mean_ic",
            "expected": 0.5,
            "abs_tolerance": 0.0,
        })
        assert result["passed"] is True

    def test_within_tolerance_passes(self, tmp_path: Path) -> None:
        _make_evidence_csv(tmp_path, "metrics.csv", "metric,value\nmean_ic,0.501\n")
        result = run_objective_check(tmp_path, {
            "id": "tol-pass",
            "type": "csv-metric",
            "path": "metrics.csv",
            "metric": "mean_ic",
            "expected": 0.5,
            "abs_tolerance": 0.01,
        })
        assert result["passed"] is True

    def test_outside_tolerance_fails(self, tmp_path: Path) -> None:
        _make_evidence_csv(tmp_path, "metrics.csv", "metric,value\nmean_ic,0.6\n")
        result = run_objective_check(tmp_path, {
            "id": "tol-fail",
            "type": "csv-metric",
            "path": "metrics.csv",
            "metric": "mean_ic",
            "expected": 0.5,
            "abs_tolerance": 0.01,
        })
        assert result["passed"] is False

    def test_csv_metric_check_uses_absolute_tolerance(self, tmp_path: Path) -> None:
        metrics = tmp_path / "evidence/artifacts/metrics.csv"
        metrics.parent.mkdir(parents=True)
        metrics.write_text("metric,value\nmean_ic,0.1234567\n", encoding="utf-8")
        result = run_objective_check(
            tmp_path,
            {
                "id": "mean-ic",
                "type": "csv-metric",
                "path": "metrics.csv",
                "metric": "mean_ic",
                "expected": 0.123456,
                "abs_tolerance": 1e-6,
                "required": True,
            },
        )
        assert result["passed"] is True


# ---------- JSON value ----------

class TestJSONValue:
    def test_match_passes(self, tmp_path: Path) -> None:
        _make_evidence_json(tmp_path, "result.json", {"status": "ok", "count": 42})
        result = run_objective_check(tmp_path, {
            "id": "json-match",
            "type": "json-value",
            "path": "result.json",
            "key_path": ["status"],
            "expected": "ok",
        })
        assert result["passed"] is True

    def test_mismatch_fails(self, tmp_path: Path) -> None:
        _make_evidence_json(tmp_path, "result.json", {"status": "fail"})
        result = run_objective_check(tmp_path, {
            "id": "json-mismatch",
            "type": "json-value",
            "path": "result.json",
            "key_path": ["status"],
            "expected": "ok",
        })
        assert result["passed"] is False

    def test_numeric_with_tolerance(self, tmp_path: Path) -> None:
        _make_evidence_json(tmp_path, "result.json", {"ic": 0.051})
        result = run_objective_check(tmp_path, {
            "id": "json-numeric",
            "type": "json-value",
            "path": "result.json",
            "key_path": ["ic"],
            "expected": 0.05,
            "abs_tolerance": 0.01,
        })
        assert result["passed"] is True


# ---------- Runtime import suffix ----------

class TestRuntimeImportSuffix:
    def test_correct_suffix_passes(self, tmp_path: Path) -> None:
        result = run_objective_check(tmp_path, {
            "id": "import-ok",
            "type": "runtime-import-path",
            "module": "json",
            "expected_path_suffix": "json/__init__.py",
        })
        assert result["passed"] is True

    def test_wrong_suffix_fails(self, tmp_path: Path) -> None:
        result = run_objective_check(tmp_path, {
            "id": "import-fail",
            "type": "runtime-import-path",
            "module": "json",
            "expected_path_suffix": "nonexistent.py",
        })
        assert result["passed"] is False


# ---------- Environment match ----------

class TestEnvironmentMatch:
    def test_matching_env_var_passes(self, tmp_path: Path) -> None:
        result = run_objective_check(
            tmp_path,
            {
                "id": "env-ok",
                "type": "environment-match",
                "variable": "MODE",
                "expected": "production",
            },
            environment={"MODE": "production"},
        )
        assert result["passed"] is True

    def test_mismatch_env_var_fails(self, tmp_path: Path) -> None:
        result = run_objective_check(
            tmp_path,
            {
                "id": "env-fail",
                "type": "environment-match",
                "variable": "MODE",
                "expected": "production",
            },
            environment={"MODE": "development"},
        )
        assert result["passed"] is False


# ---------- file-exists check ----------

class TestFileExists:
    def test_file_present_passes(self, tmp_path: Path) -> None:
        f = tmp_path / "output.txt"
        f.write_text("data", encoding="utf-8")
        result = run_objective_check(tmp_path, {
            "id": "exists-ok",
            "type": "file-exists",
            "path": "output.txt",
        })
        assert result["passed"] is True

    def test_file_missing_fails(self, tmp_path: Path) -> None:
        result = run_objective_check(tmp_path, {
            "id": "exists-fail",
            "type": "file-exists",
            "path": "nonexistent.txt",
        })
        assert result["passed"] is False


# ---------- artifact-glob min_matches/max_matches ----------

class TestArtifactGlobBounds:
    def test_within_bounds_passes(self, tmp_path: Path) -> None:
        _make_evidence_csv(tmp_path, "a.csv", "x\n1\n")
        _make_evidence_csv(tmp_path, "b.csv", "x\n2\n")
        result = run_objective_check(tmp_path, {
            "id": "glob-bounds",
            "type": "artifact-glob",
            "pattern": "*.csv",
            "min_matches": 1,
            "max_matches": 5,
        })
        assert result["passed"] is True

    def test_below_min_fails(self, tmp_path: Path) -> None:
        _make_evidence_csv(tmp_path, "a.csv", "x\n1\n")
        result = run_objective_check(tmp_path, {
            "id": "glob-below",
            "type": "artifact-glob",
            "pattern": "*.csv",
            "min_matches": 5,
        })
        assert result["passed"] is False

    def test_above_max_fails(self, tmp_path: Path) -> None:
        _make_evidence_csv(tmp_path, "a.csv", "x\n1\n")
        _make_evidence_csv(tmp_path, "b.csv", "x\n2\n")
        _make_evidence_csv(tmp_path, "c.csv", "x\n3\n")
        result = run_objective_check(tmp_path, {
            "id": "glob-above",
            "type": "artifact-glob",
            "pattern": "*.csv",
            "min_matches": 0,
            "max_matches": 1,
        })
        assert result["passed"] is False


# ---------- run_objective_checks (batch) ----------

class TestRunObjectiveChecks:
    def test_batch_returns_all_results(self, tmp_path: Path) -> None:
        f = tmp_path / "output.txt"
        f.write_text("data", encoding="utf-8")
        checks = [
            {"id": "c1", "type": "file-exists", "path": "output.txt"},
            {"id": "c2", "type": "file-exists", "path": "missing.txt"},
        ]
        results = run_objective_checks(tmp_path, checks)
        assert len(results) == 2
        assert results[0]["passed"] is True
        assert results[1]["passed"] is False


# ---------- verify_fixtures ----------

class TestVerifyFixtures:
    def test_valid_fixtures_pass(self, tmp_path: Path) -> None:
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        result = verify_fixtures(tmp_path, {})
        assert result["valid"] is True

    def test_hash_drift_detected(self, tmp_path: Path) -> None:
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        manifest = json.loads((tmp_path / "manifest.json").read_text())
        # Tamper with the first file
        first_entry = manifest["files"][0]
        target = tmp_path / first_entry["path"]
        if target.is_file():
            target.write_text("tampered", encoding="utf-8")
        result = verify_fixtures(tmp_path, {})
        assert result["valid"] is False
        assert any("hash mismatch" in e for e in result["errors"])
