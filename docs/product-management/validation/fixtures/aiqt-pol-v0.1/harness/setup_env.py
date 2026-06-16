from __future__ import annotations

from importlib.resources import as_file
from pathlib import Path
from typing import Any

from ai_quant_toolkit.installer.bundles import bundle_root, load_bundle
from ai_quant_toolkit.installer.claude import install as claude_install

from harness.errors import PreflightError
from harness.preflight import (
    read_installed_plugins,
    reject_forbidden_plugins,
)

_REQUIRED = ("signal-researcher", "strategy-builder", "portfolio-manager")


def install_bundle(bundle: str) -> int:
    return claude_install(
        bundle=bundle,
        scope="user",
        aiqt_home=Path.home() / ".aiqt",
        dry_run=False,
    )


def _compare_resource(source: Path, installed: Path) -> None:
    if not installed.is_file():
        raise PreflightError(
            f"installed resource missing: {installed}",
            details={"installed": str(installed)},
        )
    if source.read_bytes() != installed.read_bytes():
        raise PreflightError(
            f"installed resource is stale: {installed}",
            details={
                "source": str(source),
                "installed": str(installed),
            },
        )


def verify_installed_resources(
    plugins: dict[str, dict[str, Any]],
    cache_root: Path,
) -> None:
    for bundle_name in _REQUIRED:
        bundle = load_bundle(bundle_name)
        plugin = plugins.get(bundle.plugin_name)
        if (
            plugin is None
            or not plugin.get("enabled")
            or plugin.get("scope") != "user"
        ):
            raise PreflightError(
                f"required bundle unavailable after setup: {bundle.plugin_name}"
            )
        if plugin["version"] != bundle.version:
            raise PreflightError(
                f"installed bundle version is stale: {bundle.plugin_name}",
                details={
                    "expected": bundle.version,
                    "observed": plugin["version"],
                },
            )
        installed_root = (
            cache_root / bundle.plugin_name / str(plugin["version"])
        )
        with as_file(bundle_root(bundle_name)) as source_root:
            for relative in (
                "bundle.json",
                *bundle.agents,
                *bundle.skills,
            ):
                source = source_root / relative
                _compare_resource(source, installed_root / relative)


def setup_test_environment(
    *,
    cache_root: Path | None = None,
) -> dict[str, object]:
    before = read_installed_plugins()
    reject_forbidden_plugins(before)

    installed: list[str] = []
    for bundle in _REQUIRED:
        returncode = install_bundle(bundle)
        if returncode != 0:
            raise PreflightError(
                f"failed to install required bundle: {bundle}",
                details={
                    "returncode": returncode,
                    "installed_before_failure": installed,
                    "recovery": "rerun aiqt-pol setup",
                },
            )
        installed.append(bundle)

    after = read_installed_plugins()
    reject_forbidden_plugins(after)
    verify_installed_resources(
        after,
        cache_root
        or Path.home() / ".claude/plugins/cache/aiqt",
    )
    return {"installed": installed, "plugins": after}
