from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
FILENAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def local_timestamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def generate_run_id() -> str:
    return f"run_{local_timestamp()}_{uuid.uuid4().hex[:6]}"


def generate_call_id() -> str:
    return f"call_{local_timestamp()}_{uuid.uuid4().hex[:6]}"


def safe_slug(value: str, label: str) -> str:
    if not SLUG_RE.fullmatch(value):
        raise ValueError(f"{label} must be lowercase kebab-case, 1-64 chars, with no path separators")
    return value


def safe_filename(value: str) -> str:
    if not FILENAME_RE.fullmatch(value):
        raise ValueError("filename must use letters, numbers, dot, underscore, or hyphen")
    path = Path(value)
    if path.name != value or value in {".", ".."} or value.startswith("."):
        raise ValueError("filename must be a plain non-hidden file name")
    return value


def resolve_artifact_root(
    *,
    cwd: Path | None = None,
    explicit_root: Path | str | None = None,
    for_run_create: bool = False,
) -> Path:
    if explicit_root is not None:
        return Path(explicit_root).expanduser().resolve() / ".aiqt"

    current = (cwd or Path.cwd()).resolve()
    home = Path.home().resolve()
    for candidate in (current, *current.parents):
        aiqt = candidate / ".aiqt"
        if aiqt.exists() and aiqt.is_dir() and candidate != home:
            return aiqt

    if for_run_create:
        return current / ".aiqt"

    raise ValueError("No project-local .aiqt directory found. Run 'artifact run create' or pass --root.")


def atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def session_hash(session_id: str) -> str:
    return hashlib.sha256(session_id.encode("utf-8")).hexdigest()[:16]


def append_event(events_path: Path, run_id: str, event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    event = {"ts": utc_now(), "type": event_type, "run_id": run_id, "payload": payload}
    events_path.parent.mkdir(parents=True, exist_ok=True)
    with events_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")
        handle.flush()
    return event


def last_jsonl_event(path: Path) -> dict[str, Any] | None:
    if not path.exists() or path.stat().st_size == 0:
        return None
    with path.open("rb") as handle:
        handle.seek(0, os.SEEK_END)
        position = handle.tell()
        buffer = bytearray()
        while position > 0:
            position -= 1
            handle.seek(position)
            byte = handle.read(1)
            if byte == b"\n" and buffer:
                break
            if byte != b"\n":
                buffer.extend(byte)
        if not buffer:
            return None
    line = bytes(reversed(buffer)).decode("utf-8")
    return json.loads(line)
