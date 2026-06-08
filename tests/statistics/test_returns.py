from __future__ import annotations

import pandas as pd

from ai_quant_toolkit.statistics.returns import forward_returns, simple_returns


def test_simple_returns() -> None:
    prices = pd.Series([100.0, 110.0, 99.0])
    result = simple_returns(prices)
    assert result.iloc[0] == 0.0
    assert round(result.iloc[1], 4) == 0.1
    assert round(result.iloc[2], 4) == -0.1


def test_forward_returns() -> None:
    prices = pd.Series([100.0, 110.0, 121.0])
    result = forward_returns(prices, periods=1)
    assert round(result.iloc[0], 4) == 0.1
    assert round(result.iloc[1], 4) == 0.1
    assert pd.isna(result.iloc[2])
