from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import ai_quant_toolkit

from ai_quant_toolkit._cli import BUNDLES, aiqt_home
from ai_quant_toolkit.installer.markers import ManagedMarker, read_marker


def dependency_status(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def runtime_status() -> dict[str, object]:
    path = aiqt_home() / "python_path"
    if not path.exists():
        return {"path": str(path), "python": None, "valid": False}
    python = path.read_text(encoding="utf-8").strip()
    return {"path": str(path), "python": python, "valid": Path(python).exists()}


def bundle_status(marker: ManagedMarker | None) -> dict[str, object]:
    if marker is None:
        return {
            "status": "not_installed",
            "scope": None,
            "installed_version": None,
            "current_version": ai_quant_toolkit.__version__,
            "installed_at": None,
            "stale": False,
        }
    return {
        "status": "installed",
        "scope": marker.scope,
        "installed_version": marker.version,
        "current_version": ai_quant_toolkit.__version__,
        "installed_at": marker.installed_at,
        "stale": marker.version != ai_quant_toolkit.__version__,
    }


def codex_marker_for_bundle(home: Path, bundle: str) -> ManagedMarker | None:
    for skills_dir in (
        home / ".agents" / "skills" / f"aiqt-{bundle}",
        Path(".codex") / "skills" / f"aiqt-{bundle}",
    ):
        marker = read_marker(skills_dir)
        if marker is not None:
            return marker
    return None


def claude_marker_for_bundle(home: Path, bundle: str) -> ManagedMarker | None:
    installed_plugins = home / ".claude" / "plugins" / "installed_plugins.json"
    if not installed_plugins.exists():
        return None
    data = json.loads(installed_plugins.read_text(encoding="utf-8"))
    plugin_name = f"aiqt-{bundle}"
    for key, installs in data.get("plugins", {}).items():
        if key != f"{plugin_name}@aiqt" and key != plugin_name:
            continue
        for entry in installs:
            return ManagedMarker(
                version=str(entry.get("version", "")),
                bundle=bundle,
                platform="claude-code",
                scope=str(entry.get("scope", "unknown")),
                installed_at=str(entry.get("installedAt", "")),
            )
    return None


def platform_status() -> dict[str, object]:
    home = Path.home()
    return {
        "claude-code": {
            "detected": (home / ".claude").exists(),
            "bundles": {bundle: bundle_status(claude_marker_for_bundle(home, bundle)) for bundle in BUNDLES},
        },
        "codex": {
            "detected": (home / ".codex").exists() or (home / ".agents").exists() or Path(".codex").exists(),
            "bundles": {bundle: bundle_status(codex_marker_for_bundle(home, bundle)) for bundle in BUNDLES},
        },
    }


def doctor_data() -> dict[str, object]:
    return {
        "python": {
            "executable": sys.executable,
            "aiqt_importable": True,
            "version": ai_quant_toolkit.__version__,
        },
        "runtime_registry": runtime_status(),
        "dependencies": {
            "numpy": dependency_status("numpy"),
            "pandas": dependency_status("pandas"),
            "akshare": dependency_status("akshare"),
            "pyarrow": dependency_status("pyarrow"),
        },
        "platforms": platform_status(),
    }


def print_human(data: dict[str, object]) -> None:
    print(f"AIQT: {data['python']['version']}")
    print(f"Python: {data['python']['executable']}")
    runtime = data["runtime_registry"]
    print(f"Runtime registry: {runtime['python'] or 'missing'}")
    deps = data["dependencies"]
    for name, ok in deps.items():
        print(f"{name}: {'ok' if ok else 'missing'}")


def run(json_output: bool = False) -> int:
    data = doctor_data()
    if json_output:
        print(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True))
    else:
        print_human(data)
    return 0
