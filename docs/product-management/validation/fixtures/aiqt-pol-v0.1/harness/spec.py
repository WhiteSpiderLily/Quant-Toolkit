from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import jsonschema

from harness.errors import SpecError, SafetyError
from harness.io import resolve_within

_SCHEMA_NAME = "cases.schema.json"
_CASES_NAME = "cases.json"


def _load_schema() -> dict[str, Any]:
    schema_path = Path(__file__).resolve().parent.parent / _SCHEMA_NAME
    return json.loads(schema_path.read_text(encoding="utf-8"))


def _validate_schema(document: dict[str, Any], schema: dict[str, Any]) -> None:
    validator = jsonschema.Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(document), key=lambda e: list(e.path))
    if not errors:
        return
    first = errors[0]
    path = ".".join(str(p) for p in first.absolute_path) or "(root)"
    raise SpecError(
        f"schema validation failed at {path}: {first.message}",
        details={"path": path, "message": first.message},
    )


def _check_unique_ids(cases: list[dict[str, Any]], field: str, label: str) -> None:
    seen: set[str] = set()
    for value in cases:
        if field not in value:
            continue
        items = value[field]
        if isinstance(items, list):
            if items and isinstance(items[0], dict):
                ids = [it.get(f"{field[:-1]}_id", it.get("check_id")) for it in items]
            else:
                ids = list(items)
            for item_id in ids:
                if item_id in seen:
                    raise SpecError(
                        f"duplicate {label}: {item_id}",
                        details={"duplicate": item_id},
                    )
                seen.add(item_id)


def _check_case_id_uniqueness(cases: list[dict[str, Any]]) -> None:
    seen: set[str] = set()
    for case in cases:
        case_id = case["id"]
        if case_id in seen:
            raise SpecError(
                f"duplicate case id: {case_id}",
                details={"duplicate": case_id},
            )
        seen.add(case_id)


def _check_fixture_paths(root: Path, cases: list[dict[str, Any]]) -> None:
    for case in cases:
        fixture = case.get("fixture", {})
        for key in ("input_dir", "oracle_file"):
            value = fixture.get(key)
            if value is not None:
                try:
                    resolve_within(root, value)
                except SafetyError as exc:
                    raise SpecError(
                        f"fixture {key} path rejected: {value}",
                        details={"path": value, "reason": str(exc)},
                    ) from exc


def _check_rerun_source_variant(cases: list[dict[str, Any]]) -> None:
    for case in cases:
        for _vname, variant in case.get("variants", {}).items():
            if variant.get("variant_kind") == "rerun" and variant.get("source_variant") is None:
                raise SpecError(
                    "rerun variant requires non-null source_variant",
                    details={"case_id": case["id"]},
                )


def load_case_document(root: Path) -> dict[str, object]:
    cases_path = root / _CASES_NAME
    if not cases_path.is_file():
        raise SpecError(f"cases file not found: {cases_path}")
    document: dict[str, Any] = json.loads(
        cases_path.read_text(encoding="utf-8")
    )
    schema = _load_schema()
    _validate_schema(document, schema)

    cases = document.get("cases", [])
    _check_case_id_uniqueness(cases)
    _check_rerun_source_variant(cases)
    _check_fixture_paths(root, cases)
    _check_unique_ids(cases, "critical_expectation_ids", "critical expectation id")
    _check_unique_ids(cases, "objective_checks", "objective check id")
    _check_unique_ids(cases, "fixed_follow_ups", "follow up id")
    return document


def case_by_id(document: dict[str, object], case_id: str) -> dict[str, object]:
    for case in document.get("cases", []):
        if case.get("id") == case_id:
            return case  # type: ignore[return-value]
    raise SpecError(
        f"case not found: {case_id}",
        details={"case_id": case_id},
    )


def variant_for(case: dict[str, object], variant: str) -> dict[str, object]:
    variants = case.get("variants", {})
    if variant in variants:
        return variants[variant]  # type: ignore[return-value]
    raise SpecError(
        f"variant not found: {variant}",
        details={"variant": variant},
    )


def fixture_case_root(root: Path, pack_id: str, case_id: str) -> Path:
    return root / pack_id / case_id
