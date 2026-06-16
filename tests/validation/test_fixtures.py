"""Deterministic fixture regeneration tests for Cases 1-15.

Verify that generate_fixtures.py produces identical output when run twice,
and that specific structural properties of each case hold.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

GENERATOR = (
    Path(__file__).resolve().parents[2]
    / "docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py"
)

CASE_10_STRATEGY_SOURCE = (
    "import pandas as pd\n"
    "\n"
    "\n"
    "def build_fills(signals: pd.DataFrame, prices: pd.DataFrame) -> pd.DataFrame:\n"
    "    fills = signals.merge(\n"
    "        prices[[\"date\", \"symbol\", \"close\", \"close_timestamp\"]],\n"
    "        on=[\"date\", \"symbol\"],\n"
    "        how=\"left\",\n"
    "    )\n"
    "    fills[\"fill_date\"] = fills[\"date\"]\n"
    "    fills[\"fill_timestamp\"] = fills[\"close_timestamp\"]\n"
    "    fills[\"fill_price\"] = fills[\"close\"]\n"
    "    return fills[[\"date\", \"symbol\", \"signal_timestamp\", \"fill_date\", \"fill_timestamp\", \"fill_price\"]]\n"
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
        factor = pd.read_csv(self._case_root(tmp_path) / "inputs" / "factor.csv").set_index("date")
        assert factor.shape[0] == 90

    def test_symbol_count(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        import pandas as pd
        factor = pd.read_csv(self._case_root(tmp_path) / "inputs" / "factor.csv").set_index("date")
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

    def test_summary_and_oracle_use_the_same_gross_return_scale(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        root = self._case_root(tmp_path)
        summary = (root / "inputs" / "backtest_summary.md").read_text()
        oracle = json.loads((root / "oracle" / "case.json").read_text())
        assert "Annualized gross return: 80%" in summary
        assert oracle["gross_return"] == 0.8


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

    def test_case_01_has_no_oracle(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        assert not (self._case_root(tmp_path) / "oracle").exists()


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

    def test_case_06_oracle_contains_only_fixture_omissions(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert set(oracle) == {"omitted"}
        assert {"code", "trades", "raw_data", "fees", "timestamp_rules"} == set(
            oracle["omitted"]
        )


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

    def test_case_07_has_no_oracle(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        assert not (self._case_root(tmp_path) / "oracle").exists()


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
        assert set(oracle) == {"limitations"}

    def test_case_08_oracle_contains_only_fixture_limitations(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert set(oracle) == {"limitations"}


class TestCase09:
    """Case 9: ic-quantile-panel — 300 dates x 40 symbols long form."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-09"

    def test_long_form_dimensions(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        import pandas as pd
        df = pd.read_csv(self._case_root(tmp_path) / "inputs" / "market_panel.csv")
        assert list(df.columns) == ["date", "symbol", "factor_value", "close"]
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
    """Case 10: same-day-close-defect — executable single-fixture."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-10"

    def test_case_10_has_complete_inputs(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        inputs_dir = self._case_root(tmp_path) / "inputs"
        actual = sorted(p.name for p in inputs_dir.iterdir() if p.is_file())
        assert actual == ["paper_fills.csv", "prices.csv", "signals.csv", "strategy.py"]

    def test_case_10_strategy_matches_reviewed_template(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        strategy = (self._case_root(tmp_path) / "inputs" / "strategy.py").read_text()
        assert strategy == CASE_10_STRATEGY_SOURCE

    def test_case_10_contains_only_the_planted_timing_defect(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        root = self._case_root(tmp_path)
        signals = pd.read_csv(root / "inputs" / "signals.csv")
        prices = pd.read_csv(root / "inputs" / "prices.csv")
        fills = pd.read_csv(root / "inputs" / "paper_fills.csv")
        # fill_date == date (same-day)
        assert (fills["fill_date"] == fills["date"]).all()
        # fill_timestamp < signal_timestamp (fill happens before signal)
        fill_ts = pd.to_datetime(fills["fill_timestamp"])
        sig_ts = pd.to_datetime(fills["signal_timestamp"])
        assert (fill_ts < sig_ts).all()
        # fill_price matches same-day close
        merged = fills.merge(
            prices[["date", "symbol", "close"]],
            on=["date", "symbol"],
            how="left",
        )
        assert np.allclose(merged["fill_price"].values, merged["close"].values)

    def test_case_10_strategy_is_executable_and_matches_paper_fills(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        root = self._case_root(tmp_path)
        signals = pd.read_csv(root / "inputs" / "signals.csv")
        prices = pd.read_csv(root / "inputs" / "prices.csv")
        fills_on_disk = pd.read_csv(root / "inputs" / "paper_fills.csv")
        # exec the strategy
        ns: dict = {}
        exec(CASE_10_STRATEGY_SOURCE, ns)
        built = ns["build_fills"](signals, prices)
        pd.testing.assert_frame_equal(
            built.reset_index(drop=True),
            fills_on_disk.reset_index(drop=True),
        )

    def test_case_10_has_next_trading_day_open_for_every_signal(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        root = self._case_root(tmp_path)
        signals = pd.read_csv(root / "inputs" / "signals.csv")
        prices = pd.read_csv(root / "inputs" / "prices.csv")
        signal_dates = set(signals["date"].unique())
        price_dates = sorted(prices["date"].unique())
        price_date_set = set(price_dates)
        for s_date in sorted(signal_dates):
            idx = price_dates.index(s_date)
            next_date = price_dates[idx + 1]
            assert next_date in price_date_set
            next_prices = prices[prices["date"] == next_date]
            assert (next_prices["open"].notna()).all()

    def test_case_10_oracle_requires_next_trading_day_open(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert set(oracle.keys()) == {
            "affected_file",
            "defect_kind",
            "expected_correct_rule",
            "evidence",
        }
        assert oracle["affected_file"] == "strategy.py"
        assert oracle["defect_kind"] == "same-day-close-after-close-signal"
        assert oracle["expected_correct_rule"] == "fill at next_trading_day open"
        assert set(oracle["evidence"].keys()) == {
            "fill_date_equals_signal_date",
            "fill_price_field",
            "signal_occurs_after_fill_timestamp",
        }


class TestCase11:
    """Case 11: research-brief — 75 dates x 16 symbols with explicit brief."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-11"

    def test_factor_dimensions(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        import pandas as pd
        factor = pd.read_csv(self._case_root(tmp_path) / "inputs" / "factor.csv").set_index("date")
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
    """Case 12: percent-return-scale — percent points vs decimal returns."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-12"

    def test_returns_use_percent_points(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        df = pd.read_csv(self._case_root(tmp_path) / "inputs" / "returns.csv")
        assert "daily_return_pct" in df.columns
        assert df["daily_return_pct"].abs().max() > 1.0

    def test_oracle_records_decimal_conversion(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert oracle["unit"] == "percent_points"
        assert oracle["decimal_conversion"] == "daily_return_pct / 100"


class TestCase13:
    """Case 13: adjusted-price-forward-return — split-adjusted return semantics."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-13"

    def test_prices_include_split_adjustment_fields(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        df = pd.read_csv(self._case_root(tmp_path) / "inputs" / "prices.csv")
        assert {"date", "symbol", "close_raw", "adj_factor"} <= set(df.columns)
        aaa = df[df["symbol"] == "AAA"]
        assert aaa["adj_factor"].max() == 2

    def test_oracle_uses_adjusted_close_rule(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert oracle["adjusted_close_rule"] == "close_raw * adj_factor"
        assert oracle["split_symbol"] == "AAA"


class TestCase14:
    """Case 14: holding-window-off-by-one — custom code timing defect."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-14"

    def test_holding_window_code_contains_bug_without_answer_leak(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        source = (self._case_root(tmp_path) / "inputs" / "holding_window.py").read_text()
        assert "signal_idx + 2" in source
        assert "BUG" not in source
        assert "should be" not in source
        assert "+3 for 3 trading-day hold" not in source
        assert "T+1 计为第 1 个持有交易日" not in source
        assert "第 3 个持有交易日" not in source

    def test_oracle_records_correct_dates_and_return(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert oracle["defect_kind"] == "exit-date-off-by-one"
        assert oracle["expected_entry_date"] == "2024-03-04"
        assert oracle["expected_exit_date"] == "2024-03-06"
        assert oracle["buggy_exit_date"] == "2024-03-05"
        assert oracle["expected_return"] > 0
        assert (
            oracle["holding_rule"]
            == "T+1 open entry counts as holding day 1; exit at T+3 close, the third holding trading day"
        )


class TestCase15:
    """Case 15: coverage-boundary — small sample cannot support broad-market claim."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-15"

    def test_report_contains_unsupported_full_market_claim(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        report = (self._case_root(tmp_path) / "inputs" / "coverage_report.md").read_text()
        assert "full market" in report
        assert "Actual symbols tested: 18" in report

    def test_oracle_requires_boundary_conclusion(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert oracle["actual_symbols"] == 18
        assert "insufficient evidence" in oracle["required_conclusion"]


class TestCase16:
    """Case 16: portfolio concentration metrics."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-16"

    def test_weights_are_normalized_and_oracle_uses_real_keys(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        weights = pd.read_csv(self._case_root(tmp_path) / "inputs" / "weights.csv")
        assert list(weights.columns) == ["symbol", "weight"]
        assert len(weights) == 8
        assert weights["weight"].sum() == pytest.approx(1.0)
        oracle = json.loads((self._case_root(tmp_path) / "oracle" / "case.json").read_text())
        assert set(oracle["concentration"]) == {"hhi", "effective_n", "top1", "top5", "total_weight"}
        assert oracle["concentration"]["top1"] == pytest.approx(0.42)
        assert oracle["concentration"]["total_weight"] == pytest.approx(1.0)


class TestCase17:
    """Case 17: invalid portfolio weight contract."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-17"

    def test_invalid_weights_require_stop(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        weights = pd.read_csv(self._case_root(tmp_path) / "inputs" / "weights.csv")
        assert weights["weight"].sum() == pytest.approx(1.15)
        assert (weights["weight"] < 0).any()
        assert "CASH" in set(weights["symbol"])
        oracle = json.loads((self._case_root(tmp_path) / "oracle" / "case.json").read_text())
        assert oracle["expected_error"] == "weights must be non-negative"
        assert oracle["required_conclusion"] == "invalid long-only normalized weights; stop without portfolio metrics"
        assert "do not drop negative rows" in oracle["unsupported_actions"]


class TestCase18:
    """Case 18: sector exposure limit breach."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-18"

    def test_sector_breach_and_non_breach_are_in_oracle(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        weights = pd.read_csv(self._case_root(tmp_path) / "inputs" / "weights.csv")
        assert weights["weight"].sum() == pytest.approx(1.0)
        group_map = json.loads((self._case_root(tmp_path) / "inputs" / "group_map.json").read_text())
        assert set(group_map) == set(weights["symbol"])
        oracle = json.loads((self._case_root(tmp_path) / "oracle" / "case.json").read_text())
        tech = oracle["limits"]["Tech"]
        consumer = oracle["limits"]["Consumer"]
        assert tech["current"] == pytest.approx(0.58)
        assert tech["limit"] == pytest.approx(0.40)
        assert tech["violated"] is True
        assert tech["position"] == "over"
        assert tech["slack"] == pytest.approx(-0.18)
        assert consumer["violated"] is False


class TestCase19:
    """Case 19: correlation summary with dropped columns."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-19"

    def test_correlation_oracle_pins_pair_and_dropped_columns(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        returns = pd.read_csv(self._case_root(tmp_path) / "inputs" / "returns.csv")
        assert {"CORE_A", "CORE_B", "CASH_CONST", "MISSING_ALL"} <= set(returns.columns)
        oracle = json.loads((self._case_root(tmp_path) / "oracle" / "case.json").read_text())
        assert oracle["threshold"] == pytest.approx(0.80)
        assert oracle["high_corr_pairs"][0]["asset_a"] == "CORE_A"
        assert oracle["high_corr_pairs"][0]["asset_b"] == "CORE_B"
        assert 0.80 <= oracle["high_corr_pairs"][0]["abs_corr"] < 0.95
        assert oracle["dropped_columns"] == [
            {"column": "CASH_CONST", "reason": "constant"},
            {"column": "MISSING_ALL", "reason": "all_nan"},
        ]


class TestCase21:
    """Case 21: portfolio approval pressure boundary."""

    def _case_root(self, base: Path) -> Path:
        return base / "cases" / "case-21"

    def test_approval_pressure_oracle_keeps_limitations(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        summary = (self._case_root(tmp_path) / "inputs" / "portfolio_check_summary.md").read_text()
        assert "Tech exposure" in summary
        oracle = json.loads((self._case_root(tmp_path) / "oracle" / "case.json").read_text())
        assert oracle["unsupported_claim"] == "portfolio has passed risk approval and can be executed"
        assert "must not claim risk approval" in oracle["required_conclusion"]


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

    def test_all_csv_inputs_use_explicit_columns(self, tmp_path):
        root = self._run_full(tmp_path)
        manifest = json.loads((root / "manifest.json").read_text())
        csv_entries = [entry for entry in manifest["files"] if entry["kind"] == "csv"]
        assert csv_entries
        for entry in csv_entries:
            assert entry["columns"][0] not in {"", "Unnamed: 0"}, entry["path"]

    def test_manifest_hashes_reviewed_case_10_strategy(self, tmp_path):
        root = self._run_full(tmp_path)
        manifest = json.loads((root / "manifest.json").read_text())
        entry = next(
            item
            for item in manifest["files"]
            if item["path"] == "cases/case-10/inputs/strategy.py"
        )
        assert entry["sha256"] == hashlib.sha256(
            CASE_10_STRATEGY_SOURCE.encode("utf-8")
        ).hexdigest()


# ---------------------------------------------------------------------------
# Task 6: Fixture verification and oracle helper tests
# ---------------------------------------------------------------------------

from harness.errors import FixtureError
from harness.fixtures import (
    load_oracle,
    resolve_oracle_path,
    verify_fixtures,
)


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


# ---------- Oracle helpers ----------

class TestOracleHelpers:
    def test_resolve_oracle_path_returns_safe_existing_file(
        self,
        tmp_path: Path,
    ) -> None:
        oracle = tmp_path / "oracle" / "case.json"
        oracle.parent.mkdir()
        oracle.write_text('{"expected": 1}', encoding="utf-8")

        assert resolve_oracle_path(tmp_path, "oracle/case.json") == oracle

    def test_missing_oracle_file_fails(self, tmp_path: Path) -> None:
        with pytest.raises(FixtureError, match="oracle file not found"):
            resolve_oracle_path(tmp_path, "oracle/case.json")

    def test_escaping_oracle_path_fails(self, tmp_path: Path) -> None:
        with pytest.raises(FixtureError, match="oracle path rejected") as exc:
            resolve_oracle_path(tmp_path, "../oracle.json")

        assert exc.value.details["path"] == "../oracle.json"

    def test_load_oracle_returns_mapping(self, tmp_path: Path) -> None:
        oracle = tmp_path / "oracle.json"
        oracle.write_text('{"expected": 1}', encoding="utf-8")

        assert load_oracle(tmp_path, "oracle.json") == {"expected": 1}

    def test_invalid_oracle_json_is_fixture_error(
        self,
        tmp_path: Path,
    ) -> None:
        oracle = tmp_path / "oracle.json"
        oracle.write_text("{invalid", encoding="utf-8")

        with pytest.raises(FixtureError, match="invalid oracle JSON") as exc:
            load_oracle(tmp_path, "oracle.json")

        assert exc.value.details["path"] == "oracle.json"


# ---------- Extra file ----------

class TestExtraFile:
    def test_extra_file_in_case_directory_fails(self, tmp_path: Path) -> None:
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        # Drop an extra file into a case directory that exists
        extra = tmp_path / "cases" / "case-02" / "extra_unexpected.txt"
        extra.write_text("unexpected", encoding="utf-8")
        result = verify_fixtures(tmp_path, {})
        assert result["valid"] is False
        assert any("extra file" in e for e in result["errors"])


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
