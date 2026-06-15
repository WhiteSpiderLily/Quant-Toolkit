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

    result = run_cli(
        env,
        tmp_path,
        "install",
        "--platform",
        "codex",
        "--bundle",
        "signal-researcher",
    )

    assert result.returncode == 0, result.stderr
    executor = home / ".codex/agents/aiqt-signal-research-executor.toml"
    reviewer = home / ".codex/agents/aiqt-signal-research-reviewer.toml"
    legacy = home / ".codex/agents/aiqt-signal-researcher.toml"
    assert executor.exists()
    assert reviewer.exists()
    assert not legacy.exists()

    skill_dir = home / ".agents/skills/aiqt-signal-researcher"
    assert (skill_dir / "signal-research/SKILL.md").exists()
    assert (skill_dir / "AIQT_MANAGED").exists()

    executor_text = executor.read_text(encoding="utf-8")
    reviewer_text = reviewer.read_text(encoding="utf-8")
    assert 'name = "signal-research-executor"' in executor_text
    assert "You are the AIQT Signal Research Executor." in executor_text
    assert 'name = "signal-research-reviewer"' in reviewer_text
    assert "You are the AIQT Signal Research Reviewer." in reviewer_text
    assert str(skill_dir / "signal-research/SKILL.md") in executor_text
    assert str(skill_dir / "signal-research/SKILL.md") in reviewer_text


def test_codex_portfolio_manager_bundle_writes_toml_and_selected_skills(tmp_path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["AIQT_HOME"] = str(tmp_path / "aiqt")

    result = run_cli(
        env,
        tmp_path,
        "install",
        "--platform",
        "codex",
        "--bundle",
        "portfolio-manager",
    )

    assert result.returncode == 0, result.stderr
    executor = home / ".codex/agents/aiqt-portfolio-manager-executor.toml"
    reviewer = home / ".codex/agents/aiqt-portfolio-manager-reviewer.toml"
    assert executor.exists()
    assert reviewer.exists()

    skill_dir = home / ".agents/skills/aiqt-portfolio-manager"
    assert (skill_dir / "portfolio-check/SKILL.md").exists()
    assert (skill_dir / "data-access/SKILL.md").exists()
    assert not (skill_dir / "quant-statistics/SKILL.md").exists()
    assert (skill_dir / "AIQT_MANAGED").exists()

    executor_text = executor.read_text(encoding="utf-8")
    reviewer_text = reviewer.read_text(encoding="utf-8")
    assert 'name = "portfolio-manager-executor"' in executor_text
    assert 'name = "portfolio-manager-reviewer"' in reviewer_text
    assert str(skill_dir / "portfolio-check/SKILL.md") in executor_text
    assert str(skill_dir / "data-access/SKILL.md") in executor_text
    assert str(skill_dir / "portfolio-check/SKILL.md") in reviewer_text
    assert str(skill_dir / "data-access/SKILL.md") in reviewer_text


def test_codex_install_removes_legacy_managed_bundle_agent(tmp_path) -> None:
    home = tmp_path / "home"
    legacy = home / ".codex/agents/aiqt-signal-researcher.toml"
    legacy.parent.mkdir(parents=True)
    legacy.write_text(
        'name = "aiqt-signal-researcher"\n'
        '[aiqt]\nmanaged = true\nbundle = "signal-researcher"\n',
        encoding="utf-8",
    )
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["AIQT_HOME"] = str(tmp_path / "aiqt")

    result = run_cli(
        env, tmp_path, "install", "--platform", "codex", "--bundle", "signal-researcher"
    )

    assert result.returncode == 0, result.stderr
    assert not legacy.exists()


def test_codex_install_preserves_unmanaged_agent_file(tmp_path) -> None:
    home = tmp_path / "home"
    unmanaged = home / ".codex/agents/aiqt-custom.toml"
    unmanaged.parent.mkdir(parents=True)
    unmanaged.write_text('name = "custom"\n', encoding="utf-8")
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["AIQT_HOME"] = str(tmp_path / "aiqt")

    result = run_cli(
        env, tmp_path, "install", "--platform", "codex", "--bundle", "signal-researcher"
    )

    assert result.returncode == 0, result.stderr
    assert unmanaged.read_text(encoding="utf-8") == 'name = "custom"\n'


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
    assert not (home / ".codex/agents/aiqt-signal-research-executor.toml").exists()
    assert not (home / ".codex/agents/aiqt-signal-research-reviewer.toml").exists()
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
