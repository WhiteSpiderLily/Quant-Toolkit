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

    def rename_run(self, run_id: str, *, title: str | None) -> dict[str, Any]:
        state = self._read_state(run_id)
        old_title = state.get("title")
        state["title"] = title
        state["updated_at"] = utc_now()
        self._write_state(run_id, state)
        append_event(self._events_path(run_id), run_id, "run_renamed", {"old_title": old_title, "new_title": title})
        return state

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

    # -- call lifecycle --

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
        if manifest["status"] == status:
            return manifest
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
