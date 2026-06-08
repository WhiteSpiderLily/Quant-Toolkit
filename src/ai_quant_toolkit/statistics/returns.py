from __future__ import annotations

import pandas as pd


def simple_returns(prices: pd.Series) -> pd.Series:
    """Return one-period simple returns from a price series, filling the first value with zero."""
    return prices.astype(float).pct_change().fillna(0.0)


def forward_returns(prices: pd.Series, periods: int = 1) -> pd.Series:
    """Return forward simple returns over a positive number of periods."""
    if periods <= 0:
        raise ValueError("periods must be positive")
    return prices.astype(float).shift(-periods) / prices.astype(float) - 1.0


def cumulative_returns(returns: pd.Series) -> pd.Series:
    """Return cumulative compounded returns from a simple-return series."""
    return (1.0 + returns.astype(float).fillna(0.0)).cumprod() - 1.0
