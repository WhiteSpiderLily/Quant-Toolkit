"""Human review, finalize, cleanup, and submit."""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import yaml

from harness.errors import StateError
from harness.io import atomic_write_json, atomic_write_text, read_marker, utc_now
from harness.run import RunContext, read_run_state, transition_phase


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
    """Build YAML front matter from machine-generated evidence."""
    fields = {
        "case_id": evidence["case_id"],
        "run_id": evidence["run_id"],
        "host": evidence["host"],
        "expected_model": evidence["expected_model"],
        "observed_model": evidence["observed_model"],
        "model_match": evidence["model_match"],
        "python_path": evidence["python_path"],
        "enabled_bundles": evidence["enabled_bundles"],
        "prepared_at": evidence["prepared_at"],
        "evaluated_at": evidence["evaluated_at"],
        "critical_expectations": evidence["critical_expectations"],
        "evidence": evidence["evidence"],
        "failed_objective_check_ids": evidence[
            "failed_objective_check_ids"
        ],
        "baseline_drift": evidence["baseline_drift"],
        "user_home_paths": evidence["user_home_paths"],
    }
    return yaml.safe_dump(fields, sort_keys=False, allow_unicode=True)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def write_run_log_draft(
    run_result_root: Path,
    evidence: dict[str, object],
) -> Path:
    """Create run-log.md with YAML front matter and return its path."""
    front_matter = _build_front_matter(evidence)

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
        "",
        "## Observed Behavior",
        "",
        "REVIEW_REQUIRED",
        "",
        "## Expected Behavior",
        "",
        "REVIEW_REQUIRED",
        "",
    ]

    content = "\n".join(lines)
    path = run_result_root / "run-log.md"
    atomic_write_text(path, content)
    return path


def _validate_run_log(
    content: str,
    front_matter: dict[str, Any],
) -> None:
    """Validate completion sentinel and minimum machine identity."""
    if "REVIEW_REQUIRED" in content:
        raise StateError("run log still contains REVIEW_REQUIRED")
    if not isinstance(front_matter, dict) or not front_matter:
        raise StateError(
            "run-log front matter missing, empty, or not a mapping"
        )
    for field in ("case_id", "run_id", "evidence"):
        if not front_matter.get(field):
            raise StateError(f"run log requires {field}")


def finalize_run(context: RunContext) -> dict[str, object]:
    """Validate run-log front matter, finalize human review."""
    state = read_run_state(context)
    if state["phase"] == "finalized":
        return state
    if state["phase"] != "evaluated":
        raise StateError(
            f"cannot finalize run in phase {state['phase']}"
        )

    log_path = context.result_root / "run-log.md"
    if not log_path.is_file():
        raise StateError("run-log.md not found")
    transcript = context.result_root / "evidence/transcript.txt"
    if not transcript.is_file():
        raise StateError("evidence/transcript.txt not found")
    content = log_path.read_text(encoding="utf-8")
    try:
        front_matter = _parse_front_matter(content)
    except yaml.YAMLError as exc:
        raise StateError(
            "run-log front matter is invalid",
        ) from exc
    _validate_run_log(content, front_matter)

    finalized_at = utc_now()
    front_matter["finalized_at"] = finalized_at
    rendered = yaml.safe_dump(
        front_matter,
        sort_keys=False,
        allow_unicode=True,
    )
    end = content.find("---", 3)
    body = content[end + 3:] if end != -1 else ""
    atomic_write_text(log_path, f"---\n{rendered}---{body}")
    transition_phase(
        context,
        "finalized",
        finalized_at=finalized_at,
    )
    return {"phase": "finalized", "finalized_at": finalized_at}


def _clean_temporary_run(context: RunContext) -> None:
    """Remove the temporary run directory after verifying identity."""
    if not context.run_root.exists():
        return
    try:
        marker = read_marker(context.run_root)
    except Exception as exc:
        raise StateError(
            "cannot clean temporary run: marker unreadable",
            details={"run_root": str(context.run_root), "cause": str(exc)},
        ) from exc
    if marker.get("run_id") != context.run_id:
        raise StateError("temporary run marker mismatch")
    shutil.rmtree(context.run_root)


def submit_run(context: RunContext) -> int:
    """Finalize if needed, clean temp directory, transition to submitted."""
    state = read_run_state(context)
    phase = state["phase"]
    if phase == "submitted":
        return 99
    if phase == "prepared":
        raise StateError("run must be evaluated before submit")
    if not (context.result_root / "evidence/transcript.txt").is_file():
        raise StateError("evidence/transcript.txt not found")
    if phase == "evaluated":
        if not context.run_root.is_dir():
            raise StateError("run was cleaned before finalization")
        finalize_run(context)
    elif phase != "finalized":
        raise StateError(f"invalid submit phase: {phase}")

    _clean_temporary_run(context)
    submitted_at = utc_now()
    transition_phase(
        context,
        "submitted",
        submitted_at=submitted_at,
    )
    return 99
