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
