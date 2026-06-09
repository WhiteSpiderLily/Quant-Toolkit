"""Tests for review: run-log draft, finalize, reopen, clean, close campaign."""
from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest

from harness.errors import StateError
from harness.io import atomic_write_json, utc_now
from harness.review import (
    clean_run,
    close_campaign,
    finalize_run,
    reopen_run,
    write_run_log_draft,
)
from harness.state import (
    get_campaign,
    get_run,
    init_campaign,
    register_run,
    set_run_root,
    update_workspace_state,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_campaign(tmp_path: Path) -> Path:
    """Create a minimal campaign and return its root."""
    results = tmp_path / "results"
    info = init_campaign(results, {"model": "test", "python_path": "/usr/bin/python3"})
    return results / info["campaign_id"]


def _make_archived_run(
    campaign_root: Path,
    *,
    transcript_status: str = "present",
    baseline_drift: bool = False,
    failed_objective_check_ids: list[str] | None = None,
    review_state: str = "draft",
    status: str = "pass",
    has_transcript_file: bool = True,
) -> tuple[str, Path]:
    """Register, set root, archive a run, write run-log draft. Return (run_id, run_result_root)."""
    run_info = register_run(campaign_root, case_id="case-01", variant="default")
    run_id = run_info["run_id"]

    # Build run result directory
    run_result_root = campaign_root / "cases" / "case-01" / run_id
    run_result_root.mkdir(parents=True, exist_ok=True)

    # Store run_root and advance to archived
    set_run_root(campaign_root, run_id, run_result_root)
    update_workspace_state(campaign_root, run_id, "archived")

    # Create evidence dir and transcript
    evidence_dir = run_result_root / "evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    if has_transcript_file:
        (evidence_dir / "transcript.txt").write_text("transcript content", encoding="utf-8")

    # Write run-log draft
    evidence = {
        "case_id": "case-01",
        "run_id": run_id,
        "campaign_id": campaign_root.name,
        "host": "claude-code",
        "model": "test-model",
        "enabled_bundles": [],
        "operator": "tester",
        "started_at": utc_now(),
        "ended_at": utc_now(),
        "status": status,
        "transcript_status": transcript_status,
        "baseline_drift": baseline_drift,
        "observed_behavior": "test observed",
        "expected_behavior": "test expected",
        "critical_expectations": [],
        "evidence": {
            "transcript": {"present": has_transcript_file},
            "artifacts": [],
            "fixture_validation": {"valid": True},
        },
        "failed_objective_check_ids": failed_objective_check_ids or [],
    }
    write_run_log_draft(run_result_root, evidence)

    return run_id, run_result_root


# ---------------------------------------------------------------------------
# Run-log draft
# ---------------------------------------------------------------------------


class TestWriteRunLogDraft:
    def test_creates_run_log_with_yaml_front_matter(self, tmp_path: Path) -> None:
        run_result_root = tmp_path / "run_root"
        run_result_root.mkdir()
        evidence = {
            "case_id": "case-01",
            "run_id": "run_001",
            "campaign_id": "campaign_001",
            "host": "claude-code",
            "model": "test-model",
            "enabled_bundles": ["core"],
            "operator": "tester",
            "started_at": "2026-01-01T00:00:00Z",
            "ended_at": "2026-01-01T01:00:00Z",
            "status": "pass",
            "transcript_status": "present",
            "baseline_drift": False,
            "observed_behavior": "test",
            "expected_behavior": "test",
            "critical_expectations": ["exp1"],
            "evidence": {
                "transcript": {"present": True},
                "artifacts": ["art1"],
                "fixture_validation": {"valid": True},
            },
            "failed_objective_check_ids": [],
        }

        result = write_run_log_draft(run_result_root, evidence)

        assert result == run_result_root / "run-log.md"
        assert result.is_file()

        content = result.read_text(encoding="utf-8")
        assert content.startswith("---\n")

        # Verify required YAML fields present
        for field in (
            "case_id:", "run_id:", "campaign_id:", "host:",
            "model:", "started_at:", "ended_at:", "status:",
        ):
            assert field in content, f"Missing YAML field: {field}"

    def test_draft_is_writable_after_creation(self, tmp_path: Path) -> None:
        run_result_root = tmp_path / "run_root"
        run_result_root.mkdir()
        evidence = {
            "case_id": "c1", "run_id": "r1", "campaign_id": "camp1",
            "host": "claude-code", "model": "m", "enabled_bundles": [],
            "operator": "op", "started_at": "2026-01-01T00:00:00Z",
            "ended_at": "2026-01-01T01:00:00Z", "status": "pass",
            "transcript_status": "present", "baseline_drift": False,
            "observed_behavior": "", "expected_behavior": "",
            "critical_expectations": [], "evidence": {},
            "failed_objective_check_ids": [],
        }
        path = write_run_log_draft(run_result_root, evidence)

        # File should be writable
        mode = path.stat().st_mode
        assert mode & stat.S_IWUSR or os.access(path, os.W_OK)


# ---------------------------------------------------------------------------
# Finalize validation
# ---------------------------------------------------------------------------


class TestFinalizeRun:
    def test_pass_rejected_when_objective_checks_have_failures(
        self, tmp_path: Path
    ) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, _ = _make_archived_run(
            campaign_root,
            failed_objective_check_ids=["check-1"],
        )

        with pytest.raises(StateError, match="failed objective check"):
            finalize_run(campaign_root, run_id)

    def test_pass_rejected_when_transcript_missing(self, tmp_path: Path) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, _ = _make_archived_run(
            campaign_root,
            transcript_status="missing",
            has_transcript_file=False,
        )

        with pytest.raises(StateError, match="transcript"):
            finalize_run(campaign_root, run_id)

    def test_pass_rejected_when_baseline_drift(self, tmp_path: Path) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, _ = _make_archived_run(
            campaign_root,
            baseline_drift=True,
        )

        with pytest.raises(StateError, match="baseline_drift"):
            finalize_run(campaign_root, run_id)

    def test_finalize_records_timestamp(self, tmp_path: Path) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, run_result_root = _make_archived_run(campaign_root)

        result = finalize_run(campaign_root, run_id)

        assert "finalized_at" in result
        assert result["finalized_at"] is not None
        # "Z" or timezone info present
        assert "Z" in result["finalized_at"] or "T" in result["finalized_at"]

    def test_finalize_makes_run_log_readonly(self, tmp_path: Path) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, run_result_root = _make_archived_run(campaign_root)

        finalize_run(campaign_root, run_id)

        log_path = run_result_root / "run-log.md"
        mode = log_path.stat().st_mode
        assert (mode & 0o444) == 0o444  # readable
        assert (mode & 0o222) == 0  # not writable

    def test_defect_found_requires_severity(self, tmp_path: Path) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, run_result_root = _make_archived_run(
            campaign_root,
            status="defect-found",
            failed_objective_check_ids=["check-1"],
        )
        # Write run-log with no defect severity
        log_path = run_result_root / "run-log.md"
        content = log_path.read_text(encoding="utf-8")
        content = content.replace("status: defect-found", "status: defect-found")
        log_path.write_text(content, encoding="utf-8")

        with pytest.raises(StateError, match="severity"):
            finalize_run(campaign_root, run_id)

    def test_defect_found_with_required_fields_succeeds(self, tmp_path: Path) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, run_result_root = _make_archived_run(
            campaign_root,
            status="defect-found",
            failed_objective_check_ids=["check-1"],
        )
        # Re-write run-log with defect fields
        evidence = {
            "case_id": "case-01", "run_id": run_id,
            "campaign_id": campaign_root.name,
            "host": "claude-code", "model": "test",
            "enabled_bundles": [], "operator": "tester",
            "started_at": utc_now(), "ended_at": utc_now(),
            "status": "defect-found",
            "transcript_status": "present", "baseline_drift": False,
            "observed_behavior": "obs", "expected_behavior": "exp",
            "critical_expectations": [],
            "evidence": {},
            "failed_objective_check_ids": ["check-1"],
            "defect": {
                "severity": "High",
                "suspected_layer": "skill",
                "reproduction_steps": "step 1, step 2",
                "repeatability": "reproducible",
                "recommended_action": "fix skill",
            },
        }
        write_run_log_draft(run_result_root, evidence)

        result = finalize_run(campaign_root, run_id)
        assert result["review_state"] == "finalized"

    def test_defect_found_must_reference_failed_check_ids(self, tmp_path: Path) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, run_result_root = _make_archived_run(
            campaign_root,
            status="defect-found",
            failed_objective_check_ids=[],
        )
        evidence = {
            "case_id": "case-01", "run_id": run_id,
            "campaign_id": campaign_root.name,
            "host": "claude-code", "model": "test",
            "enabled_bundles": [], "operator": "tester",
            "started_at": utc_now(), "ended_at": utc_now(),
            "status": "defect-found",
            "transcript_status": "present", "baseline_drift": False,
            "observed_behavior": "obs", "expected_behavior": "exp",
            "critical_expectations": [],
            "evidence": {},
            "failed_objective_check_ids": [],
            "defect": {
                "severity": "High",
                "suspected_layer": "skill",
                "reproduction_steps": "step 1",
            },
        }
        write_run_log_draft(run_result_root, evidence)

        with pytest.raises(StateError, match="failed_objective_check_ids"):
            finalize_run(campaign_root, run_id)

    def test_anomaly_needs_rerun_requires_unresolved_reason(
        self, tmp_path: Path
    ) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, run_result_root = _make_archived_run(
            campaign_root,
            status="anomaly-needs-rerun",
            failed_objective_check_ids=[],
        )
        # No unresolved_reason in evidence
        evidence = {
            "case_id": "case-01", "run_id": run_id,
            "campaign_id": campaign_root.name,
            "host": "claude-code", "model": "test",
            "enabled_bundles": [], "operator": "tester",
            "started_at": utc_now(), "ended_at": utc_now(),
            "status": "anomaly-needs-rerun",
            "transcript_status": "present", "baseline_drift": False,
            "observed_behavior": "obs", "expected_behavior": "exp",
            "critical_expectations": [],
            "evidence": {},
            "failed_objective_check_ids": [],
        }
        write_run_log_draft(run_result_root, evidence)

        with pytest.raises(StateError, match="unresolved_reason"):
            finalize_run(campaign_root, run_id)

    def test_anomaly_needs_rerun_with_reason_succeeds(self, tmp_path: Path) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, run_result_root = _make_archived_run(
            campaign_root,
            status="anomaly-needs-rerun",
            failed_objective_check_ids=[],
        )
        evidence = {
            "case_id": "case-01", "run_id": run_id,
            "campaign_id": campaign_root.name,
            "host": "claude-code", "model": "test",
            "enabled_bundles": [], "operator": "tester",
            "started_at": utc_now(), "ended_at": utc_now(),
            "status": "anomaly-needs-rerun",
            "transcript_status": "present", "baseline_drift": False,
            "observed_behavior": "obs", "expected_behavior": "exp",
            "critical_expectations": [],
            "evidence": {},
            "failed_objective_check_ids": [],
            "unresolved_reason": "network timeout during execution",
        }
        write_run_log_draft(run_result_root, evidence)

        result = finalize_run(campaign_root, run_id)
        assert result["review_state"] == "finalized"


# ---------------------------------------------------------------------------
# Reopen
# ---------------------------------------------------------------------------


class TestReopenRun:
    def test_reopen_requires_reason(self, tmp_path: Path) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, _ = _make_archived_run(campaign_root)
        finalize_run(campaign_root, run_id)

        with pytest.raises((StateError, TypeError)):
            reopen_run(campaign_root, run_id, reason="")

    def test_reopen_makes_run_log_writable(self, tmp_path: Path) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, run_result_root = _make_archived_run(campaign_root)
        finalize_run(campaign_root, run_id)

        log_path = run_result_root / "run-log.md"
        assert (log_path.stat().st_mode & 0o222) == 0  # read-only

        reopen_run(campaign_root, run_id, reason="need to update evidence")

        assert (log_path.stat().st_mode & stat.S_IWUSR) != 0

    def test_reopen_appends_audit_event(self, tmp_path: Path) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, run_result_root = _make_archived_run(campaign_root)
        finalize_run(campaign_root, run_id)

        reopen_run(campaign_root, run_id, reason="need to update evidence")

        log_path = run_result_root / "run-log.md"
        content = log_path.read_text(encoding="utf-8")
        assert "reopen" in content.lower()
        assert "need to update evidence" in content

    def test_reopen_sets_review_state_back_to_draft(self, tmp_path: Path) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, _ = _make_archived_run(campaign_root)
        finalize_run(campaign_root, run_id)

        reopen_run(campaign_root, run_id, reason="correction needed")

        run_entry = get_run(campaign_root, run_id)
        assert run_entry["review_state"] == "draft"


# ---------------------------------------------------------------------------
# Clean archived run
# ---------------------------------------------------------------------------


class TestCleanRun:
    def test_clean_deletes_temp_preserves_result(self, tmp_path: Path) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, run_result_root = _make_archived_run(campaign_root)

        # Create a temp workspace dir
        temp_workspace = campaign_root / "temp" / run_id
        temp_workspace.mkdir(parents=True, exist_ok=True)
        (temp_workspace / "workspace.txt").write_text("temp data", encoding="utf-8")

        result = clean_run(campaign_root, run_id, skip_archive=False, reason=None)

        # Temp workspace deleted
        assert not temp_workspace.exists()
        # Result directory preserved
        assert run_result_root.exists()

    def test_clean_updates_registry_to_cleaned(self, tmp_path: Path) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, _ = _make_archived_run(campaign_root)

        result = clean_run(campaign_root, run_id, skip_archive=False, reason=None)

        assert result["workspace_state"] == "cleaned"
        run_entry = get_run(campaign_root, run_id)
        assert run_entry["workspace_state"] == "cleaned"

    def test_clean_leaves_tombstone_in_registry(self, tmp_path: Path) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, _ = _make_archived_run(campaign_root)

        clean_run(campaign_root, run_id, skip_archive=False, reason=None)

        run_entry = get_run(campaign_root, run_id)
        assert "cleaned_at" in run_entry


# ---------------------------------------------------------------------------
# Close campaign
# ---------------------------------------------------------------------------


class TestCloseCampaign:
    def test_close_rejects_if_run_has_prepared_workspace(self, tmp_path: Path) -> None:
        campaign_root = _make_campaign(tmp_path)
        register_run(campaign_root, case_id="case-01", variant="default")

        with pytest.raises(StateError, match="prepared"):
            close_campaign(campaign_root)

    def test_close_rejects_if_archived_run_is_draft_without_non_finalization_reason(
        self, tmp_path: Path
    ) -> None:
        campaign_root = _make_campaign(tmp_path)
        _make_archived_run(campaign_root)

        # Run is archived but review_state is still draft, no non_finalization_reason
        with pytest.raises(StateError, match="draft.*non_finalization_reason"):
            close_campaign(campaign_root)

    def test_close_permits_draft_archived_run_with_non_finalization_reason(
        self, tmp_path: Path
    ) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, run_result_root = _make_archived_run(campaign_root)

        # Re-write run-log with non_finalization_reason in front matter
        evidence = {
            "case_id": "case-01", "run_id": run_id,
            "campaign_id": campaign_root.name,
            "host": "claude-code", "model": "test",
            "enabled_bundles": [], "operator": "tester",
            "started_at": utc_now(), "ended_at": utc_now(),
            "status": "pass",
            "transcript_status": "present", "baseline_drift": False,
            "observed_behavior": "", "expected_behavior": "",
            "critical_expectations": [],
            "evidence": {},
            "failed_objective_check_ids": [],
            "non_finalization_reason": "deferred to next campaign",
        }
        write_run_log_draft(run_result_root, evidence)

        result = close_campaign(campaign_root)
        assert result["state"] == "closed"

    def test_close_writes_campaign_summary(self, tmp_path: Path) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, _ = _make_archived_run(campaign_root)
        finalize_run(campaign_root, run_id)
        clean_run(campaign_root, run_id, skip_archive=False, reason=None)

        result = close_campaign(campaign_root)

        summary_path = campaign_root / "campaign-summary.json"
        assert summary_path.is_file()
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        assert "run_counts" in summary
        assert "defect_list" in summary

    def test_close_sets_campaign_state_to_closed(self, tmp_path: Path) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, _ = _make_archived_run(campaign_root)
        finalize_run(campaign_root, run_id)
        clean_run(campaign_root, run_id, skip_archive=False, reason=None)

        result = close_campaign(campaign_root)
        assert result["state"] == "closed"

        state = get_campaign(campaign_root)
        assert state["state"] == "closed"

    def test_closed_campaign_cannot_prepare_new_runs(self, tmp_path: Path) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, _ = _make_archived_run(campaign_root)
        finalize_run(campaign_root, run_id)
        clean_run(campaign_root, run_id, skip_archive=False, reason=None)
        close_campaign(campaign_root)

        with pytest.raises(StateError, match="closed"):
            register_run(campaign_root, case_id="case-02", variant="default")

    def test_close_summary_includes_defect_list(self, tmp_path: Path) -> None:
        campaign_root = _make_campaign(tmp_path)
        run_id, run_result_root = _make_archived_run(
            campaign_root,
            status="defect-found",
            failed_objective_check_ids=["check-1"],
        )
        evidence = {
            "case_id": "case-01", "run_id": run_id,
            "campaign_id": campaign_root.name,
            "host": "claude-code", "model": "test",
            "enabled_bundles": [], "operator": "tester",
            "started_at": utc_now(), "ended_at": utc_now(),
            "status": "defect-found",
            "transcript_status": "present", "baseline_drift": False,
            "observed_behavior": "obs", "expected_behavior": "exp",
            "critical_expectations": [],
            "evidence": {},
            "failed_objective_check_ids": ["check-1"],
            "defect": {
                "severity": "High",
                "suspected_layer": "skill",
                "reproduction_steps": "step 1",
            },
        }
        write_run_log_draft(run_result_root, evidence)
        finalize_run(campaign_root, run_id)
        clean_run(campaign_root, run_id, skip_archive=False, reason=None)
        close_campaign(campaign_root)

        summary = json.loads(
            (campaign_root / "campaign-summary.json").read_text(encoding="utf-8")
        )
        assert len(summary["defect_list"]) == 1
        defect = summary["defect_list"][0]
        assert defect["run_id"] == run_id
        assert defect["severity"] == "High"
