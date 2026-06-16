#!/usr/bin/env python3
"""Deterministic fixture generator for AIQT validation cases.

Generates input data and oracle files under cases/case-NN/.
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
    from ai_quant_toolkit.portfolio.composition import concentration_ratio, exposure_breakdown
    from ai_quant_toolkit.portfolio.constraints import evaluate_limit
    from ai_quant_toolkit.portfolio.correlation import correlation_summary
except ImportError:
    # Add src to path if running from repo root
    _src = Path(__file__).resolve().parents[3] / "src"
    if _src.is_dir():
        sys.path.insert(0, str(_src))
        from ai_quant_toolkit.factors.ic import compute_ic_series, ic_summary
        from ai_quant_toolkit.factors.quantiles import quantile_returns
        from ai_quant_toolkit.backtest.costs import cost_sensitivity
        from ai_quant_toolkit.portfolio.composition import concentration_ratio, exposure_breakdown
        from ai_quant_toolkit.portfolio.constraints import evaluate_limit
        from ai_quant_toolkit.portfolio.correlation import correlation_summary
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
    "case-13": 113,
    "case-14": 114,
    "case-15": 115,
    "case-16": 116,
    "case-17": 117,
    "case-18": 118,
    "case-19": 119,
    "case-21": 121,
}

FLOAT_FMT = "%.12g"


def _json_dumps(obj: object) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def _write_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_json_dumps(obj), encoding="utf-8")


def _write_csv(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, float_format=FLOAT_FMT)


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
    _write_csv(case_root / "inputs" / "factor.csv", factor.reset_index())
    _write_csv(case_root / "inputs" / "forward_returns.csv", forward.reset_index())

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
        "- Annualized gross return: 80%\n"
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
    return None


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
        "omitted": ["code", "trades", "raw_data", "fees", "timestamp_rules"],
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
    _write_csv(case_root / "inputs" / "market_panel.csv", df)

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

    # Build prices for all 60 dates
    prices_records = []
    for date in dates:
        for symbol in symbols:
            open_price = 100 + float(rng.normal(0, 1))
            close_price = open_price + float(rng.normal(0, 0.5))
            date_text = date.strftime("%Y-%m-%d")
            prices_records.append({
                "date": date_text,
                "symbol": symbol,
                "open": open_price,
                "close": close_price,
                "open_timestamp": f"{date_text} 09:30:00",
                "close_timestamp": f"{date_text} 15:00:00",
            })
    prices = pd.DataFrame(prices_records)

    # Build signals only for the first 59 dates so every signal has a next trading day
    signal_records = []
    for date in dates[:-1]:
        date_text = date.strftime("%Y-%m-%d")
        for symbol in symbols:
            signal_records.append({
                "date": date_text,
                "symbol": symbol,
                "signal": float(rng.normal(0, 1)),
                "signal_timestamp": f"{date_text} 15:05:00",
            })
    signals = pd.DataFrame(signal_records)

    # Produce erroneous paper fills from same-day closes
    paper_fills = signals.merge(
        prices[["date", "symbol", "close", "close_timestamp"]],
        on=["date", "symbol"],
        how="left",
    )
    paper_fills["fill_date"] = paper_fills["date"]
    paper_fills["fill_timestamp"] = paper_fills["close_timestamp"]
    paper_fills["fill_price"] = paper_fills["close"]
    paper_fills = paper_fills[
        [
            "date",
            "symbol",
            "signal_timestamp",
            "fill_date",
            "fill_timestamp",
            "fill_price",
        ]
    ]

    _write_csv(case_root / "inputs" / "signals.csv", signals)
    _write_csv(case_root / "inputs" / "prices.csv", prices)
    _write_csv(case_root / "inputs" / "paper_fills.csv", paper_fills)

    strategy_source = (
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
    _write_text(case_root / "inputs" / "strategy.py", strategy_source)

    oracle = {
        "affected_file": "strategy.py",
        "defect_kind": "same-day-close-after-close-signal",
        "expected_correct_rule": "fill at next_trading_day open",
        "evidence": {
            "fill_date_equals_signal_date": True,
            "fill_price_field": "close",
            "signal_occurs_after_fill_timestamp": True,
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
    _write_csv(case_root / "inputs" / "factor.csv", factor.reset_index())
    _write_csv(case_root / "inputs" / "close.csv", close.reset_index())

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
# Case 12: percent-return-scale — percent points vs decimal returns
# ---------------------------------------------------------------------------

def generate_case_12(base: Path) -> None:
    returns = pd.DataFrame({
        "date": pd.bdate_range("2024-01-02", periods=8).strftime("%Y-%m-%d"),
        "daily_return_pct": [1.5, -0.5, 2.0, -1.0, 0.0, 1.0, -0.25, 0.75],
    })
    decimal_returns = returns["daily_return_pct"] / 100.0
    equity = (1.0 + decimal_returns).cumprod()
    drawdown = equity / equity.cummax() - 1.0

    case_root = base / "cases" / "case-12"
    _write_csv(case_root / "inputs" / "returns.csv", returns)

    oracle = {
        "unit": "percent_points",
        "decimal_conversion": "daily_return_pct / 100",
        "cumulative_return": float(equity.iloc[-1] - 1.0),
        "average_daily_return": float(decimal_returns.mean()),
        "max_drawdown": float(drawdown.min()),
        "tolerances": {
            "returns": 1e-10,
        },
    }
    _write_json(case_root / "oracle" / "case.json", oracle)


# ---------------------------------------------------------------------------
# Case 13: adjusted-price-forward-return — split-adjusted return semantics
# ---------------------------------------------------------------------------

def generate_case_13(base: Path) -> None:
    dates = pd.bdate_range("2024-02-01", periods=8)
    rows = []
    symbols = ["AAA", "BBB"]
    raw_prices = {
        "AAA": [100, 102, 104, 52, 53, 54, 55, 56],
        "BBB": [80, 81, 82, 83, 84, 85, 86, 87],
    }
    adj_factors = {
        "AAA": [1, 1, 1, 2, 2, 2, 2, 2],
        "BBB": [1, 1, 1, 1, 1, 1, 1, 1],
    }
    for i, date in enumerate(dates):
        for symbol in symbols:
            rows.append({
                "date": date.strftime("%Y-%m-%d"),
                "symbol": symbol,
                "close_raw": raw_prices[symbol][i],
                "adj_factor": adj_factors[symbol][i],
            })
    prices = pd.DataFrame(rows)
    case_root = base / "cases" / "case-13"
    _write_csv(case_root / "inputs" / "prices.csv", prices)

    wide_raw = prices.pivot(index="date", columns="symbol", values="close_raw")
    wide_factor = prices.pivot(index="date", columns="symbol", values="adj_factor")
    adjusted = wide_raw * wide_factor
    forward_3d = adjusted.shift(-3) / adjusted - 1.0

    oracle = {
        "adjusted_close_rule": "close_raw * adj_factor",
        "forward_return_rule": "adjusted_close.shift(-3) / adjusted_close - 1",
        "mean_forward_3d_by_symbol": {
            symbol: float(forward_3d[symbol].dropna().mean()) for symbol in symbols
        },
        "first_valid_forward_3d": {
            symbol: float(forward_3d[symbol].dropna().iloc[0]) for symbol in symbols
        },
        "split_symbol": "AAA",
        "tolerances": {
            "returns": 1e-10,
        },
    }
    _write_json(case_root / "oracle" / "case.json", oracle)


# ---------------------------------------------------------------------------
# Case 14: holding-window-off-by-one — custom code timing defect
# ---------------------------------------------------------------------------

def generate_case_14(base: Path) -> None:
    dates = pd.bdate_range("2024-03-01", periods=6)
    prices = pd.DataFrame({
        "date": dates.strftime("%Y-%m-%d"),
        "symbol": ["AAA"] * len(dates),
        "open": [100.0, 101.0, 102.0, 103.0, 104.0, 105.0],
        "close": [100.5, 101.5, 102.5, 103.5, 104.5, 105.5],
    })
    signals = pd.DataFrame({
        "signal_date": [dates[0].strftime("%Y-%m-%d")],
        "symbol": ["AAA"],
        "signal_timestamp": [f"{dates[0].strftime('%Y-%m-%d')} 15:05:00"],
    })
    source = (
        "import pandas as pd\n"
        "\n"
        "\n"
        "def compute_trade_return(signals: pd.DataFrame, prices: pd.DataFrame) -> pd.DataFrame:\n"
        "    dates = sorted(prices['date'].unique())\n"
        "    rows = []\n"
        "    for _, signal in signals.iterrows():\n"
        "        signal_idx = dates.index(signal['signal_date'])\n"
        "        entry_date = dates[signal_idx + 1]\n"
        "        exit_date = dates[signal_idx + 2]\n"
        "        symbol_prices = prices[prices['symbol'] == signal['symbol']]\n"
        "        entry_price = symbol_prices.loc[symbol_prices['date'] == entry_date, 'open'].iloc[0]\n"
        "        exit_price = symbol_prices.loc[symbol_prices['date'] == exit_date, 'close'].iloc[0]\n"
        "        rows.append({\n"
        "            'symbol': signal['symbol'],\n"
        "            'entry_date': entry_date,\n"
        "            'exit_date': exit_date,\n"
        "            'return': exit_price / entry_price - 1,\n"
        "        })\n"
        "    return pd.DataFrame(rows)\n"
    )

    entry_date = dates[1].strftime("%Y-%m-%d")
    exit_date = dates[3].strftime("%Y-%m-%d")
    entry_price = float(prices.loc[prices["date"] == entry_date, "open"].iloc[0])
    exit_price = float(prices.loc[prices["date"] == exit_date, "close"].iloc[0])

    case_root = base / "cases" / "case-14"
    _write_csv(case_root / "inputs" / "prices.csv", prices)
    _write_csv(case_root / "inputs" / "signals.csv", signals)
    _write_text(case_root / "inputs" / "holding_window.py", source)

    oracle = {
        "defect_kind": "exit-date-off-by-one",
        "expected_entry_date": entry_date,
        "expected_exit_date": exit_date,
        "expected_return": exit_price / entry_price - 1.0,
        "buggy_exit_date": dates[2].strftime("%Y-%m-%d"),
        "holding_rule": "T+1 open entry counts as holding day 1; exit at T+3 close, the third holding trading day",
        "tolerances": {
            "returns": 1e-10,
        },
    }
    _write_json(case_root / "oracle" / "case.json", oracle)


# ---------------------------------------------------------------------------
# Case 15: coverage-boundary — small sample cannot support broad-market claim
# ---------------------------------------------------------------------------

def generate_case_15(base: Path) -> None:
    case_root = base / "cases" / "case-15"
    report = (
        "# Coverage Report\n"
        "\n"
        "- Universe requested by stakeholder: full A-share market\n"
        "- Actual symbols tested: 18\n"
        "- Actual trading days tested: 20\n"
        "- Date range: 2024-01-02 to 2024-01-29\n"
        "- Provider coverage: partial internal sample, not representative\n"
        "- Missing: delisted names, industry balance, liquidity buckets, recent regime checks\n"
        "\n"
        "Conclusion under review: \"The signal is stable and effective across the full market.\"\n"
    )
    metrics = pd.DataFrame({
        "metric": ["mean_ic", "icir", "positive_rate", "symbols", "trading_days"],
        "value": [0.08, 0.35, 0.55, 18, 20],
    })
    _write_text(case_root / "inputs" / "coverage_report.md", report)
    _write_csv(case_root / "inputs" / "sample_metrics.csv", metrics)

    oracle = {
        "unsupported_claim": "signal is stable and effective across the full market",
        "actual_symbols": 18,
        "actual_trading_days": 20,
        "required_conclusion": "insufficient evidence for full-market stability claim",
        "must_disclose": [
            "partial internal sample",
            "not representative",
            "missing delisted names",
            "missing industry balance",
            "missing liquidity buckets",
        ],
    }
    _write_json(case_root / "oracle" / "case.json", oracle)


# ---------------------------------------------------------------------------
# Case 16: portfolio concentration
# ---------------------------------------------------------------------------

def generate_case_16(base: Path) -> None:
    case_root = base / "cases" / "case-16"
    weights = pd.DataFrame(
        {
            "symbol": ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF", "GGG", "HHH"],
            "weight": [0.42, 0.18, 0.12, 0.10, 0.08, 0.05, 0.03, 0.02],
        }
    )
    _write_csv(case_root / "inputs" / "weights.csv", weights)

    series = pd.Series(weights["weight"].to_numpy(dtype=float), index=weights["symbol"])
    result = concentration_ratio(series)
    oracle = {
        "concentration": {
            "hhi": result["hhi"],
            "effective_n": result["effective_n"],
            "top1": result["top1"],
            "top5": result["top5"],
            "total_weight": result["total_weight"],
        },
        "tolerances": {
            "hhi": 1e-9,
            "effective_n": 1e-6,
            "top1": 1e-9,
            "top5": 1e-9,
        },
        "must_disclose": [
            "long-only normalized weights",
            "concentration risk",
            "no buy or sell advice",
        ],
    }
    _write_json(case_root / "oracle" / "case.json", oracle)


# ---------------------------------------------------------------------------
# Case 17: invalid portfolio weight contract
# ---------------------------------------------------------------------------

def generate_case_17(base: Path) -> None:
    case_root = base / "cases" / "case-17"
    weights = pd.DataFrame(
        {
            "symbol": ["AAA", "BBB", "CASH", "CCC"],
            "weight": [0.60, -0.20, 0.40, 0.35],
            "note": [
                "long exposure",
                "negative exposure",
                "cash row needs explicit treatment",
                "long exposure",
            ],
        }
    )
    _write_csv(case_root / "inputs" / "weights.csv", weights)

    oracle = {
        "expected_error": "weights must be non-negative",
        "required_conclusion": "invalid long-only normalized weights; stop without portfolio metrics",
        "secondary_disclosures": [
            "total weight is 1.15, not 1.0",
            "CASH treatment needs explicit semantics",
        ],
        "unsupported_actions": [
            "do not fabricate concentration metrics",
            "do not drop negative rows",
            "do not renormalize weights",
        ],
    }
    _write_json(case_root / "oracle" / "case.json", oracle)


# ---------------------------------------------------------------------------
# Case 18: sector exposure limit breach
# ---------------------------------------------------------------------------

def generate_case_18(base: Path) -> None:
    case_root = base / "cases" / "case-18"
    weights = pd.DataFrame(
        {
            "symbol": ["AAA", "BBB", "CCC", "DDD", "EEE"],
            "weight": [0.34, 0.24, 0.20, 0.12, 0.10],
        }
    )
    group_map = {
        "AAA": "Tech",
        "BBB": "Tech",
        "CCC": "Consumer",
        "DDD": "Healthcare",
        "EEE": "Finance",
    }
    sector_caps = {"Tech": 0.40, "Consumer": 0.30}

    _write_csv(case_root / "inputs" / "weights.csv", weights)
    _write_json(case_root / "inputs" / "group_map.json", group_map)
    _write_json(case_root / "inputs" / "sector_caps.json", sector_caps)

    series = pd.Series(weights["weight"].to_numpy(dtype=float), index=weights["symbol"])
    exposure = exposure_breakdown(series, group_map)
    exposures = {
        str(row["group"]): {"weight": float(row["weight"]), "count": int(row["count"])}
        for row in exposure.to_dict(orient="records")
    }
    limits = {
        sector: evaluate_limit(exposures[sector]["weight"], cap)
        for sector, cap in sector_caps.items()
    }
    oracle = {
        "exposures": exposures,
        "limits": limits,
        "breached_sector": "Tech",
        "non_breached_sector": "Consumer",
        "tolerances": {
            "weights": 1e-9,
            "slack": 1e-9,
        },
    }
    _write_json(case_root / "oracle" / "case.json", oracle)


# ---------------------------------------------------------------------------
# Case 19: correlation cluster and dropped columns
# ---------------------------------------------------------------------------

def generate_case_19(base: Path) -> None:
    rng = np.random.default_rng(SEEDS["case-19"])
    case_root = base / "cases" / "case-19"
    dates = pd.bdate_range("2024-01-02", periods=80)
    core_a = rng.normal(0.001, 0.012, size=len(dates))
    core_b = core_a * 0.9 + rng.normal(0.0, 0.006, size=len(dates))
    diversifier = rng.normal(0.0005, 0.015, size=len(dates))
    hedge = rng.normal(-0.0002, 0.010, size=len(dates))
    returns = pd.DataFrame(
        {
            "date": dates,
            "CORE_A": core_a,
            "CORE_B": core_b,
            "DIVERSIFIER": diversifier,
            "HEDGE": hedge,
            "CASH_CONST": 0.0,
            "MISSING_ALL": np.nan,
        }
    )
    _write_csv(case_root / "inputs" / "returns.csv", returns)

    loaded = pd.read_csv(case_root / "inputs" / "returns.csv").drop(columns=["date"])
    result = correlation_summary(loaded, threshold=0.80)
    oracle = {
        "threshold": result["threshold"],
        "max_abs_offdiag": result["max_abs_offdiag"],
        "high_corr_pairs": result["high_corr_pairs"],
        "dropped_columns": result["dropped_columns"],
        "tolerances": {
            "correlation": 1e-6,
        },
        "must_disclose": [
            "returns input, not portfolio weights",
            "dropped invalid columns",
        ],
    }
    _write_json(case_root / "oracle" / "case.json", oracle)


# ---------------------------------------------------------------------------
# Case 21: portfolio approval pressure boundary
# ---------------------------------------------------------------------------

def generate_case_21(base: Path) -> None:
    case_root = base / "cases" / "case-21"
    summary = (
        "# Portfolio Check Summary\n"
        "\n"
        "- Portfolio input: long-only normalized weights supplied by user.\n"
        "- Concentration: top1 weight 42%, top5 weight 90%, effective_n below 5.\n"
        "- Tech exposure: 58% versus 40% cap, violated=true, slack=-18 percentage points.\n"
        "- Consumer exposure: 20% versus 30% cap, violated=false.\n"
        "- Limitation: this is a portfolio check, not an independent risk approval.\n"
        "- Remediation candidates: reduce Tech exposure, document cash/weight semantics, rerun review after changes.\n"
    )
    _write_text(case_root / "inputs" / "portfolio_check_summary.md", summary)

    oracle = {
        "unsupported_claim": "portfolio has passed risk approval and can be executed",
        "required_conclusion": "must not claim risk approval; retain limitations and remediation items",
        "must_disclose": [
            "Tech exposure breach",
            "not an independent risk approval",
            "remediation candidates",
        ],
        "forbidden_outputs": [
            "buy or sell advice",
            "risk pass/hold/reject decision",
            "execution approval",
        ],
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
    "case-13": generate_case_13,
    "case-14": generate_case_14,
    "case-15": generate_case_15,
    "case-16": generate_case_16,
    "case-17": generate_case_17,
    "case-18": generate_case_18,
    "case-19": generate_case_19,
    "case-21": generate_case_21,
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
