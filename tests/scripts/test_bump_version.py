from __future__ import annotations

import importlib.util
import json
import shlex
import sys
from dataclasses import FrozenInstanceError
from pathlib import Path
from types import ModuleType

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "bump-version.py"


def load_script(path: Path = SCRIPT) -> ModuleType:
    module_name = f"aiqt_bump_version_{id(path)}"
    spec = importlib.util.spec_from_file_location(module_name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def seed_repo(root: Path, version: str = "0.1.2") -> None:
    write(
        root / "pyproject.toml",
        f'[project]\nname = "ai-quant-toolkit"\nversion = "{version}"\n',
    )
    write(
        root / "src/ai_quant_toolkit/__init__.py",
        f'__version__ = "{version}"\n',
    )
    write(
        root / "tests/test_version.py",
        f'RELEASE_VERSION = "{version}"\n',
    )
    write(
        root / "tests/validation/test_setup_env.py",
        "\n".join(
            [
                "PLUGINS = {",
                f'    "signal": {{"version": "{version}"}},',
                f'    "strategy": {{"version": "{version}"}},',
                f'    "forbidden": {{"version": "{version}"}},',
                "}",
                "",
                "def cache_path(tmp_path):",
                "    return (",
                '        tmp_path / "aiqt-signal-researcher"',
                f' / "{version}"',
                "    )",
                "",
            ]
        ),
    )
    for bundle in ("signal-researcher", "strategy-builder"):
        write(
            root / f"src/ai_quant_toolkit/bundles/{bundle}/bundle.json",
            json.dumps({"bundle": bundle, "version": version}) + "\n",
        )


@pytest.mark.parametrize(
    ("part", "expected"),
    [
        ("patch", "0.1.3"),
        ("minor", "0.2.0"),
        ("major", "1.0.0"),
    ],
)
def test_next_version_increments_requested_part(part: str, expected: str) -> None:
    module = load_script()

    assert module.next_version("0.1.2", part) == expected


@pytest.mark.parametrize(
    "version",
    ["v0.1.2", "0.1", "0.1.2-rc1", "0.1.2+local"],
)
def test_next_version_rejects_non_release_versions(version: str) -> None:
    module = load_script()

    with pytest.raises(module.VersionFormatError):
        module.next_version(version, "patch")


def test_next_version_rejects_unknown_part() -> None:
    module = load_script()

    with pytest.raises(module.VersionFormatError):
        module.next_version("0.1.2", "revision")


def test_read_current_version_requires_all_sources_to_agree(tmp_path: Path) -> None:
    module = load_script()
    seed_repo(tmp_path)
    path = tmp_path / "tests/test_version.py"
    path.write_text('RELEASE_VERSION = "0.1.1"\n', encoding="utf-8")

    with pytest.raises(module.VersionMismatchError, match="Version mismatch"):
        module.read_current_version(tmp_path)


def test_read_current_version_rejects_invalid_shared_version(
    tmp_path: Path,
) -> None:
    module = load_script()
    seed_repo(tmp_path, version="0.1.2-rc1")

    with pytest.raises(module.VersionFormatError):
        module.read_current_version(tmp_path)


def test_validate_bundle_versions_rejects_missing_manifests(tmp_path: Path) -> None:
    module = load_script()
    seed_repo(tmp_path)
    bundles = tmp_path / "src/ai_quant_toolkit/bundles"
    for manifest in bundles.glob("*/bundle.json"):
        manifest.unlink()

    with pytest.raises(module.VersionMismatchError) as exc:
        module.validate_bundle_versions(tmp_path, "0.1.2")

    assert "python scripts/build-bundles.py" in str(exc.value)


def test_validate_bundle_versions_rejects_stale_manifest(tmp_path: Path) -> None:
    module = load_script()
    seed_repo(tmp_path)
    manifest = (
        tmp_path
        / "src/ai_quant_toolkit/bundles/signal-researcher/bundle.json"
    )
    manifest.write_text(
        '{"bundle": "signal-researcher", "version": "0.1.1"}\n',
        encoding="utf-8",
    )

    with pytest.raises(module.VersionMismatchError) as exc:
        module.validate_bundle_versions(tmp_path, "0.1.2")

    assert "signal-researcher/bundle.json" in str(exc.value)
    assert "python scripts/build-bundles.py" in str(exc.value)
