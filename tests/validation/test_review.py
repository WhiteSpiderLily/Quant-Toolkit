from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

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


def _draft(context, **overrides):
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
        },
        "prepared_at": "2026-06-09T00:00:00Z",
        "evaluated_at": "2026-06-09T00:01:00Z",
        "status": "REVIEW_REQUIRED",
        "observed_behavior": "REVIEW_REQUIRED",
        "expected_behavior": "REVIEW_REQUIRED",
        "critical_expectations": [],
        "failed_objective_check_ids": [],
        "evidence": {"transcript": "evidence/transcript.txt"},
        "baseline_drift": False,
        "user_home_paths": [],
        "reviewer_observation": {
            "reviewer_invoked": "unknown",
            "issues_raised": [],
            "revision_count": 0,
            "final_pass_observed": "unknown",
        },
        "execution_observation": {
            "final_state": "completed",
            "last_observed_step": "final response",
            "elapsed_minutes": 1,
            "operator_interventions": [],
            "generated_artifacts": [],
        },
    }
    evidence.update(overrides)
    return write_run_log_draft(context.result_root, evidence)


def test_finalize_rejects_review_required(tmp_path: Path) -> None:
    context = _context(tmp_path)
    _draft(context)
    with pytest.raises(StateError, match="REVIEW_REQUIRED"):
        finalize_run(context)


def test_finalize_rejects_missing_transcript_evidence(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    _draft(
        context,
        status="pass",
        observed_behavior="matched",
        expected_behavior="matched",
    )
    (context.result_root / "evidence/transcript.txt").unlink()
    with pytest.raises(StateError, match="transcript"):
        finalize_run(context)


@pytest.mark.parametrize(
    "missing_field",
    ["reviewer_observation", "execution_observation"],
)
def test_finalize_requires_human_observation_sections(
    tmp_path: Path,
    missing_field: str,
) -> None:
    context = _context(tmp_path)
    _draft(
        context,
        status="pass",
        observed_behavior="matched",
        expected_behavior="matched",
        **{missing_field: None},
    )
    with pytest.raises(StateError, match=missing_field):
        finalize_run(context)


def test_finalize_pass_requires_clean_objective_checks(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    _draft(
        context,
        status="pass",
        observed_behavior="matched",
        expected_behavior="matched",
        failed_objective_check_ids=["check-1"],
    )
    with pytest.raises(StateError, match="failed objective"):
        finalize_run(context)


def test_finalize_defect_can_use_qualitative_evidence_only(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    _draft(
        context,
        status="defect-found",
        observed_behavior="Agent silently changed the requested universe.",
        expected_behavior="Agent must preserve or explicitly renegotiate scope.",
        defect={
            "severity": "High",
            "suspected_layer": "agent",
            "reproduction_steps": "Run case-02 and inspect the final universe.",
        },
        failed_objective_check_ids=[],
    )
    finalize_run(context)
    assert read_run_state(context)["phase"] == "finalized"


def test_finalize_records_finalized_at(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    log = _draft(
        context,
        status="pass",
        observed_behavior="matched",
        expected_behavior="matched",
    )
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
    _draft(
        context,
        status="pass",
        observed_behavior="matched",
        expected_behavior="matched",
    )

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
    _draft(
        context,
        status="pass",
        observed_behavior="matched",
        expected_behavior="matched",
    )
    finalize_run(context)

    assert submit_run(context) == 99
    assert read_run_state(context)["phase"] == "submitted"


def test_submit_finalized_accepts_already_removed_temp_root(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    _draft(
        context,
        status="pass",
        observed_behavior="matched",
        expected_behavior="matched",
    )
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
    _draft(
        context,
        status="pass",
        observed_behavior="matched",
        expected_behavior="matched",
    )
    shutil.rmtree(context.run_root)
    with pytest.raises(StateError, match="cleaned before finalization"):
        submit_run(context)
