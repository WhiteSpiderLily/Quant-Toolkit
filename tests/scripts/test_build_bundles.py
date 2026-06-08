from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "build-bundles.py"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def run_build(repo: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(repo)],
        text=True,
        capture_output=True,
        check=False,
    )


def test_build_bundles_syncs_agent_skills_and_package_resources(tmp_path: Path) -> None:
    write(
        tmp_path / "src/ai_quant_toolkit/__init__.py",
        '__version__ = "0.1.0"\n',
    )
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md",
        "signal vertical\n",
    )
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/factor-research/SKILL.md",
        "factor vertical\n",
    )
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/quant-statistics/SKILL.md",
        "stats vertical\n",
    )
    write(
        tmp_path / "plugins/agent-plugins/signal-researcher/agents/signal-researcher.md",
        "## Skills this agent uses\n\n`signal-research` · `factor-research` · `quant-statistics`\n",
    )

    result = run_build(tmp_path)

    assert result.returncode == 0, result.stderr
    agent_skill = tmp_path / "plugins/agent-plugins/signal-researcher/skills/signal-research/SKILL.md"
    assert agent_skill.read_text(encoding="utf-8") == "signal vertical\n"
    bundle = tmp_path / "src/ai_quant_toolkit/bundles/signal-researcher"
    manifest = json.loads((bundle / "bundle.json").read_text(encoding="utf-8"))
    assert manifest["bundle"] == "signal-researcher"
    assert manifest["plugin_name"] == "aiqt-signal-researcher"
    assert manifest["kind"] == "agent"
    assert manifest["version"] == "0.1.0"
    assert manifest["agents"] == ["agents/signal-researcher.md"]
    assert "skills/signal-research/SKILL.md" in manifest["skills"]
    assert (bundle / "agents/signal-researcher.md").exists()
    assert (bundle / "skills/signal-research/SKILL.md").read_text(encoding="utf-8") == "signal vertical\n"


def test_build_bundles_writes_vertical_bundle_without_agents_or_commands(tmp_path: Path) -> None:
    write(
        tmp_path / "src/ai_quant_toolkit/__init__.py",
        '__version__ = "0.1.0"\n',
    )
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md",
        "signal vertical\n",
    )
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/commands/signal-research.md",
        "old command\n",
    )
    write(
        tmp_path / "plugins/agent-plugins/signal-researcher/agents/signal-researcher.md",
        "## Skills this agent uses\n\n`signal-research`\n",
    )

    result = run_build(tmp_path)

    assert result.returncode == 0, result.stderr
    bundle = tmp_path / "src/ai_quant_toolkit/bundles/signal-research"
    manifest = json.loads((bundle / "bundle.json").read_text(encoding="utf-8"))
    assert manifest["kind"] == "vertical"
    assert manifest["agents"] == []
    assert "commands" not in manifest
    assert not (bundle / "commands").exists()


def test_build_bundles_fails_for_conflicting_vertical_skill_sources(tmp_path: Path) -> None:
    write(
        tmp_path / "src/ai_quant_toolkit/__init__.py",
        '__version__ = "0.1.0"\n',
    )
    write(tmp_path / "plugins/vertical-plugins/a/skills/quant-statistics/SKILL.md", "first\n")
    write(tmp_path / "plugins/vertical-plugins/b/skills/quant-statistics/SKILL.md", "second\n")
    write(
        tmp_path / "plugins/agent-plugins/strategy-builder/agents/strategy-builder.md",
        "## Skills this agent uses\n\n`quant-statistics`\n",
    )

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "conflicting vertical skill 'quant-statistics'" in result.stderr


def test_build_bundles_honors_skills_txt_and_copies_assets(tmp_path: Path) -> None:
    write(tmp_path / "src/ai_quant_toolkit/__init__.py", '__version__ = "0.1.0"\n')
    write(tmp_path / "plugins/vertical-plugins/data-source/skills/data-access/SKILL.md", "data access\n")
    write(tmp_path / "plugins/vertical-plugins/data-source/skills/data-access/assets/akshare.md", "akshare docs\n")
    write(tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md", "signal\n")
    write(tmp_path / "plugins/vertical-plugins/signal-research/skills/unused-local/SKILL.md", "unused\n")
    write(tmp_path / "plugins/vertical-plugins/signal-research/skills.txt", "signal-research\ndata-access\n")
    write(
        tmp_path / "plugins/agent-plugins/signal-researcher/agents/signal-researcher.md",
        "## Skills this agent uses\n\n`signal-research` · `data-access`\n",
    )

    result = run_build(tmp_path)

    assert result.returncode == 0, result.stderr
    vertical_bundle = tmp_path / "src/ai_quant_toolkit/bundles/signal-research"
    manifest = json.loads((vertical_bundle / "bundle.json").read_text(encoding="utf-8"))
    assert manifest["skills"] == ["skills/signal-research/SKILL.md", "skills/data-access/SKILL.md"]
    assert not (vertical_bundle / "skills/unused-local").exists()
    assert (vertical_bundle / "skills/data-access/assets/akshare.md").read_text(encoding="utf-8") == "akshare docs\n"
    agent_bundle = tmp_path / "src/ai_quant_toolkit/bundles/signal-researcher"
    assert (agent_bundle / "skills/data-access/assets/akshare.md").exists()


def test_build_bundles_fails_for_missing_skills_txt_entry(tmp_path: Path) -> None:
    write(tmp_path / "src/ai_quant_toolkit/__init__.py", '__version__ = "0.1.0"\n')
    write(tmp_path / "plugins/vertical-plugins/signal-research/skills.txt", "missing-skill\n")

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "missing vertical source for skill 'missing-skill'" in result.stderr


def test_build_bundles_fails_for_duplicate_skill_names_with_different_content(tmp_path: Path) -> None:
    write(tmp_path / "src/ai_quant_toolkit/__init__.py", '__version__ = "0.1.0"\n')
    write(tmp_path / "plugins/vertical-plugins/a/skills/data-access/SKILL.md", "first\n")
    write(tmp_path / "plugins/vertical-plugins/b/skills/data-access/SKILL.md", "second\n")

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "conflicting vertical skill 'data-access'" in result.stderr
