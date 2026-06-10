# Primitive Schema Progressive Disclosure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add canonical MCP-style schemas for all 14 public primitives and generate skill-scoped `assets/primitives.json` files during bundle builds.

**Architecture:** `_primitive_schemas.py` owns schema data and side-effect-free validation. `scripts/build-bundles.py` loads the repository-local package, validates all inputs before mutation, materializes vertical skill assets, then reuses existing hash and copy paths. Vertical `SKILL.md` files own exact module declarations; generated vertical, agent, and package assets remain copies.

**Tech Stack:** Python 3.11, `inspect`, `importlib`, `pathlib`, JSON, pandas, pytest, Markdown skill resources.

---

## File Map

- Create `src/ai_quant_toolkit/_primitive_schemas.py`: canonical schemas and shared validation.
- Create `tests/test_primitive_schemas.py`: schema/signature synchronization and 14 primitive output contracts.
- Modify `scripts/build-bundles.py`: declaration parsing, read-only preflight, repository-local imports, asset generation, stale cleanup.
- Modify `tests/scripts/test_build_bundles.py`: seed importable temporary packages and cover generation/failure/copy behavior.
- Modify five calculation `plugins/vertical-plugins/*/skills/*/SKILL.md`: remove legacy declarations, read generated assets, add exact module sections.
- Generate five vertical `assets/primitives.json` files.
- Regenerate `plugins/agent-plugins/*/skills/` and `src/ai_quant_toolkit/bundles/`.
- Modify `docs/architecture-map/research-primitives.md`: document canonical schema ownership.
- Modify `docs/architecture-map/plugins.md`: document declaration parsing and generated assets.

## Implementation Note

`diagnose_backtest` currently annotates `benchmark_return`, `daily_turnover`, and `trade_count` as
nullable but does not assign `= None`. They remain required parameters. Their schemas use
`anyOf` with `null`, omit `default`, and include them in `required`. Do not change the primitive
signature as part of this work. Define them with `_parameter(NULLABLE_NUMBER, "...")` or
`_parameter(NULLABLE_INTEGER, "...")` without a `default=` keyword, so no JSON `"default"` key is
emitted.

### Task 1: Add Canonical Schema Validation

**Files:**
- Create: `src/ai_quant_toolkit/_primitive_schemas.py`
- Create: `tests/test_primitive_schemas.py`

- [ ] **Step 1: Write failing synchronization tests**

Create `tests/test_primitive_schemas.py` with the initial structural tests:

```python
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
        "description": "pandas.Series: simple returns with the input index.",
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
```

- [ ] **Step 2: Run tests and verify missing module failure**

Run:

```bash
rtk pytest -q tests/test_primitive_schemas.py
```

Expected: collection fails with `ModuleNotFoundError: No module named 'ai_quant_toolkit._primitive_schemas'`.

- [ ] **Step 3: Add schema helpers and validation implementation**

Create `src/ai_quant_toolkit/_primitive_schemas.py` with these helpers and validator:

```python
from __future__ import annotations

import importlib
import inspect


# Type mapping convention for JSON Schema:
# pd.Series -> {"type": "object", "description": "pandas.Series: ..."}
# pd.DataFrame -> {"type": "object", "description": "pandas.DataFrame: ..."}
# float/int/str/bool -> standard JSON Schema scalar types
# list[T] -> {"type": "array", "items": {...}}
# nullable T -> {"anyOf": [{"type": ...}, {"type": "null"}]}
# Callable -> {"type": "object", "description": "Callable[[...], ...]: ..."}
# dict with fixed keys -> {"type": "object", "properties": {...}, "required": [...]}


def _parameter(type_schema: dict[str, object], description: str, *, default: object = inspect.Parameter.empty) -> dict[str, object]:
    schema = {**type_schema, "description": description}
    if default is not inspect.Parameter.empty:
        schema["default"] = default
    return schema


def _object_output(description: str, properties: dict[str, dict[str, object]]) -> dict[str, object]:
    return {
        "type": "object",
        "description": description,
        "properties": properties,
        "required": list(properties),
    }


def _entry(
    module: str,
    name: str,
    description: str,
    properties: dict[str, dict[str, object]],
    required: list[str],
    output_schema: dict[str, object],
) -> dict[str, object]:
    return {
        "module": module,
        "name": name,
        "description": description,
        "inputSchema": {
            "type": "object",
            "properties": properties,
            "required": required,
        },
        "outputSchema": output_schema,
    }


def _pair(entry: object) -> tuple[str, str]:
    return (str(getattr(entry, "module")), str(getattr(entry, "name")))


def _validate_output_schema(schema: object, label: str, errors: list[str]) -> None:
    if not isinstance(schema, dict):
        errors.append(f"{label} outputSchema must be an object")
        return
    description = schema.get("description")
    if not isinstance(description, str) or not description.strip():
        errors.append(f"{label} outputSchema.description must be non-empty")
    properties = schema.get("properties")
    if isinstance(properties, dict):
        if schema.get("required") != list(properties):
            errors.append(f"{label} output required keys do not match properties")
        for output_name, output_property in properties.items():
            if not isinstance(output_property, dict):
                errors.append(f"{label} output property {output_name} must be an object")
                continue
            output_description = output_property.get("description")
            if not isinstance(output_description, str) or not output_description.strip():
                errors.append(f"{label} output property {output_name} description must be non-empty")
    items = schema.get("items")
    if schema.get("type") == "array" and isinstance(items, dict) and items.get("type") == "object":
        _validate_output_schema(items, f"{label}[]", errors)


def validate_primitive_schemas(registry: list, schemas: list[dict]) -> list[str]:
    errors: list[str] = []
    registry_pairs = [_pair(entry) for entry in registry]
    schema_pairs: list[tuple[str, str]] = []

    for index, schema in enumerate(schemas):
        label = f"schema[{index}]"
        if not isinstance(schema, dict):
            errors.append(f"{label} must be an object")
            continue
        missing = [
            key
            for key in ("module", "name", "description", "inputSchema", "outputSchema")
            if key not in schema
        ]
        if missing:
            errors.append(f"{label} missing fields: {', '.join(missing)}")
            continue
        pair = (str(schema["module"]), str(schema["name"]))
        schema_pairs.append(pair)
        primitive_label = f"{pair[0]}:{pair[1]}"
        if not isinstance(schema["description"], str) or not schema["description"].strip():
            errors.append(f"{primitive_label} description must be non-empty")

        input_schema = schema["inputSchema"]
        output_schema = schema["outputSchema"]
        if not isinstance(input_schema, dict) or input_schema.get("type") != "object":
            errors.append(f"{primitive_label} inputSchema.type must be object")
            continue
        properties = input_schema.get("properties")
        required = input_schema.get("required")
        if not isinstance(properties, dict):
            errors.append(f"{primitive_label} inputSchema.properties must be an object")
            continue
        if not isinstance(required, list):
            errors.append(f"{primitive_label} inputSchema.required must be an array")
            continue
        for parameter_name, parameter_schema in properties.items():
            if not isinstance(parameter_schema, dict):
                errors.append(f"{primitive_label}.{parameter_name} schema must be an object")
                continue
            description = parameter_schema.get("description")
            if not isinstance(description, str) or not description.strip():
                errors.append(f"{primitive_label}.{parameter_name} description must be non-empty")
        _validate_output_schema(output_schema, primitive_label, errors)

        if pair not in registry_pairs:
            continue
        module = importlib.import_module(pair[0])
        function = getattr(module, pair[1], None)
        if not callable(function):
            errors.append(f"{primitive_label} is not callable")
            continue
        if not inspect.getdoc(function):
            errors.append(f"{primitive_label} docstring must be non-empty")
        signature = inspect.signature(function)
        parameters = list(signature.parameters.values())
        if list(properties) != [parameter.name for parameter in parameters]:
            errors.append(f"{primitive_label} properties do not match signature")
            continue
        expected_required = [
            parameter.name
            for parameter in parameters
            if parameter.default is inspect.Parameter.empty
        ]
        if required != expected_required:
            errors.append(f"{primitive_label} required parameters do not match signature")
        for parameter in parameters:
            parameter_schema = properties[parameter.name]
            if parameter.default is inspect.Parameter.empty:
                if "default" in parameter_schema:
                    errors.append(f"{primitive_label}.{parameter.name} has unexpected default")
            elif parameter_schema.get("default", inspect.Parameter.empty) != parameter.default:
                errors.append(f"{primitive_label}.{parameter.name} default does not match signature")

    for pair in registry_pairs:
        if schema_pairs.count(pair) == 0:
            errors.append(f"registered primitive has no schema: {pair[0]}:{pair[1]}")
    for pair in schema_pairs:
        if registry_pairs.count(pair) == 0:
            errors.append(f"schema entry is not registered: {pair[0]}:{pair[1]}")
        if schema_pairs.count(pair) > 1:
            errors.append(f"duplicate schema entry: {pair[0]}:{pair[1]}")
    return errors
```

Keep `PRIMITIVE_SCHEMAS = []` temporarily at the end. The validator tests use a local schema and
therefore can pass before the complete catalog is added.

- [ ] **Step 4: Run validator tests**

Run:

```bash
rtk pytest -q tests/test_primitive_schemas.py
```

Expected: all three validator tests pass.

- [ ] **Step 5: Commit validator foundation**

```bash
rtk git add src/ai_quant_toolkit/_primitive_schemas.py tests/test_primitive_schemas.py
rtk git commit -m "feat(primitives): add schema validation"
```

### Task 2: Define All 14 Canonical Schemas

**Files:**
- Modify: `src/ai_quant_toolkit/_primitive_schemas.py`
- Modify: `tests/test_primitive_schemas.py`

- [ ] **Step 1: Add a failing assertion for canonical primitive order**

Append:

```python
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
```

- [ ] **Step 2: Run the order test and verify failure**

Run:

```bash
rtk pytest -q tests/test_primitive_schemas.py::test_primitive_schema_names_follow_registry_order
```

Expected: FAIL because `PRIMITIVE_SCHEMAS` is empty.

- [ ] **Step 3: Populate canonical schemas**

Replace `PRIMITIVE_SCHEMAS = []` with the following list. Keep order identical to `REGISTRY`.

```python
SERIES = {"type": "object"}
DATAFRAME = {"type": "object"}
NUMBER = {"type": "number"}
INTEGER = {"type": "integer"}
STRING = {"type": "string"}
BOOLEAN = {"type": "boolean"}
NULLABLE_NUMBER = {"anyOf": [{"type": "number"}, {"type": "null"}]}
NULLABLE_INTEGER = {"anyOf": [{"type": "integer"}, {"type": "null"}]}

PRIMITIVE_SCHEMAS = [
    _entry(
        "ai_quant_toolkit.statistics.returns",
        "simple_returns",
        "Compute one-period simple returns from a price series.",
        {"prices": _parameter(SERIES, "pandas.Series: prices indexed in observation order.")},
        ["prices"],
        {"type": "object", "description": "pandas.Series: simple returns with the input index; first value is 0.0."},
    ),
    _entry(
        "ai_quant_toolkit.statistics.returns",
        "forward_returns",
        "Compute forward simple returns over a positive period count.",
        {
            "prices": _parameter(SERIES, "pandas.Series: prices indexed in observation order."),
            "periods": _parameter(INTEGER, "Positive forward offset in rows.", default=1),
        },
        ["prices"],
        {"type": "object", "description": "pandas.Series: forward returns with the input index and trailing periods set to NaN."},
    ),
    _entry(
        "ai_quant_toolkit.statistics.returns",
        "cumulative_returns",
        "Compound a simple-return series into cumulative returns.",
        {"returns": _parameter(SERIES, "pandas.Series: simple returns indexed in observation order.")},
        ["returns"],
        {"type": "object", "description": "pandas.Series: cumulative compounded returns with the input index."},
    ),
    _entry(
        "ai_quant_toolkit.statistics.drawdown",
        "drawdown_series",
        "Compute drawdown from each running equity peak.",
        {"equity": _parameter(SERIES, "pandas.Series: equity values indexed in observation order.")},
        ["equity"],
        {"type": "object", "description": "pandas.Series: drawdown values with the input index; values are non-positive when equity is positive."},
    ),
    _entry(
        "ai_quant_toolkit.factors.ic",
        "compute_ic_series",
        "Compute per-date Spearman rank IC after aligning factor and forward-return panels.",
        {
            "factor": _parameter(DATAFRAME, "pandas.DataFrame: index=date, columns=symbol, values=factor observations."),
            "returns": _parameter(DATAFRAME, "pandas.DataFrame: index=date, columns=symbol, values=forward returns; aligned by common dates and symbols."),
            "min_valid": _parameter(INTEGER, "Minimum aligned non-null symbol count required for a date.", default=5),
        },
        ["factor", "returns"],
        {"type": "object", "description": "pandas.Series: Spearman rank IC indexed by dates meeting min_valid; no-overlap or insufficient samples produce an empty Series."},
    ),
    _entry(
        "ai_quant_toolkit.factors.ic",
        "ic_summary",
        "Summarize valid IC observations.",
        {"ic": _parameter(SERIES, "pandas.Series: IC values indexed by observation date.")},
        ["ic"],
        _object_output(
            "Dictionary containing IC summary metrics.",
            {
                "mean_ic": _parameter(NUMBER, "Arithmetic mean of valid IC values."),
                "std_ic": _parameter(NUMBER, "Sample standard deviation of valid IC values."),
                "ir": _parameter(NUMBER, "Mean IC divided by standard deviation; 0.0 when undefined."),
                "positive_rate": _parameter(NUMBER, "Fraction of valid IC values greater than zero."),
                "count": _parameter(NUMBER, "Number of valid IC observations."),
            },
        ),
    ),
    _entry(
        "ai_quant_toolkit.factors.quantiles",
        "quantile_returns",
        "Compute date-by-quantile mean returns from aligned factor ranks.",
        {
            "factor": _parameter(DATAFRAME, "pandas.DataFrame: index=date, columns=symbol, values=factor observations."),
            "returns": _parameter(DATAFRAME, "pandas.DataFrame: index=date, columns=symbol, values=returns aligned by common dates and symbols."),
            "n_groups": _parameter(INTEGER, "Number of quantile groups; must be at least 2.", default=5),
        },
        ["factor", "returns"],
        {"type": "object", "description": "pandas.DataFrame: index=date; columns are Group_1 through Group_N where N equals n_groups; dates with fewer than n_groups shared samples are omitted."},
    ),
    _entry(
        "ai_quant_toolkit.factors.leakage",
        "detect_future_return_factor_name",
        "Detect factor names that indicate future-return leakage.",
        {"name": _parameter(STRING, "Factor name to inspect case-insensitively.")},
        ["name"],
        {"type": "boolean", "description": "True when the name contains a future-looking token and the word return."},
    ),
    _entry(
        "ai_quant_toolkit.factors.leakage",
        "lookahead_perturbation_check",
        "Perturb future panel rows and compare one historical factor output.",
        {
            "panel": _parameter(DATAFRAME, "pandas.DataFrame: ordered observations; numeric values at and after perturb_from are replaced in a copy."),
            "factor_func": _parameter({"type": "object"}, "Callable[[pandas.DataFrame], pandas.Series]: deterministic factor calculation over the panel."),
            "probe_index": _parameter(INTEGER, "Positional output index to compare before and after perturbation."),
            "perturb_from": _parameter(INTEGER, "Positional input index where future perturbation begins."),
            "perturb_value": _parameter(NUMBER, "Replacement value for numeric future cells.", default=1e10),
            "tolerance": _parameter(NUMBER, "Maximum absolute difference considered unchanged.", default=1e-9),
        },
        ["panel", "factor_func", "probe_index", "perturb_from"],
        _object_output(
            "Dictionary describing whether the historical factor output survived future perturbation.",
            {
                "passed": _parameter(BOOLEAN, "True when the probed output is unchanged within tolerance."),
                "probe_index": _parameter(INTEGER, "Probed positional output index."),
                "perturb_from": _parameter(INTEGER, "Positional input index where perturbation began."),
                "baseline_value": _parameter(NULLABLE_NUMBER, "Baseline factor value, or null when NaN."),
                "perturbed_value": _parameter(NULLABLE_NUMBER, "Perturbed factor value, or null when NaN."),
            },
        ),
    ),
    _entry(
        "ai_quant_toolkit.backtest.costs",
        "turnover_cost",
        "Compute trading cost from turnover, commission, and slippage rates.",
        {
            "turnover": _parameter(NUMBER, "Turnover multiplier in decimal units."),
            "commission": _parameter(NUMBER, "Commission rate in decimal units per unit turnover."),
            "slippage": _parameter(NUMBER, "Slippage rate in decimal units per unit turnover."),
        },
        ["turnover", "commission", "slippage"],
        {"type": "number", "description": "Total cost in return units."},
    ),
    _entry(
        "ai_quant_toolkit.backtest.costs",
        "cost_sensitivity",
        "Compute net return under multiple cost-rate assumptions.",
        {
            "gross_return": _parameter(NUMBER, "Gross annual return in decimal units."),
            "annual_turnover": _parameter(NUMBER, "Annual turnover multiplier."),
            "cost_rates": _parameter({"type": "array", "items": {"type": "number"}}, "Cost rates in decimal units per unit turnover."),
        },
        ["gross_return", "annual_turnover", "cost_rates"],
        {
            "type": "array",
            "description": "One dictionary per input cost rate, preserving cost_rates order.",
            "items": _object_output(
                "Cost sensitivity row.",
                {
                    "cost_rate": _parameter(NUMBER, "Applied cost rate."),
                    "annual_turnover": _parameter(NUMBER, "Input annual turnover."),
                    "annual_cost": _parameter(NUMBER, "Annual turnover multiplied by cost rate."),
                    "gross_return": _parameter(NUMBER, "Input gross return."),
                    "net_return": _parameter(NUMBER, "Gross return minus annual cost."),
                },
            ),
        },
    ),
    _entry(
        "ai_quant_toolkit.backtest.diagnostics",
        "diagnose_backtest",
        "Flag common backtest fragility conditions.",
        {
            "total_return": _parameter(NUMBER, "Strategy total return in decimal units."),
            "benchmark_return": _parameter(NULLABLE_NUMBER, "Benchmark total return in decimal units, or null when unavailable."),
            "daily_turnover": _parameter(NULLABLE_NUMBER, "Daily turnover multiplier, or null when unavailable."),
            "trade_count": _parameter(NULLABLE_INTEGER, "Executed trade count, or null when unavailable."),
            "cost_assumption_present": _parameter(BOOLEAN, "Whether the backtest included an explicit trading-cost assumption."),
        },
        ["total_return", "benchmark_return", "daily_turnover", "trade_count", "cost_assumption_present"],
        _object_output(
            "Dictionary containing diagnostic flags and aggregate severity.",
            {
                "flags": _parameter({"type": "array", "items": {"type": "string"}}, "Ordered diagnostic flag names."),
                "severity": _parameter(STRING, "One of low, medium, or high."),
            },
        ),
    ),
    _entry(
        "ai_quant_toolkit.statistics.metrics",
        "performance_summary",
        "Compute return, drawdown, and risk-adjusted metrics from an equity curve.",
        {
            "equity": _parameter(SERIES, "pandas.Series: equity values indexed in observation order."),
            "periods_per_year": _parameter(INTEGER, "Observation periods per year used for annualization.", default=252),
        },
        ["equity"],
        _object_output(
            "Dictionary containing performance summary metrics.",
            {
                "final_value": _parameter(NUMBER, "Final equity value."),
                "total_return": _parameter(NUMBER, "Total equity return."),
                "annual_return": _parameter(NUMBER, "Annualized return."),
                "max_drawdown": _parameter(NUMBER, "Most negative drawdown."),
                "sharpe": _parameter(NUMBER, "Annualized Sharpe ratio."),
                "sortino": _parameter(NUMBER, "Annualized Sortino ratio."),
                "calmar": _parameter(NUMBER, "Annual return divided by absolute maximum drawdown."),
            },
        ),
    ),
    _entry(
        "ai_quant_toolkit.statistics.drawdown",
        "max_drawdown",
        "Return the most negative drawdown of an equity curve.",
        {"equity": _parameter(SERIES, "pandas.Series: equity values indexed in observation order.")},
        ["equity"],
        {"type": "number", "description": "Most negative drawdown value, or 0.0 for empty input."},
    ),
]
```

- [ ] **Step 4: Run schema tests**

Run:

```bash
rtk pytest -q tests/test_primitive_schemas.py
```

Expected: all structural and signature tests pass.

- [ ] **Step 5: Commit canonical schemas**

```bash
rtk git add src/ai_quant_toolkit/_primitive_schemas.py tests/test_primitive_schemas.py
rtk git commit -m "feat(primitives): define canonical schemas"
```

### Task 3: Lock Runtime Output Contracts

**Files:**
- Modify: `tests/test_primitive_schemas.py`

- [ ] **Step 1: Add the parameterized 14-primitive contract test**

Add imports and the fixture table:

```python
import importlib

import pandas as pd
import pytest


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
```

- [ ] **Step 2: Add focused boundary tests**

Append:

```python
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
```

- [ ] **Step 3: Run contract tests**

Run:

```bash
rtk pytest -q tests/test_primitive_schemas.py
```

Expected: all tests pass. Failures indicate schema text or contract fixtures disagree with current primitive behavior; do not change primitive calculations unless the existing behavior itself violates the approved spec.

- [ ] **Step 4: Commit output contracts**

```bash
rtk git add tests/test_primitive_schemas.py
rtk git commit -m "test(primitives): lock schema contracts"
```

### Task 4: Add Bundle Preflight and Asset Generation

**Files:**
- Modify: `scripts/build-bundles.py`
- Modify: `tests/scripts/test_build_bundles.py`

- [ ] **Step 1: Add a reusable temporary AIQT package seed**

Add this helper near `write()` in `tests/scripts/test_build_bundles.py`:

```python
def seed_primitive_package(repo: Path, *, description: str = "fixture primitive") -> None:
    write(repo / "src/ai_quant_toolkit/__init__.py", '__version__ = "0.1.0"\n')
    write(
        repo / "src/ai_quant_toolkit/_registry.py",
        "\n".join(
            [
                "from typing import NamedTuple",
                "",
                "class PrimitiveEntry(NamedTuple):",
                "    module: str",
                "    name: str",
                "",
                "REGISTRY = [PrimitiveEntry('ai_quant_toolkit.fixture', 'fixture_primitive')]",
                "",
            ]
        ),
    )
    write(
        repo / "src/ai_quant_toolkit/fixture.py",
        "def fixture_primitive(value: float = 1.0) -> float:\n"
        '    """Fixture primitive."""\n'
        "    return float(value)\n",
    )
    write(
        repo / "src/ai_quant_toolkit/_primitive_schemas.py",
        "from ai_quant_toolkit.fixture import fixture_primitive\n"
        "\n"
        f"PRIMITIVE_SCHEMAS = [{{'module': 'ai_quant_toolkit.fixture', 'name': 'fixture_primitive', 'description': {description!r}, "
        "'inputSchema': {'type': 'object', 'properties': {'value': {'type': 'number', 'description': 'Fixture value.', 'default': 1.0}}, 'required': []}, "
        "'outputSchema': {'type': 'number', 'description': 'Fixture result.'}}}]\n"
        "\n"
        "def validate_primitive_schemas(registry, schemas):\n"
        "    return []\n",
    )
```

Do not use an autouse fixture. Add `seed_primitive_package(tmp_path)` explicitly near the start of
every existing and new test that calls `run_build()`. The new builder validates Python schema SSOT
even when a skill has no primitive declaration, so all temporary repositories need an importable
registry and schema module. Explicit calls keep each test's filesystem setup visible.

Remove each existing direct write of `src/ai_quant_toolkit/__init__.py`; the helper owns the complete
temporary Python package setup.

Insert the explicit seed call in these existing tests:

```python
def test_build_bundles_syncs_agent_skills_and_package_resources(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)


def test_build_bundles_writes_vertical_bundle_without_agents_or_commands(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)


def test_build_bundles_fails_for_conflicting_vertical_skill_sources(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)


def test_build_bundles_honors_skills_txt_and_copies_assets(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)


def test_build_bundles_fails_for_missing_skills_txt_entry(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)


def test_build_bundles_fails_for_duplicate_skill_names_with_different_content(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)


def test_build_bundles_allows_reviewer_agent_without_manifest(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)


def test_build_bundles_fails_when_vertical_skill_declares_agent_protocol(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)


def test_build_bundles_fails_when_vertical_skill_mentions_agent_plugin_slug(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)


def test_build_bundles_fails_when_vertical_skill_mentions_agent_plugin_display_name(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)


def test_build_bundles_fails_when_vertical_skill_calls_another_skill(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)


def test_build_bundles_fails_when_vertical_skill_links_another_skill_file(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)


def test_build_bundles_fails_when_vertical_skill_declares_skill_dependency_heading(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
```

These snippets show only the function header and first setup line; keep each test's existing body
immediately after the seed call.

- [ ] **Step 2: Run existing build tests and verify current builder ignores schema fixtures**

Run:

```bash
rtk pytest -q tests/scripts/test_build_bundles.py
```

Expected: existing tests pass; no schema assets are generated because declaration parsing is not implemented.

- [ ] **Step 3: Add failing generation and failure-order tests**

Append:

```python
def test_build_generates_primitive_assets_before_copying(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md",
        "# Signal\n\n## Primitive modules\n\n`ai_quant_toolkit.fixture`\n",
    )
    write(
        tmp_path / "plugins/agent-plugins/signal-researcher/agents/executor.md",
        "## Skills this agent uses\n\n`signal-research`\n",
    )

    result = run_build(tmp_path)

    assert result.returncode == 0, result.stderr
    vertical_asset = tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/assets/primitives.json"
    agent_asset = tmp_path / "plugins/agent-plugins/signal-researcher/skills/signal-research/assets/primitives.json"
    package_asset = tmp_path / "src/ai_quant_toolkit/bundles/signal-researcher/skills/signal-research/assets/primitives.json"
    assert json.loads(vertical_asset.read_text()) == json.loads(agent_asset.read_text())
    assert vertical_asset.read_bytes() == package_asset.read_bytes()


def test_build_rejects_legacy_primitive_declaration_before_mutation(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    skill = tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research"
    write(skill / "SKILL.md", "Primitives: `ai_quant_toolkit.fixture`\n")
    write(skill / "assets/primitives.json", '[{"stale": true}]\n')

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "legacy 'Primitives:' declaration" in result.stderr
    assert (skill / "assets/primitives.json").read_text() == '[{"stale": true}]\n'


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("## Primitive modules\n\n", "primitive module section is empty"),
        (
            "## Primitive modules\n\n`ai_quant_toolkit.fixture` · `ai_quant_toolkit.fixture`\n",
            "duplicate primitive module",
        ),
        ("## Primitive modules\n\n`ai_quant_toolkit.unknown`\n", "unknown primitive module"),
        (
            "## Primitive modules\n\n`ai_quant_toolkit.fixture`\n\n## Later\n",
            "must be the final level-2 section",
        ),
        (
            "## Primitive modules\n\nuse `ai_quant_toolkit.fixture`\n",
            "contains non-module content",
        ),
    ],
)
def test_build_rejects_invalid_primitive_module_sections(
    tmp_path: Path,
    body: str,
    message: str,
) -> None:
    seed_primitive_package(tmp_path)
    skill = tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research"
    write(skill / "SKILL.md", body)
    write(skill / "assets/primitives.json", '[{"stale": true}]\n')

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert message in result.stderr
    assert (skill / "assets/primitives.json").read_text() == '[{"stale": true}]\n'
```

Add a build-level schema failure test:

```python
def test_build_rejects_schema_drift_before_asset_mutation(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    skill = tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research"
    write(skill / "SKILL.md", "## Primitive modules\n\n`ai_quant_toolkit.fixture`\n")
    write(skill / "assets/primitives.json", '[{"stale": true}]\n')
    schema_file = tmp_path / "src/ai_quant_toolkit/_primitive_schemas.py"
    text = schema_file.read_text()
    schema_file.write_text(
        text.replace("def validate_primitive_schemas(registry, schemas):\\n    return []", "def validate_primitive_schemas(registry, schemas):\\n    return ['signature drift']"),
        encoding="utf-8",
    )

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "primitive schema validation failed" in result.stderr
    assert "signature drift" in result.stderr
    assert (skill / "assets/primitives.json").read_text() == '[{"stale": true}]\n'
```

- [ ] **Step 4: Run focused tests and verify failure**

Run:

```bash
rtk pytest -q tests/scripts/test_build_bundles.py -k "primitive"
```

Expected: new tests fail because `assets/primitives.json` is not generated and invalid sections are not rejected.

- [ ] **Step 5: Implement repository-local loading, parsing, and validation**

Add constants and dataclasses:

```python
PRIMITIVE_MODULES_HEADING = "## Primitive modules"
LEGACY_PRIMITIVES_RE = re.compile(r"^Primitives:", re.MULTILINE)


@dataclass(frozen=True)
class SkillDeclaration:
    path: Path
    modules: tuple[str, ...] | None


@dataclass(frozen=True)
class PrimitiveCatalog:
    registry: list
    schemas: list[dict[str, object]]
```

Add these functions before `build_vertical_index()`:

```python
def load_primitive_catalog(root: Path) -> PrimitiveCatalog:
    source_root = str(root / "src")
    sys.path.insert(0, source_root)
    from ai_quant_toolkit._primitive_schemas import PRIMITIVE_SCHEMAS, validate_primitive_schemas
    from ai_quant_toolkit._registry import REGISTRY

    errors = validate_primitive_schemas(REGISTRY, PRIMITIVE_SCHEMAS)
    if errors:
        fail("primitive schema validation failed:\n" + "\n".join(f"- {error}" for error in errors))
    return PrimitiveCatalog(list(REGISTRY), list(PRIMITIVE_SCHEMAS))


def parse_primitive_modules(skill_file: Path) -> tuple[str, ...] | None:
    text = skill_file.read_text(encoding="utf-8")
    legacy = LEGACY_PRIMITIVES_RE.search(text)
    if legacy is not None:
        fail_vertical_authoring(
            skill_file,
            f"legacy 'Primitives:' declaration is not allowed at line {line_number(text, legacy.start())}",
        )
    lines = text.splitlines()
    heading_indexes = [index for index, line in enumerate(lines) if line.strip() == PRIMITIVE_MODULES_HEADING]
    if not heading_indexes:
        return None
    if len(heading_indexes) > 1:
        fail_vertical_authoring(skill_file, "multiple primitive module sections")
    heading_index = heading_indexes[0]
    if any(line.startswith("## ") for line in lines[heading_index + 1 :]):
        fail_vertical_authoring(skill_file, "primitive module section must be the final level-2 section")
    body = "\n".join(lines[heading_index + 1 :]).strip()
    if not body:
        fail_vertical_authoring(skill_file, "primitive module section is empty")
    modules = SKILL_RE.findall(body)
    remainder = SKILL_RE.sub("", body).replace("·", "").strip()
    if remainder:
        fail_vertical_authoring(skill_file, "primitive module section contains non-module content")
    if len(modules) != len(set(modules)):
        fail_vertical_authoring(skill_file, "duplicate primitive module")
    return tuple(modules)


def read_skill_declarations(
    verticals: dict[str, SkillSource],
    catalog: PrimitiveCatalog,
) -> list[SkillDeclaration]:
    registered_modules = {entry.module for entry in catalog.registry}
    declarations: list[SkillDeclaration] = []
    for source in sorted(verticals.values(), key=lambda item: item.path.as_posix()):
        skill_file = source.path / "SKILL.md"
        if not skill_file.exists():
            fail_vertical_authoring(skill_file, "missing SKILL.md")
        modules = parse_primitive_modules(skill_file)
        for module in modules or ():
            if module not in registered_modules:
                fail_vertical_authoring(skill_file, f"unknown primitive module '{module}'")
        declarations.append(SkillDeclaration(source.path, modules))
    return declarations
```

Refactor existing read-only checks so `build()` performs them before asset mutation:

```python
def validate_build_inputs(
    root: Path,
) -> tuple[list[AgentManifest], list[SkillDeclaration], PrimitiveCatalog, list[str]]:
    verticals, warnings = build_vertical_index(root)
    catalog = load_primitive_catalog(root)
    declarations = read_skill_declarations(verticals, catalog)
    validate_vertical_skill_authoring(root, verticals)
    manifests: list[AgentManifest] = []
    for plugin_dir in sorted((root / "plugins" / "agent-plugins").glob("*")):
        if not plugin_dir.is_dir():
            continue
        manifest = read_agent_manifest(plugin_dir)
        manifests.append(manifest)
        warnings.extend(manifest.warnings)
        for skill in manifest.skills:
            if skill not in verticals:
                fail(f"missing vertical source for skill '{skill}' required by {plugin_dir}")
    for vertical_dir in sorted((root / "plugins" / "vertical-plugins").glob("*")):
        if not vertical_dir.is_dir():
            continue
        declared = read_skills_txt(vertical_dir / "skills.txt")
        for skill in declared or ():
            if skill not in verticals:
                fail(f"missing vertical source for skill '{skill}' required by {vertical_dir}")
    return manifests, declarations, catalog, warnings
```

The first `build_vertical_index()` call is read-only. Its hashes describe the pre-generation tree
and are used only to reuse existing discovery, path validation, and conflict checks. After asset
mutation, `build()` calls `build_vertical_index()` again to calculate authoritative final hashes.
Do not add a second glob-based skill discovery function.

- [ ] **Step 6: Implement atomic asset mutation**

Add:

```python
def write_primitive_json(path: Path, data: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(
        json.dumps(data, indent=2, ensure_ascii=False, sort_keys=False) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def sync_primitive_assets(
    declarations: list[SkillDeclaration],
    catalog: PrimitiveCatalog,
) -> None:
    pending_deletes: list[Path] = []
    schemas_by_pair = {
        (str(schema["module"]), str(schema["name"])): schema
        for schema in catalog.schemas
    }
    for declaration in declarations:
        asset = declaration.path / "assets" / "primitives.json"
        if declaration.modules is None:
            if asset.exists():
                pending_deletes.append(asset)
            continue
        selected = [
            schemas_by_pair[(entry.module, entry.name)]
            for entry in catalog.registry
            if entry.module in declaration.modules
        ]
        write_primitive_json(asset, selected)
    for asset in pending_deletes:
        asset.unlink()
```

Update `build()`:

```python
def build(root: Path) -> int:
    root = root.resolve()
    version = get_version(root)
    manifests, declarations, catalog, warnings = validate_build_inputs(root)
    sync_primitive_assets(declarations, catalog)
    verticals, hash_warnings = build_vertical_index(root)
    warnings.extend(hash_warnings)
    for warning in warnings:
        print(warning)

    bundles_root = root / "src" / "ai_quant_toolkit" / "bundles"
    reset_dir(bundles_root)
    (bundles_root / "__init__.py").write_text(
        '"""Generated AIQT install bundles."""\n',
        encoding="utf-8",
    )

    skill_count = 0
    for manifest in manifests:
        skill_count += write_agent_bundle(root, version, manifest, verticals)
    for vertical_dir in sorted((root / "plugins" / "vertical-plugins").glob("*")):
        if vertical_dir.is_dir():
            skill_count += write_vertical_bundle(root, version, vertical_dir, verticals)

    print(f"built {len(manifests)} agent bundle(s), {skill_count} skill copy/copies")
    return 0
```

Delete old `preflight()` after `build()` uses `validate_build_inputs()`. Do not retain a second
manifest/authoring validation path.

- [ ] **Step 7: Run focused bundle tests**

Run:

```bash
rtk pytest -q tests/scripts/test_build_bundles.py -k "primitive"
```

Expected: new primitive generation and failure-order tests pass.

- [ ] **Step 8: Run all bundle tests**

Run:

```bash
rtk pytest -q tests/scripts/test_build_bundles.py
```

Expected: all tests pass. Existing bundle manifest JSON remains key-sorted because `write_json()` was not changed.

- [ ] **Step 9: Commit build integration**

```bash
rtk git add scripts/build-bundles.py tests/scripts/test_build_bundles.py
rtk git commit -m "build: generate primitive schema assets"
```

### Task 5: Cover Stale Cleanup and Repository-Local Reloads

**Files:**
- Modify: `tests/scripts/test_build_bundles.py`
- Modify: `scripts/build-bundles.py` only if tests expose defects

- [ ] **Step 1: Add stale cleanup and non-schema asset preservation test**

Append:

```python
def test_build_removes_stale_primitive_asset_without_removing_other_assets(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    skill = tmp_path / "plugins/vertical-plugins/data-source/skills/data-access"
    write(skill / "SKILL.md", "# Data Access\n")
    write(skill / "assets/primitives.json", '[{"stale": true}]\n')
    write(skill / "assets/provider.md", "keep\n")

    result = run_build(tmp_path)

    assert result.returncode == 0, result.stderr
    assert not (skill / "assets/primitives.json").exists()
    assert (skill / "assets/provider.md").read_text() == "keep\n"
```

- [ ] **Step 2: Add source-priority and A-to-B rebuild test**

Append:

```python
def test_build_reloads_schema_from_target_repo_on_each_subprocess(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path, description="schema A")
    skill = tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research"
    write(skill / "SKILL.md", "## Primitive modules\n\n`ai_quant_toolkit.fixture`\n")

    first = run_build(tmp_path)
    assert first.returncode == 0, first.stderr
    asset = skill / "assets/primitives.json"
    assert json.loads(asset.read_text())[0]["description"] == "schema A"

    seed_primitive_package(tmp_path, description="schema B")
    second = run_build(tmp_path)

    assert second.returncode == 0, second.stderr
    assert json.loads(asset.read_text())[0]["description"] == "schema B"
```

This test executes the repository script while the development environment already has the real
`ai_quant_toolkit` importable. Passing proves `root/src` wins over the installed/development package.

- [ ] **Step 3: Add schema order/hash copy test**

Append:

```python
def test_generated_asset_preserves_schema_key_order_and_copy_bytes(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    skill = tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research"
    write(skill / "SKILL.md", "## Primitive modules\n\n`ai_quant_toolkit.fixture`\n")
    write(
        tmp_path / "plugins/agent-plugins/signal-researcher/agents/executor.md",
        "## Skills this agent uses\n\n`signal-research`\n",
    )

    result = run_build(tmp_path)

    assert result.returncode == 0, result.stderr
    vertical = skill / "assets/primitives.json"
    agent = tmp_path / "plugins/agent-plugins/signal-researcher/skills/signal-research/assets/primitives.json"
    package = tmp_path / "src/ai_quant_toolkit/bundles/signal-researcher/skills/signal-research/assets/primitives.json"
    text = vertical.read_text()
    assert text.index('"module"') < text.index('"name"') < text.index('"description"')
    assert vertical.read_bytes() == agent.read_bytes() == package.read_bytes()
```

- [ ] **Step 4: Run focused tests**

Run:

```bash
rtk pytest -q tests/scripts/test_build_bundles.py -k "stale or reloads or preserves_schema"
```

Expected: all three tests pass.

- [ ] **Step 5: Commit hardening tests**

```bash
rtk git add tests/scripts/test_build_bundles.py scripts/build-bundles.py
rtk git commit -m "test(build): cover primitive asset drift"
```

### Task 6: Migrate Calculation Skills

**Files:**
- Modify: `plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md`
- Modify: `plugins/vertical-plugins/signal-research/skills/factor-research/SKILL.md`
- Modify: `plugins/vertical-plugins/signal-research/skills/quant-statistics/SKILL.md`
- Modify: `plugins/vertical-plugins/strategy-research/skills/backtest-diagnose/SKILL.md`
- Modify: `plugins/vertical-plugins/strategy-research/skills/strategy-generate/SKILL.md`

- [ ] **Step 1: Add a failing repository migration test**

Add to `tests/scripts/test_build_bundles.py`:

```python
def test_repository_vertical_skills_use_only_new_primitive_declarations() -> None:
    skill_files = sorted(
        (ROOT / "plugins/vertical-plugins").glob("*/skills/*/SKILL.md")
    )
    calculation_skills = {
        "signal-research",
        "factor-research",
        "quant-statistics",
        "backtest-diagnose",
        "strategy-generate",
    }
    for skill_file in skill_files:
        text = skill_file.read_text(encoding="utf-8")
        assert not any(line.startswith("Primitives:") for line in text.splitlines())
        if skill_file.parent.name in calculation_skills:
            assert "## Primitive modules" in text
            assert text.rstrip().splitlines()[-2] == ""
```

- [ ] **Step 2: Run migration test and verify failure**

Run:

```bash
rtk pytest -q tests/scripts/test_build_bundles.py::test_repository_vertical_skills_use_only_new_primitive_declarations
```

Expected: FAIL because all five calculation skills still contain legacy `Primitives:` declarations.

- [ ] **Step 3: Migrate Runtime guidance in all five files**

Delete each legacy `Primitives:` block near the top. Replace:

```md
Use that interpreter to import modules listed above. For available functions, run:

`python -m ai_quant_toolkit primitives list --json`
```

with:

```md
Before calling AIQT primitives, read `assets/primitives.json` for exact modules, parameters,
defaults, input shapes, and output contracts. Use keyword arguments in generated Python code.
```

Keep:

```md
If runtime fails, run:

`python -m ai_quant_toolkit doctor`
```

- [ ] **Step 4: Append exact final module sections**

Append to `factor-research/SKILL.md`:

```md
## Primitive modules

`ai_quant_toolkit.factors.ic` · `ai_quant_toolkit.factors.quantiles` · `ai_quant_toolkit.factors.leakage`
```

Append to `quant-statistics/SKILL.md`:

```md
## Primitive modules

`ai_quant_toolkit.statistics.returns` · `ai_quant_toolkit.statistics.drawdown` · `ai_quant_toolkit.statistics.metrics`
```

Append to `signal-research/SKILL.md`:

```md
## Primitive modules

`ai_quant_toolkit.factors.ic` · `ai_quant_toolkit.factors.quantiles` · `ai_quant_toolkit.factors.leakage` · `ai_quant_toolkit.statistics.returns`
```

Append to `backtest-diagnose/SKILL.md`:

```md
## Primitive modules

`ai_quant_toolkit.backtest.costs` · `ai_quant_toolkit.backtest.diagnostics` · `ai_quant_toolkit.statistics.metrics`
```

Append to `strategy-generate/SKILL.md`:

```md
## Primitive modules

`ai_quant_toolkit.backtest.costs` · `ai_quant_toolkit.backtest.diagnostics` · `ai_quant_toolkit.statistics.returns` · `ai_quant_toolkit.statistics.drawdown` · `ai_quant_toolkit.statistics.metrics`
```

Each section must be the final level-2 section and final non-empty content in its file.

- [ ] **Step 5: Run migration and authoring tests**

Run:

```bash
rtk pytest -q tests/scripts/test_build_bundles.py::test_repository_vertical_skills_use_only_new_primitive_declarations
rtk pytest -q tests/scripts/test_build_bundles.py -k "legacy or primitive_module"
```

Expected: all selected tests pass.

- [ ] **Step 6: Commit skill migration**

```bash
rtk git add plugins/vertical-plugins tests/scripts/test_build_bundles.py
rtk git commit -m "docs(skills): declare primitive modules"
```

### Task 7: Generate and Verify Committed Assets

**Files:**
- Create: `plugins/vertical-plugins/signal-research/skills/signal-research/assets/primitives.json`
- Create: `plugins/vertical-plugins/signal-research/skills/factor-research/assets/primitives.json`
- Create: `plugins/vertical-plugins/signal-research/skills/quant-statistics/assets/primitives.json`
- Create: `plugins/vertical-plugins/strategy-research/skills/backtest-diagnose/assets/primitives.json`
- Create: `plugins/vertical-plugins/strategy-research/skills/strategy-generate/assets/primitives.json`
- Modify generated: `plugins/agent-plugins/*/skills/`
- Modify generated: `src/ai_quant_toolkit/bundles/`

- [ ] **Step 1: Run bundle generation**

Run:

```bash
rtk python scripts/build-bundles.py
```

Expected:

```text
built 2 agent bundle(s), 14 skill copy/copies
```

No schema validation or legacy declaration error.

- [ ] **Step 2: Verify vertical asset primitive counts**

Run:

```bash
rtk python - <<'PY'
import json
from pathlib import Path

expected = {
    "factor-research": 5,
    "quant-statistics": 6,
    "signal-research": 8,
    "backtest-diagnose": 4,
    "strategy-generate": 9,
}
root = Path("plugins/vertical-plugins")
for skill, count in expected.items():
    asset = next(root.glob(f"*/skills/{skill}/assets/primitives.json"))
    rows = json.loads(asset.read_text(encoding="utf-8"))
    assert len(rows) == count, (skill, len(rows), count)
print("primitive asset counts ok")
PY
```

Expected: `primitive asset counts ok`.

Counts derive from registered functions in each exact module, not from package prefixes.

- [ ] **Step 3: Verify generated copies are byte-identical**

Run:

```bash
rtk python - <<'PY'
from pathlib import Path

root = Path(".")
for source in root.glob("plugins/vertical-plugins/*/skills/*/assets/primitives.json"):
    skill = source.parents[1].name
    copies = list(root.glob(f"plugins/agent-plugins/*/skills/{skill}/assets/primitives.json"))
    copies += list(root.glob(f"src/ai_quant_toolkit/bundles/*/skills/{skill}/assets/primitives.json"))
    assert copies, skill
    for copy in copies:
        assert copy.read_bytes() == source.read_bytes(), (source, copy)
print("primitive asset copies ok")
PY
```

Expected: `primitive asset copies ok`.

- [ ] **Step 4: Run focused tests**

Run:

```bash
rtk pytest -q tests/test_primitive_schemas.py tests/scripts/test_build_bundles.py
```

Expected: all focused tests pass.

- [ ] **Step 5: Commit generated assets and copies**

```bash
rtk git add plugins/vertical-plugins plugins/agent-plugins src/ai_quant_toolkit/bundles
rtk git commit -m "build: publish primitive schema assets"
```

### Task 8: Update Architecture Documentation

**Files:**
- Modify: `docs/architecture-map/research-primitives.md`
- Modify: `docs/architecture-map/plugins.md`

- [ ] **Step 1: Update primitive architecture ownership**

In `research-primitives.md`, update the directory tree to include:

```text
├── _primitive_schemas.py  # canonical MCP-style primitive schema SSOT
```

Update registry/schema descriptions to state:

```md
- `_registry.REGISTRY` defines the 14 public primitive identities.
- `_primitive_schemas.PRIMITIVE_SCHEMAS` defines their LLM-facing input/output contracts.
- `validate_primitive_schemas()` checks registry identity, required fields, descriptions, signatures,
  required parameters, and defaults without wrapping runtime calls.
- `primitives list` remains lightweight `{name,module,description}` discovery.
```

- [ ] **Step 2: Update plugin build flow**

In `plugins.md`, update the bundle flow and core entities to state:

```md
- Vertical `SKILL.md` files optionally declare exact modules in final `## Primitive modules`.
- `scripts/build-bundles.py` validates repository-local schemas and all build inputs before mutation.
- It generates committed vertical `assets/primitives.json` before calculating final tree hashes.
- Existing directory copies propagate the asset to agent plugins and package bundles.
- Generated assets are not schema SSOT and must not be edited manually.
```

Update Mermaid flow with:

```text
Python schema SSOT -> build-bundles -> vertical generated asset -> agent/package copies
```

- [ ] **Step 3: Check docs for stale runtime instructions**

Run:

```bash
rtk rg -n "primitives list --json|Primitives:" plugins/vertical-plugins docs/architecture-map
```

Expected:

- No vertical calculation skill contains legacy `Primitives:`.
- No vertical calculation skill requires `primitives list --json`.
- Architecture docs may mention `primitives list --json` only as retained lightweight discovery.

- [ ] **Step 4: Commit architecture docs**

```bash
rtk git add docs/architecture-map/research-primitives.md docs/architecture-map/plugins.md
rtk git commit -m "docs: map primitive schema generation"
```

### Task 9: Full Verification and Drift Gate

**Files:**
- Verify all files changed by Tasks 1-8.

- [ ] **Step 1: Rebuild generated resources**

Run:

```bash
rtk python scripts/build-bundles.py
```

Expected: successful build with no warnings caused by primitive schema declarations.

- [ ] **Step 2: Run schema and bundle tests**

Run:

```bash
rtk pytest -q tests/test_primitive_schemas.py
rtk pytest -q tests/scripts/test_build_bundles.py
```

Expected: both suites pass.

- [ ] **Step 3: Run full test suite without parallelism**

Run:

```bash
rtk pytest -q
```

Expected: full non-integration suite passes.

- [ ] **Step 4: Check formatting and generated drift**

Run:

```bash
rtk git diff --check
rtk git status --short
```

Inspect status. Expected changed paths belong only to this feature. The pre-existing untracked
`docs/superpowers/plans/2026-06-10-aiqt-pol-run-log-simplification.md` may remain and must not be
staged or modified.

Then verify a second build is idempotent:

```bash
rtk python scripts/build-bundles.py
rtk git diff --exit-code -- plugins/vertical-plugins plugins/agent-plugins src/ai_quant_toolkit/bundles
```

Expected: exit code 0 after the second build.

- [ ] **Step 5: Commit any verification-only generated corrections**

Only if the second build produced legitimate feature drift:

```bash
rtk git add plugins/vertical-plugins plugins/agent-plugins src/ai_quant_toolkit/bundles
rtk git commit -m "build: refresh primitive schema bundles"
```

If no drift exists, do not create an empty commit.
