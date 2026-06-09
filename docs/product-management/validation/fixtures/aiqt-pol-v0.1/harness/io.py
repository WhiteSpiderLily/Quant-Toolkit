from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

from harness.errors import SafetyError


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        tmp.replace(path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(content, encoding="utf-8")
        tmp.replace(path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def utc_now() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def resolve_within(root: Path, relative: str) -> Path:
    if Path(relative).is_absolute() or ".." in Path(relative).parts:
        raise SafetyError("path must be relative and cannot contain '..'", details={"path": relative})
    resolved_root = root.resolve()
    candidate = root / relative
    existing_parent = candidate
    while not existing_parent.exists() and existing_parent != root:
        existing_parent = existing_parent.parent
    resolved_parent = existing_parent.resolve()
    if resolved_parent != resolved_root and resolved_root not in resolved_parent.parents:
        raise SafetyError("path escapes allowed root", details={"path": relative})
    return candidate


def tree_hashes(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): sha256_file(path)
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def write_marker(root: Path, payload: dict[str, Any]) -> Path:
    marker = root / ".aiqt-pol-fixture"
    atomic_write_json(marker, payload)
    return marker


def read_marker(root: Path) -> dict[str, Any]:
    marker = root / ".aiqt-pol-fixture"
    if not marker.is_file():
        raise SafetyError("fixture marker is missing", details={"root": str(root)})
    return json.loads(marker.read_text(encoding="utf-8"))
