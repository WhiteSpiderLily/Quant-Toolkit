from __future__ import annotations

import pandas as pd


def drawdown_series(equity: pd.Series) -> pd.Series:
    """Return the drawdown series of an equity curve relative to its running peak."""
    values = equity.astype(float)
    peak = values.cummax()
    return values / peak.replace(0, pd.NA) - 1.0


def max_drawdown(equity: pd.Series) -> float:
    """Return the maximum drawdown (most negative peak-to-trough decline) of an equity curve."""
    dd = drawdown_series(equity)
    if dd.empty:
        return 0.0
    return float(dd.min())
