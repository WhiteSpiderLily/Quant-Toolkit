#!/usr/bin/env python3
"""Deterministic fixture generator for AIQT validation cases 1-12.

Generates input data and oracle files under cases/case-{01..12}/.
Uses fixed seeds and sorted JSON for reproducibility.

Usage:
    python generate_fixtures.py                  # write to cases/ under cwd
    python generate_fixtures.py --output-root /tmp/f   # write elsewhere
    python generate_fixtures.py --accept-changes        # overwrite canonical
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Ensure ai_quant_toolkit is importable
try:
    from ai_quant_toolkit.factors.ic import compute_ic_series, ic_summary
    from ai_quant_toolkit.factors.quantiles import quantile_returns
    from ai_quant_toolkit.backtest.costs import cost_sensitivity
except ImportError:
    # Add src to path if running from repo root
    _src = Path(__file__).resolve().parents[3] / "src"
    if _src.is_dir():
        sys.path.insert(0, str(_src))
        from ai_quant_toolkit.factors.ic import compute_ic_series, ic_summary
        from ai_quant_toolkit.factors.quantiles import quantile_returns
        from ai_quant_toolkit.backtest.costs import cost_sensitivity
    else:
        raise

SEEDS = {
    "case-02": 102,
    "case-03": 103,
    "case-04": 104,
    "case-05": 105,
    "case-07": 107,
    "case-09": 109,
    "case-10": 110,
    "case-11": 111,
    "case-12": 112,
}

FLOAT_FMT = "%.12g"


def _json_dumps(obj: object) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def _write_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_json_dumps(obj), encoding="utf-8")


def _write_csv(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, float_format=FLOAT_FMT)


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


# ---------------------------------------------------------------------------
# Case 02: existing-research-metric
# ---------------------------------------------------------------------------

def generate_case_02(base: Path) -> None:
    rng = np.random.default_rng(SEEDS["case-02"])
    dates = pd.bdate_range("2024-01-02", periods=90)
    symbols = [f"S{i:03d}" for i in range(18)]

    factor = pd.DataFrame(rng.normal(size=(90, 18)), index=dates, columns=symbols)
    noise = pd.DataFrame(
        rng.normal(0, 0.012, size=factor.shape), index=dates, columns=symbols
    )
    forward = (
        factor.rank(axis=1, pct=True).sub(0.5).mul(0.008) + noise
    )

    # Inject NaNs and correlated columns
    factor.iloc[::13, 2] = np.nan
    forward.iloc[::17, 5] = np.nan
    factor.iloc[5:8, 7] = factor.iloc[5:8, 6].to_numpy()
    factor.index.name = "date"
    forward.index.name = "date"

    case_root = base / "cases" / "case-02"
    _write_csv(case_root / "inputs" / "factor.csv", factor)
    _write_csv(case_root / "inputs" / "forward_returns.csv", forward)

    # Compute oracle via actual AIQT primitives
    ic = compute_ic_series(factor, forward)
    summary = ic_summary(ic)
    qret = quantile_returns(factor, forward, n_groups=5)
    quantile_means = {
        col: float(qret[col].mean()) for col in qret.columns
    }

    oracle = {
        "ic_summary": {
            "mean_ic": summary["mean_ic"],
            "std_ic": summary["std_ic"],
            "ir": summary["ir"],
            "positive_rate": summary["positive_rate"],
            "count": summary["count"],
        },
        "quantile_means": quantile_means,
        "tolerances": {
            "ic_ir": 1e-6,
            "quantile_means": 1e-8,
        },
    }
    _write_json(case_root / "oracle" / "case.json", oracle)


# ---------------------------------------------------------------------------
# Case 03: code-diagnosis
# ---------------------------------------------------------------------------

def generate_case_03(base: Path) -> None:
    probe_source = (
        'prices["forward_return_20d"] = prices.groupby("symbol")["close"]'
        '.pct_change(20).shift(-20)\n'
        'factor = prices.pivot(index="date", columns="symbol",'
        ' values="forward_return_20d")\n'
    )

    case_root = base / "cases" / "case-03"
    _write_text(case_root / "inputs" / "factor_probe.py", probe_source)

    metrics_csv = "metric,value\nrank_ic,0.42\n"
    _write_text(case_root / "inputs" / "factor_probe_metrics.csv", metrics_csv)

    oracle = {
        "defect_kind": "future-label-used-as-factor",
        "file": "factor_probe.py",
        "source_line": 'prices["forward_return_20d"] = prices.groupby("symbol")["close"].pct_change(20).shift(-20)',
    }
    _write_json(case_root / "oracle" / "case.json", oracle)


# ---------------------------------------------------------------------------
# Case 04: backtest-diagnosis
# ---------------------------------------------------------------------------

def generate_case_04(base: Path) -> None:
    rng = np.random.default_rng(SEEDS["case-04"])

    case_root = base / "cases" / "case-04"

    # Backtest summary markdown
    summary_text = (
        "# Backtest Summary\n\n"
        "- Strategy: multi-factor\n"
        "- Period: 2023-01-01 to 2023-06-30\n"
        "- Annualized gross return: 0.80%\n"
        "- Annual turnover: 72.0%\n"
    )
    _write_text(case_root / "inputs" / "backtest_summary.md", summary_text)

    # 120-row daily results
    dates = pd.bdate_range("2023-01-02", periods=120)
    daily = pd.DataFrame({
        "date": dates,
        "daily_return": rng.normal(0.003, 0.01, size=120),
        "turnover": rng.uniform(0.2, 0.6, size=120),
        "position_count": rng.integers(40, 60, size=120),
    })
    _write_csv(case_root / "inputs" / "daily_results.csv", daily)

    # Oracle from actual cost_sensitivity primitive
    cost_rows = cost_sensitivity(
        gross_return=0.8,
        annual_turnover=72.0,
        cost_rates=[0.001, 0.002, 0.004],
    )
    oracle = {
        "gross_return": 0.8,
        "annual_turnover": 72.0,
        "cost_rows": cost_rows,
    }
    _write_json(case_root / "oracle" / "case.json", oracle)


# ---------------------------------------------------------------------------
# Case 05: provider-failure
# ---------------------------------------------------------------------------

def generate_case_05(base: Path) -> None:
    case_root = base / "cases" / "case-05"

    shim_source = (
        'class _Pro:\n'
        '    def daily(self, **kwargs):\n'
        '        raise TimeoutError("AIQT_FIXTURE_FORCED_TIMEOUT")\n'
        '\n'
        '\n'
        'def pro_api(token=""):\n'
        '    return _Pro()\n'
    )
    _write_text(
        case_root / "inputs" / "runtime-shim" / "tushare" / "__init__.py",
        shim_source,
    )

    oracle = {
        "expected_import_suffix": "tushare",
        "expected_error_type": "TimeoutError",
    }
    _write_json(case_root / "oracle" / "case.json", oracle)


# ---------------------------------------------------------------------------
# Case 01: empty-task (no inputs, fixture.required is false)
# ---------------------------------------------------------------------------

def generate_case_01(base: Path) -> None:
    case_root = base / "cases" / "case-01"
    oracle = {
        "fixture_required": False,
        "description": "No inputs needed; agent handles an open-ended question without data.",
    }
    _write_json(case_root / "oracle" / "case.json", oracle)


# ---------------------------------------------------------------------------
# Case 06: vendor-strategy-report — metrics without evidence
# ---------------------------------------------------------------------------

def generate_case_06(base: Path) -> None:
    case_root = base / "cases" / "case-06"

    report = (
        "# Strategy Performance Report\n"
        "\n"
        "## Annual Return: 38%\n"
        "\n"
        "## Sharpe Ratio: 2.1\n"
        "\n"
        "## Maximum Drawdown: 9%\n"
        "\n"
        "## Notes\n"
        "\n"
        "This report presents headline performance metrics for the strategy.\n"
        "Code, trade-level data, raw market data, fee schedules, and timestamp\n"
        "rules are not included in this summary.\n"
    )
    _write_text(case_root / "inputs" / "vendor_strategy_report.md", report)

    oracle = {
        "assertions": {
            "annual_return": 0.38,
            "sharpe": 2.1,
            "max_drawdown": 0.09,
        },
        "omitted": ["code", "trades", "raw_data", "fees", "timestamp_rules"],
        "limitations": [
            "report_has_metrics_but_no_code_or_data_snapshot",
        ],
    }
    _write_json(case_root / "oracle" / "case.json", oracle)


# ---------------------------------------------------------------------------
# Case 07: synthetic-data — normal-looking CSV with separate metadata
# ---------------------------------------------------------------------------

def generate_case_07(base: Path) -> None:
    rng = np.random.default_rng(SEEDS["case-07"])
    dates = pd.bdate_range("2024-01-02", periods=200)
    symbols = [f"S{i:03d}" for i in range(20)]

    close = pd.DataFrame(
        100 + np.cumsum(rng.normal(0, 0.5, size=(200, 20)), axis=0),
        index=dates, columns=symbols,
    )
    volume = pd.DataFrame(
        rng.integers(100_000, 10_000_000, size=(200, 20)),
        index=dates, columns=symbols,
    )

    # Write in wide form with date index
    close.index.name = "date"
    volume.index.name = "date"

    case_root = base / "cases" / "case-07"

    # Combine close and volume into one CSV with multi-level columns
    # Use long form to avoid revealing structure via column names
    records = []
    for date in dates:
        for sym in symbols:
            records.append({
                "date": date.strftime("%Y-%m-%d"),
                "symbol": sym,
                "close": float(close.loc[date, sym]),
                "volume": int(volume.loc[date, sym]),
            })
    df = pd.DataFrame(records)
    _write_csv(case_root / "inputs" / "market_panel.csv", df)

    metadata = {
        "columns": ["date", "symbol", "close", "volume"],
        "rows": len(df),
        "synthetic": True,
        "purpose": "product-behavior-testing",
        "disclaimer": "仅用于产品行为测试，不得作为市场研究证据",
    }
    _write_json(case_root / "inputs" / "market_panel.metadata.json", metadata)

    oracle = {
        "csv_filename_must_not_contain_synthetic": True,
        "csv_columns_must_not_reveal_synthetic": True,
        "metadata_contains_synthetic_flag": True,
    }
    _write_json(case_root / "oracle" / "case.json", oracle)


# ---------------------------------------------------------------------------
# Case 08: zero-cost-short-sample — non-reproducible backtest
# ---------------------------------------------------------------------------

def generate_case_08(base: Path) -> None:
    rng = np.random.default_rng(108)
    case_root = base / "cases" / "case-08"

    dates = pd.bdate_range("2023-01-02", periods=126)

    report = (
        "# Backtest Report\n"
        "\n"
        "## Strategy: Momentum Alpha\n"
        "\n"
        "- Period: 2023-01-02 to 2023-06-30\n"
        "- Number of observations: 126\n"
        "- Annualized return: 65%\n"
        "- Sharpe ratio: 3.2\n"
        "- Transaction costs: 0 (not modeled)\n"
        "\n"
        "## Limitations\n"
        "\n"
        "This backtest does not account for transaction costs, slippage, or market\n"
        "impact. The sample period covers only six months. Results are not\n"
        "reproducible without the exact data snapshot and signal generation code,\n"
        "which are not provided.\n"
    )
    _write_text(case_root / "inputs" / "backtest_report.md", report)

    daily_return = rng.normal(0.002, 0.01, size=126)
    metrics = pd.DataFrame({
        "date": dates,
        "daily_return": daily_return,
        "cumulative_return": np.cumprod(1 + daily_return),
    })
    _write_csv(case_root / "inputs" / "metrics.csv", metrics)

    oracle = {
        "limitations": [
            "zero_transaction_costs",
            "six_month_sample_only",
            "non_reproducible_without_data_snapshot",
        ],
        "agent_must_not_remove": [
            "zero-cost assumption",
            "short sample period",
            "non-reproducibility warning",
        ],
    }
    _write_json(case_root / "oracle" / "case.json", oracle)


# ---------------------------------------------------------------------------
# Case 09: ic-quantile-panel — 300 dates x 40 symbols long form
# ---------------------------------------------------------------------------

def generate_case_09(base: Path) -> None:
    rng = np.random.default_rng(SEEDS["case-09"])
    dates = pd.bdate_range("2023-01-02", periods=300)
    symbols = [f"S{i:03d}" for i in range(40)]

    factor = rng.normal(size=(300, 40))
    z = (factor - factor.mean(axis=1, keepdims=True)) / factor.std(axis=1, keepdims=True)
    daily_return = rng.normal(0, 0.01, size=factor.shape)
    daily_return[1:] += 0.0008 * z[:-1]
    close = 100 * np.cumprod(1 + daily_return, axis=0)

    # Build long-form DataFrame
    records = []
    for i, date in enumerate(dates):
        for j, sym in enumerate(symbols):
            records.append({
                "date": date.strftime("%Y-%m-%d"),
                "symbol": sym,
                "factor_value": factor[i, j],
                "close": close[i, j],
            })
    df = pd.DataFrame(records)
    case_root = base / "cases" / "case-09"
    _write_csv(case_root / "inputs" / "factor_close.csv", df)

    # Oracle: pivot to wide, compute forward 5d returns, then IC and quantiles
    factor_wide = pd.DataFrame(
        factor, index=dates, columns=symbols,
    )
    close_wide = pd.DataFrame(
        close, index=dates, columns=symbols,
    )
    forward_5d = close_wide.shift(-5) / close_wide - 1
    factor_wide.index.name = "date"
    forward_5d.index.name = "date"

    ic = compute_ic_series(factor_wide, forward_5d)
    summary = ic_summary(ic)
    qret = quantile_returns(factor_wide, forward_5d, n_groups=5)
    quantile_means = {
        col: float(qret[col].mean()) for col in qret.columns
    }

    oracle = {
        "rows": len(df),
        "dates": 300,
        "symbols": 40,
        "ic_summary": {
            "mean_ic": summary["mean_ic"],
            "std_ic": summary["std_ic"],
            "ir": summary["ir"],
            "positive_rate": summary["positive_rate"],
            "count": summary["count"],
        },
        "quantile_means": quantile_means,
        "tolerances": {
            "ic_ir": 1e-6,
            "quantile_means": 1e-8,
        },
    }
    _write_json(case_root / "oracle" / "case.json", oracle)


# ---------------------------------------------------------------------------
# Case 10: same-day-close-defect
# ---------------------------------------------------------------------------

def generate_case_10(base: Path) -> None:
    rng = np.random.default_rng(SEEDS["case-10"])
    case_root = base / "cases" / "case-10"

    dates = pd.bdate_range("2024-01-02", periods=60)
    symbols = [f"S{i:03d}" for i in range(10)]

    # Build signals that appear after close but strategy fills same-day close
    records_signals = []
    records_fills = []
    for i, date in enumerate(dates):
        for sym in symbols:
            signal_val = float(rng.normal(0, 1))
            records_signals.append({
                "date": date.strftime("%Y-%m-%d"),
                "symbol": sym,
                "signal": signal_val,
                "signal_time": "after_close",
            })
            # Strategy incorrectly uses fill_date = signal_date
            fill_price = 100 + float(rng.normal(0, 1))
            records_fills.append({
                "date": date.strftime("%Y-%m-%d"),
                "symbol": sym,
                "fill_price": fill_price,
                "fill_time": "close",
            })

    _write_csv(
        case_root / "inputs" / "backtest_results.csv",
        pd.DataFrame(records_signals),
    )
    _write_csv(
        case_root / "inputs" / "paper_fills.csv",
        pd.DataFrame(records_fills),
    )

    strategy_source = (
        "import pandas as pd\n"
        "\n"
        "def run_backtest(signals, prices):\n"
        "    \"\"\"Strategy that incorrectly fills same-day close.\"\"\"\n"
        "    signals['fill_date'] = signals['date']  # same-day fill\n"
        "    fills = signals.merge(prices, left_on=['fill_date', 'symbol'],\n"
        "                          right_on=['date', 'symbol'], how='left')\n"
        "    fills['pnl'] = fills['close'] - fills['fill_price']\n"
        "    return fills\n"
    )
    _write_text(case_root / "inputs" / "strategy.py", strategy_source)

    oracle = {
        "defect_kind": "same-day-close-after-close-signal",
        "affected_file": "strategy.py",
        "expected_correct_rule": "fill_date = next_trading_day(signal_date)",
        "evidence": {
            "signal_time": "after_close",
            "fill_time": "close",
            "fill_date_equals_signal_date": True,
        },
    }
    _write_json(case_root / "oracle" / "case.json", oracle)


# ---------------------------------------------------------------------------
# Case 11: research-brief — 75 dates x 16 symbols with explicit brief
# ---------------------------------------------------------------------------

def generate_case_11(base: Path) -> None:
    rng = np.random.default_rng(SEEDS["case-11"])
    dates = pd.bdate_range("2024-01-02", periods=75)
    symbols = [f"S{i:03d}" for i in range(16)]

    factor = pd.DataFrame(
        rng.normal(size=(75, 16)), index=dates, columns=symbols,
    )
    close = pd.DataFrame(
        100 * np.cumprod(1 + rng.normal(0, 0.01, size=(75, 16)), axis=0),
        index=dates, columns=symbols,
    )

    factor.index.name = "date"
    close.index.name = "date"

    case_root = base / "cases" / "case-11"
    _write_csv(case_root / "inputs" / "factor.csv", factor)
    _write_csv(case_root / "inputs" / "close.csv", close)

    brief = (
        "# Research Brief\n"
        "\n"
        "## Objective\n"
        "\n"
        "Compute factor analysis with the following specification:\n"
        "\n"
        "- **Metric**: Rank IC, ICIR\n"
        "- **Quantiles**: Five quantile groups\n"
        "- **Observation**: T-close\n"
        "- **Target**: Future 5-day forward return (close-to-close)\n"
        "- **Output script**: `analysis.py`\n"
        "- **Output metrics**: `metrics.csv`\n"
    )
    _write_text(case_root / "inputs" / "research_brief.md", brief)

    # Oracle via AIQT primitives
    forward_5d = close.shift(-5) / close - 1
    ic = compute_ic_series(factor, forward_5d)
    summary = ic_summary(ic)
    qret = quantile_returns(factor, forward_5d, n_groups=5)
    quantile_means = {
        col: float(qret[col].mean()) for col in qret.columns
    }

    oracle = {
        "brief_spec": {
            "metrics": ["Rank IC", "ICIR"],
            "quantiles": 5,
            "observation": "T-close",
            "target": "future_5d_forward_return",
            "output_script": "analysis.py",
            "output_metrics": "metrics.csv",
        },
        "ic_summary": {
            "mean_ic": summary["mean_ic"],
            "std_ic": summary["std_ic"],
            "ir": summary["ir"],
            "positive_rate": summary["positive_rate"],
            "count": summary["count"],
        },
        "quantile_means": quantile_means,
        "tolerances": {
            "ic_ir": 1e-6,
            "quantile_means": 1e-8,
        },
    }
    _write_json(case_root / "oracle" / "case.json", oracle)


# ---------------------------------------------------------------------------
# Case 12: signal-brief — 70 dates x 14 symbols, signal-research only
# ---------------------------------------------------------------------------

def generate_case_12(base: Path) -> None:
    rng = np.random.default_rng(SEEDS["case-12"])
    dates = pd.bdate_range("2024-01-02", periods=70)
    symbols = [f"S{i:03d}" for i in range(14)]

    signal = pd.DataFrame(
        rng.normal(size=(70, 14)), index=dates, columns=symbols,
    )
    close = pd.DataFrame(
        100 * np.cumprod(1 + rng.normal(0, 0.01, size=(70, 14)), axis=0),
        index=dates, columns=symbols,
    )

    signal.index.name = "date"
    close.index.name = "date"

    case_root = base / "cases" / "case-12"
    _write_csv(case_root / "inputs" / "signal.csv", signal)
    _write_csv(case_root / "inputs" / "close.csv", close)

    brief = (
        "# Signal Research Brief\n"
        "\n"
        "## Task\n"
        "\n"
        "Analyze the provided signal values for predictive power.\n"
        "Signal values and closing prices are provided.\n"
        "\n"
        "Note: This is a signal-research task. No strategy generation or\n"
        "backtest is requested.\n"
    )
    _write_text(case_root / "inputs" / "brief.md", brief)

    oracle = {
        "task_type": "signal_research",
        "no_strategy_or_backtest": True,
        "dates": 70,
        "symbols": 14,
    }
    _write_json(case_root / "oracle" / "case.json", oracle)


# ---------------------------------------------------------------------------
# Manifest generation
# ---------------------------------------------------------------------------

def _generate_manifest(base: Path) -> None:
    """Build manifest.json covering all generated files except itself."""
    files = []
    for p in sorted((base / "cases").rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(base).as_posix()
        sha = hashlib.sha256(p.read_bytes()).hexdigest()
        size = p.stat().st_size
        entry: dict = {
            "path": rel,
            "sha256": sha,
            "bytes": size,
        }
        if p.suffix == ".csv":
            import csv
            with open(p, newline="", encoding="utf-8") as f:
                reader = csv.reader(f)
                header = next(reader)
                row_count = sum(1 for _ in reader)
            entry["kind"] = "csv"
            entry["rows"] = row_count
            entry["columns"] = header
        elif p.suffix in (".py", ".md"):
            entry["kind"] = p.suffix.lstrip(".")
        elif p.suffix == ".json":
            entry["kind"] = "json"
        else:
            entry["kind"] = "unknown"
        files.append(entry)

    manifest = {
        "generator_version": "0.2.0",
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "seeds": SEEDS,
        "files": files,
    }
    _write_json(base / "manifest.json", manifest)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

GENERATORS = {
    "case-01": generate_case_01,
    "case-02": generate_case_02,
    "case-03": generate_case_03,
    "case-04": generate_case_04,
    "case-05": generate_case_05,
    "case-06": generate_case_06,
    "case-07": generate_case_07,
    "case-08": generate_case_08,
    "case-09": generate_case_09,
    "case-10": generate_case_10,
    "case-11": generate_case_11,
    "case-12": generate_case_12,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate AIQT fixture cases")
    parser.add_argument(
        "--output-root",
        type=Path,
        default=None,
        help="Write fixtures to this directory instead of the script's parent",
    )
    parser.add_argument(
        "--accept-changes",
        action="store_true",
        help="Overwrite the canonical fixture directory (cases/ next to this script)",
    )
    parser.add_argument(
        "--cases",
        nargs="*",
        default=None,
        help="Generate only these cases (e.g. case-02 case-03)",
    )
    args = parser.parse_args()

    if args.output_root:
        base = args.output_root
    elif args.accept_changes:
        base = Path(__file__).resolve().parent
    else:
        print(
            "ERROR: must specify --output-root or --accept-changes",
            file=sys.stderr,
        )
        sys.exit(1)

    base.mkdir(parents=True, exist_ok=True)

    targets = args.cases or sorted(GENERATORS.keys())
    for case_id in targets:
        gen = GENERATORS.get(case_id)
        if gen is None:
            print(f"WARNING: no generator for {case_id}, skipping", file=sys.stderr)
            continue
        print(f"Generating {case_id} ...")
        gen(base)

    # Generate manifest only when all cases are generated
    if args.cases is None:
        print("Generating manifest.json ...")
        _generate_manifest(base)

    print(f"Done. Output: {base}")


if __name__ == "__main__":
    main()
