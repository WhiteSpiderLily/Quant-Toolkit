from __future__ import annotations

import pandas as pd


def quantile_returns(factor: pd.DataFrame, returns: pd.DataFrame, n_groups: int = 5) -> pd.DataFrame:
    """Compute mean returns per quantile group formed from factor rankings."""
    if n_groups < 2:
        raise ValueError("n_groups must be at least 2")
    common_dates = factor.index.intersection(returns.index)
    common_symbols = factor.columns.intersection(returns.columns)
    rows: list[dict[str, float]] = []
    dates: list[pd.Timestamp] = []
    for date in common_dates:
        f = factor.loc[date, common_symbols].dropna()
        r = returns.loc[date, common_symbols].dropna()
        shared = f.index.intersection(r.index)
        if len(shared) < n_groups:
            continue
        ranks = f.loc[shared].rank(method="first")
        bins = pd.qcut(ranks, n_groups, labels=False, duplicates="drop")
        row: dict[str, float] = {}
        for group in range(n_groups):
            members = bins[bins == group].index
            row[f"Group_{group + 1}"] = float(r.loc[members].mean()) if len(members) else 0.0
        rows.append(row)
        dates.append(date)
    return pd.DataFrame(rows, index=dates)
