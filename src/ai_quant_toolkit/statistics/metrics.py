from __future__ import annotations

import numpy as np
import pandas as pd

from ai_quant_toolkit.statistics.drawdown import max_drawdown


def annualized_return(equity: pd.Series, periods_per_year: int = 252) -> float:
    values = equity.astype(float)
    if len(values) < 2 or values.iloc[0] == 0:
        return 0.0
    total = values.iloc[-1] / values.iloc[0] - 1.0
    return float((1.0 + total) ** (periods_per_year / max(len(values) - 1, 1)) - 1.0)


def sharpe_ratio(returns: pd.Series, periods_per_year: int = 252) -> float:
    values = returns.astype(float).dropna()
    std = values.std()
    if len(values) == 0 or std == 0 or pd.isna(std):
        return 0.0
    return float(values.mean() / std * np.sqrt(periods_per_year))


def sortino_ratio(returns: pd.Series, periods_per_year: int = 252) -> float:
    values = returns.astype(float).dropna()
    downside = values[values < 0]
    std = downside.std()
    if len(values) == 0 or std == 0 or pd.isna(std):
        return 0.0
    return float(values.mean() / std * np.sqrt(periods_per_year))


def performance_summary(equity: pd.Series, periods_per_year: int = 252) -> dict[str, float]:
    """Compute a full performance summary including return, drawdown, Sharpe, Sortino, and Calmar."""
    values = equity.astype(float)
    returns = values.pct_change().fillna(0.0)
    if values.empty:
        return {
            "final_value": 0.0,
            "total_return": 0.0,
            "annual_return": 0.0,
            "max_drawdown": 0.0,
            "sharpe": 0.0,
            "sortino": 0.0,
            "calmar": 0.0,
        }
    total = values.iloc[-1] / values.iloc[0] - 1.0 if values.iloc[0] else 0.0
    ann = annualized_return(values, periods_per_year)
    mdd = max_drawdown(values)
    return {
        "final_value": float(values.iloc[-1]),
        "total_return": float(total),
        "annual_return": ann,
        "max_drawdown": mdd,
        "sharpe": sharpe_ratio(returns, periods_per_year),
        "sortino": sortino_ratio(returns, periods_per_year),
        "calmar": ann / abs(mdd) if abs(mdd) > 1e-12 else 0.0,
    }
