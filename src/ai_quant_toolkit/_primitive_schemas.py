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


PRIMITIVE_SCHEMAS: list[dict] = []
