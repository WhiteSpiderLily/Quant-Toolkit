from __future__ import annotations

from datetime import datetime

from ai_quant_toolkit.installer.markers import ManagedMarker, is_managed_dir, read_marker, write_marker


def test_write_and_read_marker(tmp_path) -> None:
    marker = ManagedMarker(
        version="0.1.0",
        bundle="signal-researcher",
        platform="codex",
        scope="user",
        installed_at="2026-06-07T17:00:00+00:00",
    )
    write_marker(tmp_path, marker)
    loaded = read_marker(tmp_path)
    assert loaded == marker
    assert is_managed_dir(tmp_path)
    datetime.fromisoformat(loaded.installed_at)


def test_missing_marker_is_not_managed(tmp_path) -> None:
    assert not is_managed_dir(tmp_path)
    assert read_marker(tmp_path) is None
