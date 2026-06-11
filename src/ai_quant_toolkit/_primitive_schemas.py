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


SERIES = {"type": "object"}
DATAFRAME = {"type": "object"}
NUMBER = {"type": "number"}
INTEGER = {"type": "integer"}
STRING = {"type": "string"}
BOOLEAN = {"type": "boolean"}
NULLABLE_NUMBER = {"anyOf": [{"type": "number"}, {"type": "null"}]}
NULLABLE_INTEGER = {"anyOf": [{"type": "integer"}, {"type": "null"}]}

PRIMITIVE_SCHEMAS: list[dict[str, object]] = [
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
