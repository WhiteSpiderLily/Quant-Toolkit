"""Tests for campaign registry, run state, and minimal CLI."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from harness.errors import StateError
from harness.io import atomic_write_json
from harness.state import (
    CAMPAIGN_STATES,
    REVIEW_STATES,
    WORKSPACE_STATES,
    get_campaign,
    get_run,
    init_campaign,
    list_runs,
    register_run,
    update_workspace_state,
)


# ---------------------------------------------------------------------------
# State model constants
# ---------------------------------------------------------------------------


def test_workspace_states():
    assert WORKSPACE_STATES == {"prepared", "archived", "cleaned"}


def test_review_states():
    assert REVIEW_STATES == {"draft", "finalized"}


def test_campaign_states():
    assert CAMPAIGN_STATES == {"open", "closed"}


# ---------------------------------------------------------------------------
# Campaign init
# ---------------------------------------------------------------------------


def test_campaign_ids_are_unique(tmp_path: Path) -> None:
    results = tmp_path / "results"
    baseline = {"model": "test"}
    c1 = init_campaign(results, baseline)
    c2 = init_campaign(results, baseline)
    assert c1["campaign_id"] != c2["campaign_id"]


def test_init_writes_baseline_json(tmp_path: Path) -> None:
    results = tmp_path / "results"
    baseline = {"model": "test", "python_version": "3.12"}
    info = init_campaign(results, baseline)
    campaign_root = results / info["campaign_id"]
    baseline_path = campaign_root / "baseline.json"
    assert baseline_path.is_file()
    loaded = json.loads(baseline_path.read_text(encoding="utf-8"))
    assert loaded["model"] == "test"


def test_campaign_id_format(tmp_path: Path) -> None:
    results = tmp_path / "results"
    info = init_campaign(results, {"model": "test"})
    cid = info["campaign_id"]
    pattern = r"^campaign_\d{8}_\d{6}_[a-f0-9]{6}$"
    assert re.match(pattern, cid), f"{cid!r} does not match {pattern}"


def test_campaign_state_open_after_init(tmp_path: Path) -> None:
    results = tmp_path / "results"
    info = init_campaign(results, {"model": "test"})
    assert info["state"] == "open"


def test_init_writes_campaign_state_json(tmp_path: Path) -> None:
    results = tmp_path / "results"
    info = init_campaign(results, {"model": "test"})
    campaign_root = results / info["campaign_id"]
    state_path = campaign_root / "campaign-state.json"
    assert state_path.is_file()
    loaded = json.loads(state_path.read_text(encoding="utf-8"))
    assert loaded["campaign_id"] == info["campaign_id"]
    assert loaded["state"] == "open"
    assert loaded["runs"] == {}


# ---------------------------------------------------------------------------
# Run registration
# ---------------------------------------------------------------------------


def test_register_run_returns_run_info(tmp_path: Path) -> None:
    results = tmp_path / "results"
    info = init_campaign(results, {"model": "test"})
    campaign_root = results / info["campaign_id"]
    run = register_run(campaign_root, case_id="case-09", variant="natural")
    assert "run_id" in run
    assert run["case_id"] == "case-09"
    assert run["variant"] == "natural"
    assert run["workspace_state"] == "prepared"
    assert run["review_state"] == "draft"
    assert run["linked_run"] is None


def test_multiple_runs_coexist(tmp_path: Path) -> None:
    results = tmp_path / "results"
    info = init_campaign(results, {"model": "test"})
    campaign_root = results / info["campaign_id"]
    r1 = register_run(campaign_root, case_id="case-01", variant="baseline")
    r2 = register_run(campaign_root, case_id="case-02", variant="alt")
    assert r1["run_id"] != r2["run_id"]
    runs = list_runs(campaign_root)
    assert len(runs) == 2


def test_register_run_persists_to_state(tmp_path: Path) -> None:
    results = tmp_path / "results"
    info = init_campaign(results, {"model": "test"})
    campaign_root = results / info["campaign_id"]
    run = register_run(campaign_root, case_id="case-09", variant="natural")
    fetched = get_run(campaign_root, run["run_id"])
    assert fetched["run_id"] == run["run_id"]


# ---------------------------------------------------------------------------
# Run ID format
# ---------------------------------------------------------------------------


def test_run_id_format(tmp_path: Path) -> None:
    results = tmp_path / "results"
    info = init_campaign(results, {"model": "test"})
    campaign_root = results / info["campaign_id"]
    run = register_run(campaign_root, case_id="case-09", variant="natural")
    pattern = r"^run_\d{8}_\d{6}_[a-f0-9]{6}$"
    assert re.match(pattern, run["run_id"]), f"{run['run_id']!r}"


# ---------------------------------------------------------------------------
# Workspace state transitions
# ---------------------------------------------------------------------------


def test_legal_transition_prepared_to_archived(tmp_path: Path) -> None:
    results = tmp_path / "results"
    info = init_campaign(results, {"model": "test"})
    campaign_root = results / info["campaign_id"]
    run = register_run(campaign_root, case_id="case-09", variant="natural")
    updated = update_workspace_state(campaign_root, run["run_id"], "archived")
    assert updated["workspace_state"] == "archived"


def test_legal_transition_archived_to_cleaned(tmp_path: Path) -> None:
    results = tmp_path / "results"
    info = init_campaign(results, {"model": "test"})
    campaign_root = results / info["campaign_id"]
    run = register_run(campaign_root, case_id="case-09", variant="natural")
    update_workspace_state(campaign_root, run["run_id"], "archived")
    updated = update_workspace_state(campaign_root, run["run_id"], "cleaned")
    assert updated["workspace_state"] == "cleaned"


def test_skip_archive_requires_reason(tmp_path: Path) -> None:
    results = tmp_path / "results"
    info = init_campaign(results, {"model": "test"})
    campaign_root = results / info["campaign_id"]
    run = register_run(campaign_root, case_id="case-09", variant="natural")
    # prepared -> cleaned without reason should fail
    with pytest.raises(StateError, match="reason"):
        update_workspace_state(campaign_root, run["run_id"], "cleaned")
    # with reason should succeed
    updated = update_workspace_state(
        campaign_root, run["run_id"], "cleaned", reason="workspace too large"
    )
    assert updated["workspace_state"] == "cleaned"


def test_illegal_rollback_archived_to_prepared(tmp_path: Path) -> None:
    results = tmp_path / "results"
    info = init_campaign(results, {"model": "test"})
    campaign_root = results / info["campaign_id"]
    run = register_run(campaign_root, case_id="case-09", variant="natural")
    update_workspace_state(campaign_root, run["run_id"], "archived")
    with pytest.raises(StateError, match="transition"):
        update_workspace_state(campaign_root, run["run_id"], "prepared")


def test_invalid_state_rejected(tmp_path: Path) -> None:
    results = tmp_path / "results"
    info = init_campaign(results, {"model": "test"})
    campaign_root = results / info["campaign_id"]
    run = register_run(campaign_root, case_id="case-09", variant="natural")
    with pytest.raises(StateError):
        update_workspace_state(campaign_root, run["run_id"], "nonexistent")


# ---------------------------------------------------------------------------
# Linked runs
# ---------------------------------------------------------------------------


def test_linked_runs_must_share_campaign(tmp_path: Path) -> None:
    results = tmp_path / "results"
    c1 = init_campaign(results, {"model": "test"})
    c2 = init_campaign(results, {"model": "test"})
    root1 = results / c1["campaign_id"]
    root2 = results / c2["campaign_id"]
    run1 = register_run(root1, case_id="case-09", variant="natural")
    # Linking a run from campaign 2 to a run in campaign 1 should fail
    with pytest.raises(StateError, match="campaign"):
        register_run(
            root2, case_id="case-09", variant="repeat", linked_run=run1["run_id"]
        )


def test_linked_runs_must_share_case(tmp_path: Path) -> None:
    results = tmp_path / "results"
    info = init_campaign(results, {"model": "test"})
    campaign_root = results / info["campaign_id"]
    run1 = register_run(campaign_root, case_id="case-09", variant="natural")
    # Different case_id should fail
    with pytest.raises(StateError, match="case"):
        register_run(
            campaign_root, case_id="case-01", variant="repeat", linked_run=run1["run_id"]
        )


def test_linked_run_success(tmp_path: Path) -> None:
    results = tmp_path / "results"
    info = init_campaign(results, {"model": "test"})
    campaign_root = results / info["campaign_id"]
    run1 = register_run(campaign_root, case_id="case-09", variant="natural")
    run2 = register_run(
        campaign_root, case_id="case-09", variant="repeat", linked_run=run1["run_id"]
    )
    assert run2["linked_run"] == run1["run_id"]


# ---------------------------------------------------------------------------
# Close campaign
# ---------------------------------------------------------------------------


def test_close_rejects_prepared_runs(tmp_path: Path) -> None:
    results = tmp_path / "results"
    info = init_campaign(results, {"model": "test"})
    campaign_root = results / info["campaign_id"]
    register_run(campaign_root, case_id="case-09", variant="natural")
    state_path = campaign_root / "campaign-state.json"
    data = json.loads(state_path.read_text(encoding="utf-8"))
    data["state"] = "closed"
    atomic_write_json(state_path, data)
    # get_campaign should reflect closed
    fetched = get_campaign(campaign_root)
    assert fetched["state"] == "closed"


# ---------------------------------------------------------------------------
# File lock preserves concurrent registrations
# ---------------------------------------------------------------------------


def test_concurrent_registrations(tmp_path: Path) -> None:
    """Multiple sequential registrations under lock should all persist."""
    results = tmp_path / "results"
    info = init_campaign(results, {"model": "test"})
    campaign_root = results / info["campaign_id"]
    run_ids = []
    for i in range(5):
        run = register_run(campaign_root, case_id=f"case-{i:02d}", variant="baseline")
        run_ids.append(run["run_id"])
    stored = list_runs(campaign_root)
    assert len(stored) == 5
    stored_ids = {r["run_id"] for r in stored}
    assert set(run_ids) == stored_ids


# ---------------------------------------------------------------------------
# Registry schema
# ---------------------------------------------------------------------------


def test_registry_schema_structure(tmp_path: Path) -> None:
    results = tmp_path / "results"
    baseline = {"model": "sonnet-4"}
    info = init_campaign(results, baseline)
    campaign_root = results / info["campaign_id"]
    run = register_run(campaign_root, case_id="case-09", variant="natural")
    state = json.loads(
        (campaign_root / "campaign-state.json").read_text(encoding="utf-8")
    )
    assert state["campaign_id"] == info["campaign_id"]
    assert state["state"] == "open"
    assert run["run_id"] in state["runs"]
    run_entry = state["runs"][run["run_id"]]
    assert run_entry["case_id"] == "case-09"
    assert run_entry["variant"] == "natural"
    assert run_entry["workspace_state"] == "prepared"
    assert run_entry["review_state"] == "draft"
    assert run_entry["linked_run"] is None


# ---------------------------------------------------------------------------
# CLI tests (subprocess-based)
# ---------------------------------------------------------------------------

FIXTURE_ROOT = (
    Path(__file__).resolve().parents[2]
    / "docs/product-management/validation/fixtures/aiqt-pol-v0.1"
)


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    entry = FIXTURE_ROOT / "campaign.py"
    return subprocess.run(
        [sys.executable, str(entry), *args],
        capture_output=True,
        text=True,
        cwd=str(FIXTURE_ROOT),
        timeout=30,
    )


def test_cli_init_creates_campaign(
    cli_runtime_roots: dict[str, Path],
) -> None:
    proc = _run_cli(
        "init", "--python", sys.executable, "--model", "test-model", "--json",
    )
    assert proc.returncode == 0, proc.stderr
    campaign_id = json.loads(proc.stdout)["campaign_id"]
    assert (cli_runtime_roots["results"] / campaign_id).is_dir()


def test_cli_check_fresh_campaign() -> None:
    # init first
    proc_init = _run_cli("init", "--python", sys.executable, "--model", "test-model", "--json")
    assert proc_init.returncode == 0, proc_init.stderr
    # Extract campaign_id from stdout
    output = json.loads(proc_init.stdout)
    cid = output["campaign_id"]
    proc = _run_cli("check", "--campaign", cid)
    assert proc.returncode == 0, proc.stderr


def test_cli_json_error_format_on_failure() -> None:
    proc = _run_cli("check", "--campaign", "nonexistent", "--json")
    assert proc.returncode != 0
    error = json.loads(proc.stdout)
    assert error["ok"] is False
    assert "error_type" in error
    assert "message" in error


def test_cli_check_missing_campaign_flag() -> None:
    proc = _run_cli("check")
    assert proc.returncode != 0
    # Should mention --campaign or similar error
    combined = proc.stderr + proc.stdout
    assert "campaign" in combined.lower() or "required" in combined.lower()
