from __future__ import annotations

import json
import tomllib
from pathlib import Path

import ai_quant_toolkit


ROOT = Path(__file__).resolve().parents[1]
RELEASE_VERSION = "0.1.2"


def test_release_version_is_consistent_across_package_and_bundles() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["version"] == RELEASE_VERSION
    assert ai_quant_toolkit.__version__ == RELEASE_VERSION

    manifests = sorted((ROOT / "src/ai_quant_toolkit/bundles").glob("*/bundle.json"))
    assert manifests
    for manifest in manifests:
        data = json.loads(manifest.read_text(encoding="utf-8"))
        assert data["version"] == RELEASE_VERSION, manifest
