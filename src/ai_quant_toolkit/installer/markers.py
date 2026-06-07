from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path


MARKER_FILE = "AIQT_MANAGED"


@dataclass(frozen=True)
class ManagedMarker:
    version: str
    bundle: str
    platform: str
    scope: str
    installed_at: str
    managed: bool = True


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_marker(directory: Path, marker: ManagedMarker) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / MARKER_FILE).write_text(
        json.dumps(asdict(marker), indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def read_marker(directory: Path) -> ManagedMarker | None:
    path = directory / MARKER_FILE
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    if not data.get("managed"):
        return None
    try:
        return ManagedMarker(
            version=data["version"],
            bundle=data["bundle"],
            platform=data["platform"],
            scope=data["scope"],
            installed_at=data["installed_at"],
            managed=True,
        )
    except KeyError:
        return None


def is_managed_dir(directory: Path) -> bool:
    return read_marker(directory) is not None


def ensure_managed_or_absent(path: Path) -> None:
    if not path.exists():
        return
    if path.is_dir() and is_managed_dir(path):
        return
    raise FileExistsError(f"target exists but is not AIQT-managed: {path}")
