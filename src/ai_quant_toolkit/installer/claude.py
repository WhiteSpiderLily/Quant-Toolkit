from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from ai_quant_toolkit.installer._util import copy_resource_tree
from ai_quant_toolkit.installer.bundles import bundle_root, load_bundle
from ai_quant_toolkit.installer.markers import ManagedMarker, now_utc_iso, write_marker


MARKETPLACE_NAME = "aiqt"


def generate_marketplace(aiqt_home: Path, scope: str) -> Path:
    marketplace = aiqt_home / "marketplace"
    if marketplace.exists():
        shutil.rmtree(marketplace)
    plugins_dir = marketplace / "plugins"
    plugins_dir.mkdir(parents=True, exist_ok=True)
    write_marker(
        marketplace,
        ManagedMarker(
            version=load_bundle("signal-researcher").version,
            bundle="all",
            platform="claude-code",
            scope=scope,
            installed_at=now_utc_iso(),
        ),
    )
    plugins: list[dict[str, str]] = []
    for bundle_name in (
        "signal-researcher",
        "strategy-builder",
        "portfolio-manager",
        "signal-research",
        "strategy-research",
        "portfolio-management",
        "data-source",
    ):
        bundle = load_bundle(bundle_name)
        plugin_dir = plugins_dir / bundle.plugin_name
        copy_resource_tree(bundle_root(bundle_name), plugin_dir)
        plugin_manifest_dir = plugin_dir / ".claude-plugin"
        plugin_manifest_dir.mkdir(parents=True, exist_ok=True)
        (plugin_manifest_dir / "plugin.json").write_text(
            json.dumps(
                {
                    "name": bundle.plugin_name,
                    "version": bundle.version,
                    "description": f"AIQT {bundle.name} bundle",
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        plugins.append({"name": bundle.plugin_name, "source": f"./plugins/{bundle.plugin_name}"})
    (marketplace / ".claude-plugin").mkdir(parents=True, exist_ok=True)
    (marketplace / ".claude-plugin" / "marketplace.json").write_text(
        json.dumps(
            {
                "name": MARKETPLACE_NAME,
                "owner": {"name": "AI Quant Toolkit"},
                "plugins": plugins,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    return marketplace


def command_strings(marketplace: Path, bundle: str, scope: str) -> list[list[str]]:
    plugin_name = load_bundle(bundle).plugin_name
    return [
        ["claude", "plugin", "marketplace", "add", str(marketplace)],
        ["claude", "plugin", "marketplace", "update", MARKETPLACE_NAME],
        ["claude", "plugin", "install", f"{plugin_name}@{MARKETPLACE_NAME}", "-s", scope],
        ["claude", "plugin", "update", f"{plugin_name}@{MARKETPLACE_NAME}", "-s", scope],
    ]


def install(bundle: str, scope: str, aiqt_home: Path, dry_run: bool = False) -> int:
    marketplace = generate_marketplace(aiqt_home, scope)
    commands = command_strings(marketplace, bundle, scope)
    if dry_run:
        for command in commands:
            print(" ".join(command))
        return 0
    if shutil.which("claude") is None:
        print("ERROR: claude command not found.", file=sys.stderr)
        print(f"Marketplace generated at: {marketplace}", file=sys.stderr)
        for command in commands:
            print(" ".join(command), file=sys.stderr)
        return 1
    for command in commands:
        result = subprocess.run(command, text=True, capture_output=True, check=False)
        if result.returncode != 0:
            print(f"ERROR: failed command: {' '.join(command)}", file=sys.stderr)
            if result.stderr:
                print(result.stderr, file=sys.stderr)
            print(f"Marketplace generated at: {marketplace}", file=sys.stderr)
            for retry in commands:
                print(" ".join(retry), file=sys.stderr)
            return result.returncode
    return 0


def uninstall(bundle: str, scope: str) -> int:
    plugin_name = load_bundle(bundle).plugin_name
    command = ["claude", "plugin", "uninstall", plugin_name, "-s", scope]
    if shutil.which("claude") is None:
        print("ERROR: claude command not found.", file=sys.stderr)
        print(" ".join(command), file=sys.stderr)
        return 1
    result = subprocess.run(command, text=True, capture_output=True, check=False)
    if result.returncode != 0:
        print(f"ERROR: failed command: {' '.join(command)}", file=sys.stderr)
        if result.stderr:
            print(result.stderr, file=sys.stderr)
    return result.returncode
