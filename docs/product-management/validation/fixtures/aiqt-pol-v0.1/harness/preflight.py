"""Preflight: collect immutable baseline and detect drift."""
from __future__ import annotations

import hashlib
import json
import platform
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from harness.errors import PreflightError
from harness.io import sha256_file, tree_hashes

# Required agent bundles that must be enabled.
_REQUIRED_BUNDLES = (
    "aiqt-signal-researcher",
    "aiqt-strategy-builder",
    "aiqt-portfolio-manager",
)

# Forbidden bundles that must not be enabled.
_FORBIDDEN_BUNDLES = (
    "aiqt-signal-research",
    "aiqt-strategy-research",
    "aiqt-data-source",
    "aiqt-portfolio-management",
)


def parse_plugin_list(text: str) -> dict[str, dict[str, Any]]:
    """Parse ``claude plugin list`` output into a dict keyed by bundle name.

    Returns ``{name: {"version": str, "marketplace": str, "scope": str, "enabled": bool}}``.

    Returns ``{}`` when output contains no plugin blocks (fresh profile).
    Raises PreflightError with manual_check_required when output cannot be
    reliably parsed.
    """
    plugins: dict[str, dict[str, Any]] = {}
    blocks = re.split(r"(?=❯ )", text)

    for block in blocks:
        block = block.strip()
        if not block:
            continue

        name_match = re.match(r"❯ ([^@\s]+)@(\S+)", block)
        if not name_match:
            continue

        name = name_match.group(1)
        marketplace = name_match.group(2)

        version_match = re.search(r"Version:\s*(\S+)", block)
        scope_match = re.search(r"Scope:\s*(\S+)", block)
        status_match = re.search(r"Status:\s*([✔✘]\s*\S+)", block)

        if (
            version_match is None
            or scope_match is None
            or status_match is None
        ):
            raise PreflightError(
                f"cannot reliably parse plugin output for {name}",
                details={"manual_check_required": True, "raw_block": block},
            )

        plugins[name] = {
            "marketplace": marketplace,
            "version": version_match.group(1),
            "scope": scope_match.group(1),
            "enabled": status_match.group(1).startswith("✔"),
        }

    return plugins


def _validate_plugins(plugins: dict[str, dict[str, Any]]) -> None:
    """Raise PreflightError if required bundles missing/disabled/wrong-scope or forbidden enabled."""
    for bundle in _REQUIRED_BUNDLES:
        info = plugins.get(bundle)
        if info is None:
            raise PreflightError(
                f"required bundle not found: {bundle}",
                details={"required": list(_REQUIRED_BUNDLES), "missing": bundle},
            )
        if not info["enabled"]:
            raise PreflightError(
                f"required bundle is disabled: {bundle}",
                details={"required": list(_REQUIRED_BUNDLES), "disabled": bundle},
            )
        if info.get("scope") != "user":
            raise PreflightError(
                f"required bundle not in user scope: {bundle}",
                details={
                    "required_scope": "user",
                    "observed_scope": info.get("scope"),
                    "bundle": bundle,
                },
            )

    for bundle in _FORBIDDEN_BUNDLES:
        info = plugins.get(bundle)
        if info is not None and info["enabled"]:
            raise PreflightError(
                f"forbidden bundle is enabled: {bundle}",
                details={"forbidden": list(_FORBIDDEN_BUNDLES), "enabled": bundle},
            )


def reject_forbidden_plugins(
    plugins: dict[str, dict[str, Any]],
) -> None:
    """Reject any forbidden bundle presence regardless of enabled state."""
    present = [
        bundle for bundle in _FORBIDDEN_BUNDLES if bundle in plugins
    ]
    if present:
        raise PreflightError(
            f"forbidden bundle installed: {present[0]}",
            details={"forbidden_present": present},
        )


def read_installed_plugins() -> dict[str, dict[str, Any]]:
    """Run ``claude plugin list`` and return parsed plugin dict."""
    try:
        result = subprocess.run(
            ["claude", "plugin", "list"],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except FileNotFoundError as exc:
        raise PreflightError(
            "Claude Code command not found",
            details={"recovery": "install Claude Code and rerun aiqt-pol setup"},
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise PreflightError(
            "Claude plugin listing timed out",
            details={"recovery": "check Claude Code, then rerun aiqt-pol setup"},
        ) from exc
    if result.returncode != 0:
        raise PreflightError(
            "failed to list Claude Code plugins",
            details={
                "returncode": result.returncode,
                "stderr": result.stderr[:500],
            },
        )
    return parse_plugin_list(result.stdout)


def _fixture_manifest_hash(fixture_root: Path) -> str:
    """Hash the manifest.json content as the fixture baseline."""
    manifest = fixture_root / "manifest.json"
    if manifest.is_file():
        return sha256_file(manifest)
    # Fallback: hash the tree of all files under fixture_root.
    hashes = tree_hashes(fixture_root)
    content = json.dumps(hashes, sort_keys=True)
    return hashlib.sha256(content.encode()).hexdigest()


def _run_version_cmd(python: Path) -> tuple[str, str]:
    """Run the aiqt package version query under the given interpreter.

    Returns ``(version, module_path)``.
    """
    cmd = [
        str(python),
        "-c",
        "import ai_quant_toolkit, pathlib;"
        " print(ai_quant_toolkit.__version__);"
        " print(pathlib.Path(ai_quant_toolkit.__file__).resolve())",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if result.returncode != 0:
        raise PreflightError(
            "failed to query aiqt package version",
            details={"returncode": result.returncode, "stderr": result.stderr[:500]},
        )
    lines = result.stdout.strip().splitlines()
    if len(lines) < 2:
        raise PreflightError(
            "unexpected output from aiqt version query",
            details={"stdout": result.stdout[:500]},
        )
    return lines[0], lines[1]


def collect_baseline(
    python: Path,
    model: str,
    home: Path,
    fixture_root: Path,
    plugin_list_text: str | None = None,
    claude_version_text: str | None = None,
) -> dict[str, object]:
    """Collect an immutable run baseline.

    When *plugin_list_text* is provided, it is used instead of running
    ``claude plugin list``.  When *claude_version_text* is provided, it is
    used instead of running ``claude --version``.
    """
    # -- Python version --
    python_version_result = subprocess.run(
        [str(python), "--version"],
        capture_output=True, text=True, timeout=15,
    )
    python_version = python_version_result.stdout.strip().split()[-1] if python_version_result.returncode == 0 else "unknown"

    # -- AIQT package version & path --
    aiqt_version, aiqt_module_path = _run_version_cmd(python)

    # -- Claude version --
    if claude_version_text is not None:
        claude_version = claude_version_text
    else:
        try:
            claude_result = subprocess.run(
                ["claude", "--version"],
                capture_output=True, text=True, timeout=15,
            )
            claude_version = claude_result.stdout.strip() if claude_result.returncode == 0 else "unknown"
        except FileNotFoundError:
            claude_version = "unknown"

    # -- Plugin list --
    if plugin_list_text is not None:
        raw_plugin_text = plugin_list_text
    else:
        try:
            plugin_result = subprocess.run(
                ["claude", "plugin", "list"],
                capture_output=True, text=True, timeout=30,
            )
            raw_plugin_text = plugin_result.stdout if plugin_result.returncode == 0 else ""
        except FileNotFoundError:
            raw_plugin_text = ""

    plugins = parse_plugin_list(raw_plugin_text)
    _validate_plugins(plugins)

    # -- Fixture manifest hash --
    fixture_hash = _fixture_manifest_hash(fixture_root)

    # -- OS info --
    os_info = {
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
    }

    return {
        "python_version": python_version,
        "python_path": str(python),
        "aiqt_version": aiqt_version,
        "aiqt_module_path": aiqt_module_path,
        "claude_version": claude_version,
        "model": model,
        "plugins": plugins,
        "fixture_hash": fixture_hash,
        "os_info": os_info,
    }


def compare_baseline(
    baseline: dict[str, object],
    current: dict[str, object],
) -> list[dict[str, object]]:
    """Compare two baseline dicts, return list of drift items.

    Each drift item is ``{"field": ..., "was": ..., "is": ...}``.
    """
    scalar_fields = (
        "python_version",
        "aiqt_version",
        "aiqt_module_path",
        "claude_version",
        "model",
        "fixture_hash",
    )

    drifts: list[dict[str, object]] = []

    for field in scalar_fields:
        was = baseline.get(field)
        is_ = current.get(field)
        if was != is_:
            drifts.append({"field": field, "was": was, "is": is_})

    # Plugins: compare as JSON for deep-equality.
    plugins_was = json.dumps(baseline.get("plugins"), sort_keys=True)
    plugins_is = json.dumps(current.get("plugins"), sort_keys=True)
    if plugins_was != plugins_is:
        drifts.append({
            "field": "plugins",
            "was": baseline.get("plugins"),
            "is": current.get("plugins"),
        })

    return drifts
