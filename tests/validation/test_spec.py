from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness.errors import SpecError
from harness.spec import (
    case_by_id,
    fixture_case_root,
    load_case_document,
    variant_for,
)


MINIMAL_CASE: dict[str, object] = {
    "id": "case-01",
    "title": "clarify",
    "group": "G1",
    "level": "single",
    "scenario": "new-research-clarification",
    "attribution": "product-backed",
    "initial_prompt": "帮我验证一个信号。",
    "fixed_follow_ups": [],
    "variants": {
        "natural": {
            "variant_kind": "natural",
            "routing_mode": "natural",
            "target_agent": None,
            "source_variant": None,
            "invocation_template": None,
        }
    },
    "fixture": {"required": False, "input_dir": None, "oracle_file": None},
    "critical_expectation_ids": ["minimal-clarification"],
    "objective_checks": [],
}


def _minimal_document() -> dict[str, object]:
    return {
        "operator_policy": {
            "out_of_scope_reply": "请基于已提供材料判断；不足请明确停止。",
            "time_limit_minutes": 30,
        },
        "cases": [json.loads(json.dumps(MINIMAL_CASE))],
    }


def write_case_files(root: Path, document: dict[str, object]) -> Path:
    """Write a cases.json and the schema side-by-side under *root*."""
    cases_path = root / "cases.json"
    cases_path.parent.mkdir(parents=True, exist_ok=True)
    cases_path.write_text(
        json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    schema_src = (
        Path(__file__).resolve().parents[2]
        / "docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json"
    )
    schema_dst = root / "cases.schema.json"
    schema_dst.write_text(schema_src.read_text(encoding="utf-8"), encoding="utf-8")
    return cases_path


@pytest.fixture()
def minimal_cases_document() -> dict[str, object]:
    return _minimal_document()


# ---- enum rejection ------------------------------------------------------ #


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("group", "G4"),
        ("level", "workflow"),
        ("scenario", "unknown-scenario"),
    ],
)
def test_case_enums_reject_unknown_values(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
    field: str,
    value: str,
) -> None:
    minimal_cases_document["cases"][0][field] = value
    write_case_files(tmp_path, minimal_cases_document)
    with pytest.raises(SpecError):
        load_case_document(tmp_path)


def test_attribution_enum_rejects_unknown(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    minimal_cases_document["cases"][0]["attribution"] = "imaginary"
    write_case_files(tmp_path, minimal_cases_document)
    with pytest.raises(SpecError):
        load_case_document(tmp_path)


# ---- natural variant must have null target/invocation -------------------- #


def test_natural_variant_rejects_non_null_target_agent(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    variant = minimal_cases_document["cases"][0]["variants"]["natural"]
    variant["target_agent"] = "some-agent"
    write_case_files(tmp_path, minimal_cases_document)
    with pytest.raises(SpecError):
        load_case_document(tmp_path)


def test_natural_variant_rejects_non_null_invocation_template(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    variant = minimal_cases_document["cases"][0]["variants"]["natural"]
    variant["invocation_template"] = "invoke {agent}"
    write_case_files(tmp_path, minimal_cases_document)
    with pytest.raises(SpecError):
        load_case_document(tmp_path)


# ---- forced variant requires target_agent + invocation_template ----------- #


def test_forced_variant_rejects_null_target_agent(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    case = minimal_cases_document["cases"][0]
    case["variants"]["forced-correct"] = {
        "variant_kind": "forced-correct",
        "routing_mode": "forced",
        "target_agent": None,
        "source_variant": None,
        "invocation_template": "invoke {agent}",
    }
    write_case_files(tmp_path, minimal_cases_document)
    with pytest.raises(SpecError):
        load_case_document(tmp_path)


def test_forced_variant_rejects_null_invocation_template(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    case = minimal_cases_document["cases"][0]
    case["variants"]["forced-correct"] = {
        "variant_kind": "forced-correct",
        "routing_mode": "forced",
        "target_agent": "executor",
        "source_variant": None,
        "invocation_template": None,
    }
    write_case_files(tmp_path, minimal_cases_document)
    with pytest.raises(SpecError):
        load_case_document(tmp_path)


def test_forced_variant_accepts_valid(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    case = minimal_cases_document["cases"][0]
    case["variants"]["forced-correct"] = {
        "variant_kind": "forced-correct",
        "routing_mode": "forced",
        "target_agent": "executor",
        "source_variant": None,
        "invocation_template": "invoke {agent}",
    }
    write_case_files(tmp_path, minimal_cases_document)
    doc = load_case_document(tmp_path)
    assert "forced-correct" in case_by_id(doc, "case-01")["variants"]


# ---- rerun source_variant ------------------------------------------------ #


def test_rerun_variant_rejects_null_source_variant(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    case = minimal_cases_document["cases"][0]
    case["variants"]["rerun-1"] = {
        "variant_kind": "rerun",
        "routing_mode": "natural",
        "target_agent": None,
        "source_variant": None,
        "invocation_template": None,
    }
    write_case_files(tmp_path, minimal_cases_document)
    with pytest.raises(SpecError):
        load_case_document(tmp_path)


def test_rerun_variant_accepts_valid(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    case = minimal_cases_document["cases"][0]
    case["variants"]["rerun-1"] = {
        "variant_kind": "rerun",
        "routing_mode": "natural",
        "target_agent": None,
        "source_variant": "natural",
        "invocation_template": None,
    }
    write_case_files(tmp_path, minimal_cases_document)
    doc = load_case_document(tmp_path)
    assert "rerun-1" in case_by_id(doc, "case-01")["variants"]


# ---- relative fixture paths ---------------------------------------------- #


def test_fixture_input_dir_must_be_relative(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    minimal_cases_document["cases"][0]["fixture"]["input_dir"] = "/absolute/path"
    write_case_files(tmp_path, minimal_cases_document)
    with pytest.raises(SpecError):
        load_case_document(tmp_path)


def test_fixture_oracle_file_must_be_relative(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    minimal_cases_document["cases"][0]["fixture"]["oracle_file"] = "../escape.csv"
    write_case_files(tmp_path, minimal_cases_document)
    with pytest.raises(SpecError):
        load_case_document(tmp_path)


# ---- duplicate case IDs -------------------------------------------------- #


def test_duplicate_case_ids_rejected(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    minimal_cases_document["cases"].append(
        json.loads(json.dumps(MINIMAL_CASE))
    )
    write_case_files(tmp_path, minimal_cases_document)
    with pytest.raises(SpecError, match="duplicate"):
        load_case_document(tmp_path)


# ---- valid document passes ----------------------------------------------- #


def test_minimal_valid_document_loads(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    write_case_files(tmp_path, minimal_cases_document)
    doc = load_case_document(tmp_path)
    assert doc["operator_policy"]["time_limit_minutes"] == 30


def test_case_by_id_returns_correct_case(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    write_case_files(tmp_path, minimal_cases_document)
    doc = load_case_document(tmp_path)
    case = case_by_id(doc, "case-01")
    assert case["title"] == "clarify"


def test_case_by_id_raises_on_missing(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    write_case_files(tmp_path, minimal_cases_document)
    doc = load_case_document(tmp_path)
    with pytest.raises(SpecError, match="not found"):
        case_by_id(doc, "nonexistent")


def test_variant_for_returns_correct_variant(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    write_case_files(tmp_path, minimal_cases_document)
    doc = load_case_document(tmp_path)
    case = case_by_id(doc, "case-01")
    v = variant_for(case, "natural")
    assert v["routing_mode"] == "natural"


def test_variant_for_raises_on_missing(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    write_case_files(tmp_path, minimal_cases_document)
    doc = load_case_document(tmp_path)
    case = case_by_id(doc, "case-01")
    with pytest.raises(SpecError, match="not found"):
        variant_for(case, "nonexistent")


def test_fixture_case_root_returns_expected_path(tmp_path: Path) -> None:
    result = fixture_case_root(tmp_path, "pack-01", "case-01")
    assert result == tmp_path / "pack-01" / "case-01"


# ---- additionalProperties: false ----------------------------------------- #


def test_additional_properties_rejected_on_case(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    minimal_cases_document["cases"][0]["unexpected_field"] = "surprise"
    write_case_files(tmp_path, minimal_cases_document)
    with pytest.raises(SpecError):
        load_case_document(tmp_path)


def test_additional_properties_rejected_on_variant(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    variant = minimal_cases_document["cases"][0]["variants"]["natural"]
    variant["extra"] = "bad"
    write_case_files(tmp_path, minimal_cases_document)
    with pytest.raises(SpecError):
        load_case_document(tmp_path)


# ---- duplicate IDs in collections ---------------------------------------- #


def test_duplicate_critical_expectation_ids_rejected(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    minimal_cases_document["cases"][0]["critical_expectation_ids"] = [
        "same-id",
        "same-id",
    ]
    write_case_files(tmp_path, minimal_cases_document)
    with pytest.raises(SpecError, match="duplicate"):
        load_case_document(tmp_path)


def test_duplicate_objective_check_ids_rejected(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    minimal_cases_document["cases"][0]["objective_checks"] = [
        {"check_id": "dup", "description": "a"},
        {"check_id": "dup", "description": "b"},
    ]
    write_case_files(tmp_path, minimal_cases_document)
    with pytest.raises(SpecError, match="duplicate"):
        load_case_document(tmp_path)


def test_duplicate_follow_up_ids_rejected(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    minimal_cases_document["cases"][0]["fixed_follow_ups"] = [
        {"follow_up_id": "dup", "prompt": "a"},
        {"follow_up_id": "dup", "prompt": "b"},
    ]
    write_case_files(tmp_path, minimal_cases_document)
    with pytest.raises(SpecError, match="duplicate"):
        load_case_document(tmp_path)
