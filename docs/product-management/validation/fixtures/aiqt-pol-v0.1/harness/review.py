"""Human review, finalize, cleanup, and campaign close."""
from __future__ import annotations

import shutil
import stat
from pathlib import Path
from typing import Any

import yaml

from harness.errors import StateError
from harness.io import atomic_write_json, atomic_write_text, utc_now


# ---------------------------------------------------------------------------
# YAML front matter helpers
# ---------------------------------------------------------------------------


def _parse_front_matter(text: str) -> dict[str, Any]:
    """Parse YAML front matter from a markdown file (--- delimited)."""
    if not text.startswith("---"):
        return {}
    end = text.find("---", 3)
    if end == -1:
        return {}
    yaml_str = text[3:end].strip()
    return yaml.safe_load(yaml_str) or {}


def _build_front_matter(evidence: dict[str, object]) -> str:
    """Build YAML front matter string from evidence dict."""
    fm: dict[str, Any] = {}

    # Required scalar fields
    for key in (
        "case_id", "run_id", "campaign_id", "host", "model",
        "operator", "started_at", "ended_at",
    ):
        fm[key] = evidence.get(key, "")

    fm["enabled_bundles"] = evidence.get("enabled_bundles", [])
    fm["status"] = evidence.get("status", "pass")
    fm["workspace_state"] = evidence.get("workspace_state", "")
    fm["review_state"] = evidence.get("review_state", "draft")
    fm["transcript_status"] = evidence.get("transcript_status", "present")
    fm["baseline_drift"] = evidence.get("baseline_drift", False)
    fm["observed_behavior"] = evidence.get("observed_behavior", "")
    fm["expected_behavior"] = evidence.get("expected_behavior", "")
    fm["critical_expectations"] = evidence.get("critical_expectations", [])
    fm["evidence"] = evidence.get("evidence", {})
    fm["failed_objective_check_ids"] = evidence.get("failed_objective_check_ids", [])

    # Optional fields
    for key in ("defect", "reviewer_observation", "execution_observation",
                "unresolved_reason", "non_finalization_reason"):
        if key in evidence:
            fm[key] = evidence[key]

    return yaml.dump(fm, default_flow_style=False, sort_keys=False)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def write_run_log_draft(
    run_result_root: Path,
    evidence: dict[str, object],
) -> Path:
    """Create run-log.md with YAML front matter and return its path."""
    front_matter = _build_front_matter(evidence)

    # Determine status line for markdown body
    status = evidence.get("status", "pass")
    case_id = evidence.get("case_id", "")
    run_id = evidence.get("run_id", "")

    lines = [
        "---",
        front_matter.rstrip("\n"),
        "---",
        "",
        f"# Run Log: {run_id}",
        "",
        f"**Case:** {case_id}",
        f"**Status:** {status}",
        "",
        "## Observed Behavior",
        "",
        str(evidence.get("observed_behavior", "")),
        "",
        "## Expected Behavior",
        "",
        str(evidence.get("expected_behavior", "")),
        "",
    ]

    # Append audit log section for reopen events
    lines.append("## Audit Log")
    lines.append("")

    content = "\n".join(lines)
    path = run_result_root / "run-log.md"
    atomic_write_text(path, content)
    return path


def finalize_run(
    campaign_root: Path,
    run_id: str,
) -> dict[str, object]:
    """Validate run-log front matter, check conditions, record finalized_at, chmod read-only."""
    from harness.state import _campaign_lock, _read_state, _write_state, get_run

    run_entry = get_run(campaign_root, run_id)
    workspace_state = run_entry["workspace_state"]

    if workspace_state not in ("archived", "cleaned"):
        raise StateError(
            f"cannot finalize run in workspace state {workspace_state!r}",
            details={"run_id": run_id, "workspace_state": workspace_state},
        )

    # Locate run result root
    run_result_root = campaign_root / "cases" / run_entry["case_id"] / run_id
    log_path = run_result_root / "run-log.md"
    if not log_path.is_file():
        raise StateError(
            "run-log.md not found",
            details={"run_id": run_id, "path": str(log_path)},
        )

    content = log_path.read_text(encoding="utf-8")
    fm = _parse_front_matter(content)

    status = fm.get("status", "pass")
    failed_ids: list[str] = fm.get("failed_objective_check_ids") or []
    transcript_status = fm.get("transcript_status", "present")
    baseline_drift = fm.get("baseline_drift", False)

    # Validation rules by status
    if status == "pass":
        if failed_ids:
            raise StateError(
                "pass rejected: failed objective checks exist",
                details={"run_id": run_id, "failed_objective_check_ids": failed_ids},
            )
        if transcript_status == "missing":
            raise StateError(
                "pass rejected: transcript is missing",
                details={"run_id": run_id, "transcript_status": transcript_status},
            )
        if baseline_drift:
            raise StateError(
                "pass rejected: baseline_drift is true",
                details={"run_id": run_id, "baseline_drift": True},
            )

    elif status == "defect-found":
        defect = fm.get("defect")
        if not defect or not isinstance(defect, dict):
            raise StateError(
                "defect-found requires defect with severity, suspected_layer, reproduction_steps",
                details={"run_id": run_id},
            )
        for required_field in ("severity", "suspected_layer", "reproduction_steps"):
            if not defect.get(required_field):
                raise StateError(
                    f"defect-found requires defect.{required_field}",
                    details={"run_id": run_id, "defect": defect},
                )
        if not failed_ids:
            raise StateError(
                "defect-found must reference failed_objective_check_ids",
                details={"run_id": run_id},
            )

    elif status == "anomaly-needs-rerun":
        if not fm.get("unresolved_reason"):
            raise StateError(
                "anomaly-needs-rerun requires unresolved_reason",
                details={"run_id": run_id},
            )

    # Record finalized_at timestamp
    finalized_at = utc_now()
    fm["finalized_at"] = finalized_at
    fm["review_state"] = "finalized"

    # Rewrite the file with updated front matter
    new_fm_str = yaml.dump(dict(fm), default_flow_style=False, sort_keys=False)
    # Replace the front matter block
    end = content.find("---", 3)
    body = content[end + 3:] if end != -1 else ""
    new_content = f"---\n{new_fm_str}---{body}"
    atomic_write_text(log_path, new_content)

    # Make read-only
    log_path.chmod(0o444)

    # Update registry
    lock = _campaign_lock(campaign_root)
    with lock:
        state = _read_state(campaign_root)
        if run_id in state["runs"]:
            state["runs"][run_id]["review_state"] = "finalized"
            state["runs"][run_id]["finalized_at"] = finalized_at
            _write_state(campaign_root, state)

    return {
        "run_id": run_id,
        "review_state": "finalized",
        "finalized_at": finalized_at,
    }


def reopen_run(
    campaign_root: Path,
    run_id: str,
    reason: str,
) -> dict[str, object]:
    """Make writable, append audit event, revert review_state to draft."""
    from harness.state import _campaign_lock, _read_state, _write_state, get_run

    if not reason or not reason.strip():
        raise StateError(
            "reopen requires a non-empty reason",
            details={"run_id": run_id},
        )

    run_entry = get_run(campaign_root, run_id)
    case_id = run_entry["case_id"]

    run_result_root = campaign_root / "cases" / case_id / run_id
    log_path = run_result_root / "run-log.md"

    if log_path.is_file():
        # Make writable
        log_path.chmod(stat.S_IWUSR | stat.S_IRUSR)

        content = log_path.read_text(encoding="utf-8")
        reopened_at = utc_now()

        # Append audit event
        audit_entry = f"- **Reopened** at {reopened_at}: {reason}\n"
        content = content.rstrip("\n") + "\n" + audit_entry
        atomic_write_text(log_path, content)

    # Update registry
    reopened_at = utc_now()
    lock = _campaign_lock(campaign_root)
    with lock:
        state = _read_state(campaign_root)
        if run_id in state["runs"]:
            state["runs"][run_id]["review_state"] = "draft"
            state["runs"][run_id]["reopened_at"] = reopened_at
            state["runs"][run_id]["reopen_reason"] = reason
            _write_state(campaign_root, state)

    return {
        "run_id": run_id,
        "review_state": "draft",
        "reopened_at": reopened_at,
    }


def clean_run(
    campaign_root: Path,
    run_id: str,
    skip_archive: bool,
    reason: str | None,
) -> dict[str, object]:
    """Delete temp workspace for archived runs. Preserves results."""
    from harness.state import get_run

    run_entry = get_run(campaign_root, run_id)
    workspace_state = run_entry["workspace_state"]

    if workspace_state == "cleaned":
        raise StateError(
            "run is already cleaned",
            details={"run_id": run_id},
        )

    # Delete temp workspace if it exists
    temp_workspace = campaign_root / "temp" / run_id
    if temp_workspace.is_dir():
        shutil.rmtree(temp_workspace)

    # Also check for run_root temp dir
    run_root_str = run_entry.get("run_root")
    if run_root_str:
        run_root = Path(run_root_str)
        if run_root.is_dir() and "temp" in run_root.parts:
            shutil.rmtree(run_root)

    cleaned_at = utc_now()

    # Update registry via state module
    from harness.state import update_workspace_state

    if workspace_state == "prepared":
        update_workspace_state(campaign_root, run_id, "cleaned", reason=reason or "skip-archive")
    elif workspace_state == "archived":
        update_workspace_state(campaign_root, run_id, "cleaned")

    # Add cleaned_at tombstone
    from harness.state import _campaign_lock, _read_state, _write_state

    lock = _campaign_lock(campaign_root)
    with lock:
        state = _read_state(campaign_root)
        if run_id in state["runs"]:
            state["runs"][run_id]["cleaned_at"] = cleaned_at
            _write_state(campaign_root, state)

    return {
        "run_id": run_id,
        "workspace_state": "cleaned",
        "cleaned_at": cleaned_at,
    }


def close_campaign(
    campaign_root: Path,
) -> dict[str, object]:
    """Validate all runs are cleaned or have non_finalization_reason. Write summary."""
    from harness.state import _campaign_lock, _read_state, _write_state

    lock = _campaign_lock(campaign_root)
    with lock:
        state = _read_state(campaign_root)

        if state.get("state") == "closed":
            raise StateError(
                "campaign is already closed",
                details={"campaign_id": state.get("campaign_id")},
            )

        runs = state.get("runs", {})

        # Validate all runs
        for run_id, entry in runs.items():
            ws = entry.get("workspace_state")

            # No prepared runs allowed
            if ws == "prepared":
                raise StateError(
                    "cannot close: run has prepared workspace",
                    details={"run_id": run_id, "workspace_state": ws},
                )

            # Archived runs in draft review need non_finalization_reason
            review_state = entry.get("review_state", "draft")
            if ws == "archived" and review_state == "draft":
                # Check run-log for non_finalization_reason
                case_id = entry.get("case_id", "")
                run_result_root = campaign_root / "cases" / case_id / run_id
                log_path = run_result_root / "run-log.md"
                has_reason = False
                if log_path.is_file():
                    content = log_path.read_text(encoding="utf-8")
                    fm = _parse_front_matter(content)
                    if fm.get("non_finalization_reason"):
                        has_reason = True
                if not has_reason:
                    raise StateError(
                        "cannot close: archived run in draft without non_finalization_reason",
                        details={"run_id": run_id},
                    )

        # Build campaign summary
        run_counts: dict[str, int] = {
            "total": len(runs),
            "cleaned": 0,
            "archived": 0,
            "finalized": 0,
            "draft": 0,
        }
        defect_list: list[dict[str, Any]] = []
        unresolved_anomalies: list[dict[str, Any]] = []

        for run_id, entry in runs.items():
            ws = entry.get("workspace_state", "")
            rs = entry.get("review_state", "draft")

            if ws == "cleaned":
                run_counts["cleaned"] += 1
            elif ws == "archived":
                run_counts["archived"] += 1

            if rs == "finalized":
                run_counts["finalized"] += 1
            else:
                run_counts["draft"] += 1

            # Collect defect info
            case_id = entry.get("case_id", "")
            run_result_root = campaign_root / "cases" / case_id / run_id
            log_path = run_result_root / "run-log.md"
            if log_path.is_file():
                content = log_path.read_text(encoding="utf-8")
                fm = _parse_front_matter(content)
                run_status = fm.get("status", "pass")

                if run_status == "defect-found":
                    defect = fm.get("defect", {})
                    defect_list.append({
                        "run_id": run_id,
                        "case_id": case_id,
                        "severity": defect.get("severity", "N/A"),
                        "suspected_layer": defect.get("suspected_layer", "unknown"),
                    })
                elif run_status == "anomaly-needs-rerun":
                    unresolved_anomalies.append({
                        "run_id": run_id,
                        "case_id": case_id,
                        "unresolved_reason": fm.get("unresolved_reason", ""),
                    })

        closed_at = utc_now()
        summary = {
            "campaign_id": state.get("campaign_id"),
            "closed_at": closed_at,
            "run_counts": run_counts,
            "defect_list": defect_list,
            "unresolved_anomalies": unresolved_anomalies,
        }

        # Write summary
        atomic_write_json(campaign_root / "campaign-summary.json", summary)

        # Set campaign state to closed
        state["state"] = "closed"
        state["closed_at"] = closed_at
        _write_state(campaign_root, state)

    return {
        "campaign_id": state.get("campaign_id"),
        "state": "closed",
        "closed_at": closed_at,
        "summary": summary,
    }
