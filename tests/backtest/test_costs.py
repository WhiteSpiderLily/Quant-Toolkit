from __future__ import annotations

from ai_quant_toolkit.backtest.costs import cost_sensitivity, turnover_cost


def test_turnover_cost() -> None:
    assert turnover_cost(turnover=3.0, commission=0.001, slippage=0.001) == 0.006


def test_cost_sensitivity() -> None:
    result = cost_sensitivity(gross_return=0.8, annual_turnover=720.0, cost_rates=[0.0005, 0.001])
    assert result[0]["net_return"] < 0.8
    assert result[1]["net_return"] < result[0]["net_return"]
