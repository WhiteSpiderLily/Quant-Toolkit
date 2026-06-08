from __future__ import annotations

import pandas as pd

from ai_quant_toolkit.statistics.drawdown import max_drawdown
from ai_quant_toolkit.statistics.metrics import performance_summary


def test_max_drawdown() -> None:
    equity = pd.Series([100.0, 120.0, 90.0, 110.0])
    assert round(max_drawdown(equity), 4) == -0.25


def test_performance_summary() -> None:
    equity = pd.Series([100.0, 110.0, 121.0])
    summary = performance_summary(equity, periods_per_year=252)
    assert summary["final_value"] == 121.0
    assert round(summary["total_return"], 4) == 0.21
    assert "max_drawdown" in summary
    assert "sharpe" in summary
