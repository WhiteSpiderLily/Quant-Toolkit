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


def test_double_complete_call_is_idempotent(tmp_path: Path) -> None:
    store = ArtifactStore(root=tmp_path / ".aiqt")
    run = store.create_run(title="idempotent")
    call = store.create_call(run["run_id"], agent="signal-researcher", skill="factor-research")

    first = store.complete_call(run["run_id"], agent="signal-researcher", skill="factor-research", call_id=call["call_id"])
    second = store.complete_call(run["run_id"], agent="signal-researcher", skill="factor-research", call_id=call["call_id"])

    assert first["status"] == "completed"
    assert first["completed_at"] == second["completed_at"]
