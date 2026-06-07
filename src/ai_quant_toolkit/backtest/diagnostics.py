from __future__ import annotations


def diagnose_backtest(
    *,
    total_return: float,
    benchmark_return: float | None,
    daily_turnover: float | None,
    trade_count: int | None,
    cost_assumption_present: bool,
) -> dict[str, object]:
    """Run heuristic checks on backtest results and return flagged issues with severity."""
    flags: list[str] = []
    if daily_turnover is not None and daily_turnover >= 1.0:
        flags.append("high_turnover")
    if not cost_assumption_present:
        flags.append("missing_cost_assumption")
    if trade_count is not None and trade_count < 5:
        flags.append("too_few_trades")
    if benchmark_return is not None and total_return < benchmark_return:
        flags.append("benchmark_underperformance")
    severity = "high" if "high_turnover" in flags or "missing_cost_assumption" in flags else "medium" if flags else "low"
    return {"flags": flags, "severity": severity}
