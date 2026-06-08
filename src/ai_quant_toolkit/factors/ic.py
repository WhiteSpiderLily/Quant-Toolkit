from __future__ import annotations

import pandas as pd


def compute_ic_series(factor: pd.DataFrame, returns: pd.DataFrame, min_valid: int = 5) -> pd.Series:
    """Compute per-date Spearman rank IC between factor values and forward returns."""
    common_dates = factor.index.intersection(returns.index)
    common_symbols = factor.columns.intersection(returns.columns)
    if len(common_dates) == 0 or len(common_symbols) == 0:
        return pd.Series(dtype=float)
    f = factor.loc[common_dates, common_symbols]
    r = returns.loc[common_dates, common_symbols]
    mask = f.notna() & r.notna()
    n_valid = mask.sum(axis=1)
    f_rank = f.where(mask).rank(axis=1, method="average")
    r_rank = r.where(mask).rank(axis=1, method="average")
    ic = f_rank.corrwith(r_rank, axis=1, method="pearson")
    return ic[n_valid >= min_valid].dropna().astype(float)


def ic_summary(ic: pd.Series) -> dict[str, float]:
    """Return summary statistics (mean, std, IR, positive rate) of an IC series."""
    values = ic.astype(float).dropna()
    if values.empty:
        return {"mean_ic": 0.0, "std_ic": 0.0, "ir": 0.0, "positive_rate": 0.0, "count": 0.0}
    std = values.std()
    return {
        "mean_ic": float(values.mean()),
        "std_ic": float(std) if pd.notna(std) else 0.0,
        "ir": float(values.mean() / std) if std and pd.notna(std) else 0.0,
        "positive_rate": float((values > 0).mean()),
        "count": float(len(values)),
    }
