from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import yaml

from harness.errors import StateError
from harness.review import finalize_run, submit_run, write_run_log_draft
from harness.run import create_run_context, read_run_state, transition_phase


def _context(tmp_path: Path):
    context = create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    (context.result_root / "evidence").mkdir()
    (context.result_root / "evidence/transcript.txt").write_text("transcript")
    transition_phase(context, "evaluated", evaluated_at="2026-06-09T00:00:00Z")
    return context


def _draft(context):
    evidence = {
        "case_id": context.case_id,
        "run_id": context.run_id,
        "host": "claude-code",
        "expected_model": context.model,
        "observed_model": context.model,
        "model_match": True,
        "python_path": str(context.python_path),
        "enabled_bundles": {
            "aiqt-signal-researcher": {
                "version": "0.1.1",
                "scope": "user",
                "enabled": True,
            },
            "aiqt-strategy-builder": {
                "version": "0.1.1",
                "scope": "user",
                "enabled": True,
            },
            "aiqt-portfolio-manager": {
                "version": "0.1.1",
                "scope": "user",
                "enabled": True,
            },
        },
        "prepared_at": "2026-06-09T00:00:00Z",
        "evaluated_at": "2026-06-09T00:01:00Z",
        "critical_expectations": [],
        "evidence": {"transcript": "evidence/transcript.txt"},
        "baseline_drift": False,
        "user_home_paths": [],
    }
    return write_run_log_draft(context.result_root, evidence)


def _complete(log: Path) -> None:
    content = log.read_text(encoding="utf-8")
    content = content.replace(
        "## Observed Behavior\n\nREVIEW_REQUIRED",
        "## Observed Behavior\n\nFinal answer reported the requested evidence.",
    )
    content = content.replace(
        "## Final Output Accuracy\n\nREVIEW_REQUIRED",
        "## Final Output Accuracy\n\ncorrect: Final answer is accurate.",
    )
    content = content.replace(
        "## Expected Behavior\n\nREVIEW_REQUIRED",
        "## Expected Behavior\n\nCorrect output should report the requested evidence.",
    )
    log.write_text(content, encoding="utf-8")


def test_draft_contains_machine_facts_and_three_body_sentinels(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    log = _draft(context)
    content = log.read_text(encoding="utf-8")

    assert "critical_expectations:" in content
    assert "failed_objective_check_ids:" not in content
    assert "baseline_drift: false" in content
    assert "\nstatus:" not in content
    assert "\nobserved_behavior:" not in content
    assert "\nexpected_behavior:" not in content
    assert "\nreviewer_observation:" not in content
    assert "\nexecution_observation:" not in content
    assert "**Status:**" not in content
    assert "## Final Output Accuracy\n\nREVIEW_REQUIRED" in content
    assert content.count("REVIEW_REQUIRED") == 3


def test_run_log_template_describes_final_output_accuracy() -> None:
    template = (
        Path(__file__).resolve().parents[2]
        / "docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md"
    ).read_text(encoding="utf-8")

    assert (
        "- **`## Observed Behavior`** — what the final user-visible answer said."
        in template
    )
    assert (
        "- **`## Expected Behavior`** — what the correct output should be, based on the case's critical expectations."
        in template
    )
    assert "- `correct:` key final conclusions are correct." in template
    assert "- `partially_correct:` conclusion direction is right" in template
    assert "missing prompt-requested field in a non-accuracy case" in template
    assert "- `incorrect:` key final conclusion is wrong." in template
    assert "- `unsupported:` final conclusion may be right" in template
    assert "process compliance is ignored unless it changes final output correctness" in template


def test_finalize_rejects_review_required(tmp_path: Path) -> None:
    context = _context(tmp_path)
    _draft(context)
    with pytest.raises(StateError, match="REVIEW_REQUIRED"):
        finalize_run(context)


def test_finalize_accepts_completed_body_without_status(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    log = _draft(context)
    _complete(log)

    finalize_run(context)

    assert read_run_state(context)["phase"] == "finalized"


def test_finalize_rejects_invalid_front_matter(tmp_path: Path) -> None:
    context = _context(tmp_path)
    log = _draft(context)
    _complete(log)
    log.write_text("---\ncase_id: [\n---\nbody\n", encoding="utf-8")

    with pytest.raises(StateError, match="front matter"):
        finalize_run(context)


def test_finalize_rejects_missing_front_matter(tmp_path: Path) -> None:
    context = _context(tmp_path)
    log = _draft(context)
    log.write_text("completed body without front matter\n", encoding="utf-8")

    with pytest.raises(StateError, match="mapping"):
        finalize_run(context)


def test_finalize_rejects_non_mapping_front_matter(tmp_path: Path) -> None:
    context = _context(tmp_path)
    log = _draft(context)
    log.write_text("---\n- just\n- a\n- list\n---\nbody\n", encoding="utf-8")

    with pytest.raises(StateError, match="mapping"):
        finalize_run(context)


@pytest.mark.parametrize("missing_field", ["case_id", "run_id", "evidence"])
def test_finalize_requires_minimum_machine_identity(
    tmp_path: Path,
    missing_field: str,
) -> None:
    context = _context(tmp_path)
    log = _draft(context)
    _complete(log)
    content = log.read_text(encoding="utf-8")
    front_matter = content.split("---", 2)[1]
    data = yaml.safe_load(front_matter)
    data.pop(missing_field)
    body = content.split("---", 2)[2]
    log.write_text(
        f"---\n{yaml.safe_dump(data, sort_keys=False)}---{body}",
        encoding="utf-8",
    )

    with pytest.raises(StateError, match=missing_field):
        finalize_run(context)


def test_finalize_accepts_and_preserves_legacy_human_fields(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    log = _draft(context)
    _complete(log)
    content = log.read_text(encoding="utf-8")
    data = yaml.safe_load(content.split("---", 2)[1])
    data.update(
        {
            "status": "defect-found",
            "observed_behavior": "legacy observed",
            "expected_behavior": "legacy expected",
            "reviewer_observation": {"reviewer_invoked": "no"},
        }
    )
    body = content.split("---", 2)[2]
    log.write_text(
        f"---\n{yaml.safe_dump(data, sort_keys=False)}---{body}",
        encoding="utf-8",
    )

    finalize_run(context)

    finalized = log.read_text(encoding="utf-8")
    assert "status: defect-found" in finalized
    assert "observed_behavior: legacy observed" in finalized


def test_finalize_rejects_missing_transcript_evidence(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    log = _draft(context)
    _complete(log)
    (context.result_root / "evidence/transcript.txt").unlink()
    with pytest.raises(StateError, match="transcript"):
        finalize_run(context)


def test_finalize_records_finalized_at(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    log = _draft(context)
    _complete(log)
    finalize_run(context)
    state = read_run_state(context)
    assert state["phase"] == "finalized"
    assert "finalized_at" in state
    assert "submitted_at" not in state
    assert "finalized_at:" in log.read_text()


def test_submit_evaluated_finalizes_cleans_and_returns_99(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    log = _draft(context)
    _complete(log)

    assert submit_run(context) == 99
    state = read_run_state(context)
    assert state["phase"] == "submitted"
    assert "finalized_at" in state
    assert "submitted_at" in state
    assert not context.run_root.exists()


def test_submit_finalized_retries_clean_only(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    log = _draft(context)
    _complete(log)
    finalize_run(context)

    assert submit_run(context) == 99
    assert read_run_state(context)["phase"] == "submitted"


def test_submit_finalized_accepts_already_removed_temp_root(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    log = _draft(context)
    _complete(log)
    finalize_run(context)
    shutil.rmtree(context.run_root)

    assert submit_run(context) == 99
    assert read_run_state(context)["phase"] == "submitted"


def test_submit_submitted_returns_99(tmp_path: Path) -> None:
    context = _context(tmp_path)
    state = read_run_state(context)
    state["phase"] = "submitted"
    (context.result_root / "run-state.json").write_text(json.dumps(state))
    assert submit_run(context) == 99


def test_submit_prepared_is_rejected(tmp_path: Path) -> None:
    context = create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    with pytest.raises(StateError, match="evaluate"):
        submit_run(context)


def test_submit_evaluated_with_missing_run_root_is_illegal(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    _draft(context)
    shutil.rmtree(context.run_root)
    with pytest.raises(StateError, match="cleaned before finalization"):
        submit_run(context)
