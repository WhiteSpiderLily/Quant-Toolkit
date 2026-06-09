from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness.errors import SafetyError
from harness.io import atomic_write_json, resolve_within, sha256_file


def test_resolve_within_accepts_relative_child(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    assert resolve_within(root, "inputs/data.csv") == root / "inputs/data.csv"


@pytest.mark.parametrize("value", ["/tmp/escape", "../escape", "a/../../escape"])
def test_resolve_within_rejects_escape(tmp_path: Path, value: str) -> None:
    root = tmp_path / "root"
    root.mkdir()
    with pytest.raises(SafetyError):
        resolve_within(root, value)


def test_resolve_within_rejects_symlink_escape(tmp_path: Path) -> None:
    root = tmp_path / "root"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    (root / "link").symlink_to(outside, target_is_directory=True)
    with pytest.raises(SafetyError):
        resolve_within(root, "link/file.txt")


def test_atomic_write_json_and_hash(tmp_path: Path) -> None:
    path = tmp_path / "state.json"
    atomic_write_json(path, {"status": "prepared"})
    assert json.loads(path.read_text(encoding="utf-8")) == {"status": "prepared"}
    assert len(sha256_file(path)) == 64
    assert not list(tmp_path.glob("*.tmp"))
