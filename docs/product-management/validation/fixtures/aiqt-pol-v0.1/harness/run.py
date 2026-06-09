from __future__ import annotations

import json
import os
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from harness.errors import SafetyError, StateError
from harness.io import atomic_write_json, read_marker, utc_now, write_marker

_PHASES = {"prepared", "evaluated", "finalized", "submitted"}
_TRANSITIONS = {
    ("prepared", "evaluated"),
    ("evaluated", "finalized"),
    ("finalized", "submitted"),
}


def _new_run_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    return f"run_{stamp}_{secrets.token_hex(3)}"


@dataclass(frozen=True)
class RunContext:
    run_id: str
    case_id: str
    model: str
    python_path: Path
    results_root: Path
    result_root: Path
    run_root: Path
    workspace: Path
    aiqt_home: Path


def create_run_context(
    *,
    case_id: str,
    model: str,
    python_path: Path,
    results_root: Path,
    temp_root: Path,
) -> RunContext:
    run_id = _new_run_id()
    results_root = results_root.expanduser().resolve()
    temp_root = temp_root.expanduser().resolve()
    result_root = results_root / run_id
    run_root = temp_root / run_id
    workspace = run_root / "workspace"
    aiqt_home = run_root / "aiqt-home"

    result_root.mkdir(parents=True, exist_ok=False)
    workspace.mkdir(parents=True, exist_ok=False)
    aiqt_home.mkdir(parents=True, exist_ok=False)

    context = RunContext(
        run_id=run_id,
        case_id=case_id,
        model=model,
        python_path=python_path.expanduser().resolve(),
        results_root=results_root,
        result_root=result_root,
        run_root=run_root,
        workspace=workspace,
        aiqt_home=aiqt_home,
    )
    atomic_write_json(
        result_root / "baseline.json",
        {
            "run_id": run_id,
            "case_id": case_id,
            "model": model,
            "python_path": str(context.python_path),
            "prepared_at": utc_now(),
        },
    )
    atomic_write_json(
        result_root / "run-state.json",
        {
            "run_id": run_id,
            "case_id": case_id,
            "model": model,
            "python_path": str(context.python_path),
            "phase": "prepared",
            "prepared_at": utc_now(),
            "temporary_run_root": str(run_root),
        },
    )
    write_marker(
        run_root,
        {
            "run_id": run_id,
            "case_id": case_id,
            "results_root": str(results_root),
            "result_root": str(result_root),
        },
    )
    return context


def read_run_state(context: RunContext) -> dict[str, Any]:
    return json.loads(
        (context.result_root / "run-state.json").read_text(encoding="utf-8")
    )


def write_run_state(context: RunContext, state: dict[str, Any]) -> None:
    atomic_write_json(context.result_root / "run-state.json", state)


def load_context_from_env(
    environment: dict[str, str] | None = None,
) -> RunContext:
    env = environment or os.environ
    required = (
        "AIQT_POL_RUN_ROOT",
        "AIQT_POL_RUN_ID",
        "AIQT_POL_RESULTS_ROOT",
    )
    missing = [name for name in required if not env.get(name)]
    if missing:
        raise SafetyError(
            "command must run inside an AIQT PoL run shell",
            details={"missing": missing},
        )

    run_root = Path(env["AIQT_POL_RUN_ROOT"])
    results_root = Path(env["AIQT_POL_RESULTS_ROOT"])
    if not run_root.is_absolute() or not results_root.is_absolute():
        raise SafetyError("run shell paths must be absolute")

    run_id = env["AIQT_POL_RUN_ID"]
    result_root = results_root / run_id
    state_path = result_root / "run-state.json"
    if not state_path.is_file():
        raise SafetyError("persistent run state is missing")
    state = json.loads(state_path.read_text(encoding="utf-8"))
    if state.get("run_id") != run_id:
        raise SafetyError("run state identity mismatch")
    if Path(state["temporary_run_root"]).resolve() != run_root.resolve():
        raise SafetyError("temporary run path mismatch")

    context = RunContext(
        run_id=run_id,
        case_id=state["case_id"],
        model=state["model"],
        python_path=Path(state["python_path"]),
        results_root=results_root.resolve(),
        result_root=result_root.resolve(),
        run_root=run_root.resolve(),
        workspace=(run_root / "workspace").resolve(),
        aiqt_home=(run_root / "aiqt-home").resolve(),
    )
    try:
        marker = read_marker(run_root)
    except SafetyError as exc:
        marker_missing = str(exc) == "fixture marker is missing"
        if marker_missing and state["phase"] in {"finalized", "submitted"}:
            return context
        if marker_missing:
            raise SafetyError(
                "temporary run marker is missing before finalization"
            ) from exc
        raise
    if marker.get("run_id") != run_id:
        raise SafetyError("run identity mismatch")
    if (
        Path(str(marker.get("result_root"))).resolve()
        != result_root.resolve()
    ):
        raise SafetyError("run result path mismatch")
    return context


def transition_phase(
    context: RunContext,
    new_phase: str,
    **updates: object,
) -> dict[str, Any]:
    if new_phase not in _PHASES:
        raise StateError(f"invalid run phase: {new_phase}")
    state = read_run_state(context)
    old_phase = state["phase"]
    if old_phase == new_phase:
        return state
    if (old_phase, new_phase) not in _TRANSITIONS:
        raise StateError(f"illegal run phase transition: {old_phase} -> {new_phase}")
    state["phase"] = new_phase
    state.update(updates)
    write_run_state(context, state)
    return state
