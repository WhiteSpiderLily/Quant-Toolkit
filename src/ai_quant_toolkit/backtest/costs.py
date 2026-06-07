from __future__ import annotations


def turnover_cost(*, turnover: float, commission: float, slippage: float) -> float:
    """Compute total trading cost from turnover, commission rate, and slippage rate."""
    return float(turnover * (commission + slippage))


def cost_sensitivity(gross_return: float, annual_turnover: float, cost_rates: list[float]) -> list[dict[str, float]]:
    """Compute net returns across multiple cost-rate assumptions."""
    rows: list[dict[str, float]] = []
    for rate in cost_rates:
        annual_cost = annual_turnover * rate
        rows.append(
            {
                "cost_rate": float(rate),
                "annual_turnover": float(annual_turnover),
                "annual_cost": float(annual_cost),
                "gross_return": float(gross_return),
                "net_return": float(gross_return - annual_cost),
            }
        )
    return rows
