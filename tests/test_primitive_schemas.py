from __future__ import annotations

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
    assert len(PRIMITIVE_SCHEMAS) == len(REGISTRY) == 14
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
    ]
