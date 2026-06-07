from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path


def make_fake_claude(directory: Path, exit_code: int = 0) -> Path:
    script = directory / "claude"
    script.write_text(
        "#!/usr/bin/env python3\n"
        "from pathlib import Path\n"
        "import os, sys\n"
        "Path(os.environ['FAKE_CLAUDE_LOG']).write_text(' '.join(sys.argv[1:]) + '\\n', encoding='utf-8')\n"
        f"raise SystemExit({exit_code})\n",
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return script


def run_cli(env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "ai_quant_toolkit", *args],
        text=True,
        capture_output=True,
        check=False,
        env=env,
    )


def test_claude_dry_run_generates_marketplace_and_skips_subprocess(tmp_path) -> None:
    env = os.environ.copy()
    env["AIQT_HOME"] = str(tmp_path / "aiqt")
    result = run_cli(env, "install", "--platform", "claude-code", "--bundle", "signal-researcher", "--dry-run")
    assert result.returncode == 0, result.stderr
    assert "claude plugin marketplace add" in result.stdout
    marketplace_json = tmp_path / "aiqt/marketplace/.claude-plugin/marketplace.json"
    assert marketplace_json.exists()
    data = json.loads(marketplace_json.read_text(encoding="utf-8"))
    assert data["plugins"][0]["source"].startswith("./plugins/")
    assert "path" not in data["plugins"][0]


def test_claude_install_missing_cli_fails_after_marketplace_generation(tmp_path) -> None:
    env = os.environ.copy()
    env["AIQT_HOME"] = str(tmp_path / "aiqt")
    env["PATH"] = str(tmp_path / "empty-bin")
    Path(env["PATH"]).mkdir()
    result = run_cli(env, "install", "--platform", "claude-code", "--bundle", "signal-researcher")
    assert result.returncode != 0
    assert "claude command not found" in result.stderr
    assert (tmp_path / "aiqt/marketplace/.claude-plugin/marketplace.json").exists()


def test_claude_install_calls_platform_commands(tmp_path) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "claude.log"
    make_fake_claude(bin_dir)
    env = os.environ.copy()
    env["AIQT_HOME"] = str(tmp_path / "aiqt")
    env["FAKE_CLAUDE_LOG"] = str(log)
    env["PATH"] = f"{bin_dir}{os.pathsep}{env['PATH']}"
    result = run_cli(env, "install", "--platform", "claude-code", "--bundle", "signal-researcher")
    assert result.returncode == 0, result.stderr
    assert "plugin install aiqt-signal-researcher@aiqt -s user" in log.read_text(encoding="utf-8")


def test_claude_install_subprocess_failure_reports_stderr(tmp_path) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "claude.log"
    make_fake_claude(bin_dir, exit_code=7)
    env = os.environ.copy()
    env["AIQT_HOME"] = str(tmp_path / "aiqt")
    env["FAKE_CLAUDE_LOG"] = str(log)
    env["PATH"] = f"{bin_dir}{os.pathsep}{env['PATH']}"
    result = run_cli(env, "install", "--platform", "claude-code", "--bundle", "signal-researcher")
    assert result.returncode != 0
    assert "failed command" in result.stderr
    assert (tmp_path / "aiqt/marketplace").exists()


def test_claude_uninstall_calls_platform_command(tmp_path) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "claude.log"
    make_fake_claude(bin_dir)
    env = os.environ.copy()
    env["AIQT_HOME"] = str(tmp_path / "aiqt")
    env["FAKE_CLAUDE_LOG"] = str(log)
    env["PATH"] = f"{bin_dir}{os.pathsep}{env['PATH']}"
    result = run_cli(env, "uninstall", "--platform", "claude-code", "--bundle", "signal-researcher")
    assert result.returncode == 0, result.stderr
    assert "plugin uninstall aiqt-signal-researcher -s user" in log.read_text(encoding="utf-8")
