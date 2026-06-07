from __future__ import annotations

import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "sync-agent-skills.py"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def run_sync(repo: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(repo)],
        text=True,
        capture_output=True,
        check=False,
    )


def test_tree_hash_verifies_copied_agent_skill_matches_vertical_source(tmp_path: Path) -> None:
    write(
        tmp_path / "plugins/vertical-plugins/v1/skills/signal-research/SKILL.md",
        "vertical source\n",
    )
    write(
        tmp_path / "plugins/vertical-plugins/v1/skills/signal-research/nested/.meta",
        "metadata\n",
    )
    write(
        tmp_path / "plugins/agent-plugins/a1/agents/a1.md",
        "## Skills this agent uses\n\n`signal-research`\n",
    )

    result = run_sync(tmp_path)

    assert result.returncode == 0, result.stderr
    agent_skill = tmp_path / "plugins/agent-plugins/a1/skills/signal-research"
    assert (agent_skill / "SKILL.md").read_text(encoding="utf-8") == "vertical source\n"
    assert (agent_skill / "nested/.meta").read_text(encoding="utf-8") == "metadata\n"


def test_normal_sync_overwrites_stale_copy_and_creates_missing_skill(tmp_path: Path) -> None:
    write(
        tmp_path / "plugins/vertical-plugins/v1/skills/signal-research/SKILL.md",
        "signal vertical\n",
    )
    write(
        tmp_path / "plugins/vertical-plugins/v2/skills/quant-statistics/SKILL.md",
        "stats vertical\n",
    )
    write(
        tmp_path / "plugins/agent-plugins/a1/agents/a1.md",
        "## Skills this agent uses\n\n`signal-research` · `quant-statistics`\n",
    )
    write(
        tmp_path / "plugins/agent-plugins/a1/skills/signal-research/SKILL.md",
        "stale agent copy\n",
    )

    result = run_sync(tmp_path)

    assert result.returncode == 0, result.stderr
    assert "synced 2 skill dir(s) for 1 agent plugin(s)" in result.stdout
    assert (tmp_path / "plugins/agent-plugins/a1/skills/signal-research/SKILL.md").read_text(encoding="utf-8") == "signal vertical\n"
    assert (tmp_path / "plugins/agent-plugins/a1/skills/quant-statistics/SKILL.md").read_text(encoding="utf-8") == "stats vertical\n"


def test_orphan_bundled_skill_warns_and_is_removed(tmp_path: Path) -> None:
    write(
        tmp_path / "plugins/vertical-plugins/v1/skills/signal-research/SKILL.md",
        "signal vertical\n",
    )
    write(
        tmp_path / "plugins/agent-plugins/a1/agents/a1.md",
        "## Skills this agent uses\n\n`signal-research`\n",
    )
    write(
        tmp_path / "plugins/agent-plugins/a1/skills/old-skill/SKILL.md",
        "old\n",
    )

    result = run_sync(tmp_path)

    assert result.returncode == 0, result.stderr
    assert "WARN orphan bundled skill plugins/agent-plugins/a1/skills/old-skill not listed in manifest; removing" in result.stdout
    assert not (tmp_path / "plugins/agent-plugins/a1/skills/old-skill").exists()


def test_missing_vertical_source_hard_fails_before_mutation(tmp_path: Path) -> None:
    (tmp_path / "plugins/vertical-plugins").mkdir(parents=True)
    write(
        tmp_path / "plugins/agent-plugins/a1/agents/a1.md",
        "## Skills this agent uses\n\n`nonexistent-skill`\n",
    )
    write(
        tmp_path / "plugins/agent-plugins/a1/skills/keep-me/SKILL.md",
        "keep\n",
    )

    result = run_sync(tmp_path)

    assert result.returncode != 0
    assert "missing vertical source for skill 'nonexistent-skill'" in result.stderr
    assert (tmp_path / "plugins/agent-plugins/a1/skills/keep-me/SKILL.md").exists()


def test_duplicate_vertical_skill_identical_warns_and_succeeds(tmp_path: Path) -> None:
    write(
        tmp_path / "plugins/vertical-plugins/v1/skills/quant-statistics/SKILL.md",
        "same\n",
    )
    write(
        tmp_path / "plugins/vertical-plugins/v2/skills/quant-statistics/SKILL.md",
        "same\n",
    )
    write(
        tmp_path / "plugins/agent-plugins/a1/agents/a1.md",
        "## Skills this agent uses\n\n`quant-statistics`\n",
    )

    result = run_sync(tmp_path)

    assert result.returncode == 0, result.stderr
    assert "WARN duplicate skill 'quant-statistics' identical" in result.stdout
    assert "using" in result.stdout
    assert (tmp_path / "plugins/agent-plugins/a1/skills/quant-statistics/SKILL.md").read_text(encoding="utf-8") == "same\n"


def test_duplicate_vertical_skill_different_content_hard_fails(tmp_path: Path) -> None:
    write(
        tmp_path / "plugins/vertical-plugins/v1/skills/quant-statistics/SKILL.md",
        "first\n",
    )
    write(
        tmp_path / "plugins/vertical-plugins/v2/skills/quant-statistics/SKILL.md",
        "second\n",
    )
    write(
        tmp_path / "plugins/agent-plugins/a1/agents/a1.md",
        "## Skills this agent uses\n\n`quant-statistics`\n",
    )

    result = run_sync(tmp_path)

    assert result.returncode != 0
    assert "conflicting vertical skill 'quant-statistics'" in result.stderr
    assert "plugins/vertical-plugins/v1/skills/quant-statistics" in result.stderr
    assert "plugins/vertical-plugins/v2/skills/quant-statistics" in result.stderr
