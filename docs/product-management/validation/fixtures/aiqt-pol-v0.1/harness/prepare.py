"""Prepare isolated case runs: copy inputs, generate env, launch shell."""
from __future__ import annotations

import json
import os
import shutil
import stat
from pathlib import Path
from typing import Any

from harness.errors import SafetyError, StateError
from harness.io import (
    atomic_write_text,
    utc_now,
)
from harness.run import RunContext
from harness.spec import case_by_id, load_case_document

# ---------------------------------------------------------------------------
# Case 5 identifiers
# ---------------------------------------------------------------------------

_CASE_05_ID = "case-05"
_CASE_05_CREDENTIALS = {"tushare": {"token": "AIQT_TEST_TOKEN"}}

_SHELL_EXIT_SIGNAL = 99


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
    for item in src.iterdir():
        if item.name == "runtime-shim":
            continue
        if item.is_dir():
            shutil.copytree(item, workspace / item.name, symlinks=False)
        else:
            shutil.copy2(item, workspace / item.name)
    from harness.io import tree_hashes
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


def _write_env_sh(context: RunContext, case: dict[str, Any]) -> Path:
    """Write env.sh with run-local environment contract."""
    env_sh = context.run_root / "env.sh"
    lines = [
        f"export AIQT_POL_RUN_ROOT='{context.run_root}'",
        f"export AIQT_POL_RUN_ID='{context.run_id}'",
        f"export AIQT_POL_RESULTS_ROOT='{context.results_root}'",
        f"export AIQT_CASE_WORKSPACE='{context.workspace}'",
        f"export AIQT_HOME='{context.aiqt_home}'",
        f"export PATH='{context.run_root / 'bin'}':\"$PATH\"",
    ]
    if case["id"] == _CASE_05_ID:
        lines.append(
            f"export PYTHONPATH='{context.run_root / 'runtime-shim'}'"
        )
    atomic_write_text(env_sh, "\n".join(lines) + "\n")
    return env_sh


def _write_launch_instructions(
    context: RunContext,
    case: dict[str, Any],
    document: dict[str, Any],
) -> Path:
    """Write launch-instructions.md with prompt, follow-ups, policy."""
    path = context.run_root / "launch-instructions.md"
    parts: list[str] = []

    parts.append("# Launch Instructions\n")
    parts.append("**Launch command:** `claude`\n")
    parts.append("## Initial Prompt\n")
    parts.append(f"> {case['initial_prompt']}\n")

    follow_ups = case.get("fixed_follow_ups", [])
    if follow_ups:
        parts.append("## Permitted Fixed Follow-ups\n")
        for fu in follow_ups:
            parts.append(f"### {fu['follow_up_id']}\n")
            parts.append(f"> {fu['prompt']}\n")
            when = fu.get("when")
            if when:
                parts.append(f"*When:* {when}\n")

    policy = document.get("operator_policy", {})
    oos = policy.get("out_of_scope_reply")
    if oos:
        parts.append("## Out-of-Scope Reply\n")
        parts.append(f"> {oos}\n")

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
    context: RunContext,
    fixture_root: Path,
) -> dict[str, object]:
    """Prepare one isolated run: copy inputs, write env, write instructions."""
    document = load_case_document(fixture_root)
    case = case_by_id(document, context.case_id)

    _copy_inputs(fixture_root, case, context.workspace)
    _copy_runtime_shim(fixture_root, case, context.run_root)
    _validate_no_symlink_escape(context.run_root, context.workspace)
    _write_aiqt_home(context.aiqt_home, str(context.python_path), case)
    _write_bin_python(context.run_root, str(context.python_path))
    env_sh = _write_env_sh(context, case)
    launch = _write_launch_instructions(context, case, document)

    return {
        "run_id": context.run_id,
        "case_id": context.case_id,
        "run_root": context.run_root,
        "workspace": context.workspace,
        "env_sh": env_sh,
        "launch_instructions": launch,
    }


def write_run_shell(
    context: RunContext,
    *,
    console_script: Path,
) -> Path:
    """Write .zshrc for the isolated run shell."""
    shell_dir = context.run_root / "shell"
    shell_dir.mkdir(parents=True, exist_ok=True)
    zshrc = shell_dir / ".zshrc"
    content = f"""source '{context.run_root / "env.sh"}'

aiqt-pol() {{
    command "{console_script}" "$@"
    _pol_status=$?
    if [ "$_pol_status" -eq {_SHELL_EXIT_SIGNAL} ]; then
        exit 0
    fi
    return "$_pol_status"
}}

cat '{context.run_root / "launch-instructions.md"}'
"""
    atomic_write_text(zshrc, content)
    return zshrc


def launch_run_shell(context: RunContext) -> None:
    """Replace the current process with an isolated zsh shell."""
    zsh = shutil.which("zsh")
    console = shutil.which("aiqt-pol")
    if zsh is None:
        raise StateError("zsh is required for AIQT PoL v0.1")
    if console is None:
        raise StateError(
            "aiqt-pol console script not found; run python -m pip install -e ."
        )

    zsh_path = str(Path(zsh).resolve())
    console_path = Path(console).resolve()
    write_run_shell(context, console_script=console_path)

    environment = os.environ.copy()
    environment["ZDOTDIR"] = str(context.run_root / "shell")
    os.chdir(context.workspace)
    os.execve(zsh_path, [zsh_path, "-d", "-i"], environment)
