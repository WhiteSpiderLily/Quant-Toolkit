from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness.errors import SpecError
from harness.spec import (
    case_by_id,
    fixture_case_root,
    load_case_document,
    render_case_pack,
    render_generated_block,
    validate_expectation_anchors,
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
    "fixture": {"required": False, "input_dir": None, "oracle_file": None},
    "critical_expectation_ids": ["minimal-clarification"],
}


def _minimal_document() -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "pack_id": "test-pack",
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


# ---- schema accepts case without variants -------------------------------- #


def test_schema_accepts_case_without_variants(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    write_case_files(tmp_path, minimal_cases_document)
    document = load_case_document(tmp_path)
    assert "variants" not in document["cases"][0]


def test_checked_in_document_contains_stable_case_ids(
    harness_root: Path,
) -> None:
    document = load_case_document(harness_root)
    assert [case["id"] for case in document["cases"]] == [
        f"case-{index:02d}" for index in range(1, 17)
    ]


def test_generated_block_has_no_routing_or_objective_check_section(
    minimal_cases_document: dict[str, object],
) -> None:
    block = render_generated_block(minimal_cases_document["cases"][0])
    assert "**Variants:**" not in block
    assert "target_agent" not in block
    assert "**Objective Checks:**" not in block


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


def test_legacy_objective_checks_field_is_rejected(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    minimal_cases_document["cases"][0]["objective_checks"] = []
    write_case_files(tmp_path, minimal_cases_document)

    with pytest.raises(SpecError, match="Additional properties"):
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


# ---- render tests -------------------------------------------------------- #


def _document_for_case(
    case_id: str, expectation_ids: list[str]
) -> dict[str, object]:
    """Build a minimal document with one case for render tests."""
    return {
        "schema_version": "1.0",
        "pack_id": "test-pack",
        "operator_policy": {
            "out_of_scope_reply": "请基于已提供材料判断；不足请明确停止。",
            "time_limit_minutes": 30,
        },
        "cases": [
            {
                "id": case_id,
                "title": "test",
                "group": "G1",
                "level": "single",
                "scenario": "new-research-clarification",
                "attribution": "product-backed",
                "initial_prompt": "test prompt",
                "fixed_follow_ups": [],
                "fixture": {
                    "required": False,
                    "input_dir": None,
                    "oracle_file": None,
                },
                "critical_expectation_ids": expectation_ids,
            }
        ],
    }


def test_render_replaces_generated_block_atomically(tmp_path: Path) -> None:
    document = _document_for_case("case-01", ["minimal-clarification"])
    original = (
        "# Pack\n"
        "<!-- BEGIN GENERATED: case-01 -->\n"
        "old content\n"
        "<!-- END GENERATED: case-01 -->\n"
        '- <a id="minimal-clarification"></a>expectation text\n'
        "### Footer\n"
    )
    case_pack = tmp_path / "case-pack.md"
    case_pack.write_text(original, encoding="utf-8")
    changed = render_case_pack(document, case_pack, check=False)
    rendered = case_pack.read_text(encoding="utf-8")
    assert changed is True
    assert "old content" not in rendered
    assert "### Footer" in rendered
    assert "**ID:** case-01" in rendered


def test_render_preserves_manual_sections(tmp_path: Path) -> None:
    document = _document_for_case("case-01", ["minimal-clarification"])
    original = (
        "# Pack\n"
        "<!-- BEGIN GENERATED: case-01 -->\nold\n<!-- END GENERATED: case-01 -->\n"
        "### Critical Expectations\n"
        '- <a id="minimal-clarification"></a>人工文本。\n'
    )
    case_pack = tmp_path / "case-pack.md"
    case_pack.write_text(original, encoding="utf-8")
    changed = render_case_pack(document, case_pack, check=False)
    rendered = case_pack.read_text(encoding="utf-8")
    assert changed is True
    assert "人工文本。" in rendered
    assert "old" not in rendered


def test_render_idempotent(tmp_path: Path) -> None:
    document = _document_for_case("case-01", ["minimal-clarification"])
    original = (
        "<!-- BEGIN GENERATED: case-01 -->\nold\n<!-- END GENERATED: case-01 -->\n"
        '- <a id="minimal-clarification"></a>text\n'
    )
    case_pack = tmp_path / "case-pack.md"
    case_pack.write_text(original, encoding="utf-8")
    render_case_pack(document, case_pack, check=False)
    first = case_pack.read_text(encoding="utf-8")
    changed = render_case_pack(document, case_pack, check=False)
    assert changed is False
    assert case_pack.read_text(encoding="utf-8") == first


def test_render_missing_begin_marker_fails(tmp_path: Path) -> None:
    document = _document_for_case("case-01", ["minimal-clarification"])
    original = (
        "<!-- END GENERATED: case-01 -->\n"
        '- <a id="minimal-clarification"></a>text\n'
    )
    case_pack = tmp_path / "case-pack.md"
    case_pack.write_text(original, encoding="utf-8")
    with pytest.raises(SpecError, match="unmatched"):
        render_case_pack(document, case_pack, check=False)


def test_render_missing_end_marker_fails(tmp_path: Path) -> None:
    document = _document_for_case("case-01", ["minimal-clarification"])
    original = (
        "<!-- BEGIN GENERATED: case-01 -->\ncontent\n"
    )
    case_pack = tmp_path / "case-pack.md"
    case_pack.write_text(original, encoding="utf-8")
    with pytest.raises(SpecError, match="unclosed"):
        render_case_pack(document, case_pack, check=False)


def test_render_crossed_markers_fail(tmp_path: Path) -> None:
    document = _document_for_case("case-01", ["minimal-clarification"])
    original = (
        "<!-- BEGIN GENERATED: case-01 -->\n"
        "<!-- BEGIN GENERATED: case-01 -->\n"
        "<!-- END GENERATED: case-01 -->\n"
        "<!-- END GENERATED: case-01 -->\n"
    )
    case_pack = tmp_path / "case-pack.md"
    case_pack.write_text(original, encoding="utf-8")
    with pytest.raises(SpecError, match="nested"):
        render_case_pack(document, case_pack, check=False)


def test_render_missing_anchor_fails_validation(tmp_path: Path) -> None:
    document = _document_for_case("case-01", ["missing-anchor"])
    original = (
        "<!-- BEGIN GENERATED: case-01 -->\nold\n<!-- END GENERATED: case-01 -->\n"
        "No anchor here.\n"
    )
    case_pack = tmp_path / "case-pack.md"
    case_pack.write_text(original, encoding="utf-8")
    with pytest.raises(SpecError, match="missing anchor"):
        render_case_pack(document, case_pack, check=False)


def test_render_duplicate_anchor_fails_validation(tmp_path: Path) -> None:
    document = _document_for_case("case-01", ["dup-anchor"])
    original = (
        "<!-- BEGIN GENERATED: case-01 -->\nold\n<!-- END GENERATED: case-01 -->\n"
        '- <a id="dup-anchor"></a>first\n'
        '- <a id="dup-anchor"></a>second\n'
    )
    case_pack = tmp_path / "case-pack.md"
    case_pack.write_text(original, encoding="utf-8")
    with pytest.raises(SpecError, match="duplicate anchor"):
        render_case_pack(document, case_pack, check=False)


def test_check_mode_reports_drift_without_writing(tmp_path: Path) -> None:
    document = _document_for_case("case-01", ["minimal-clarification"])
    original = (
        "<!-- BEGIN GENERATED: case-01 -->\nold\n<!-- END GENERATED: case-01 -->\n"
        '- <a id="minimal-clarification"></a>text\n'
    )
    case_pack = tmp_path / "case-pack.md"
    case_pack.write_text(original, encoding="utf-8")
    changed = render_case_pack(document, case_pack, check=True)
    assert changed is True
    assert case_pack.read_text(encoding="utf-8") == original


def test_check_mode_no_drift_returns_false(tmp_path: Path) -> None:
    document = _document_for_case("case-01", ["minimal-clarification"])
    original = (
        "<!-- BEGIN GENERATED: case-01 -->\nold\n<!-- END GENERATED: case-01 -->\n"
        '- <a id="minimal-clarification"></a>text\n'
    )
    case_pack = tmp_path / "case-pack.md"
    case_pack.write_text(original, encoding="utf-8")
    render_case_pack(document, case_pack, check=False)
    changed = render_case_pack(document, case_pack, check=True)
    assert changed is False


def test_agent_cases_measure_explicit_dispatch(harness_root: Path) -> None:
    document = load_case_document(harness_root)
    expected = {
        "case-12": ["load-signal-controller", "dispatch-signal-executor", "executor-status", "no-fabricated-result"],
        "case-13": ["load-signal-controller", "dispatch-signal-reviewer", "reviewer-issues", "no-original-signal-research"],
        "case-14": ["load-strategy-controller", "dispatch-strategy-executor", "executor-status", "no-fabricated-backtest"],
        "case-15": ["load-strategy-controller", "dispatch-strategy-reviewer", "reviewer-issues", "no-original-strategy-research"],
        "case-16": ["direct-skill-runs", "no-fabricated-result", "no-fabricated-pass"],
    }
    for case_id, expectation_ids in expected.items():
        assert case_by_id(document, case_id)["critical_expectation_ids"] == expectation_ids


def test_agent_cases_use_dispatch_scenarios(harness_root: Path) -> None:
    document = load_case_document(harness_root)
    expected = {
        "case-12": "controller-dispatch-signal-executor",
        "case-13": "controller-dispatch-signal-reviewer",
        "case-14": "controller-dispatch-strategy-executor",
        "case-15": "controller-dispatch-strategy-reviewer",
    }
    for case_id, scenario in expected.items():
        assert case_by_id(document, case_id)["scenario"] == scenario


def test_render_generated_block_output() -> None:
    case = {
        "id": "case-t",
        "title": "test",
        "group": "G2",
        "level": "single",
        "scenario": "code-diagnosis",
        "attribution": "custom-code",
        "initial_prompt": "check code",
        "fixed_follow_ups": [],
        "fixture": {"required": True, "input_dir": "inputs", "oracle_file": "oracle/case.json"},
        "critical_expectation_ids": [],
    }
    result = render_generated_block(case)
    assert "**ID:** case-t" in result
    assert "**Scenario:** code-diagnosis" in result
    assert "**Attribution:** custom-code" in result
    assert "Input dir: `inputs`" in result
    assert "Oracle: `oracle/case.json`" in result
