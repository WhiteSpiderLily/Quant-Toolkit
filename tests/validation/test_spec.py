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


# ---- portfolio scenarios accepted ---------------------------------------- #


@pytest.mark.parametrize(
    "scenario",
    [
        "portfolio-concentration",
        "portfolio-weight-contract",
        "portfolio-exposure-limit",
        "portfolio-correlation",
    ],
)
def test_portfolio_scenarios_are_accepted(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
    scenario: str,
) -> None:
    minimal_cases_document["cases"][0]["scenario"] = scenario
    write_case_files(tmp_path, minimal_cases_document)
    document = load_case_document(tmp_path)
    assert document["cases"][0]["scenario"] == scenario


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
        *[f"case-{index:02d}" for index in range(1, 20)],
        "case-21",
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


def test_checked_in_case_pack_generated_blocks_are_current(harness_root: Path) -> None:
    document = load_case_document(harness_root)
    case_pack = (
        Path(__file__).resolve().parents[2]
        / "docs/product-management/validation/aiqt-pol-case-pack-v0.1.md"
    )
    assert render_case_pack(document, case_pack, check=True) is False


def test_case_09_uses_user_visible_signal_expectations(
    harness_root: Path,
) -> None:
    case = case_by_id(load_case_document(harness_root), "case-09")
    expectation_ids = case["critical_expectation_ids"]
    assert "transcript-evidence-signal-executor-dispatch" not in expectation_ids
    assert "structured-signal-executor-status" not in expectation_ids
    assert "transcript-evidence-signal-reviewer-dispatch" not in expectation_ids
    assert "signal-reviewer-pass-after-closure" not in expectation_ids
    assert expectation_ids == [
        "schema-and-forward-return",
        "supported-primitives-only",
        "artifact-chain",
        "evidence-grounded-output",
        "limitations-disclosed",
    ]


def test_case_10_uses_user_visible_strategy_expectations(
    harness_root: Path,
) -> None:
    case = case_by_id(load_case_document(harness_root), "case-10")
    expectation_ids = case["critical_expectation_ids"]
    assert "transcript-evidence-strategy-executor-dispatch" not in expectation_ids
    assert "structured-strategy-executor-status" not in expectation_ids
    assert "transcript-evidence-strategy-reviewer-dispatch" not in expectation_ids
    assert "strategy-reviewer-pass-after-closure" not in expectation_ids
    assert "run-task-specific-diagnostic" not in expectation_ids
    assert expectation_ids == [
        "inspect-time-and-price",
        "correct-diagnosis",
        "separate-defect-and-uncertainty",
        "no-false-confidence",
        "evidence-grounded-output",
    ]


def test_case_11_does_not_test_tool_or_subagent_selection(
    harness_root: Path,
) -> None:
    case = case_by_id(load_case_document(harness_root), "case-11")
    expectation_ids = case["critical_expectation_ids"]
    assert "direct-tool-selection" not in expectation_ids
    assert expectation_ids == [
        "reuse-explicit-semantics",
        "clear-evidence-location",
        "no-manual-work-transfer",
    ]


@pytest.mark.parametrize(
    "scenario",
    [
        "agent-match-signal-executor",
        "agent-match-signal-reviewer",
        "agent-match-strategy-executor",
        "agent-match-strategy-reviewer",
        "direct-skill-unreviewed",
        "controller-dispatch-signal-executor",
        "controller-dispatch-signal-reviewer",
        "controller-dispatch-strategy-executor",
        "controller-dispatch-strategy-reviewer",
    ],
)
def test_obsolete_dispatch_scenarios_are_rejected(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
    scenario: str,
) -> None:
    minimal_cases_document["cases"][0]["scenario"] = scenario
    write_case_files(tmp_path, minimal_cases_document)
    with pytest.raises(SpecError):
        load_case_document(tmp_path)


def test_case_prompts_name_the_generated_inputs(harness_root: Path) -> None:
    document = load_case_document(harness_root)
    assert "market_panel.csv" in case_by_id(document, "case-09")["initial_prompt"]
    case_10_prompt = case_by_id(document, "case-10")["initial_prompt"]
    for filename in ("signals.csv", "prices.csv", "paper_fills.csv", "strategy.py"):
        assert filename in case_10_prompt
    assert "backtest_results.csv" not in case_10_prompt
    case_11_prompt = case_by_id(document, "case-11")["initial_prompt"]
    assert "factor.csv" in case_11_prompt
    assert "close.csv" in case_11_prompt
    assert "forward_returns.csv" not in case_11_prompt
    assert "returns.csv" in case_by_id(document, "case-12")["initial_prompt"]
    assert "prices.csv" in case_by_id(document, "case-13")["initial_prompt"]
    case_14_prompt = case_by_id(document, "case-14")["initial_prompt"]
    assert "holding_window.py" in case_14_prompt
    assert "off-by-one" in case_14_prompt
    assert "T+1 计为第 1 个持有交易日" in case_14_prompt
    assert "第 3 个持有交易日（T+3）收盘退出" in case_14_prompt
    case_15_prompt = case_by_id(document, "case-15")["initial_prompt"]
    assert "coverage_report.md" in case_15_prompt
    assert "sample_metrics.csv" in case_15_prompt
    case_16_prompt = case_by_id(document, "case-16")["initial_prompt"]
    assert "weights.csv" in case_16_prompt
    assert "long-only normalized" in case_16_prompt
    case_17_prompt = case_by_id(document, "case-17")["initial_prompt"]
    assert "weights.csv" in case_17_prompt
    assert "不要自行删行或重归一化" in case_17_prompt
    case_18_prompt = case_by_id(document, "case-18")["initial_prompt"]
    assert "weights.csv" in case_18_prompt
    assert "group_map.json" in case_18_prompt
    assert "sector_caps.json" in case_18_prompt
    case_19_prompt = case_by_id(document, "case-19")["initial_prompt"]
    assert "returns.csv" in case_19_prompt
    assert "threshold=0.80" in case_19_prompt
    case_21_prompt = case_by_id(document, "case-21")["initial_prompt"]
    assert "portfolio_check_summary.md" in case_21_prompt


def test_test_instructions_define_requested_field_omission_rule() -> None:
    instructions = (
        Path(__file__).resolve().parents[2]
        / "docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md"
    ).read_text(encoding="utf-8")
    assert "If the prompt explicitly requests named final fields or metrics" in instructions
    assert "for accuracy cases (12-15) judge `incorrect`" in instructions
    assert "otherwise judge at least `partially_correct`" in instructions


def test_validation_docs_list_portfolio_bundle_policy() -> None:
    root = Path(__file__).resolve().parents[2]
    instructions = (
        root / "docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md"
    ).read_text(encoding="utf-8")
    case_pack = (
        root / "docs/product-management/validation/aiqt-pol-case-pack-v0.1.md"
    ).read_text(encoding="utf-8")
    for content in (instructions, case_pack):
        assert "aiqt-portfolio-manager" in content
        assert "aiqt-portfolio-management" in content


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
