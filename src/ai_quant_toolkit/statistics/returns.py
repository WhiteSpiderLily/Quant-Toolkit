from __future__ import annotations

import pandas as pd


def simple_returns(prices: pd.Series) -> pd.Series:
    return prices.astype(float).pct_change().fillna(0.0)


def forward_returns(prices: pd.Series, periods: int = 1) -> pd.Series:
    if periods <= 0:
        raise ValueError("periods must be positive")
    return prices.astype(float).shift(-periods) / prices.astype(float) - 1.0


def cumulative_returns(returns: pd.Series) -> pd.Series:
    return (1.0 + returns.astype(float).fillna(0.0)).cumprod() - 1.0
