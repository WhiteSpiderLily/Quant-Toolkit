from __future__ import annotations

import json
from dataclasses import dataclass
from importlib.resources import files


@dataclass(frozen=True)
class Bundle:
    name: str
    plugin_name: str
    kind: str
    version: str
    agents: tuple[str, ...]
    skills: tuple[str, ...]
    resource_package: str


def load_bundle(bundle: str) -> Bundle:
    root = files("ai_quant_toolkit.bundles").joinpath(bundle)
    manifest_path = root.joinpath("bundle.json")
    if not manifest_path.is_file():
        raise ValueError(f"unknown AIQT bundle: {bundle}")
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    return Bundle(
        name=data["bundle"],
        plugin_name=data["plugin_name"],
        kind=data["kind"],
        version=data["version"],
        agents=tuple(data["agents"]),
        skills=tuple(data["skills"]),
        resource_package=f"ai_quant_toolkit.bundles.{bundle}",
    )


def bundle_root(bundle: str):
    return files("ai_quant_toolkit.bundles").joinpath(bundle)
