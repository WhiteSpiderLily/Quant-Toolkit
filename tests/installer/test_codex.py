from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def run_cli(env: dict[str, str], cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "ai_quant_toolkit", *args],
        text=True,
        capture_output=True,
        check=False,
        env=env,
        cwd=cwd,
    )


def test_codex_user_agent_bundle_writes_toml_skills_and_marker(tmp_path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["AIQT_HOME"] = str(tmp_path / "aiqt")
    result = run_cli(env, tmp_path, "install", "--platform", "codex", "--bundle", "signal-researcher")
    assert result.returncode == 0, result.stderr
    assert (home / ".codex/agents/aiqt-signal-researcher.toml").exists()
    skill_dir = home / ".agents/skills/aiqt-signal-researcher"
    assert (skill_dir / "signal-research/SKILL.md").exists()
    assert (skill_dir / "AIQT_MANAGED").exists()
    toml = (home / ".codex/agents/aiqt-signal-researcher.toml").read_text(encoding="utf-8")
    assert "[[skills.config]]" in toml
    assert str(skill_dir / "signal-research/SKILL.md") in toml


def test_codex_vertical_bundle_writes_only_skills(tmp_path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["AIQT_HOME"] = str(tmp_path / "aiqt")
    result = run_cli(env, tmp_path, "install", "--platform", "codex", "--bundle", "signal-research")
    assert result.returncode == 0, result.stderr
    assert not (home / ".codex/agents/aiqt-signal-research.toml").exists()
    assert (home / ".agents/skills/aiqt-signal-research/AIQT_MANAGED").exists()


def test_codex_project_scope_hard_fails_when_relative_paths_unverified(tmp_path) -> None:
    env = os.environ.copy()
    env["AIQT_HOME"] = str(tmp_path / "aiqt")
    result = run_cli(env, tmp_path, "install", "--platform", "codex", "--bundle", "signal-researcher", "--scope", "project")
    assert result.returncode != 0
    assert "Codex project scope requires verified relative skills.config paths" in result.stderr


def test_codex_uninstall_deletes_managed_targets(tmp_path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["AIQT_HOME"] = str(tmp_path / "aiqt")
    install = run_cli(env, tmp_path, "install", "--platform", "codex", "--bundle", "signal-researcher")
    assert install.returncode == 0, install.stderr
    uninstall = run_cli(env, tmp_path, "uninstall", "--platform", "codex", "--bundle", "signal-researcher")
    assert uninstall.returncode == 0, uninstall.stderr
    assert not (home / ".codex/agents/aiqt-signal-researcher.toml").exists()
    assert not (home / ".agents/skills/aiqt-signal-researcher").exists()


def test_codex_uninstall_vertical_bundle_removes_skills(tmp_path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["AIQT_HOME"] = str(tmp_path / "aiqt")
    install = run_cli(env, tmp_path, "install", "--platform", "codex", "--bundle", "signal-research")
    assert install.returncode == 0, install.stderr
    assert (home / ".agents/skills/aiqt-signal-research/AIQT_MANAGED").exists()

    uninstall = run_cli(env, tmp_path, "uninstall", "--platform", "codex", "--bundle", "signal-research")
    assert uninstall.returncode == 0, uninstall.stderr
    assert not (home / ".agents/skills/aiqt-signal-research").exists()
