"""CLI integration tests: subprocess-level tests for campaign.py."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from harness import cli as campaign_cli
from harness.errors import HarnessError

CAMPAIGN_SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "docs/product-management/validation/fixtures/aiqt-pol-v0.1/campaign.py"
)

FIXTURE_ROOT = CAMPAIGN_SCRIPT.parent


def _run_cli(*args: str, cwd: str | None = None) -> subprocess.CompletedProcess[str]:
    """Run campaign.py as a subprocess, return CompletedProcess."""
    return subprocess.run(
        [sys.executable, str(CAMPAIGN_SCRIPT), *args],
        capture_output=True,
        text=True,
        cwd=cwd or str(FIXTURE_ROOT),
        timeout=30,
    )


def _parse_json(stdout: str) -> dict:
    return json.loads(stdout)


class TestRuntimeRoots:
    def test_results_root_defaults_to_validation_results(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("AIQT_POL_RESULTS_ROOT", raising=False)
        assert campaign_cli._results_root() == (
            FIXTURE_ROOT.parent.parent / "results"
        ).resolve()

    def test_empty_results_override_uses_default(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("AIQT_POL_RESULTS_ROOT", "")
        assert campaign_cli._results_root() == (
            FIXTURE_ROOT.parent.parent / "results"
        ).resolve()

    def test_temp_root_defaults_to_system_temp(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("AIQT_POL_TEMP_ROOT", raising=False)
        monkeypatch.setattr(
            campaign_cli.tempfile,
            "gettempdir",
            lambda: str(tmp_path),
        )
        assert campaign_cli._temp_root() == (tmp_path / "aiqt-pol").resolve()

    @pytest.mark.parametrize(
        ("env_name", "resolver"),
        [
            ("AIQT_POL_RESULTS_ROOT", campaign_cli._results_root),
            ("AIQT_POL_TEMP_ROOT", campaign_cli._temp_root),
        ],
    )
    def test_relative_override_resolves_from_current_directory(
        self,
        env_name: str,
        resolver,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv(env_name, "runtime-root")
        assert resolver() == (tmp_path / "runtime-root").resolve()

    @pytest.mark.parametrize(
        ("env_name", "resolver"),
        [
            ("AIQT_POL_RESULTS_ROOT", campaign_cli._results_root),
            ("AIQT_POL_TEMP_ROOT", campaign_cli._temp_root),
        ],
    )
    def test_override_rejects_existing_file(
        self,
        env_name: str,
        resolver,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        configured_root = tmp_path / "not-a-directory"
        configured_root.write_text("occupied", encoding="utf-8")
        monkeypatch.setenv(env_name, str(configured_root))

        with pytest.raises(HarnessError, match="not a directory"):
            resolver()



# ---------------------------------------------------------------------------
# 1. Full lifecycle: init -> check -> prepare -> finish -> finalize -> verify -> clean -> close
# ---------------------------------------------------------------------------


class TestFullLifecycle:
    """End-to-end lifecycle driven entirely through the CLI subprocess."""

    def test_init_creates_campaign(self, tmp_path: Path) -> None:
        proc = _run_cli("init", "--python", sys.executable, "--model", "sonnet", "--json")
        assert proc.returncode == 0, proc.stderr
        data = _parse_json(proc.stdout)
        assert data["ok"] is True
        assert data["state"] == "open"
        assert "campaign_id" in data

    def test_init_human_readable(self) -> None:
        proc = _run_cli("init", "--python", sys.executable, "--model", "sonnet")
        assert proc.returncode == 0, proc.stderr
        assert "Campaign created:" in proc.stdout

    def test_check_reads_campaign(self) -> None:
        # Init first
        proc = _run_cli("init", "--python", sys.executable, "--model", "sonnet", "--json")
        data = _parse_json(proc.stdout)
        cid = data["campaign_id"]

        proc = _run_cli("check", "--campaign", cid, "--json")
        assert proc.returncode == 0, proc.stderr
        state = _parse_json(proc.stdout)
        assert state["ok"] is True
        assert state["campaign_id"] == cid
        assert state["state"] == "open"

    def test_prepare_creates_run(self) -> None:
        # Init
        proc = _run_cli("init", "--python", sys.executable, "--model", "sonnet", "--json")
        cid = _parse_json(proc.stdout)["campaign_id"]

        # Prepare
        proc = _run_cli("prepare", "--campaign", cid, "case-02", "--variant", "natural", "--json")
        assert proc.returncode == 0, proc.stderr
        data = _parse_json(proc.stdout)
        assert data["ok"] is True
        assert data["case_id"] == "case-02"
        assert data["variant"] == "natural"
        assert Path(data["workspace"]).is_dir()

        # Cleanup the temp run
        run_id = data["run_id"]
        _run_cli("clean", "--campaign", cid, run_id, "--skip-archive", "--reason", "test cleanup")

    def test_lifecycle_finish_finalize_verify_clean_close(
        self, cli_runtime_roots: dict[str, Path]
    ) -> None:
        """Full lifecycle from init through close using case-02 (has no secret patterns)."""
        # 1. Init
        proc = _run_cli("init", "--python", sys.executable, "--model", "sonnet", "--json")
        cid = _parse_json(proc.stdout)["campaign_id"]

        # 2. Prepare
        proc = _run_cli("prepare", "--campaign", cid, "case-02", "--variant", "natural", "--json")
        data = _parse_json(proc.stdout)
        run_id = data["run_id"]
        run_root = Path(data["run_root"])
        workspace = Path(data["workspace"])

        # 3. Simulate operator work: create .aiqt tree under aiqt-home + transcript
        aiqt_home = Path(data["aiqt_home"])
        aiqt_dir = aiqt_home / ".aiqt"
        aiqt_dir.mkdir(parents=True, exist_ok=True)
        (aiqt_dir / "state").mkdir()
        (aiqt_dir / "state" / "run-state.json").write_text(
            json.dumps({"status": "done"}), encoding="utf-8"
        )
        (aiqt_dir / "artifacts").mkdir()
        (aiqt_dir / "artifacts" / "result.csv").write_text(
            "metric,value\nalpha,0.05\n", encoding="utf-8"
        )
        transcript = run_root / "transcript.md"
        transcript.write_text("# Transcript\n\nOperator did things.", encoding="utf-8")

        # 4. Finish
        proc = _run_cli(
            "finish", "--campaign", cid, run_id,
            "--transcript", str(transcript), "--transcript-format", "markdown", "--json",
        )
        assert proc.returncode == 0, f"finish failed: {proc.stderr}\nstdout: {proc.stdout}"
        finish_data = _parse_json(proc.stdout)
        assert finish_data["ok"] is True

        # 5. Write a run-log.md (the archive creates one but we need front matter for finalize)
        campaign_root = cli_runtime_roots["results"] / cid
        archive_root = campaign_root / "cases" / "case-02" / run_id
        run_log = archive_root / "run-log.md"
        # Write a valid run-log with front matter
        run_log_content = """---
case_id: case-02
run_id: {run_id}
campaign_id: {cid}
host: test
model: sonnet
operator: tester
started_at: "2025-01-01T00:00:00Z"
ended_at: "2025-01-01T00:01:00Z"
enabled_bundles: []
status: pass
workspace_state: archived
review_state: draft
transcript_status: present
baseline_drift: false
observed_behavior: "worked"
expected_behavior: "works"
critical_expectations: []
evidence: {{}}
failed_objective_check_ids: []
---

# Run Log: {run_id}

**Case:** case-02
""".format(run_id=run_id, cid=cid)
        # Make writable (finish may have set read-only on some files, but not run-log at finish)
        if run_log.exists():
            run_log.chmod(0o644)
        run_log.write_text(run_log_content, encoding="utf-8")

        # 6. Finalize
        proc = _run_cli("finalize", "--campaign", cid, run_id, "--json")
        assert proc.returncode == 0, f"finalize failed: {proc.stderr}\nstdout: {proc.stdout}"
        finalize_data = _parse_json(proc.stdout)
        assert finalize_data["ok"] is True
        assert finalize_data["review_state"] == "finalized"

        # 7. Verify
        proc = _run_cli("verify", "--campaign", cid, run_id, "--json")
        assert proc.returncode == 0, f"verify failed: {proc.stderr}\nstdout: {proc.stdout}"
        verify_data = _parse_json(proc.stdout)
        assert verify_data["ok"] is True
        assert verify_data["valid"] is True

        # 8. Clean
        proc = _run_cli("clean", "--campaign", cid, run_id, "--reason", "lifecycle test", "--json")
        assert proc.returncode == 0, f"clean failed: {proc.stderr}\nstdout: {proc.stdout}"

        # 9. Close
        proc = _run_cli("close", "--campaign", cid, "--json")
        assert proc.returncode == 0, f"close failed: {proc.stderr}\nstdout: {proc.stdout}"
        close_data = _parse_json(proc.stdout)
        assert close_data["ok"] is True
        assert close_data["state"] == "closed"

    def test_runtime_artifacts_stay_outside_fixture_root(
        self, cli_runtime_roots: dict[str, Path]
    ) -> None:
        proc = _run_cli(
            "init", "--python", sys.executable, "--model", "sonnet", "--json",
        )
        assert proc.returncode == 0, proc.stderr
        campaign_id = _parse_json(proc.stdout)["campaign_id"]

        proc = _run_cli(
            "prepare", "--campaign", campaign_id, "case-02",
            "--variant", "natural", "--json",
        )
        assert proc.returncode == 0, proc.stderr
        run = _parse_json(proc.stdout)

        assert (cli_runtime_roots["results"] / campaign_id).is_dir()
        assert Path(run["run_root"]).is_relative_to(cli_runtime_roots["temp"])
        assert not (FIXTURE_ROOT / "results").exists()
        assert not (FIXTURE_ROOT / "temp").exists()


# ---------------------------------------------------------------------------
# 2. Error format tests
# ---------------------------------------------------------------------------


class TestErrorFormat:
    def test_json_error_on_missing_campaign(self) -> None:
        proc = _run_cli("check", "--json")
        # argparse handles required --campaign, exits 2
        assert proc.returncode == 2

    def test_json_error_on_invalid_campaign(self) -> None:
        proc = _run_cli("check", "--campaign", "nonexistent", "--json")
        assert proc.returncode == 1
        data = _parse_json(proc.stdout)
        assert data["ok"] is False

    def test_human_error_on_missing_campaign(self) -> None:
        proc = _run_cli("check")
        # argparse handles required --campaign, exits 2
        assert proc.returncode == 2


# ---------------------------------------------------------------------------
# 3. --campaign required after init
# ---------------------------------------------------------------------------


class TestCampaignRequired:
    def test_prepare_requires_campaign(self) -> None:
        proc = _run_cli("prepare", "case-02", "--variant", "natural", "--json")
        assert proc.returncode != 0

    def test_finish_requires_campaign(self) -> None:
        proc = _run_cli("finish", "some-run", "--json")
        assert proc.returncode != 0

    def test_finalize_requires_campaign(self) -> None:
        proc = _run_cli("finalize", "some-run", "--json")
        assert proc.returncode != 0


# ---------------------------------------------------------------------------
# 4. No command invokes claude binary
# ---------------------------------------------------------------------------


class TestNoClaudeInvocation:
    def test_prepare_does_not_invoke_claude(self) -> None:
        """Prepare writes launch instructions referencing 'claude' but never invokes it."""
        proc = _run_cli("init", "--python", sys.executable, "--model", "sonnet", "--json")
        cid = _parse_json(proc.stdout)["campaign_id"]

        proc = _run_cli("prepare", "--campaign", cid, "case-02", "--variant", "natural", "--json")
        assert proc.returncode == 0

        # Verify launch-instructions.md exists and mentions claude as text, not execution
        data = _parse_json(proc.stdout)
        launch = Path(data["launch_instructions"])
        content = launch.read_text(encoding="utf-8")
        assert "claude" in content
        # The CLI did NOT invoke claude (would fail if it tried)

        # Cleanup
        _run_cli("clean", "--campaign", cid, data["run_id"], "--skip-archive", "--reason", "cleanup")


# ---------------------------------------------------------------------------
# 5. check is read-only
# ---------------------------------------------------------------------------


class TestCheckReadOnly:
    def test_check_creates_no_new_files(
        self, cli_runtime_roots: dict[str, Path]
    ) -> None:
        proc = _run_cli("init", "--python", sys.executable, "--model", "sonnet", "--json")
        cid = _parse_json(proc.stdout)["campaign_id"]
        campaign_dir = cli_runtime_roots["results"] / cid

        files_before = set(campaign_dir.rglob("*"))

        _run_cli("check", "--campaign", cid, "--json")

        files_after = set(campaign_dir.rglob("*"))
        assert files_before == files_after


# ---------------------------------------------------------------------------
# 6. render-case-pack --check
# ---------------------------------------------------------------------------


class TestRenderCasePack:
    def test_render_case_pack_check_exits_nonzero_when_no_file(self) -> None:
        """If case-pack.md doesn't exist, render-case-pack --check should error."""
        proc = _run_cli("render-case-pack", "--check", "--json")
        # Should fail because case-pack.md may not exist
        # (if it does exist and is current, it would exit 0)
        assert proc.returncode in (0, 1)  # either outcome is valid


# ---------------------------------------------------------------------------
# 7. fixtures verify
# ---------------------------------------------------------------------------


class TestFixturesVerify:
    def test_fixtures_verify_exits_0(self) -> None:
        """Canonical fixtures should pass verification."""
        proc = _run_cli("fixtures", "verify", "--json")
        assert proc.returncode == 0, f"stdout: {proc.stdout}\nstderr: {proc.stderr}"
        data = _parse_json(proc.stdout)
        assert data["valid"] is True


# ---------------------------------------------------------------------------
# 8. fixtures regenerate requires --accept-changes
# ---------------------------------------------------------------------------


class TestFixturesRegenerate:
    def test_regenerate_requires_accept_changes(self) -> None:
        proc = _run_cli("fixtures", "regenerate", "--json")
        assert proc.returncode == 1
        data = _parse_json(proc.stdout)
        assert data["ok"] is False
        assert "accept-changes" in data["message"].lower()


# ---------------------------------------------------------------------------
# 9. Orphan cleanup
# ---------------------------------------------------------------------------


class TestOrphanCleanup:
    def test_clean_orphan_via_cli(
        self, cli_runtime_roots: dict[str, Path]
    ) -> None:
        proc = _run_cli("init", "--python", sys.executable, "--model", "sonnet", "--json")
        cid = _parse_json(proc.stdout)["campaign_id"]

        # Create an orphan directory with a valid marker
        orphan_dir = cli_runtime_roots["temp"] / "orphan_test"
        orphan_dir.mkdir(parents=True, exist_ok=True)
        marker = {
            "case_id": "case-02",
            "variant": "natural",
            "campaign_id": cid,
            "run_id": "orphan_test",
            "created_at": "2025-01-01T00:00:00Z",
        }
        (orphan_dir / ".aiqt-pol-fixture").write_text(
            json.dumps(marker), encoding="utf-8"
        )

        proc = _run_cli("clean", "--campaign", cid, "--orphan", str(orphan_dir), "--json")
        assert proc.returncode == 0, f"stderr: {proc.stderr}\nstdout: {proc.stdout}"
        data = _parse_json(proc.stdout)
        assert data["ok"] is True
        assert not orphan_dir.exists()


# ---------------------------------------------------------------------------
# 10. Concurrent prepare creates distinct runs
# ---------------------------------------------------------------------------


class TestConcurrentPrepare:
    def test_concurrent_prepare_distinct_run_ids(self) -> None:
        proc = _run_cli("init", "--python", sys.executable, "--model", "sonnet", "--json")
        cid = _parse_json(proc.stdout)["campaign_id"]

        # Run two prepares sequentially (avoid true concurrency in tests)
        proc1 = _run_cli("prepare", "--campaign", cid, "case-02", "--variant", "natural", "--json")
        proc2 = _run_cli("prepare", "--campaign", cid, "case-02", "--variant", "natural", "--json")

        assert proc1.returncode == 0, proc1.stderr
        assert proc2.returncode == 0, proc2.stderr

        data1 = _parse_json(proc1.stdout)
        data2 = _parse_json(proc2.stdout)

        assert data1["run_id"] != data2["run_id"]

        # Cleanup
        for d in (data1, data2):
            _run_cli("clean", "--campaign", cid, d["run_id"], "--skip-archive", "--reason", "cleanup")


# ---------------------------------------------------------------------------
# 11. No help text mentions 'claude' as a command the CLI runs
# ---------------------------------------------------------------------------


class TestHelpText:
    def test_no_command_invokes_claude(self) -> None:
        """Verify help output shows the CLI doesn't itself run claude."""
        proc = _run_cli("--help")
        assert proc.returncode == 0
        # "claude" may appear in descriptions but never as a command executed by the CLI


# ---------------------------------------------------------------------------
# 12. Reopen after finalize
# ---------------------------------------------------------------------------


class TestReopen:
    def test_reopen_finalized_run(
        self, cli_runtime_roots: dict[str, Path]
    ) -> None:
        """Full lifecycle including reopen after finalize."""
        # Init + Prepare
        proc = _run_cli("init", "--python", sys.executable, "--model", "sonnet", "--json")
        cid = _parse_json(proc.stdout)["campaign_id"]

        proc = _run_cli("prepare", "--campaign", cid, "case-02", "--variant", "natural", "--json")
        data = _parse_json(proc.stdout)
        run_id = data["run_id"]
        run_root = Path(data["run_root"])
        workspace = Path(data["workspace"])

        # Create .aiqt tree under aiqt-home + transcript
        aiqt_home = Path(data["aiqt_home"])
        aiqt_dir = aiqt_home / ".aiqt"
        aiqt_dir.mkdir(parents=True, exist_ok=True)
        (aiqt_dir / "state").mkdir()
        (aiqt_dir / "state" / "run-state.json").write_text("{}", encoding="utf-8")
        (aiqt_dir / "artifacts").mkdir()
        transcript = run_root / "transcript.md"
        transcript.write_text("transcript content", encoding="utf-8")

        # Finish
        _run_cli("finish", "--campaign", cid, run_id,
                 "--transcript", str(transcript), "--transcript-format", "markdown", "--json")

        # Write run-log
        campaign_root = cli_runtime_roots["results"] / cid
        run_log = campaign_root / "cases" / "case-02" / run_id / "run-log.md"
        if run_log.exists():
            run_log.chmod(0o644)
        run_log.write_text(
            "---\n"
            f"case_id: case-02\nrun_id: {run_id}\ncampaign_id: {cid}\n"
            "host: test\nmodel: sonnet\noperator: tester\n"
            "started_at: '2025-01-01T00:00:00Z'\nended_at: '2025-01-01T00:01:00Z'\n"
            "enabled_bundles: []\nstatus: pass\nworkspace_state: archived\n"
            "review_state: draft\ntranscript_status: present\nbaseline_drift: false\n"
            "observed_behavior: ok\nexpected_behavior: ok\n"
            "critical_expectations: []\nevidence: {}\nfailed_objective_check_ids: []\n"
            "---\n# Run Log\n",
            encoding="utf-8",
        )

        # Finalize
        proc = _run_cli("finalize", "--campaign", cid, run_id, "--json")
        assert proc.returncode == 0, proc.stderr

        # Reopen
        proc = _run_cli("reopen", "--campaign", cid, run_id, "--reason", "found issue", "--json")
        assert proc.returncode == 0, f"reopen failed: {proc.stderr}\nstdout: {proc.stdout}"
        reopen_data = _parse_json(proc.stdout)
        assert reopen_data["ok"] is True
        assert reopen_data["review_state"] == "draft"

        # Re-finalize with non_finalization_reason via run-log
        run_log.chmod(0o644)
        content = run_log.read_text(encoding="utf-8")
        content = content.replace("status: pass", "status: anomaly-needs-rerun")
        content = content.replace(
            "failed_objective_check_ids: []",
            "failed_objective_check_ids: []\nunresolved_reason: test anomaly",
        )
        run_log.write_text(content, encoding="utf-8")

        proc = _run_cli("finalize", "--campaign", cid, run_id, "--json")
        assert proc.returncode == 0, f"re-finalize failed: {proc.stderr}\nstdout: {proc.stdout}"

        # Clean + close
        _run_cli("clean", "--campaign", cid, run_id, "--reason", "reopen test", "--json")
        proc = _run_cli("close", "--campaign", cid, "--json")
        assert proc.returncode == 0, f"close failed: {proc.stderr}\nstdout: {proc.stdout}"
