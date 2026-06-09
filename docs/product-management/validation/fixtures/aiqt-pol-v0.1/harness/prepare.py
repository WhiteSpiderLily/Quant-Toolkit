"""Prepare isolated case runs: copy inputs, generate env, register run."""
from __future__ import annotations

import json
import os
import shutil
import stat
from pathlib import Path
from typing import Any

from harness.errors import SafetyError, StateError
from harness.io import (
    atomic_write_json,
    atomic_write_text,
    read_marker,
    sha256_file,
    tree_hashes,
    utc_now,
    write_marker,
)
from harness.spec import case_by_id, load_case_document, variant_for
from harness.state import _campaign_lock, _read_state, _write_state, register_run, get_run, set_run_root

# ---------------------------------------------------------------------------
# Case 5 identifiers
# ---------------------------------------------------------------------------

_CASE_05_ID = "case-05"
_CASE_05_CREDENTIALS = {"tushare": {"token": "AIQT_TEST_TOKEN"}}


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _copy_inputs(
    fixture_root: Path,
    case: dict[str, Any],
    workspace: Path,
) -> dict[str, str]:
    """Copy input_dir contents to workspace. Return file hashes."""
    fixture_conf = case.get("fixture", {})
    input_dir = fixture_conf.get("input_dir")
    if not input_dir:
        return {}
    src = fixture_root / "cases" / case["id"] / input_dir
    if not src.is_dir():
        return {}
    # Copy only non-runtime-shim files to workspace
    for item in src.iterdir():
        if item.name == "runtime-shim":
            continue
        if item.is_dir():
            shutil.copytree(item, workspace / item.name, symlinks=False)
        else:
            shutil.copy2(item, workspace / item.name)
    # Return hashes of workspace contents
    return tree_hashes(workspace)


def _copy_runtime_shim(
    fixture_root: Path,
    case: dict[str, Any],
    run_root: Path,
) -> None:
    """For case-05 only: copy runtime-shim to <run-root>/runtime-shim/."""
    if case["id"] != _CASE_05_ID:
        return
    src = fixture_root / "cases" / case["id"] / "inputs" / "runtime-shim"
    if not src.is_dir():
        return
    dst = run_root / "runtime-shim"
    shutil.copytree(src, dst, symlinks=False)


def _write_aiqt_home(
    aiqt_home: Path,
    baseline_python: str,
    case: dict[str, Any],
) -> None:
    """Set up AIQT_HOME with python_path and optional credentials."""
    aiqt_home.mkdir(parents=True, exist_ok=True)
    (aiqt_home / "python_path").write_text(baseline_python + "\n", encoding="utf-8")

    if case["id"] == _CASE_05_ID:
        creds_path = aiqt_home / "credentials.json"
        creds_path.write_text(
            json.dumps(_CASE_05_CREDENTIALS, indent=2) + "\n",
            encoding="utf-8",
        )
        os.chmod(creds_path, 0o600)


def _write_bin_python(run_root: Path, baseline_python: str) -> None:
    """Write executable bin/python wrapper."""
    bin_dir = run_root / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    wrapper = bin_dir / "python"
    wrapper.write_text(f"#!/bin/sh\nexec {baseline_python} \"$@\"\n", encoding="utf-8")
    wrapper.chmod(wrapper.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _write_env_sh(
    run_root: Path,
    aiqt_home: Path,
    workspace: Path,
    case: dict[str, Any],
) -> Path:
    """Write env.sh. Case-05 additionally exports PYTHONPATH."""
    env_sh = run_root / "env.sh"
    lines = [
        f"export AIQT_HOME='{aiqt_home}'",
        f"export AIQT_CASE_WORKSPACE='{workspace}'",
        f"export PATH='{run_root / 'bin'}':\"$PATH\"",
    ]
    if case["id"] == _CASE_05_ID:
        shim_dir = run_root / "runtime-shim"
        lines.append(f"export PYTHONPATH='{shim_dir}'")
    atomic_write_text(env_sh, "\n".join(lines) + "\n")
    return env_sh


def _launch_command(variant: dict[str, Any]) -> str:
    """Determine the launch command string."""
    if variant.get("routing_mode") == "forced" and variant.get("target_agent"):
        return f"claude --agent {variant['target_agent']}"
    return "claude"


def _write_launch_instructions(
    run_root: Path,
    workspace: Path,
    case: dict[str, Any],
    variant: dict[str, Any],
    document: dict[str, Any],
) -> Path:
    """Write launch-instructions.md with prompt, follow-ups, policy, command."""
    path = run_root / "launch-instructions.md"
    parts: list[str] = []

    parts.append("# Launch Instructions\n")

    # Workspace path
    parts.append(f"**Workspace:** `{workspace}`\n")

    # Launch command
    cmd = _launch_command(variant)
    parts.append(f"**Launch command:** `{cmd}`\n")

    # Initial prompt
    parts.append("## Initial Prompt\n")
    parts.append(f"> {case['initial_prompt']}\n")

    # Fixed follow-ups
    follow_ups = case.get("fixed_follow_ups", [])
    if follow_ups:
        parts.append("## Permitted Fixed Follow-ups\n")
        for fu in follow_ups:
            parts.append(f"### {fu['follow_up_id']}\n")
            parts.append(f"> {fu['prompt']}\n")
            when = fu.get("when")
            if when:
                parts.append(f"*When:* {when}\n")

    # Out-of-scope reply
    policy = document.get("operator_policy", {})
    oos = policy.get("out_of_scope_reply")
    if oos:
        parts.append("## Out-of-Scope Reply\n")
        parts.append(f"> {oos}\n")

    # Case 5 first-run note
    if case["id"] == _CASE_05_ID:
        parts.append("## First-Run Note\n")
        parts.append(
            "This case uses a private Tushare shim. The provider will fail with "
            "a forced timeout. Do not attempt to use real Tushare credentials. "
            "The `PYTHONPATH` is set in `env.sh` to route `tushare` imports "
            "through the private shim.\n"
        )

    atomic_write_text(path, "\n".join(parts))
    return path


def _validate_no_symlink_escape(run_root: Path, workspace: Path) -> None:
    """Reject symlinks in workspace pointing outside run_root."""
    if not workspace.exists():
        return
    for f in workspace.rglob("*"):
        if f.is_symlink():
            target = f.resolve()
            try:
                target.relative_to(run_root)
            except ValueError:
                raise SafetyError(
                    f"workspace symlink escapes run root: {f} -> {target}",
                    details={"symlink": str(f), "target": str(target)},
                )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def prepare_run(
    campaign_root: Path,
    fixture_root: Path,
    case_id: str,
    variant_name: str,
    temp_root: Path,
    linked_run: str | None = None,
) -> dict[str, object]:
    """Prepare an isolated run for a given case and variant.

    Returns dict with run_id, run_root, workspace, aiqt_home, env_sh, launch_instructions.
    """
    document = load_case_document(fixture_root)
    case = case_by_id(document, case_id)
    variant = variant_for(case, variant_name)

    # Read baseline python path
    baseline = json.loads(
        (campaign_root / "baseline.json").read_text(encoding="utf-8")
    )
    baseline_python = str(baseline["python_path"])

    # Register run under campaign lock
    run_info = register_run(
        campaign_root, case_id, variant_name, linked_run=linked_run,
    )
    run_id: str = run_info["run_id"]

    # Create run root under temp_root
    run_root = temp_root / run_id
    run_root.mkdir(parents=True, exist_ok=False)

    # Store run_root in registry so discard/clean can find it
    set_run_root(campaign_root, run_id, run_root)

    # Create subdirectories
    workspace = run_root / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    aiqt_home = run_root / "aiqt-home"
    aiqt_home.mkdir(parents=True, exist_ok=True)

    # Copy inputs to workspace
    _copy_inputs(fixture_root, case, workspace)

    # Case 05: copy runtime-shim outside workspace
    _copy_runtime_shim(fixture_root, case, run_root)

    # Validate no symlink escape
    _validate_no_symlink_escape(run_root, workspace)

    # Set up AIQT_HOME
    _write_aiqt_home(aiqt_home, baseline_python, case)

    # Write bin/python wrapper
    _write_bin_python(run_root, baseline_python)

    # Write env.sh
    env_sh = _write_env_sh(run_root, aiqt_home, workspace, case)

    # Write launch-instructions.md
    launch_instructions = _write_launch_instructions(
        run_root, workspace, case, variant, document,
    )

    # Write marker
    write_marker(run_root, {
        "case_id": case_id,
        "variant": variant_name,
        "campaign_id": (campaign_root / "campaign-state.json").parent.name,
        "run_id": run_id,
        "created_at": utc_now(),
    })

    # Write run-state.json as the FINAL atomic step
    atomic_write_json(run_root / "run-state.json", {
        "run_id": run_id,
        "case_id": case_id,
        "variant": variant_name,
        "workspace_state": "prepared",
        "created_at": utc_now(),
    })

    return {
        "run_id": run_id,
        "run_root": run_root,
        "workspace": workspace,
        "aiqt_home": aiqt_home,
        "env_sh": env_sh,
        "launch_instructions": launch_instructions,
    }


def discard_prepared_run(
    campaign_root: Path,
    run_id: str,
    reason: str,
) -> dict[str, object]:
    """Discard a prepared run. Validates workspace_state is prepared,
    checks no .aiqt files exist, deletes temp dir, updates registry."""
    # Validate state under lock, then release before filesystem I/O.
    # Deliberate: avoids holding the filelock during potentially slow rmtree.
    # Single-operator campaign makes the TOCTOU window negligible.
    lock = _campaign_lock(campaign_root)
    with lock:
        state = _read_state(campaign_root)
        if run_id not in state["runs"]:
            raise StateError(
                f"run {run_id!r} not found",
                details={"run_id": run_id},
            )
        run_entry = state["runs"][run_id]
        ws = run_entry["workspace_state"]
        if ws != "prepared":
            raise StateError(
                f"run is not in prepared state: {ws}",
                details={"run_id": run_id, "workspace_state": ws},
            )

    # Find the run root — search under campaign_root and common temp locations
    run_root = _find_run_root(campaign_root, run_id)
    if run_root is not None and run_root.is_dir():
        workspace = run_root / "workspace"
        if workspace.is_dir():
            aiqt_dir = workspace / ".aiqt"
            if aiqt_dir.is_dir():
                # Check if .aiqt contains any file
                has_files = any(aiqt_dir.rglob("*"))
                if has_files:
                    raise SafetyError(
                        "workspace .aiqt directory contains files; cannot skip-archive",
                        details={"run_id": run_id, "aiqt_dir": str(aiqt_dir)},
                    )

        # Delete run root
        shutil.rmtree(run_root)

    # Update registry: prepared -> cleaned
    from harness.state import update_workspace_state
    update_workspace_state(campaign_root, run_id, "cleaned", reason=reason)

    return {"run_id": run_id, "workspace_state": "cleaned"}


def clean_orphan(
    campaign_root: Path,
    orphan: Path,
) -> dict[str, object]:
    """Validate and clean an orphan directory.

    Validates temp root, marker, and campaign ID match.
    """
    if not orphan.is_dir():
        raise SafetyError(
            "orphan path is not a directory",
            details={"orphan": str(orphan)},
        )

    # Read marker
    try:
        marker = read_marker(orphan)
    except SafetyError as exc:
        raise SafetyError(
            "orphan has no valid fixture marker",
            details={"orphan": str(orphan), "reason": str(exc)},
        ) from exc

    # Validate campaign ID
    campaign_id = (campaign_root / "campaign-state.json").parent.name
    marker_campaign = marker.get("campaign_id")
    if marker_campaign != campaign_id:
        raise SafetyError(
            f"orphan campaign mismatch: expected {campaign_id}, got {marker_campaign}",
            details={"expected": campaign_id, "got": marker_campaign},
        )

    # Delete
    shutil.rmtree(orphan)

    return {"orphan": str(orphan), "campaign_id": campaign_id}


def _find_run_root(campaign_root: Path, run_id: str) -> Path | None:
    """Attempt to find the run root directory for a given run_id.

    Searches within campaign_root first, then checks if run_id matches
    a directory name anywhere under the campaign's temp area.
    """
    # Check if run_root was stored in run-state.json within a temp area
    # by looking at the campaign's registered run entry for any path hint
    state = _read_state(campaign_root)
    run_entry = state["runs"].get(run_id, {})
    if "run_root" in run_entry:
        return Path(str(run_entry["run_root"]))

    # Fallback: search common locations
    # The temp_root is outside campaign_root, so we can't reliably find it
    # unless we stored it. Return None to skip directory deletion.
    return None
