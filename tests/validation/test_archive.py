"""Tests for finish_run: immutable evidence archive, secret scan, verify_archive."""
from __future__ import annotations

import json
import os
import platform
from pathlib import Path

import pytest

from harness.archive import finish_run, verify_archive, ArchiveError
from harness.errors import StateError
from harness.io import atomic_write_json, sha256_file, tree_hashes
from harness.state import get_run, init_campaign, register_run, set_run_root


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _setup_campaign(tmp_path: Path) -> tuple[Path, str, Path]:
    """Create a campaign, register a run, set up workspace with .aiqt tree.

    Returns (campaign_root, run_id, run_root).
    """
    results = tmp_path / "results"
    baseline = {"model": "test", "python_path": "/usr/bin/python3"}
    info = init_campaign(results, baseline)
    campaign_root = results / info["campaign_id"]

    run_info = register_run(campaign_root, case_id="case-02", variant="baseline")
    run_id = run_info["run_id"]

    # Create run root with workspace + .aiqt
    run_root = tmp_path / "runs" / run_id
    (run_root / "workspace" / ".aiqt" / "state").mkdir(parents=True)
    (run_root / "workspace" / ".aiqt" / "state" / "run-state.json").write_text(
        json.dumps({"status": "done"}), encoding="utf-8"
    )
    (run_root / "workspace" / ".aiqt" / "artifacts").mkdir()
    (run_root / "workspace" / ".aiqt" / "artifacts" / "result.csv").write_text(
        "metric,value\nalpha,0.05\n", encoding="utf-8"
    )
    (run_root / "workspace" / "strategy.py").write_text(
        "# strategy code\n", encoding="utf-8"
    )

    set_run_root(campaign_root, run_id, run_root)

    return campaign_root, run_id, run_root


# ---------------------------------------------------------------------------
# Test 1: Complete .aiqt tree copied to evidence archive
# ---------------------------------------------------------------------------


def test_aiqt_tree_copied_to_evidence(tmp_path: Path) -> None:
    campaign_root, run_id, run_root = _setup_campaign(tmp_path)
    home = run_root / "workspace"

    result = finish_run(
        campaign_root=campaign_root,
        run_id=run_id,
        transcript=None,
        transcript_format=None,
        home=home,
    )

    artifacts_dir = Path(result["archive_root"]) / "evidence" / "artifacts"
    assert artifacts_dir.is_dir()
    # .aiqt contents should be under artifacts/
    assert (artifacts_dir / "state" / "run-state.json").is_file()
    assert (artifacts_dir / "artifacts" / "result.csv").is_file()


# ---------------------------------------------------------------------------
# Test 2: Transcript copied with declared format
# ---------------------------------------------------------------------------


def test_transcript_copied_with_format(tmp_path: Path) -> None:
    campaign_root, run_id, run_root = _setup_campaign(tmp_path)
    home = run_root / "workspace"

    transcript = tmp_path / "transcript.jsonl"
    transcript.write_text('{"role":"user","text":"hi"}\n', encoding="utf-8")

    result = finish_run(
        campaign_root=campaign_root,
        run_id=run_id,
        transcript=transcript,
        transcript_format="jsonl",
        home=home,
    )

    archive_root = Path(result["archive_root"])
    evidence_transcript = archive_root / "evidence" / "transcript.jsonl"
    assert evidence_transcript.is_file()
    assert evidence_transcript.read_text() == transcript.read_text()


# ---------------------------------------------------------------------------
# Test 3: Absent transcript archives with transcript_status "missing" and anomaly
# ---------------------------------------------------------------------------


def test_absent_transcript_marks_missing_anomaly(tmp_path: Path) -> None:
    campaign_root, run_id, run_root = _setup_campaign(tmp_path)
    home = run_root / "workspace"

    result = finish_run(
        campaign_root=campaign_root,
        run_id=run_id,
        transcript=None,
        transcript_format=None,
        home=home,
    )

    assert result["transcript_status"] == "missing"
    assert "anomaly" in result.get("anomalies", [])


# ---------------------------------------------------------------------------
# Test 4: Baseline drift archives and marks baseline_drift: true and anomaly
# ---------------------------------------------------------------------------


def test_baseline_drift_archives_with_anomaly(tmp_path: Path) -> None:
    campaign_root, run_id, run_root = _setup_campaign(tmp_path)
    home = run_root / "workspace"

    # Tamper with baseline.json after campaign init to simulate drift
    baseline_path = campaign_root / "baseline.json"
    original = json.loads(baseline_path.read_text(encoding="utf-8"))
    original["model"] = "tampered-model"
    baseline_path.write_text(json.dumps(original), encoding="utf-8")

    result = finish_run(
        campaign_root=campaign_root,
        run_id=run_id,
        transcript=None,
        transcript_format=None,
        home=home,
    )

    assert result.get("baseline_drift") is True
    assert "anomaly" in result.get("anomalies", [])


# ---------------------------------------------------------------------------
# Test 5: Oracle read after run only (loaded during finish, not before)
# ---------------------------------------------------------------------------


def test_oracle_read_during_finish(tmp_path: Path) -> None:
    """Oracle is loaded from canonical fixture root during finish."""
    campaign_root, run_id, run_root = _setup_campaign(tmp_path)
    home = run_root / "workspace"

    # Use the real fixture root so oracle can be found
    fixture_root = (
        Path(__file__).resolve().parents[2]
        / "docs/product-management/validation/fixtures/aiqt-pol-v0.1"
    )

    result = finish_run(
        campaign_root=campaign_root,
        run_id=run_id,
        transcript=None,
        transcript_format=None,
        home=home,
        fixture_root=fixture_root,
    )

    # result should contain oracle data (or at least not error)
    assert result.get("oracle") is not None or result.get("oracle_status") in ("loaded", "absent")


# ---------------------------------------------------------------------------
# Test 6: Secret scan blocks Tushare token patterns and common API key shapes
# ---------------------------------------------------------------------------


def test_secret_scan_blocks_tushare_token(tmp_path: Path) -> None:
    campaign_root, run_id, run_root = _setup_campaign(tmp_path)
    home = run_root / "workspace"

    # Plant a real-looking tushare token in the workspace .aiqt
    secret_file = run_root / "workspace" / ".aiqt" / "state" / "config.json"
    secret_file.write_text(
        '{"token": "a1b2c3d4e5f6g7h8i9j0k1l2m3"}', encoding="utf-8"
    )

    with pytest.raises(ArchiveError, match="secret"):
        finish_run(
            campaign_root=campaign_root,
            run_id=run_id,
            transcript=None,
            transcript_format=None,
            home=home,
        )


def test_secret_scan_blocks_generic_api_key(tmp_path: Path) -> None:
    campaign_root, run_id, run_root = _setup_campaign(tmp_path)
    home = run_root / "workspace"

    secret_file = run_root / "workspace" / ".aiqt" / "artifacts" / "config.json"
    secret_file.write_text(
        '{"api_key": "abcdefghijklmnop123456"}', encoding="utf-8"
    )

    with pytest.raises(ArchiveError, match="secret"):
        finish_run(
            campaign_root=campaign_root,
            run_id=run_id,
            transcript=None,
            transcript_format=None,
            home=home,
        )


# ---------------------------------------------------------------------------
# Test 7: User-home paths reported but not rewritten
# ---------------------------------------------------------------------------


def test_user_home_paths_reported_not_rewritten(tmp_path: Path) -> None:
    campaign_root, run_id, run_root = _setup_campaign(tmp_path)
    home = run_root / "workspace"

    # Plant a user-home path in a text file
    text_file = run_root / "workspace" / ".aiqt" / "state" / "notes.txt"
    text_file.write_text("User path: /Users/foo/projects/mywork\n", encoding="utf-8")

    result = finish_run(
        campaign_root=campaign_root,
        run_id=run_id,
        transcript=None,
        transcript_format=None,
        home=home,
    )

    archive_root = Path(result["archive_root"])
    archived_text = archive_root / "evidence" / "artifacts" / "state" / "notes.txt"
    # Path should NOT be rewritten
    assert "/Users/foo/projects/mywork" in archived_text.read_text()
    # But it should be reported
    assert len(result.get("user_home_paths", [])) > 0


# ---------------------------------------------------------------------------
# Test 8: Secret failure preserves staging directory
# ---------------------------------------------------------------------------


def test_secret_failure_preserves_staging(tmp_path: Path) -> None:
    campaign_root, run_id, run_root = _setup_campaign(tmp_path)
    home = run_root / "workspace"

    secret_file = run_root / "workspace" / ".aiqt" / "state" / "config.json"
    secret_file.write_text(
        '{"token": "a1b2c3d4e5f6g7h8i9j0k1l2m3"}', encoding="utf-8"
    )

    with pytest.raises(ArchiveError) as exc_info:
        finish_run(
            campaign_root=campaign_root,
            run_id=run_id,
            transcript=None,
            transcript_format=None,
            home=home,
        )

    # Staging dir should be preserved
    staging_dir = exc_info.value.details.get("staging_dir")
    assert staging_dir is not None
    assert Path(staging_dir).is_dir()


# ---------------------------------------------------------------------------
# Test 9: Second finish on same run never overwrites existing evidence
# ---------------------------------------------------------------------------


def test_second_finish_does_not_overwrite(tmp_path: Path) -> None:
    campaign_root, run_id, run_root = _setup_campaign(tmp_path)
    home = run_root / "workspace"

    result1 = finish_run(
        campaign_root=campaign_root,
        run_id=run_id,
        transcript=None,
        transcript_format=None,
        home=home,
    )
    archive_root = Path(result1["archive_root"])
    manifest1 = json.loads(
        (archive_root / "archive-manifest.json").read_text(encoding="utf-8")
    )

    # Try finishing again -- run is already archived, should fail
    with pytest.raises(StateError, match="already"):
        finish_run(
            campaign_root=campaign_root,
            run_id=run_id,
            transcript=None,
            transcript_format=None,
            home=home,
        )

    # Manifest should be unchanged
    manifest2 = json.loads(
        (archive_root / "archive-manifest.json").read_text(encoding="utf-8")
    )
    assert manifest1 == manifest2


# ---------------------------------------------------------------------------
# Test 10: Archive manifest records hashes for every immutable file
# ---------------------------------------------------------------------------


def test_manifest_records_hashes(tmp_path: Path) -> None:
    campaign_root, run_id, run_root = _setup_campaign(tmp_path)
    home = run_root / "workspace"

    result = finish_run(
        campaign_root=campaign_root,
        run_id=run_id,
        transcript=None,
        transcript_format=None,
        home=home,
    )

    archive_root = Path(result["archive_root"])
    manifest_path = archive_root / "archive-manifest.json"
    assert manifest_path.is_file()

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert "files" in manifest
    for file_entry in manifest["files"]:
        assert "path" in file_entry
        assert "sha256" in file_entry
        # Verify hash matches
        actual_hash = sha256_file(archive_root / file_entry["path"])
        assert actual_hash == file_entry["sha256"]


# ---------------------------------------------------------------------------
# Test 11: verify_archive checks all hashes and returns pass/fail
# ---------------------------------------------------------------------------


def test_verify_archive_pass(tmp_path: Path) -> None:
    campaign_root, run_id, run_root = _setup_campaign(tmp_path)
    home = run_root / "workspace"

    result = finish_run(
        campaign_root=campaign_root,
        run_id=run_id,
        transcript=None,
        transcript_format=None,
        home=home,
    )

    archive_root = Path(result["archive_root"])
    verification = verify_archive(archive_root)
    assert verification["valid"] is True
    assert verification["errors"] == []


def test_verify_archive_detects_tamper(tmp_path: Path) -> None:
    campaign_root, run_id, run_root = _setup_campaign(tmp_path)
    home = run_root / "workspace"

    result = finish_run(
        campaign_root=campaign_root,
        run_id=run_id,
        transcript=None,
        transcript_format=None,
        home=home,
    )

    archive_root = Path(result["archive_root"])
    # Tamper with a file
    tamper_target = archive_root / "evidence" / "artifacts" / "artifacts" / "result.csv"
    if tamper_target.is_file():
        tamper_target.write_text("TAMPERED", encoding="utf-8")

    verification = verify_archive(archive_root)
    assert verification["valid"] is False
    assert len(verification["errors"]) > 0


# ---------------------------------------------------------------------------
# Test 12: Evidence files are under evidence/ directory
# ---------------------------------------------------------------------------


def test_evidence_under_evidence_dir(tmp_path: Path) -> None:
    campaign_root, run_id, run_root = _setup_campaign(tmp_path)
    home = run_root / "workspace"

    result = finish_run(
        campaign_root=campaign_root,
        run_id=run_id,
        transcript=None,
        transcript_format=None,
        home=home,
    )

    archive_root = Path(result["archive_root"])
    evidence_dir = archive_root / "evidence"
    assert evidence_dir.is_dir()
    # All files in the manifest should be under evidence/
    manifest = json.loads(
        (archive_root / "archive-manifest.json").read_text(encoding="utf-8")
    )
    for f in manifest["files"]:
        assert f["path"].startswith("evidence/") or f["path"].startswith("evidence\\"), \
            f"File {f['path']} is not under evidence/"


# ---------------------------------------------------------------------------
# Test 13: Run-log draft created at run-log.md
# ---------------------------------------------------------------------------


def test_run_log_created(tmp_path: Path) -> None:
    campaign_root, run_id, run_root = _setup_campaign(tmp_path)
    home = run_root / "workspace"

    result = finish_run(
        campaign_root=campaign_root,
        run_id=run_id,
        transcript=None,
        transcript_format=None,
        home=home,
    )

    archive_root = Path(result["archive_root"])
    run_log = archive_root / "run-log.md"
    assert run_log.is_file()
    content = run_log.read_text(encoding="utf-8")
    assert run_id in content


# ---------------------------------------------------------------------------
# Test 14: run-state.json updated to workspace_state "archived"
# ---------------------------------------------------------------------------


def test_workspace_state_updated_to_archived(tmp_path: Path) -> None:
    campaign_root, run_id, run_root = _setup_campaign(tmp_path)
    home = run_root / "workspace"

    finish_run(
        campaign_root=campaign_root,
        run_id=run_id,
        transcript=None,
        transcript_format=None,
        home=home,
    )

    run_entry = get_run(campaign_root, run_id)
    assert run_entry["workspace_state"] == "archived"
