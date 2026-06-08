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
    session_hash,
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


def test_resolve_artifact_root_create_mode_skips_home_aiqt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # repo is inside fake home so the parent walk encounters home/.aiqt
    home = tmp_path / "home"
    repo = home / "projects" / "myrepo"
    (home / ".aiqt").mkdir(parents=True)
    repo.mkdir(parents=True)
    monkeypatch.setattr(Path, "home", lambda: home)

    root = resolve_artifact_root(cwd=repo, explicit_root=None, for_run_create=True)

    assert root == repo / ".aiqt"


def test_resolve_artifact_root_write_mode_skips_home_aiqt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    repo = home / "projects" / "myrepo"
    (home / ".aiqt").mkdir(parents=True)
    repo.mkdir(parents=True)
    monkeypatch.setattr(Path, "home", lambda: home)

    with pytest.raises(ValueError, match="No project-local .aiqt directory found"):
        resolve_artifact_root(cwd=repo, explicit_root=None, for_run_create=False)


def test_resolve_artifact_root_prefers_project_aiqt_over_home_aiqt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "home"
    repo = home / "projects" / "myrepo"
    (home / ".aiqt").mkdir(parents=True)
    (repo / ".aiqt").mkdir(parents=True)
    monkeypatch.setattr(Path, "home", lambda: home)

    root = resolve_artifact_root(cwd=repo, explicit_root=None, for_run_create=False)

    assert root == repo / ".aiqt"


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


def test_session_hash_is_deterministic_16_hex() -> None:
    h1 = session_hash("340e107b-2cd3-4c7e-9948-4facd5b4d12c")
    h2 = session_hash("340e107b-2cd3-4c7e-9948-4facd5b4d12c")
    assert h1 == h2
    assert len(h1) == 16
    assert all(c in "0123456789abcdef" for c in h1)


def test_append_event_and_tail_last_event(tmp_path: Path) -> None:
    events = tmp_path / "events.jsonl"
    append_event(events, "run_1", "run_created", {"status": "in_progress", "title": None})
    append_event(events, "run_1", "run_closed", {"status": "completed", "reason": "done"})

    last = last_jsonl_event(events)

    assert last is not None
    assert last["type"] == "run_closed"
    assert last["payload"]["reason"] == "done"
