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
