#!/usr/bin/env python3
"""Deterministic fixture generator for AIQT validation cases 2-5.

Generates input data and oracle files under cases/case-0{2,3,4,5}/.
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
# Main
# ---------------------------------------------------------------------------

GENERATORS = {
    "case-02": generate_case_02,
    "case-03": generate_case_03,
    "case-04": generate_case_04,
    "case-05": generate_case_05,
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

    print(f"Done. Output: {base}")


if __name__ == "__main__":
    main()
