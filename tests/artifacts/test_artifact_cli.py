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
            "artifact", "--root", str(tmp_path),
            "call", "create", "--run-id", run_id,
            "--agent", "signal-researcher", "--skill", "factor-research", "--json",
        ]
    ) == 0
    call_out = json.loads(capsys.readouterr().out)

    assert cli.main(
        [
            "artifact", "--root", str(tmp_path),
            "call", "write-artifact", "--run-id", run_id,
            "--agent", "signal-researcher", "--skill", "factor-research",
            "--call-id", call_out["call_id"],
            "--name", "metrics.csv", "--content", "x\n1\n", "--json",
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
            "artifact", "--root", str(tmp_path),
            "call", "create",
            "--agent", "signal-researcher", "--skill", "factor-research", "--json",
        ]
    ) == 0
    call_id = json.loads(capsys.readouterr().out)["call_id"]

    result = cli.main(
        [
            "artifact", "--root", str(tmp_path),
            "call", "complete",
            "--agent", "signal-researcher", "--skill", "factor-research",
            "--call-id", call_id, "--json",
        ]
    )

    completed = json.loads(capsys.readouterr().out)
    assert result == 0
    assert completed["status"] == "completed"
    manifest = json.loads(
        (
            tmp_path / ".aiqt" / "runs" / run_id
            / "signal-researcher" / "factor-research" / call_id / "manifest.json"
        ).read_text(encoding="utf-8")
    )
    assert manifest["status"] == "completed"
