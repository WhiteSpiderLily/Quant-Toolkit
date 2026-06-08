# AIQT Artifact Storage Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the project-local AIQT artifact storage CLI for run workspaces, session cursors, agent summaries, skill call manifests, generated files, logs, and events.

**Architecture:** Add a focused artifact storage layer under `src/ai_quant_toolkit/artifacts/` and expose it through `python -m ai_quant_toolkit artifact` subcommands. Keep global runtime `AIQT_HOME` separate from project-local `.aiqt/`, keep Markdown summaries as SSOT, and use events plus manifests for machine-readable state.

**Tech Stack:** Python 3.11, argparse, pathlib, json, hashlib, pytest, existing `python -m ai_quant_toolkit` CLI pattern.

---

## File Structure

Create or modify these files:

- Create `src/ai_quant_toolkit/artifacts/_paths.py`
  - Project-local `.aiqt` root resolution.
  - Slug and filename validation.
  - Run/call ID generation.
  - Atomic JSON writes, SHA-256 hashing, event append, last-event tail.
- Create `src/ai_quant_toolkit/artifacts/_store.py`
  - `ArtifactStore` operations for runs, sessions, agent summaries, calls, artifacts, code, logs, and manifests.
  - All returned values are plain `dict` objects so CLI JSON output stays simple.
- Create `src/ai_quant_toolkit/artifacts/_cli.py`
  - Argparse subcommands under `artifact`.
  - Thin handlers that call `ArtifactStore` and print text or JSON.
- Modify `src/ai_quant_toolkit/_cli.py`
  - Register `artifact` parser alongside existing `data`, `install`, `doctor`, `env`, and `primitives`.
- Keep `src/ai_quant_toolkit/artifacts/writer.py`
  - Existing `write_text_artifact()` stays compatible.
- Create `tests/artifacts/test_paths.py`
  - Tests root discovery, validation, atomic helpers, and tail behavior.
- Create `tests/artifacts/test_store.py`
  - Tests storage behavior without subprocess CLI.
- Create `tests/artifacts/test_artifact_cli.py`
  - Tests CLI command surfaces through `cli.main()` or subprocess when env behavior matters.
- Modify `tests/test_cli.py`
  - Add a smoke test that `artifact` command is registered.
- Modify `plugins/vertical-plugins/*/skills/*/SKILL.md`
  - Add artifact protocol guidance only to vertical skill source files that produce or cite artifacts.
- Run `python3 scripts/build-bundles.py`
  - Regenerate generated `src/ai_quant_toolkit/bundles/` and `plugins/agent-plugins/` resources from vertical SSOT.

No implementation step should edit `plugins/agent-plugins/*/skills/*` directly.

---

### Task 1: Path And File Helpers

**Files:**
- Create: `src/ai_quant_toolkit/artifacts/_paths.py`
- Test: `tests/artifacts/test_paths.py`

- [ ] **Step 1: Write failing tests for project root discovery and validation**

Add `tests/artifacts/test_paths.py`:

```python
from __future__ import annotations

import json
from pathlib import Path

import pytest

from ai_quant_toolkit.artifacts._paths import (
    append_event,
    atomic_write_json,
    file_sha256,
    generate_call_id,
    generate_run_id,
    last_jsonl_event,
    resolve_artifact_root,
    safe_filename,
    safe_slug,
)


def test_resolve_artifact_root_uses_explicit_root(tmp_path: Path) -> None:
    root = resolve_artifact_root(cwd=tmp_path / "nested", explicit_root=tmp_path)
    assert root == tmp_path / ".aiqt"


def test_resolve_artifact_root_walks_up_existing_aiqt(tmp_path: Path) -> None:
    project = tmp_path / "project"
    nested = project / "a" / "b"
    (project / ".aiqt").mkdir(parents=True)
    nested.mkdir(parents=True)

    root = resolve_artifact_root(cwd=nested, explicit_root=None)

    assert root == project / ".aiqt"


def test_resolve_artifact_root_create_mode_uses_cwd(tmp_path: Path) -> None:
    root = resolve_artifact_root(cwd=tmp_path, explicit_root=None, for_run_create=True)
    assert root == tmp_path / ".aiqt"


def test_resolve_artifact_root_requires_existing_root_for_write(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="No project-local .aiqt directory found"):
        resolve_artifact_root(cwd=tmp_path, explicit_root=None, for_run_create=False)


@pytest.mark.parametrize("value", ["signal-researcher", "strategy-builder", "risk-1"])
def test_safe_slug_accepts_kebab_case(value: str) -> None:
    assert safe_slug(value, "agent") == value


@pytest.mark.parametrize("value", ["Signal", "../x", "bad/path", "bad name", ".", "a" * 65])
def test_safe_slug_rejects_unsafe_values(value: str) -> None:
    with pytest.raises(ValueError):
        safe_slug(value, "agent")


@pytest.mark.parametrize("value", ["metrics.csv", "factor_probe.py", "chart-1.png"])
def test_safe_filename_accepts_plain_file_names(value: str) -> None:
    assert safe_filename(value) == value


@pytest.mark.parametrize("value", ["../x.csv", "nested/x.csv", "bad name.csv", ".hidden", ""])
def test_safe_filename_rejects_paths_and_spaces(value: str) -> None:
    with pytest.raises(ValueError):
        safe_filename(value)


def test_generate_ids_use_expected_prefixes() -> None:
    assert generate_run_id().startswith("run_")
    assert generate_call_id().startswith("call_")


def test_atomic_write_json_and_file_hash(tmp_path: Path) -> None:
    path = tmp_path / "state.json"
    atomic_write_json(path, {"status": "in_progress"})
    assert json.loads(path.read_text(encoding="utf-8")) == {"status": "in_progress"}
    assert len(file_sha256(path)) == 64


def test_append_event_and_tail_last_event(tmp_path: Path) -> None:
    events = tmp_path / "events.jsonl"
    append_event(events, "run_1", "run_created", {"status": "in_progress", "title": None})
    append_event(events, "run_1", "run_closed", {"status": "completed", "reason": "done"})

    last = last_jsonl_event(events)

    assert last is not None
    assert last["type"] == "run_closed"
    assert last["payload"]["reason"] == "done"
```

- [ ] **Step 2: Run path tests to verify they fail**

Run:

```bash
rtk pytest tests/artifacts/test_paths.py -q
```

Expected: FAIL with `ModuleNotFoundError: No module named 'ai_quant_toolkit.artifacts._paths'`.

- [ ] **Step 3: Implement path helpers**

Create `src/ai_quant_toolkit/artifacts/_paths.py`:

```python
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
    for candidate in (current, *current.parents):
        aiqt = candidate / ".aiqt"
        if aiqt.exists() and aiqt.is_dir():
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
```

- [ ] **Step 4: Run path tests to verify they pass**

Run:

```bash
rtk pytest tests/artifacts/test_paths.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit path helpers**

Run:

```bash
git add src/ai_quant_toolkit/artifacts/_paths.py tests/artifacts/test_paths.py
git commit -m "feat(artifacts): add storage path helpers"
```

---

### Task 2: Run And Session Store

**Files:**
- Create: `src/ai_quant_toolkit/artifacts/_store.py`
- Test: `tests/artifacts/test_store.py`

- [ ] **Step 1: Write failing tests for run lifecycle and session cursors**

Add this initial content to `tests/artifacts/test_store.py`:

```python
from __future__ import annotations

import json
from pathlib import Path

import pytest

from ai_quant_toolkit.artifacts._store import ArtifactStore


def test_create_run_writes_state_and_binds_codex_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CODEX_THREAD_ID", "thread-1")
    store = ArtifactStore(root=tmp_path / ".aiqt")

    result = store.create_run(title="510300 momentum")

    run_dir = tmp_path / ".aiqt" / "runs" / result["run_id"]
    assert result["bound_session"] is True
    assert run_dir.exists()
    state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
    assert state["status"] == "in_progress"
    assert state["title"] == "510300 momentum"
    session_files = list((tmp_path / ".aiqt" / "sessions" / "codex").glob("*.json"))
    assert len(session_files) == 1
    cursor = json.loads(session_files[0].read_text(encoding="utf-8"))
    assert cursor["session_id"] == "thread-1"
    assert cursor["write_run_id"] == result["run_id"]


def test_create_run_without_session_does_not_bind(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CODEX_THREAD_ID", raising=False)
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    store = ArtifactStore(root=tmp_path / ".aiqt")

    result = store.create_run(title=None)

    assert result["bound_session"] is False
    assert not (tmp_path / ".aiqt" / "sessions").exists()


def test_use_run_requires_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CODEX_THREAD_ID", raising=False)
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    store = ArtifactStore(root=tmp_path / ".aiqt")
    run = store.create_run(title=None)

    with pytest.raises(ValueError, match="No session key"):
        store.use_run(run["run_id"])


def test_use_run_updates_session_cursor_even_for_closed_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "session-a")
    store = ArtifactStore(root=tmp_path / ".aiqt")
    run = store.create_run(title=None)
    store.close_run(run["run_id"], status="completed", reason="done")

    result = store.use_run(run["run_id"])

    assert result["write_run_id"] == run["run_id"]


def test_close_and_reopen_run_change_state_and_events(tmp_path: Path) -> None:
    store = ArtifactStore(root=tmp_path / ".aiqt")
    run = store.create_run(title="risk check")

    store.close_run(run["run_id"], status="stopped", reason="insufficient data")
    closed = json.loads((tmp_path / ".aiqt" / "runs" / run["run_id"] / "state.json").read_text(encoding="utf-8"))
    assert closed["status"] == "stopped"
    assert closed["closed_at"] is not None

    store.reopen_run(run["run_id"], reason="user provided new data")
    reopened = json.loads((tmp_path / ".aiqt" / "runs" / run["run_id"] / "state.json").read_text(encoding="utf-8"))
    assert reopened["status"] == "in_progress"
    assert reopened["closed_at"] is None
    events = (tmp_path / ".aiqt" / "runs" / run["run_id"] / "events.jsonl").read_text(encoding="utf-8")
    assert "run_reopened" in events
    assert "user provided new data" in events


def test_double_close_rejects_closed_run(tmp_path: Path) -> None:
    store = ArtifactStore(root=tmp_path / ".aiqt")
    run = store.create_run(title="close once")
    store.close_run(run["run_id"], status="completed", reason="done")

    with pytest.raises(ValueError, match="run is not in_progress"):
        store.close_run(run["run_id"], status="stopped", reason="second close")


def test_reopen_in_progress_rejects_active_run(tmp_path: Path) -> None:
    store = ArtifactStore(root=tmp_path / ".aiqt")
    run = store.create_run(title="active")

    with pytest.raises(ValueError, match="run is not closed"):
        store.reopen_run(run["run_id"], reason="already active")


def test_resolve_run_id_uses_explicit_then_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CODEX_THREAD_ID", "thread-2")
    store = ArtifactStore(root=tmp_path / ".aiqt")
    first = store.create_run(title="first")
    second = store.create_run(title="second")

    assert store.resolve_run_id(first["run_id"]) == first["run_id"]
    assert store.resolve_run_id(None) == second["run_id"]


def test_resolve_run_id_without_session_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CODEX_THREAD_ID", raising=False)
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    store = ArtifactStore(root=tmp_path / ".aiqt")

    with pytest.raises(ValueError, match="--run-id"):
        store.resolve_run_id(None)
```

- [ ] **Step 2: Run store tests to verify they fail**

Run:

```bash
rtk pytest tests/artifacts/test_store.py -q
```

Expected: FAIL with `ModuleNotFoundError: No module named 'ai_quant_toolkit.artifacts._store'`.

- [ ] **Step 3: Implement run/session store methods**

Create `src/ai_quant_toolkit/artifacts/_store.py` with this content:

```python
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from ai_quant_toolkit.artifacts._paths import (
    append_event,
    atomic_write_json,
    file_sha256,
    generate_call_id,
    generate_run_id,
    last_jsonl_event,
    safe_filename,
    safe_slug,
    session_hash,
    utc_now,
)


RUN_STATUSES = {"in_progress", "completed", "stopped"}
CALL_STATUSES = {"in_progress", "completed", "failed"}


class ArtifactStore:
    def __init__(self, root: Path | str) -> None:
        self.root = Path(root)

    def _runs_dir(self) -> Path:
        return self.root / "runs"

    def _run_dir(self, run_id: str) -> Path:
        return self._runs_dir() / run_id

    def _state_path(self, run_id: str) -> Path:
        return self._run_dir(run_id) / "state.json"

    def _events_path(self, run_id: str) -> Path:
        return self._run_dir(run_id) / "events.jsonl"

    def _read_state(self, run_id: str) -> dict[str, Any]:
        path = self._state_path(run_id)
        if not path.exists():
            raise ValueError(f"run not found: {run_id}")
        return json.loads(path.read_text(encoding="utf-8"))

    def _write_state(self, run_id: str, state: dict[str, Any]) -> None:
        atomic_write_json(self._state_path(run_id), state)

    def _session_key(self, client: str | None = None, session_id: str | None = None) -> tuple[str, str] | None:
        if client and session_id:
            return safe_slug(client, "client"), session_id
        codex = os.environ.get("CODEX_THREAD_ID")
        if codex:
            return "codex", codex
        claude = os.environ.get("CLAUDE_CODE_SESSION_ID")
        if claude:
            return "claude", claude
        return None

    def _session_path(self, client: str, session_id: str) -> Path:
        return self.root / "sessions" / client / f"{session_hash(session_id)}.json"

    def _bind_session(self, run_id: str, *, client: str, session_id: str) -> dict[str, Any]:
        payload = {
            "schema_version": "0.1",
            "client": client,
            "session_id": session_id,
            "write_run_id": run_id,
            "updated_at": utc_now(),
        }
        atomic_write_json(self._session_path(client, session_id), payload)
        append_event(
            self._events_path(run_id),
            run_id,
            "session_bound",
            {"client": client, "session_id": session_id, "write_run_id": run_id},
        )
        return payload

    def create_run(
        self,
        *,
        title: str | None,
        client: str | None = None,
        session_id: str | None = None,
    ) -> dict[str, Any]:
        run_id = generate_run_id()
        run_dir = self._run_dir(run_id)
        run_dir.mkdir(parents=True, exist_ok=False)
        now = utc_now()
        state = {
            "schema_version": "0.1",
            "run_id": run_id,
            "status": "in_progress",
            "title": title,
            "created_at": now,
            "updated_at": now,
            "closed_at": None,
        }
        self._write_state(run_id, state)
        append_event(self._events_path(run_id), run_id, "run_created", {"status": "in_progress", "title": title})
        key = self._session_key(client, session_id)
        bound = False
        if key is not None:
            self._bind_session(run_id, client=key[0], session_id=key[1])
            bound = True
        return {"run_id": run_id, "path": str(run_dir), "bound_session": bound}

    def use_run(self, run_id: str, *, client: str | None = None, session_id: str | None = None) -> dict[str, Any]:
        self._read_state(run_id)
        key = self._session_key(client, session_id)
        if key is None:
            raise ValueError("No session key found. Provide --client and --session-id.")
        return self._bind_session(run_id, client=key[0], session_id=key[1])

    def resolve_run_id(
        self,
        run_id: str | None,
        *,
        client: str | None = None,
        session_id: str | None = None,
    ) -> str:
        if run_id:
            self._read_state(run_id)
            return run_id
        key = self._session_key(client, session_id)
        if key is None:
            raise ValueError("No session cursor found. Provide --run-id.")
        cursor_path = self._session_path(key[0], key[1])
        if not cursor_path.exists():
            raise ValueError("No session cursor found. Provide --run-id.")
        cursor = json.loads(cursor_path.read_text(encoding="utf-8"))
        resolved = str(cursor["write_run_id"])
        self._read_state(resolved)
        return resolved

    def close_run(self, run_id: str, *, status: str, reason: str) -> dict[str, Any]:
        if status not in {"completed", "stopped"}:
            raise ValueError("run close status must be completed or stopped")
        state = self._read_state(run_id)
        if state["status"] != "in_progress":
            raise ValueError(f"run is not in_progress: {run_id}")
        now = utc_now()
        state["status"] = status
        state["updated_at"] = now
        state["closed_at"] = now
        self._write_state(run_id, state)
        append_event(self._events_path(run_id), run_id, "run_closed", {"status": status, "reason": reason})
        return state

    def reopen_run(self, run_id: str, *, reason: str) -> dict[str, Any]:
        state = self._read_state(run_id)
        if state["status"] not in {"completed", "stopped"}:
            raise ValueError(f"run is not closed: {run_id}")
        now = utc_now()
        state["status"] = "in_progress"
        state["updated_at"] = now
        state["closed_at"] = None
        self._write_state(run_id, state)
        append_event(self._events_path(run_id), run_id, "run_reopened", {"reason": reason})
        return state

    def rename_run(self, run_id: str, *, title: str | None) -> dict[str, Any]:
        state = self._read_state(run_id)
        old_title = state.get("title")
        state["title"] = title
        state["updated_at"] = utc_now()
        self._write_state(run_id, state)
        append_event(self._events_path(run_id), run_id, "run_renamed", {"old_title": old_title, "new_title": title})
        return state
```

- [ ] **Step 4: Run run/session tests**

Run:

```bash
rtk pytest tests/artifacts/test_store.py -q
```

Expected: PASS for the tests added in this task.

- [ ] **Step 5: Commit run/session store**

Run:

```bash
git add src/ai_quant_toolkit/artifacts/_store.py tests/artifacts/test_store.py
git commit -m "feat(artifacts): add run session store"
```

---

### Task 3: Run Listing And Show Behavior

**Files:**
- Modify: `src/ai_quant_toolkit/artifacts/_store.py`
- Test: `tests/artifacts/test_store.py`

- [ ] **Step 1: Add failing tests for list/show**

Append to `tests/artifacts/test_store.py`:

```python
def test_list_runs_includes_last_activity_at(tmp_path: Path) -> None:
    store = ArtifactStore(root=tmp_path / ".aiqt")
    run = store.create_run(title="list me")

    rows = store.list_runs()

    assert len(rows) == 1
    assert rows[0]["run_id"] == run["run_id"]
    assert rows[0]["title"] == "list me"
    assert rows[0]["last_activity_at"] is not None


def test_show_run_returns_state_and_agents(tmp_path: Path) -> None:
    store = ArtifactStore(root=tmp_path / ".aiqt")
    run = store.create_run(title="show me")
    agent_dir = tmp_path / ".aiqt" / "runs" / run["run_id"] / "signal-researcher"
    agent_dir.mkdir(parents=True)
    (agent_dir / "signal-researcher-summary.md").write_text("# Summary\n", encoding="utf-8")

    data = store.show_run(run["run_id"])

    assert data["run_id"] == run["run_id"]
    assert data["state"]["title"] == "show me"
    assert data["agents"] == ["signal-researcher"]
```

- [ ] **Step 2: Run list/show tests to verify they fail**

Run:

```bash
rtk pytest tests/artifacts/test_store.py::test_list_runs_includes_last_activity_at tests/artifacts/test_store.py::test_show_run_returns_state_and_agents -q
```

Expected: FAIL with `AttributeError` for missing `list_runs` and `show_run`.

- [ ] **Step 3: Implement list/show methods**

Add these methods inside `ArtifactStore` in `src/ai_quant_toolkit/artifacts/_store.py`:

```python
    def _last_activity_at(self, run_id: str, state: dict[str, Any]) -> str | None:
        event = last_jsonl_event(self._events_path(run_id))
        if event is not None:
            return str(event["ts"])
        return state.get("updated_at")

    def list_runs(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        runs_dir = self._runs_dir()
        if not runs_dir.exists():
            return []
        for state_path in runs_dir.glob("*/state.json"):
            state = json.loads(state_path.read_text(encoding="utf-8"))
            run_id = str(state["run_id"])
            rows.append(
                {
                    "run_id": run_id,
                    "path": str(state_path.parent),
                    "status": state["status"],
                    "title": state.get("title"),
                    "created_at": state["created_at"],
                    "updated_at": state["updated_at"],
                    "closed_at": state.get("closed_at"),
                    "last_activity_at": self._last_activity_at(run_id, state),
                }
            )
        rows.sort(key=lambda row: row.get("last_activity_at") or "", reverse=True)
        return rows

    def show_run(self, run_id: str) -> dict[str, Any]:
        state = self._read_state(run_id)
        run_dir = self._run_dir(run_id)
        agents = []
        for child in sorted(run_dir.iterdir(), key=lambda item: item.name):
            if child.is_dir() and (child / f"{child.name}-summary.md").exists():
                agents.append(child.name)
        return {"run_id": run_id, "path": str(run_dir), "state": state, "agents": agents}
```

- [ ] **Step 4: Run store tests**

Run:

```bash
rtk pytest tests/artifacts/test_store.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit list/show**

Run:

```bash
git add src/ai_quant_toolkit/artifacts/_store.py tests/artifacts/test_store.py
git commit -m "feat(artifacts): list and show runs"
```

---

### Task 4: Agent Summary Writes

**Files:**
- Modify: `src/ai_quant_toolkit/artifacts/_store.py`
- Test: `tests/artifacts/test_store.py`

- [ ] **Step 1: Add failing tests for agent summary writes and closed-run rejection**

Append to `tests/artifacts/test_store.py`:

```python
def test_write_agent_summary_overwrites_and_records_event(tmp_path: Path) -> None:
    store = ArtifactStore(root=tmp_path / ".aiqt")
    run = store.create_run(title="summary")

    first = store.write_agent_summary(run["run_id"], agent="signal-researcher", status="completed", content="# First\n")
    second = store.write_agent_summary(run["run_id"], agent="signal-researcher", status="stopped", content="# Second\n")

    summary_path = tmp_path / ".aiqt" / "runs" / run["run_id"] / "signal-researcher" / "signal-researcher-summary.md"
    assert summary_path.read_text(encoding="utf-8") == "# Second\n"
    assert first["path"] == "signal-researcher/signal-researcher-summary.md"
    assert second["status"] == "stopped"
    events = (tmp_path / ".aiqt" / "runs" / run["run_id"] / "events.jsonl").read_text(encoding="utf-8")
    assert events.count("agent_summary_written") == 2


def test_write_agent_summary_rejects_closed_run(tmp_path: Path) -> None:
    store = ArtifactStore(root=tmp_path / ".aiqt")
    run = store.create_run(title="closed")
    store.close_run(run["run_id"], status="completed", reason="done")

    with pytest.raises(ValueError, match="closed run"):
        store.write_agent_summary(run["run_id"], agent="signal-researcher", status="completed", content="# Late\n")
```

- [ ] **Step 2: Run summary tests to verify they fail**

Run:

```bash
rtk pytest tests/artifacts/test_store.py::test_write_agent_summary_overwrites_and_records_event tests/artifacts/test_store.py::test_write_agent_summary_rejects_closed_run -q
```

Expected: FAIL with `AttributeError` for missing `write_agent_summary`.

- [ ] **Step 3: Implement closed-run guard and agent summary write**

Add these methods inside `ArtifactStore`:

```python
    def _ensure_writable_run(self, run_id: str) -> dict[str, Any]:
        state = self._read_state(run_id)
        if state["status"] != "in_progress":
            raise ValueError(f"closed run rejects writes: {run_id}")
        return state

    def write_agent_summary(self, run_id: str, *, agent: str, status: str, content: str) -> dict[str, Any]:
        if status not in RUN_STATUSES:
            raise ValueError("agent summary status must be in_progress, completed, or stopped")
        self._ensure_writable_run(run_id)
        agent_slug = safe_slug(agent, "agent")
        rel_path = Path(agent_slug) / f"{agent_slug}-summary.md"
        target = self._run_dir(run_id) / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        payload = {
            "agent": agent_slug,
            "status": status,
            "path": rel_path.as_posix(),
            "sha256": file_sha256(target),
            "size_bytes": target.stat().st_size,
        }
        append_event(self._events_path(run_id), run_id, "agent_summary_written", payload)
        return payload
```

- [ ] **Step 4: Run summary tests**

Run:

```bash
rtk pytest tests/artifacts/test_store.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit agent summary writes**

Run:

```bash
git add src/ai_quant_toolkit/artifacts/_store.py tests/artifacts/test_store.py
git commit -m "feat(artifacts): write agent summaries"
```

---

### Task 5: Skill Call Lifecycle And Manifest

**Files:**
- Modify: `src/ai_quant_toolkit/artifacts/_store.py`
- Test: `tests/artifacts/test_store.py`

- [ ] **Step 1: Add failing tests for call create, complete, fail, and show**

Append to `tests/artifacts/test_store.py`:

```python
def test_create_call_writes_manifest_and_event(tmp_path: Path) -> None:
    store = ArtifactStore(root=tmp_path / ".aiqt")
    run = store.create_run(title="call")

    call = store.create_call(run["run_id"], agent="signal-researcher", skill="factor-research")

    manifest_path = tmp_path / ".aiqt" / "runs" / run["run_id"] / "signal-researcher" / "factor-research" / call["call_id"] / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["status"] == "in_progress"
    assert manifest["agent"] == "signal-researcher"
    assert manifest["skill"] == "factor-research"


def test_complete_and_fail_call_update_manifest(tmp_path: Path) -> None:
    store = ArtifactStore(root=tmp_path / ".aiqt")
    run = store.create_run(title="call status")
    call = store.create_call(run["run_id"], agent="signal-researcher", skill="factor-research")

    completed = store.complete_call(run["run_id"], agent="signal-researcher", skill="factor-research", call_id=call["call_id"])
    assert completed["status"] == "completed"

    failed_call = store.create_call(run["run_id"], agent="signal-researcher", skill="data-access")
    failed = store.fail_call(run["run_id"], agent="signal-researcher", skill="data-access", call_id=failed_call["call_id"])
    assert failed["status"] == "failed"


def test_show_call_returns_manifest(tmp_path: Path) -> None:
    store = ArtifactStore(root=tmp_path / ".aiqt")
    run = store.create_run(title="show call")
    call = store.create_call(run["run_id"], agent="strategy-builder", skill="backtest-diagnose")

    data = store.show_call(run["run_id"], agent="strategy-builder", skill="backtest-diagnose", call_id=call["call_id"])

    assert data["manifest"]["call_id"] == call["call_id"]
    assert data["path"].endswith(call["call_id"])
```

- [ ] **Step 2: Run call tests to verify they fail**

Run:

```bash
rtk pytest tests/artifacts/test_store.py::test_create_call_writes_manifest_and_event tests/artifacts/test_store.py::test_complete_and_fail_call_update_manifest tests/artifacts/test_store.py::test_show_call_returns_manifest -q
```

Expected: FAIL with `AttributeError` for missing call methods.

- [ ] **Step 3: Implement call lifecycle methods**

Add these methods inside `ArtifactStore`:

```python
    def _call_dir(self, run_id: str, agent: str, skill: str, call_id: str) -> Path:
        return self._run_dir(run_id) / safe_slug(agent, "agent") / safe_slug(skill, "skill") / call_id

    def _manifest_path(self, run_id: str, agent: str, skill: str, call_id: str) -> Path:
        return self._call_dir(run_id, agent, skill, call_id) / "manifest.json"

    def _read_manifest(self, run_id: str, agent: str, skill: str, call_id: str) -> dict[str, Any]:
        path = self._manifest_path(run_id, agent, skill, call_id)
        if not path.exists():
            raise ValueError(f"call not found: {call_id}")
        return json.loads(path.read_text(encoding="utf-8"))

    def _write_manifest(self, run_id: str, manifest: dict[str, Any]) -> dict[str, Any]:
        path = self._manifest_path(run_id, manifest["agent"], manifest["skill"], manifest["call_id"])
        manifest["updated_at"] = utc_now()
        atomic_write_json(path, manifest)
        append_event(
            self._events_path(run_id),
            run_id,
            "skill_call_manifest_written",
            {
                "agent": manifest["agent"],
                "skill": manifest["skill"],
                "call_id": manifest["call_id"],
                "status": manifest["status"],
                "path": f"{manifest['agent']}/{manifest['skill']}/{manifest['call_id']}/manifest.json",
            },
        )
        return manifest

    def create_call(self, run_id: str, *, agent: str, skill: str) -> dict[str, Any]:
        self._ensure_writable_run(run_id)
        agent_slug = safe_slug(agent, "agent")
        skill_slug = safe_slug(skill, "skill")
        call_id = generate_call_id()
        call_dir = self._call_dir(run_id, agent_slug, skill_slug, call_id)
        (call_dir / "artifacts").mkdir(parents=True, exist_ok=False)
        (call_dir / "code").mkdir()
        (call_dir / "logs").mkdir()
        now = utc_now()
        manifest = {
            "schema_version": "0.1",
            "agent": agent_slug,
            "skill": skill_slug,
            "call_id": call_id,
            "status": "in_progress",
            "started_at": now,
            "updated_at": now,
            "completed_at": None,
            "artifacts": [],
            "code": [],
            "logs": [],
        }
        atomic_write_json(call_dir / "manifest.json", manifest)
        append_event(
            self._events_path(run_id),
            run_id,
            "skill_call_created",
            {"agent": agent_slug, "skill": skill_slug, "call_id": call_id, "path": f"{agent_slug}/{skill_slug}/{call_id}"},
        )
        return {"run_id": run_id, "agent": agent_slug, "skill": skill_slug, "call_id": call_id, "path": str(call_dir)}

    def _set_call_status(self, run_id: str, *, agent: str, skill: str, call_id: str, status: str) -> dict[str, Any]:
        if status not in CALL_STATUSES:
            raise ValueError("call status must be in_progress, completed, or failed")
        self._ensure_writable_run(run_id)
        manifest = self._read_manifest(run_id, agent, skill, call_id)
        manifest["status"] = status
        if status in {"completed", "failed"}:
            manifest["completed_at"] = utc_now()
        return self._write_manifest(run_id, manifest)

    def complete_call(self, run_id: str, *, agent: str, skill: str, call_id: str) -> dict[str, Any]:
        return self._set_call_status(run_id, agent=agent, skill=skill, call_id=call_id, status="completed")

    def fail_call(self, run_id: str, *, agent: str, skill: str, call_id: str) -> dict[str, Any]:
        return self._set_call_status(run_id, agent=agent, skill=skill, call_id=call_id, status="failed")

    def show_call(self, run_id: str, *, agent: str, skill: str, call_id: str) -> dict[str, Any]:
        manifest = self._read_manifest(run_id, agent, skill, call_id)
        return {"run_id": run_id, "path": str(self._call_dir(run_id, agent, skill, call_id)), "manifest": manifest}
```

- [ ] **Step 4: Run call lifecycle tests**

Run:

```bash
rtk pytest tests/artifacts/test_store.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit call lifecycle**

Run:

```bash
git add src/ai_quant_toolkit/artifacts/_store.py tests/artifacts/test_store.py
git commit -m "feat(artifacts): add skill call lifecycle"
```

---

### Task 6: Artifact, Code, And Log Writes

**Files:**
- Modify: `src/ai_quant_toolkit/artifacts/_store.py`
- Test: `tests/artifacts/test_store.py`

- [ ] **Step 1: Add failing tests for generated file writes**

Append to `tests/artifacts/test_store.py`:

```python
def test_write_artifact_rejects_overwrite_and_records_manifest(tmp_path: Path) -> None:
    store = ArtifactStore(root=tmp_path / ".aiqt")
    run = store.create_run(title="artifact")
    call = store.create_call(run["run_id"], agent="signal-researcher", skill="factor-research")

    first = store.write_call_file(
        run["run_id"],
        agent="signal-researcher",
        skill="factor-research",
        call_id=call["call_id"],
        kind="artifacts",
        name="metrics.csv",
        content="x,y\n1,2\n",
        overwrite=False,
    )
    with pytest.raises(FileExistsError):
        store.write_call_file(
            run["run_id"],
            agent="signal-researcher",
            skill="factor-research",
            call_id=call["call_id"],
            kind="artifacts",
            name="metrics.csv",
            content="x,y\n3,4\n",
            overwrite=False,
        )

    assert first["path"] == "artifacts/metrics.csv"
    manifest = store.show_call(run["run_id"], agent="signal-researcher", skill="factor-research", call_id=call["call_id"])["manifest"]
    assert manifest["artifacts"][0]["path"] == "artifacts/metrics.csv"


def test_write_code_and_append_logs(tmp_path: Path) -> None:
    store = ArtifactStore(root=tmp_path / ".aiqt")
    run = store.create_run(title="code")
    call = store.create_call(run["run_id"], agent="strategy-builder", skill="backtest-diagnose")

    code = store.write_call_file(
        run["run_id"],
        agent="strategy-builder",
        skill="backtest-diagnose",
        call_id=call["call_id"],
        kind="code",
        name="backtest.py",
        content="print('ok')\n",
        overwrite=False,
    )
    out = store.append_log(
        run["run_id"],
        agent="strategy-builder",
        skill="backtest-diagnose",
        call_id=call["call_id"],
        stream="stdout",
        content="first\n",
    )
    store.append_log(
        run["run_id"],
        agent="strategy-builder",
        skill="backtest-diagnose",
        call_id=call["call_id"],
        stream="stdout",
        content="second\n",
    )

    assert code["path"] == "code/backtest.py"
    assert out["path"] == "logs/stdout.txt"
    log_path = tmp_path / ".aiqt" / "runs" / run["run_id"] / "strategy-builder" / "backtest-diagnose" / call["call_id"] / "logs" / "stdout.txt"
    assert log_path.read_text(encoding="utf-8") == "first\nsecond\n"
```

- [ ] **Step 2: Run write tests to verify they fail**

Run:

```bash
rtk pytest tests/artifacts/test_store.py::test_write_artifact_rejects_overwrite_and_records_manifest tests/artifacts/test_store.py::test_write_code_and_append_logs -q
```

Expected: FAIL with `AttributeError` for missing `write_call_file` and `append_log`.

- [ ] **Step 3: Implement generated file and log writes**

Add these methods inside `ArtifactStore`:

```python
    def _upsert_manifest_entry(self, manifest: dict[str, Any], key: str, entry: dict[str, Any]) -> None:
        rows = [row for row in manifest[key] if row["path"] != entry["path"]]
        rows.append(entry)
        rows.sort(key=lambda row: row["path"])
        manifest[key] = rows

    def write_call_file(
        self,
        run_id: str,
        *,
        agent: str,
        skill: str,
        call_id: str,
        kind: str,
        name: str,
        content: str,
        overwrite: bool,
    ) -> dict[str, Any]:
        if kind not in {"artifacts", "code"}:
            raise ValueError("kind must be artifacts or code")
        self._ensure_writable_run(run_id)
        filename = safe_filename(name)
        manifest = self._read_manifest(run_id, agent, skill, call_id)
        call_dir = self._call_dir(run_id, agent, skill, call_id)
        target = call_dir / kind / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and not overwrite:
            raise FileExistsError(f"file exists: {target}")
        target.write_text(content, encoding="utf-8")
        entry = {"path": f"{kind}/{filename}", "sha256": file_sha256(target), "size_bytes": target.stat().st_size}
        self._upsert_manifest_entry(manifest, kind, entry)
        self._write_manifest(run_id, manifest)
        event_type = "artifact_written" if kind == "artifacts" else "code_written"
        append_event(
            self._events_path(run_id),
            run_id,
            event_type,
            {
                "agent": manifest["agent"],
                "skill": manifest["skill"],
                "call_id": call_id,
                "path": entry["path"],
                "sha256": entry["sha256"],
                "size_bytes": entry["size_bytes"],
                "overwrite": overwrite,
            },
        )
        return entry

    def append_log(
        self,
        run_id: str,
        *,
        agent: str,
        skill: str,
        call_id: str,
        stream: str,
        content: str,
    ) -> dict[str, Any]:
        if stream not in {"stdout", "stderr"}:
            raise ValueError("stream must be stdout or stderr")
        self._ensure_writable_run(run_id)
        manifest = self._read_manifest(run_id, agent, skill, call_id)
        call_dir = self._call_dir(run_id, agent, skill, call_id)
        target = call_dir / "logs" / f"{stream}.txt"
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
        entry = {"path": f"logs/{stream}.txt", "size_bytes": target.stat().st_size}
        self._upsert_manifest_entry(manifest, "logs", entry)
        self._write_manifest(run_id, manifest)
        append_event(
            self._events_path(run_id),
            run_id,
            "log_appended",
            {
                "agent": manifest["agent"],
                "skill": manifest["skill"],
                "call_id": call_id,
                "stream": stream,
                "path": entry["path"],
                "size_bytes": entry["size_bytes"],
            },
        )
        return entry
```

- [ ] **Step 4: Run all artifact store tests**

Run:

```bash
rtk pytest tests/artifacts/test_store.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit generated file writes**

Run:

```bash
git add src/ai_quant_toolkit/artifacts/_store.py tests/artifacts/test_store.py
git commit -m "feat(artifacts): write call files and logs"
```

---

### Task 7: Artifact CLI Parser

**Files:**
- Create: `src/ai_quant_toolkit/artifacts/_cli.py`
- Modify: `src/ai_quant_toolkit/_cli.py`
- Test: `tests/artifacts/test_artifact_cli.py`
- Test: `tests/test_cli.py`

- [ ] **Step 1: Write failing CLI tests**

Create `tests/artifacts/test_artifact_cli.py`:

```python
from __future__ import annotations

import json
from pathlib import Path

from ai_quant_toolkit import _cli as cli


def test_artifact_run_create_json_with_root(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("CODEX_THREAD_ID", raising=False)
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)

    result = cli.main(["artifact", "--root", str(tmp_path), "run", "create", "--title", "demo", "--json"])

    assert result == 0
    run_dirs = list((tmp_path / ".aiqt" / "runs").glob("run_*"))
    assert len(run_dirs) == 1


def test_artifact_agent_summary_cli_requires_run_without_session(tmp_path: Path, capsys, monkeypatch) -> None:
    monkeypatch.delenv("CODEX_THREAD_ID", raising=False)
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)

    result = cli.main(
        [
            "artifact",
            "--root",
            str(tmp_path),
            "agent",
            "write-summary",
            "--agent",
            "signal-researcher",
            "--status",
            "completed",
            "--content",
            "# Summary\n",
        ]
    )

    captured = capsys.readouterr()
    assert result == 1
    assert "--run-id" in captured.err


def test_artifact_call_roundtrip_cli(tmp_path: Path, capsys, monkeypatch) -> None:
    monkeypatch.setenv("CODEX_THREAD_ID", "thread-cli")
    assert cli.main(["artifact", "--root", str(tmp_path), "run", "create", "--title", "roundtrip", "--json"]) == 0
    create_out = json.loads(capsys.readouterr().out)
    run_id = create_out["run_id"]

    assert cli.main(
        [
            "artifact",
            "--root",
            str(tmp_path),
            "call",
            "create",
            "--run-id",
            run_id,
            "--agent",
            "signal-researcher",
            "--skill",
            "factor-research",
            "--json",
        ]
    ) == 0
    call_out = json.loads(capsys.readouterr().out)

    assert cli.main(
        [
            "artifact",
            "--root",
            str(tmp_path),
            "call",
            "write-artifact",
            "--run-id",
            run_id,
            "--agent",
            "signal-researcher",
            "--skill",
            "factor-research",
            "--call-id",
            call_out["call_id"],
            "--name",
            "metrics.csv",
            "--content",
            "x\n1\n",
            "--json",
        ]
    ) == 0
    artifact_out = json.loads(capsys.readouterr().out)
    assert artifact_out["path"] == "artifacts/metrics.csv"


def test_artifact_call_complete_uses_session_cursor(tmp_path: Path, capsys, monkeypatch) -> None:
    monkeypatch.setenv("CODEX_THREAD_ID", "thread-complete")
    assert cli.main(["artifact", "--root", str(tmp_path), "run", "create", "--title", "complete", "--json"]) == 0
    run_id = json.loads(capsys.readouterr().out)["run_id"]
    assert cli.main(
        [
            "artifact",
            "--root",
            str(tmp_path),
            "call",
            "create",
            "--agent",
            "signal-researcher",
            "--skill",
            "factor-research",
            "--json",
        ]
    ) == 0
    call_id = json.loads(capsys.readouterr().out)["call_id"]

    result = cli.main(
        [
            "artifact",
            "--root",
            str(tmp_path),
            "call",
            "complete",
            "--agent",
            "signal-researcher",
            "--skill",
            "factor-research",
            "--call-id",
            call_id,
            "--json",
        ]
    )

    completed = json.loads(capsys.readouterr().out)
    assert result == 0
    assert completed["status"] == "completed"
    manifest = json.loads(
        (
            tmp_path
            / ".aiqt"
            / "runs"
            / run_id
            / "signal-researcher"
            / "factor-research"
            / call_id
            / "manifest.json"
        ).read_text(encoding="utf-8")
    )
    assert manifest["status"] == "completed"
```

Append to `tests/test_cli.py`:

```python
def test_artifact_command_is_registered() -> None:
    result = run_cli("artifact", "--help")
    assert result.returncode == 0
    assert "run" in result.stdout
```

- [ ] **Step 2: Run CLI tests to verify they fail**

Run:

```bash
rtk pytest tests/artifacts/test_artifact_cli.py tests/test_cli.py::test_artifact_command_is_registered -q
```

Expected: FAIL because `artifact` command is not registered.

- [ ] **Step 3: Implement artifact CLI**

Create `src/ai_quant_toolkit/artifacts/_cli.py`:

```python
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from ai_quant_toolkit.artifacts._paths import resolve_artifact_root
from ai_quant_toolkit.artifacts._store import ArtifactStore


def _store(args: argparse.Namespace, *, for_run_create: bool = False) -> ArtifactStore:
    root = resolve_artifact_root(
        cwd=Path.cwd(),
        explicit_root=getattr(args, "root", None),
        for_run_create=for_run_create,
    )
    return ArtifactStore(root=root)


def _print(payload: dict[str, Any] | list[dict[str, Any]], *, as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(payload)


def _handle_error(exc: Exception) -> int:
    print(f"ERROR: {exc}", file=sys.stderr)
    return 1


def cmd_run_create(args: argparse.Namespace) -> int:
    try:
        result = _store(args, for_run_create=True).create_run(title=args.title)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_run_list(args: argparse.Namespace) -> int:
    try:
        rows = _store(args).list_runs()
        payload = {"runs": rows}
        _print(payload, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_run_show(args: argparse.Namespace) -> int:
    try:
        result = _store(args).show_run(args.run_id)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_run_use(args: argparse.Namespace) -> int:
    try:
        result = _store(args).use_run(args.run_id, client=args.client, session_id=args.session_id)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_run_close(args: argparse.Namespace) -> int:
    try:
        result = _store(args).close_run(args.run_id, status=args.status, reason=args.reason)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_run_reopen(args: argparse.Namespace) -> int:
    try:
        result = _store(args).reopen_run(args.run_id, reason=args.reason)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_run_rename(args: argparse.Namespace) -> int:
    try:
        result = _store(args).rename_run(args.run_id, title=args.title)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_agent_write_summary(args: argparse.Namespace) -> int:
    try:
        store = _store(args)
        run_id = store.resolve_run_id(args.run_id, client=args.client, session_id=args.session_id)
        result = store.write_agent_summary(run_id, agent=args.agent, status=args.status, content=args.content)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_call_create(args: argparse.Namespace) -> int:
    try:
        store = _store(args)
        run_id = store.resolve_run_id(args.run_id, client=args.client, session_id=args.session_id)
        result = store.create_call(run_id, agent=args.agent, skill=args.skill)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_call_write_artifact(args: argparse.Namespace) -> int:
    try:
        store = _store(args)
        run_id = store.resolve_run_id(args.run_id, client=args.client, session_id=args.session_id)
        result = store.write_call_file(
            run_id,
            agent=args.agent,
            skill=args.skill,
            call_id=args.call_id,
            kind="artifacts",
            name=args.name,
            content=args.content,
            overwrite=args.overwrite,
        )
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_call_write_code(args: argparse.Namespace) -> int:
    try:
        store = _store(args)
        run_id = store.resolve_run_id(args.run_id, client=args.client, session_id=args.session_id)
        result = store.write_call_file(
            run_id,
            agent=args.agent,
            skill=args.skill,
            call_id=args.call_id,
            kind="code",
            name=args.name,
            content=args.content,
            overwrite=args.overwrite,
        )
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_call_append_log(args: argparse.Namespace) -> int:
    try:
        store = _store(args)
        run_id = store.resolve_run_id(args.run_id, client=args.client, session_id=args.session_id)
        result = store.append_log(
            run_id,
            agent=args.agent,
            skill=args.skill,
            call_id=args.call_id,
            stream=args.stream,
            content=args.content,
        )
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_call_complete(args: argparse.Namespace) -> int:
    try:
        store = _store(args)
        run_id = store.resolve_run_id(args.run_id, client=args.client, session_id=args.session_id)
        result = store.complete_call(run_id, agent=args.agent, skill=args.skill, call_id=args.call_id)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_call_fail(args: argparse.Namespace) -> int:
    try:
        store = _store(args)
        run_id = store.resolve_run_id(args.run_id, client=args.client, session_id=args.session_id)
        result = store.fail_call(run_id, agent=args.agent, skill=args.skill, call_id=args.call_id)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_call_show(args: argparse.Namespace) -> int:
    try:
        result = _store(args).show_call(args.run_id, agent=args.agent, skill=args.skill, call_id=args.call_id)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--json", action="store_true")


def _add_session(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--client")
    parser.add_argument("--session-id")


def _add_optional_run(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--run-id")


def _add_call_identity(parser: argparse.ArgumentParser, *, require_run: bool) -> None:
    if require_run:
        parser.add_argument("--run-id", required=True)
    else:
        parser.add_argument("--run-id")
    parser.add_argument("--agent", required=True)
    parser.add_argument("--skill", required=True)
    parser.add_argument("--call-id", required=True)


def add_artifact_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    artifact = subparsers.add_parser("artifact")
    artifact.add_argument("--root")
    artifact_sub = artifact.add_subparsers(dest="artifact_command", required=True)

    run = artifact_sub.add_parser("run")
    run_sub = run.add_subparsers(dest="run_command", required=True)

    create = run_sub.add_parser("create")
    create.add_argument("--title")
    _add_common(create)
    create.set_defaults(func=cmd_run_create)

    list_cmd = run_sub.add_parser("list")
    _add_common(list_cmd)
    list_cmd.set_defaults(func=cmd_run_list)

    show = run_sub.add_parser("show")
    show.add_argument("--run-id", required=True)
    _add_common(show)
    show.set_defaults(func=cmd_run_show)

    use = run_sub.add_parser("use")
    use.add_argument("--run-id", required=True)
    _add_session(use)
    _add_common(use)
    use.set_defaults(func=cmd_run_use)

    close = run_sub.add_parser("close")
    close.add_argument("--run-id", required=True)
    close.add_argument("--status", choices=("completed", "stopped"), required=True)
    close.add_argument("--reason", required=True)
    _add_common(close)
    close.set_defaults(func=cmd_run_close)

    reopen = run_sub.add_parser("reopen")
    reopen.add_argument("--run-id", required=True)
    reopen.add_argument("--reason", required=True)
    _add_common(reopen)
    reopen.set_defaults(func=cmd_run_reopen)

    rename = run_sub.add_parser("rename")
    rename.add_argument("--run-id", required=True)
    rename.add_argument("--title")
    _add_common(rename)
    rename.set_defaults(func=cmd_run_rename)

    agent = artifact_sub.add_parser("agent")
    agent_sub = agent.add_subparsers(dest="agent_command", required=True)
    summary = agent_sub.add_parser("write-summary")
    _add_optional_run(summary)
    _add_session(summary)
    summary.add_argument("--agent", required=True)
    summary.add_argument("--status", choices=("in_progress", "completed", "stopped"), required=True)
    summary.add_argument("--content", required=True)
    _add_common(summary)
    summary.set_defaults(func=cmd_agent_write_summary)

    call = artifact_sub.add_parser("call")
    call_sub = call.add_subparsers(dest="call_command", required=True)

    call_create = call_sub.add_parser("create")
    _add_optional_run(call_create)
    _add_session(call_create)
    call_create.add_argument("--agent", required=True)
    call_create.add_argument("--skill", required=True)
    _add_common(call_create)
    call_create.set_defaults(func=cmd_call_create)

    write_artifact = call_sub.add_parser("write-artifact")
    _add_call_identity(write_artifact, require_run=False)
    _add_session(write_artifact)
    write_artifact.add_argument("--name", required=True)
    write_artifact.add_argument("--content", required=True)
    write_artifact.add_argument("--overwrite", action="store_true")
    _add_common(write_artifact)
    write_artifact.set_defaults(func=cmd_call_write_artifact)

    write_code = call_sub.add_parser("write-code")
    _add_call_identity(write_code, require_run=False)
    _add_session(write_code)
    write_code.add_argument("--name", required=True)
    write_code.add_argument("--content", required=True)
    write_code.add_argument("--overwrite", action="store_true")
    _add_common(write_code)
    write_code.set_defaults(func=cmd_call_write_code)

    append_log = call_sub.add_parser("append-log")
    _add_call_identity(append_log, require_run=False)
    _add_session(append_log)
    append_log.add_argument("--stream", choices=("stdout", "stderr"), required=True)
    append_log.add_argument("--content", required=True)
    _add_common(append_log)
    append_log.set_defaults(func=cmd_call_append_log)

    complete = call_sub.add_parser("complete")
    _add_call_identity(complete, require_run=False)
    _add_session(complete)
    _add_common(complete)
    complete.set_defaults(func=cmd_call_complete)

    fail = call_sub.add_parser("fail")
    _add_call_identity(fail, require_run=False)
    _add_session(fail)
    _add_common(fail)
    fail.set_defaults(func=cmd_call_fail)

    show = call_sub.add_parser("show")
    _add_call_identity(show, require_run=True)
    _add_common(show)
    show.set_defaults(func=cmd_call_show)
```

Modify `src/ai_quant_toolkit/_cli.py`:

```python
from ai_quant_toolkit.artifacts._cli import add_artifact_parser
```

Then inside `build_parser()` after `add_data_parser(subparsers)`:

```python
    add_artifact_parser(subparsers)
```

- [ ] **Step 4: Run CLI tests**

Run:

```bash
rtk pytest tests/artifacts/test_artifact_cli.py tests/test_cli.py::test_artifact_command_is_registered -q
```

Expected: PASS.

- [ ] **Step 5: Run artifact test suite**

Run:

```bash
rtk pytest tests/artifacts tests/test_cli.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit CLI**

Run:

```bash
git add src/ai_quant_toolkit/_cli.py src/ai_quant_toolkit/artifacts/_cli.py tests/artifacts/test_artifact_cli.py tests/test_cli.py
git commit -m "feat(artifacts): expose artifact CLI"
```

---

### Task 8: Skill Documentation Protocol

**Files:**
- Modify: `plugins/vertical-plugins/data-source/skills/data-access/SKILL.md`
- Modify: `plugins/vertical-plugins/signal-research/skills/factor-research/SKILL.md`
- Modify: `plugins/vertical-plugins/signal-research/skills/quant-statistics/SKILL.md`
- Modify: `plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md`
- Modify: `plugins/vertical-plugins/strategy-research/skills/backtest-diagnose/SKILL.md`
- Modify: `plugins/vertical-plugins/strategy-research/skills/strategy-generate/SKILL.md`
- Generated: `plugins/agent-plugins/**`
- Generated: `src/ai_quant_toolkit/bundles/**`
- Test: `tests/scripts/test_build_bundles.py`

- [ ] **Step 1: Inspect vertical skill files**

Run:

```bash
rtk rg -n "^#|^##|artifact|summary|Runtime" plugins/vertical-plugins -g 'SKILL.md'
```

Expected: list of vertical skill docs. Confirm edits target vertical sources only.

- [ ] **Step 2: Add artifact protocol block to artifact-producing skills**

Add this Markdown section after the existing Runtime section in each listed vertical `SKILL.md` file. Use the correct agent and skill slugs per file:

```markdown
## Artifact Protocol

When this skill generates evidence, create or reuse an AIQT run before writing files. Set `AGENT`
and `SKILL` to this skill's owning agent and skill slugs:

```bash
AGENT=signal-researcher
SKILL=factor-research
python -m ai_quant_toolkit artifact run create --title "510300 signal validation" --json
```

For each skill invocation, create a call directory:

```bash
python -m ai_quant_toolkit artifact call create --agent "$AGENT" --skill "$SKILL" --json
```

Write generated data, scripts, and logs into that call:

```bash
CALL_ID=call_20260608_111500_a1b2c3
python -m ai_quant_toolkit artifact call write-artifact --agent "$AGENT" --skill "$SKILL" --call-id "$CALL_ID" --name metrics.csv --content "metric,value\nic,0.04\n" --json
python -m ai_quant_toolkit artifact call write-code --agent "$AGENT" --skill "$SKILL" --call-id "$CALL_ID" --name factor_probe.py --content "print('factor probe')\n" --json
python -m ai_quant_toolkit artifact call append-log --agent "$AGENT" --skill "$SKILL" --call-id "$CALL_ID" --stream stdout --content "factor probe completed\n" --json
```

Default write behavior rejects artifact and code overwrites. Use `--overwrite` only when the user explicitly asks to replace a file.

Reference generated files from the agent summary using agent-relative attachment paths:

```markdown
## Attachments
- `factor-research/call_20260608_111500_a1b2c3/artifacts/metrics.csv` - IC metric table
```

Do not edit files under `plugins/agent-plugins/` directly. They are generated from `plugins/vertical-plugins/`.
```

Use these slug pairs:

```text
data-access skill in data-source bundle: agent=data-source, skill=data-access
signal-research/factor-research: agent=signal-researcher, skill=factor-research
signal-research/quant-statistics: agent=signal-researcher, skill=quant-statistics
signal-research/signal-research: agent=signal-researcher, skill=signal-research
strategy-research/backtest-diagnose: agent=strategy-builder, skill=backtest-diagnose
strategy-research/strategy-generate: agent=strategy-builder, skill=strategy-generate
```

- [ ] **Step 3: Regenerate bundles**

Run:

```bash
rtk python3 scripts/build-bundles.py
```

Expected: exit 0. Generated `plugins/agent-plugins/*` and `src/ai_quant_toolkit/bundles/*` reflect vertical changes.

- [ ] **Step 4: Run bundle tests**

Run:

```bash
rtk pytest tests/scripts/test_build_bundles.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit skill docs**

Run:

```bash
git add plugins/vertical-plugins src/ai_quant_toolkit/bundles plugins/agent-plugins tests/scripts/test_build_bundles.py
git commit -m "docs: add AIQT artifact protocol to skills"
```

If `tests/scripts/test_build_bundles.py` is unchanged, omit it from `git add`.

---

### Task 9: Full Verification

**Files:**
- No planned source edits.

- [ ] **Step 1: Run focused artifact tests**

Run:

```bash
rtk pytest tests/artifacts tests/test_cli.py tests/scripts/test_build_bundles.py -q
```

Expected: PASS.

- [ ] **Step 2: Run broader test suite**

Run:

```bash
rtk pytest -q
```

Expected: PASS or failures unrelated to this branch. If failures occur, inspect the first failure and fix only if caused by artifact storage changes.

- [ ] **Step 3: Smoke-test CLI manually in a temp project**

Run:

```bash
tmpdir=$(mktemp -d)
python -m ai_quant_toolkit artifact --root "$tmpdir" run create --title "smoke" --json
python -m ai_quant_toolkit artifact --root "$tmpdir" run list --json
```

Expected: first command prints one `run_id`; second command prints JSON with that run under `runs`.

- [ ] **Step 4: Check git status**

Run:

```bash
rtk git status --short
```

Expected: only intentional files modified. Do not revert unrelated pre-existing user changes.

- [ ] **Step 5: Commit verification fixes if needed**

If verification required fixes, commit the exact files changed by those fixes. Example for a CLI
stabilization fix:

```bash
git add src/ai_quant_toolkit/artifacts/_cli.py tests/artifacts/test_artifact_cli.py
git commit -m "fix(artifacts): stabilize storage CLI"
```

If no fixes were needed, do not create an empty commit.

---

## Self-Review Notes

Spec coverage:

- Project-local `.aiqt` root discovery: Task 1 and Task 7.
- Session cursor sharding: Task 2 and Task 7.
- Run lifecycle and state: Task 2 and Task 3.
- Append-only events and event payloads: Tasks 1 through 6.
- Markdown-only agent summaries: Task 4.
- Skill call directories and manifests: Task 5.
- Artifact/code/log write rules: Task 6.
- CLI command surface: Task 7.
- Vertical skill source updates and bundle regeneration: Task 8.
- Existing `write_text_artifact()` compatibility: Task 9 runs existing artifact tests; no task modifies `writer.py`.

Type consistency:

- `run_id`, `agent`, `skill`, and `call_id` names match across store, CLI, tests, and JSON payloads.
- Agent status uses `in_progress`, `completed`, `stopped`.
- Skill call status uses `in_progress`, `completed`, `failed`.
- Manifest paths remain call-relative.
- Agent summary attachment convention remains agent-relative.

No known gaps.
