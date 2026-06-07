from __future__ import annotations

from ai_quant_toolkit.installer.bundles import load_bundle


def test_load_bundle_reads_packaged_manifest() -> None:
    bundle = load_bundle("signal-researcher")
    assert bundle.name == "signal-researcher"
    assert bundle.plugin_name == "aiqt-signal-researcher"
    assert bundle.kind == "agent"
    assert bundle.skills
