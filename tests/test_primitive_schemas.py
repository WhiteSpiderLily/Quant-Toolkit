from __future__ import annotations

import importlib

import pandas as pd
import pytest

from ai_quant_toolkit._primitive_schemas import PRIMITIVE_SCHEMAS, validate_primitive_schemas
from ai_quant_toolkit._registry import REGISTRY


SIMPLE_RETURNS_SCHEMA = {
    "module": "ai_quant_toolkit.statistics.returns",
    "name": "simple_returns",
    "description": "Compute one-period simple returns.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "prices": {
                "type": "object",
                "description": "pandas.Series: prices indexed in observation order.",
            }
        },
        "required": ["prices"],
    },
    "outputSchema": {
        "type": "object",
        "description": "pandas.Series: simple returns with the input index; first value is 0.0.",
    },
}


def test_schema_validation_accepts_matching_signature() -> None:
    assert validate_primitive_schemas([REGISTRY[0]], [SIMPLE_RETURNS_SCHEMA]) == []


def test_schema_validation_reports_signature_drift() -> None:
    schema = dict(SIMPLE_RETURNS_SCHEMA)
    input_schema = dict(schema["inputSchema"])
    input_schema["properties"] = {}
    schema["inputSchema"] = input_schema

    errors = validate_primitive_schemas([REGISTRY[0]], [schema])

    assert any("properties do not match signature" in error for error in errors)


def test_schema_validation_reports_registry_drift() -> None:
    errors = validate_primitive_schemas([], [SIMPLE_RETURNS_SCHEMA])

    assert any("schema entry is not registered" in error for error in errors)


def test_primitive_schemas_match_registry_and_signatures() -> None:
    assert validate_primitive_schemas(REGISTRY, PRIMITIVE_SCHEMAS) == []
    assert len(PRIMITIVE_SCHEMAS) == len(REGISTRY) == 18
    assert [(schema["module"], schema["name"]) for schema in PRIMITIVE_SCHEMAS] == [
        (entry.module, entry.name) for entry in REGISTRY
    ]


def test_primitive_schema_names_follow_registry_order() -> None:
    assert [schema["name"] for schema in PRIMITIVE_SCHEMAS] == [
        "simple_returns",
        "forward_returns",
        "cumulative_returns",
        "drawdown_series",
        "compute_ic_series",
        "ic_summary",
        "quantile_returns",
        "detect_future_return_factor_name",
        "lookahead_perturbation_check",
        "turnover_cost",
        "cost_sensitivity",
        "diagnose_backtest",
        "performance_summary",
        "max_drawdown",
        "concentration_ratio",
        "exposure_breakdown",
        "correlation_summary",
        "evaluate_limit",
    ]


# -- Runtime output contract fixtures and tests --

DATES = pd.date_range("2024-01-01", periods=2)
SYMBOLS = ["A", "B", "C", "D", "E"]
PANEL = pd.DataFrame(
    [[1.0, 2.0, 3.0, 4.0, 5.0], [2.0, 3.0, 4.0, 5.0, 6.0]],
    index=DATES,
    columns=SYMBOLS,
)
RETURNS_PANEL = PANEL / 100.0


def stable_factor(panel: pd.DataFrame) -> pd.Series:
    return panel.iloc[:, 0]


CONTRACT_CASES = [
    ("ai_quant_toolkit.statistics.returns", "simple_returns", {"prices": pd.Series([100.0, 110.0])}, pd.Series, None),
    ("ai_quant_toolkit.statistics.returns", "forward_returns", {"prices": pd.Series([100.0, 110.0]), "periods": 1}, pd.Series, None),
    ("ai_quant_toolkit.statistics.returns", "cumulative_returns", {"returns": pd.Series([0.1, -0.05])}, pd.Series, None),
    ("ai_quant_toolkit.statistics.drawdown", "drawdown_series", {"equity": pd.Series([100.0, 90.0])}, pd.Series, None),
    ("ai_quant_toolkit.factors.ic", "compute_ic_series", {"factor": PANEL, "returns": RETURNS_PANEL, "min_valid": 5}, pd.Series, None),
    ("ai_quant_toolkit.factors.ic", "ic_summary", {"ic": pd.Series([0.1, -0.2])}, dict, ["mean_ic", "std_ic", "ir", "positive_rate", "count"]),
    ("ai_quant_toolkit.factors.quantiles", "quantile_returns", {"factor": PANEL, "returns": RETURNS_PANEL, "n_groups": 2}, pd.DataFrame, ["Group_1", "Group_2"]),
    ("ai_quant_toolkit.factors.leakage", "detect_future_return_factor_name", {"name": "future_return"}, bool, None),
    (
        "ai_quant_toolkit.factors.leakage",
        "lookahead_perturbation_check",
        {"panel": PANEL, "factor_func": stable_factor, "probe_index": 0, "perturb_from": 1},
        dict,
        ["passed", "probe_index", "perturb_from", "baseline_value", "perturbed_value"],
    ),
    (
        "ai_quant_toolkit.backtest.costs",
        "turnover_cost",
        {"turnover": 2.0, "commission": 0.001, "slippage": 0.001},
        float,
        None,
    ),
    (
        "ai_quant_toolkit.backtest.costs",
        "cost_sensitivity",
        {"gross_return": 0.2, "annual_turnover": 10.0, "cost_rates": [0.001]},
        list,
        ["cost_rate", "annual_turnover", "annual_cost", "gross_return", "net_return"],
    ),
    (
        "ai_quant_toolkit.backtest.diagnostics",
        "diagnose_backtest",
        {
            "total_return": 0.1,
            "benchmark_return": None,
            "daily_turnover": None,
            "trade_count": None,
            "cost_assumption_present": True,
        },
        dict,
        ["flags", "severity"],
    ),
    (
        "ai_quant_toolkit.statistics.metrics",
        "performance_summary",
        {"equity": pd.Series([100.0, 110.0]), "periods_per_year": 252},
        dict,
        ["final_value", "total_return", "annual_return", "max_drawdown", "sharpe", "sortino", "calmar"],
    ),
    ("ai_quant_toolkit.statistics.drawdown", "max_drawdown", {"equity": pd.Series([100.0, 90.0])}, float, None),
    (
        "ai_quant_toolkit.portfolio.composition",
        "concentration_ratio",
        {"weights": pd.Series([0.6, 0.4], index=["A", "B"])},
        dict,
        ["hhi", "effective_n", "top1", "top5", "top10", "count", "total_weight"],
    ),
    (
        "ai_quant_toolkit.portfolio.composition",
        "exposure_breakdown",
        {"weights": pd.Series([0.6, 0.4], index=["A", "B"]), "group_map": {"A": "Tech", "B": "Finance"}},
        pd.DataFrame,
        ["group", "weight", "count"],
    ),
    (
        "ai_quant_toolkit.portfolio.correlation",
        "correlation_summary",
        {"returns": pd.DataFrame({"A": [0.01, 0.02, 0.03], "B": [0.03, 0.02, 0.01]}), "threshold": 0.8},
        dict,
        ["correlation_matrix", "avg_abs_offdiag", "max_abs_offdiag", "high_corr_pairs", "threshold", "dropped_columns"],
    ),
    (
        "ai_quant_toolkit.portfolio.constraints",
        "evaluate_limit",
        {"current": 0.35, "limit": 0.30, "higher_is_worse": True},
        dict,
        ["current", "limit", "slack", "position", "violated"],
    ),
]


@pytest.mark.parametrize(("module_name", "function_name", "arguments", "result_type", "structure"), CONTRACT_CASES)
def test_registered_primitive_output_contract(
    module_name: str,
    function_name: str,
    arguments: dict[str, object],
    result_type: type,
    structure: list[str] | None,
) -> None:
    function = getattr(importlib.import_module(module_name), function_name)

    result = function(**arguments)

    assert isinstance(result, result_type)
    if isinstance(result, dict) and structure is not None:
        assert list(result) == structure
    elif isinstance(result, list) and structure is not None:
        assert result
        assert list(result[0]) == structure
    elif isinstance(result, pd.DataFrame) and structure is not None:
        assert list(result.columns) == structure


# -- Boundary tests --


def test_forward_returns_rejects_non_positive_periods() -> None:
    function = getattr(importlib.import_module("ai_quant_toolkit.statistics.returns"), "forward_returns")
    with pytest.raises(ValueError, match="periods must be positive"):
        function(pd.Series([100.0, 101.0]), periods=0)


def test_quantile_returns_rejects_one_group() -> None:
    function = getattr(importlib.import_module("ai_quant_toolkit.factors.quantiles"), "quantile_returns")
    with pytest.raises(ValueError, match="n_groups must be at least 2"):
        function(PANEL, RETURNS_PANEL, n_groups=1)


def test_compute_ic_series_returns_empty_for_no_overlap() -> None:
    function = getattr(importlib.import_module("ai_quant_toolkit.factors.ic"), "compute_ic_series")
    result = function(PANEL, RETURNS_PANEL.rename(columns=lambda column: f"X{column}"))
    assert result.empty


def test_performance_summary_empty_keys_match_schema() -> None:
    function = getattr(importlib.import_module("ai_quant_toolkit.statistics.metrics"), "performance_summary")
    result = function(pd.Series(dtype=float))
    schema = next(schema for schema in PRIMITIVE_SCHEMAS if schema["name"] == "performance_summary")
    assert list(result) == schema["outputSchema"]["required"]


# -- Portfolio wiring and output-schema stability tests --


def test_portfolio_primitives_are_registered_and_schema_backed() -> None:
    expected = [
        ("ai_quant_toolkit.portfolio.composition", "concentration_ratio"),
        ("ai_quant_toolkit.portfolio.composition", "exposure_breakdown"),
        ("ai_quant_toolkit.portfolio.correlation", "correlation_summary"),
        ("ai_quant_toolkit.portfolio.constraints", "evaluate_limit"),
    ]

    registry_pairs = [(entry.module, entry.name) for entry in REGISTRY]
    schema_pairs = [(schema["module"], schema["name"]) for schema in PRIMITIVE_SCHEMAS]

    for pair in expected:
        assert pair in registry_pairs
        assert pair in schema_pairs


def test_portfolio_output_keys_match_schemas() -> None:
    cases = [
        ("concentration_ratio", {"weights": pd.Series([1.0], index=["A"])}),
        (
            "correlation_summary",
            {"returns": pd.DataFrame({"A": [0.01, 0.02], "B": [0.02, 0.01]}), "threshold": 0.8},
        ),
        ("evaluate_limit", {"current": 0.1, "limit": 0.2, "higher_is_worse": True}),
    ]

    for function_name, arguments in cases:
        schema = next(schema for schema in PRIMITIVE_SCHEMAS if schema["name"] == function_name)
        function = getattr(importlib.import_module(schema["module"]), function_name)
        result = function(**arguments)
        assert list(result) == schema["outputSchema"]["required"]
