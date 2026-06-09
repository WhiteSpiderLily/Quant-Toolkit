"""Campaign registry and run state management."""
from __future__ import annotations

import json
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path

from filelock import FileLock

from harness.errors import StateError
from harness.io import atomic_write_json, utc_now

# ---------------------------------------------------------------------------
# State model constants
# ---------------------------------------------------------------------------

WORKSPACE_STATES = {"prepared", "archived", "cleaned"}
REVIEW_STATES = {"draft", "finalized"}
CAMPAIGN_STATES = {"open", "closed"}

# Legal workspace transitions: (from_state, to_state)
_LEGAL_TRANSITIONS = {
    ("prepared", "archived"),
    ("archived", "cleaned"),
    ("prepared", "cleaned"),  # skip-archive allowed only with reason
}

# ---------------------------------------------------------------------------
# ID generation
# ---------------------------------------------------------------------------

_TS_FORMAT = "%Y%m%d_%H%M%S"


def _make_campaign_id() -> str:
    ts = datetime.now(timezone.utc).strftime(_TS_FORMAT)
    suffix = secrets.token_hex(3)
    return f"campaign_{ts}_{suffix}"


def _make_run_id() -> str:
    ts = datetime.now(timezone.utc).strftime(_TS_FORMAT)
    suffix = secrets.token_hex(3)
    return f"run_{ts}_{suffix}"


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _campaign_lock(campaign_root: Path) -> FileLock:
    return FileLock(str(campaign_root / ".campaign.lock"), timeout=10)


def _read_state(campaign_root: Path) -> dict:
    path = campaign_root / "campaign-state.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _write_state(campaign_root: Path, state: dict) -> None:
    atomic_write_json(campaign_root / "campaign-state.json", state)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def init_campaign(
    results_root: Path,
    baseline: dict[str, object],
) -> dict[str, object]:
    """Create campaign directory, write baseline.json and campaign-state.json.

    Returns campaign info dict.
    """
    campaign_id = _make_campaign_id()
    campaign_root = results_root / campaign_id
    campaign_root.mkdir(parents=True, exist_ok=True)

    atomic_write_json(campaign_root / "baseline.json", baseline)

    state = {
        "campaign_id": campaign_id,
        "state": "open",
        "runs": {},
        "created_at": utc_now(),
    }
    atomic_write_json(campaign_root / "campaign-state.json", state)

    return {
        "campaign_id": campaign_id,
        "state": "open",
    }


def register_run(
    campaign_root: Path,
    case_id: str,
    variant: str,
    linked_run: str | None = None,
) -> dict[str, object]:
    """Create a run entry in the campaign registry.

    Returns run info dict with generated run_id.
    """
    lock = _campaign_lock(campaign_root)
    with lock:
        state = _read_state(campaign_root)

        if state.get("state") == "closed":
            raise StateError(
                "campaign is closed, cannot register new runs",
                details={"campaign_id": state.get("campaign_id")},
            )

        if linked_run is not None:
            if linked_run not in state["runs"]:
                raise StateError(
                    f"linked run {linked_run!r} not found in campaign",
                    details={"linked_run": linked_run},
                )
            linked_entry = state["runs"][linked_run]
            if linked_entry["case_id"] != case_id:
                raise StateError(
                    "linked run must share the same case_id",
                    details={
                        "linked_run": linked_run,
                        "expected_case": linked_entry["case_id"],
                        "got_case": case_id,
                    },
                )

        run_id = _make_run_id()
        state["runs"][run_id] = {
            "case_id": case_id,
            "variant": variant,
            "workspace_state": "prepared",
            "review_state": "draft",
            "linked_run": linked_run,
            "created_at": utc_now(),
        }
        _write_state(campaign_root, state)

    return {
        "run_id": run_id,
        "case_id": case_id,
        "variant": variant,
        "workspace_state": "prepared",
        "review_state": "draft",
        "linked_run": linked_run,
    }


def update_workspace_state(
    campaign_root: Path,
    run_id: str,
    new_state: str,
    *,
    reason: str | None = None,
    **kwargs,
) -> dict[str, object]:
    """Validate transition and update registry under file lock."""
    if new_state not in WORKSPACE_STATES:
        raise StateError(
            f"invalid workspace state: {new_state!r}",
            details={"new_state": new_state, "valid": sorted(WORKSPACE_STATES)},
        )

    lock = _campaign_lock(campaign_root)
    with lock:
        state = _read_state(campaign_root)

        if run_id not in state["runs"]:
            raise StateError(
                f"run {run_id!r} not found",
                details={"run_id": run_id},
            )

        run_entry = state["runs"][run_id]
        old_state = run_entry["workspace_state"]

        if old_state == new_state:
            raise StateError(
                f"run is already in state {new_state!r}",
                details={"run_id": run_id, "state": new_state},
            )

        transition = (old_state, new_state)
        if transition not in _LEGAL_TRANSITIONS:
            raise StateError(
                f"illegal transition: {old_state} -> {new_state}",
                details={"from": old_state, "to": new_state},
            )

        # Skip-archive requires a reason
        if old_state == "prepared" and new_state == "cleaned" and not reason:
            raise StateError(
                "skipping archive requires a reason",
                details={"from": old_state, "to": new_state},
            )

        run_entry["workspace_state"] = new_state
        if reason:
            run_entry["skip_reason"] = reason
        _write_state(campaign_root, state)

    return {
        "run_id": run_id,
        "workspace_state": new_state,
    }


def get_campaign(campaign_root: Path) -> dict[str, object]:
    """Read and return full campaign state."""
    return _read_state(campaign_root)


def get_run(campaign_root: Path, run_id: str) -> dict[str, object]:
    """Read and return a single run entry."""
    state = _read_state(campaign_root)
    if run_id not in state["runs"]:
        raise StateError(
            f"run {run_id!r} not found",
            details={"run_id": run_id},
        )
    run = dict(state["runs"][run_id])
    run["run_id"] = run_id
    return run


def set_run_root(campaign_root: Path, run_id: str, run_root: Path) -> None:
    """Store the run root path in the run entry under campaign lock."""
    lock = _campaign_lock(campaign_root)
    with lock:
        state = _read_state(campaign_root)
        if run_id not in state["runs"]:
            raise StateError(
                f"run {run_id!r} not found",
                details={"run_id": run_id},
            )
        state["runs"][run_id]["run_root"] = str(run_root)
        _write_state(campaign_root, state)


def list_runs(campaign_root: Path) -> list[dict[str, object]]:
    """Return all runs in campaign as list of dicts."""
    state = _read_state(campaign_root)
    result = []
    for run_id, entry in state["runs"].items():
        run = dict(entry)
        run["run_id"] = run_id
        result.append(run)
    return result
