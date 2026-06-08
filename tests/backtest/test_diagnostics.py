from __future__ import annotations

from ai_quant_toolkit.backtest.diagnostics import diagnose_backtest


def test_diagnose_backtest_flags_high_turnover() -> None:
    result = diagnose_backtest(total_return=0.8, benchmark_return=0.1, daily_turnover=3.0, trade_count=100, cost_assumption_present=False)
    assert "high_turnover" in result["flags"]
    assert "missing_cost_assumption" in result["flags"]
