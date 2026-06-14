from __future__ import annotations

import importlib
import inspect
from typing import NamedTuple


class PrimitiveEntry(NamedTuple):
    module: str
    name: str


REGISTRY: list[PrimitiveEntry] = [
    PrimitiveEntry("ai_quant_toolkit.statistics.returns", "simple_returns"),
    PrimitiveEntry("ai_quant_toolkit.statistics.returns", "forward_returns"),
    PrimitiveEntry("ai_quant_toolkit.statistics.returns", "cumulative_returns"),
    PrimitiveEntry("ai_quant_toolkit.statistics.drawdown", "drawdown_series"),
    PrimitiveEntry("ai_quant_toolkit.factors.ic", "compute_ic_series"),
    PrimitiveEntry("ai_quant_toolkit.factors.ic", "ic_summary"),
    PrimitiveEntry("ai_quant_toolkit.factors.quantiles", "quantile_returns"),
    PrimitiveEntry("ai_quant_toolkit.factors.leakage", "detect_future_return_factor_name"),
    PrimitiveEntry("ai_quant_toolkit.factors.leakage", "lookahead_perturbation_check"),
    PrimitiveEntry("ai_quant_toolkit.backtest.costs", "turnover_cost"),
    PrimitiveEntry("ai_quant_toolkit.backtest.costs", "cost_sensitivity"),
    PrimitiveEntry("ai_quant_toolkit.backtest.diagnostics", "diagnose_backtest"),
    PrimitiveEntry("ai_quant_toolkit.statistics.metrics", "performance_summary"),
    PrimitiveEntry("ai_quant_toolkit.statistics.drawdown", "max_drawdown"),
    PrimitiveEntry("ai_quant_toolkit.portfolio.composition", "concentration_ratio"),
    PrimitiveEntry("ai_quant_toolkit.portfolio.composition", "exposure_breakdown"),
    PrimitiveEntry("ai_quant_toolkit.portfolio.correlation", "correlation_summary"),
    PrimitiveEntry("ai_quant_toolkit.portfolio.constraints", "evaluate_limit"),
]


def primitive_description(entry: PrimitiveEntry) -> str:
    module = importlib.import_module(entry.module)
    function = getattr(module, entry.name)
    return inspect.getdoc(function) or ""


def primitives_as_dicts() -> list[dict[str, str]]:
    return [
        {"name": entry.name, "module": entry.module, "description": primitive_description(entry)}
        for entry in REGISTRY
    ]
