from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "build-bundles.py"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_agent_bundle_config(
    repo: Path,
    bundle: str,
    skills: object,
    *,
    agent_name: str = "executor",
) -> None:
    write(
        repo / f"plugins/agent-plugins/{bundle}/vertical-skills.json",
        json.dumps(skills, ensure_ascii=False, indent=2) + "\n",
    )
    write(
        repo / f"plugins/agent-plugins/{bundle}/agents/{agent_name}.md",
        f"---\nname: {agent_name}\ndescription: fixture agent\n---\n\nFixture role.\n",
    )


def run_build(repo: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(repo)],
        text=True,
        capture_output=True,
        check=False,
    )


def seed_primitive_package(repo: Path, *, description: str = "fixture primitive") -> None:
    write(repo / "src/ai_quant_toolkit/__init__.py", '__version__ = "0.1.0"\n')
    write(
        repo / "src/ai_quant_toolkit/_registry.py",
        "\n".join(
            [
                "from typing import NamedTuple",
                "",
                "class PrimitiveEntry(NamedTuple):",
                "    module: str",
                "    name: str",
                "",
                "REGISTRY = [PrimitiveEntry('ai_quant_toolkit.fixture', 'fixture_primitive')]",
                "",
            ]
        ),
    )
    write(
        repo / "src/ai_quant_toolkit/fixture.py",
        "def fixture_primitive(value: float = 1.0) -> float:\n"
        '    """Fixture primitive."""\n'
        "    return float(value)\n",
    )
    schema_entry = {
        "module": "ai_quant_toolkit.fixture",
        "name": "fixture_primitive",
        "description": description,
        "inputSchema": {
            "type": "object",
            "properties": {
                "value": {"type": "number", "description": "Fixture value.", "default": 1.0},
            },
            "required": [],
        },
        "outputSchema": {"type": "number", "description": "Fixture result."},
    }
    write(
        repo / "src/ai_quant_toolkit/_primitive_schemas.py",
        "from ai_quant_toolkit.fixture import fixture_primitive\n"
        "\n"
        f"PRIMITIVE_SCHEMAS = {[schema_entry]!r}\n"
        "\n"
        "def validate_primitive_schemas(registry, schemas):\n"
        "    return []\n",
    )


def test_build_bundles_syncs_agent_skills_and_package_resources(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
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
    write_agent_bundle_config(
        tmp_path,
        "signal-researcher",
        ["signal-research", "factor-research", "quant-statistics"],
        agent_name="signal-research-executor",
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
    assert manifest["agents"] == ["agents/signal-research-executor.md"]
    assert "skills/signal-research/SKILL.md" in manifest["skills"]
    assert (bundle / "agents/signal-research-executor.md").exists()
    assert (bundle / "skills/signal-research/SKILL.md").read_text(encoding="utf-8") == "signal vertical\n"


def test_build_bundles_writes_vertical_bundle_without_agents_or_commands(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md",
        "signal vertical\n",
    )
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/commands/signal-research.md",
        "old command\n",
    )
    write_agent_bundle_config(
        tmp_path,
        "signal-researcher",
        ["signal-research"],
        agent_name="signal-researcher",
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
    seed_primitive_package(tmp_path)
    write(tmp_path / "plugins/vertical-plugins/a/skills/quant-statistics/SKILL.md", "first\n")
    write(tmp_path / "plugins/vertical-plugins/b/skills/quant-statistics/SKILL.md", "second\n")
    write_agent_bundle_config(
        tmp_path,
        "strategy-builder",
        ["quant-statistics"],
        agent_name="strategy-builder",
    )

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "conflicting vertical skill 'quant-statistics'" in result.stderr


def test_build_bundles_honors_skills_txt_and_copies_assets(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    write(tmp_path / "plugins/vertical-plugins/data-source/skills/data-access/SKILL.md", "data access\n")
    write(tmp_path / "plugins/vertical-plugins/data-source/skills/data-access/assets/akshare.md", "akshare docs\n")
    write(tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md", "signal\n")
    write(tmp_path / "plugins/vertical-plugins/signal-research/skills/unused-local/SKILL.md", "unused\n")
    write(tmp_path / "plugins/vertical-plugins/signal-research/skills.txt", "signal-research\ndata-access\n")
    write_agent_bundle_config(
        tmp_path,
        "signal-researcher",
        ["signal-research", "data-access"],
        agent_name="signal-researcher",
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
    seed_primitive_package(tmp_path)
    write(tmp_path / "plugins/vertical-plugins/signal-research/skills.txt", "missing-skill\n")

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "missing vertical source for skill 'missing-skill'" in result.stderr


def test_build_bundles_fails_for_duplicate_skill_names_with_different_content(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    write(tmp_path / "plugins/vertical-plugins/a/skills/data-access/SKILL.md", "first\n")
    write(tmp_path / "plugins/vertical-plugins/b/skills/data-access/SKILL.md", "second\n")

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "conflicting vertical skill 'data-access'" in result.stderr


def test_build_bundles_copies_all_agents_from_configured_bundle(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    write(tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md", "signal\n")
    write(tmp_path / "plugins/vertical-plugins/signal-research/skills/data-access/SKILL.md", "data\n")
    write_agent_bundle_config(
        tmp_path,
        "signal-researcher",
        ["signal-research", "data-access"],
        agent_name="signal-research-executor",
    )
    write(
        tmp_path / "plugins/agent-plugins/signal-researcher/agents/signal-research-reviewer.md",
        "---\nname: signal-research-reviewer\ndescription: reviewer\n---\n\nReviewer role.\n",
    )

    result = run_build(tmp_path)

    assert result.returncode == 0, result.stderr
    bundle = tmp_path / "src/ai_quant_toolkit/bundles/signal-researcher"
    manifest = json.loads((bundle / "bundle.json").read_text(encoding="utf-8"))
    assert manifest["agents"] == [
        "agents/signal-research-executor.md",
        "agents/signal-research-reviewer.md",
    ]
    assert manifest["skills"] == [
        "skills/signal-research/SKILL.md",
        "skills/data-access/SKILL.md",
    ]
    assert (bundle / "agents/signal-research-executor.md").exists()
    assert (bundle / "agents/signal-research-reviewer.md").exists()
    assert (tmp_path / "plugins/agent-plugins/signal-researcher/skills/signal-research/SKILL.md").exists()
    assert (tmp_path / "plugins/agent-plugins/signal-researcher/skills/data-access/SKILL.md").exists()


def test_build_bundles_fails_when_vertical_skill_declares_agent_protocol(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md",
        "Agent protocol: `plugins/agent-plugins/signal-researcher/`\n",
    )
    write_agent_bundle_config(
        tmp_path,
        "signal-researcher",
        ["signal-research"],
        agent_name="signal-research-executor",
    )

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "vertical skill authoring violation" in result.stderr
    assert "Agent protocol:" in result.stderr


def test_build_bundles_fails_when_vertical_skill_mentions_agent_plugin_slug(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md",
        "Examples: `signal-researcher`\n",
    )
    write_agent_bundle_config(
        tmp_path,
        "signal-researcher",
        ["signal-research"],
        agent_name="signal-research-executor",
    )

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "hardcoded agent plugin name 'signal-researcher'" in result.stderr


def test_build_bundles_fails_when_vertical_skill_mentions_agent_plugin_display_name(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    write(
        tmp_path / "plugins/vertical-plugins/data-source/skills/data-access/SKILL.md",
        "Use this skill when a Signal Researcher task needs market data.\n",
    )
    write_agent_bundle_config(
        tmp_path,
        "signal-researcher",
        ["data-access"],
        agent_name="signal-research-executor",
    )

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "hardcoded agent plugin name 'Signal Researcher'" in result.stderr


def test_build_bundles_fails_when_vertical_skill_calls_another_skill(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md",
        "Run `factor-research` before writing the signal report.\n",
    )
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/factor-research/SKILL.md",
        "factor\n",
    )
    write_agent_bundle_config(
        tmp_path,
        "signal-researcher",
        ["signal-research", "factor-research"],
        agent_name="signal-research-executor",
    )

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "hardcoded dependency on skill 'factor-research'" in result.stderr


def test_build_bundles_fails_when_vertical_skill_links_another_skill_file(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md",
        "See `plugins/vertical-plugins/signal-research/skills/factor-research/SKILL.md`.\n",
    )
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/factor-research/SKILL.md",
        "factor\n",
    )
    write_agent_bundle_config(
        tmp_path,
        "signal-researcher",
        ["signal-research", "factor-research"],
        agent_name="signal-research-executor",
    )

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "hardcoded dependency on skill 'factor-research'" in result.stderr


def test_build_bundles_fails_when_vertical_skill_declares_skill_dependency_heading(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md",
        "## Depends on skills\n\n`factor-research`\n",
    )
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/factor-research/SKILL.md",
        "factor\n",
    )
    write_agent_bundle_config(
        tmp_path,
        "signal-researcher",
        ["signal-research", "factor-research"],
        agent_name="signal-research-executor",
    )

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "## Depends on skills" in result.stderr


def test_build_generates_primitive_assets_before_copying(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md",
        "# Signal\n\n## Primitive modules\n\n`ai_quant_toolkit.fixture`\n",
    )
    write_agent_bundle_config(
        tmp_path,
        "signal-researcher",
        ["signal-research"],
    )

    result = run_build(tmp_path)

    assert result.returncode == 0, result.stderr
    vertical_asset = tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/assets/primitives.json"
    agent_asset = tmp_path / "plugins/agent-plugins/signal-researcher/skills/signal-research/assets/primitives.json"
    package_asset = tmp_path / "src/ai_quant_toolkit/bundles/signal-researcher/skills/signal-research/assets/primitives.json"
    assert json.loads(vertical_asset.read_text()) == json.loads(agent_asset.read_text())
    assert vertical_asset.read_bytes() == package_asset.read_bytes()


def test_build_rejects_legacy_primitive_declaration_before_mutation(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    skill = tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research"
    write(skill / "SKILL.md", "Primitives: `ai_quant_toolkit.fixture`\n")
    write(skill / "assets/primitives.json", '[{"stale": true}]\n')

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "legacy 'Primitives:' declaration" in result.stderr
    assert (skill / "assets/primitives.json").read_text() == '[{"stale": true}]\n'


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("## Primitive modules\n\n", "primitive module section is empty"),
        (
            "## Primitive modules\n\n`ai_quant_toolkit.fixture` · `ai_quant_toolkit.fixture`\n",
            "duplicate primitive module",
        ),
        ("## Primitive modules\n\n`ai_quant_toolkit.unknown`\n", "unknown primitive module"),
        (
            "## Primitive modules\n\n`ai_quant_toolkit.fixture`\n\n## Later\n",
            "must be the final level-2 section",
        ),
        (
            "## Primitive modules\n\nuse `ai_quant_toolkit.fixture`\n",
            "contains non-module content",
        ),
    ],
)
def test_build_rejects_invalid_primitive_module_sections(
    tmp_path: Path,
    body: str,
    message: str,
) -> None:
    seed_primitive_package(tmp_path)
    skill = tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research"
    write(skill / "SKILL.md", body)
    write(skill / "assets/primitives.json", '[{"stale": true}]\n')

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert message in result.stderr
    assert (skill / "assets/primitives.json").read_text() == '[{"stale": true}]\n'


def test_build_rejects_schema_drift_before_asset_mutation(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    skill = tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research"
    write(skill / "SKILL.md", "## Primitive modules\n\n`ai_quant_toolkit.fixture`\n")
    write(skill / "assets/primitives.json", '[{"stale": true}]\n')
    schema_file = tmp_path / "src/ai_quant_toolkit/_primitive_schemas.py"
    text = schema_file.read_text()
    schema_file.write_text(
        text.replace("def validate_primitive_schemas(registry, schemas):\n    return []", "def validate_primitive_schemas(registry, schemas):\n    return ['signature drift']"),
        encoding="utf-8",
    )

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "primitive schema validation failed" in result.stderr
    assert "signature drift" in result.stderr
    assert (skill / "assets/primitives.json").read_text() == '[{"stale": true}]\n'


def test_build_removes_stale_primitive_asset_without_removing_other_assets(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    skill = tmp_path / "plugins/vertical-plugins/data-source/skills/data-access"
    write(skill / "SKILL.md", "# Data Access\n")
    write(skill / "assets/primitives.json", '[{"stale": true}]\n')
    write(skill / "assets/provider.md", "keep\n")

    result = run_build(tmp_path)

    assert result.returncode == 0, result.stderr
    assert not (skill / "assets/primitives.json").exists()
    assert (skill / "assets/provider.md").read_text() == "keep\n"


def test_build_reloads_schema_from_target_repo_on_each_subprocess(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path, description="schema A")
    skill = tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research"
    write(skill / "SKILL.md", "## Primitive modules\n\n`ai_quant_toolkit.fixture`\n")

    first = run_build(tmp_path)
    assert first.returncode == 0, first.stderr
    asset = skill / "assets/primitives.json"
    assert json.loads(asset.read_text())[0]["description"] == "schema A"

    seed_primitive_package(tmp_path, description="schema B")
    second = run_build(tmp_path)

    assert second.returncode == 0, second.stderr
    assert json.loads(asset.read_text())[0]["description"] == "schema B"


def test_repository_vertical_skills_use_only_new_primitive_declarations() -> None:
    skill_files = sorted(
        (ROOT / "plugins/vertical-plugins").glob("*/skills/*/SKILL.md")
    )
    calculation_skills = {
        "signal-research",
        "factor-research",
        "quant-statistics",
        "backtest-diagnose",
        "strategy-generate",
        "portfolio-check",
    }
    for skill_file in skill_files:
        text = skill_file.read_text(encoding="utf-8")
        assert not any(line.startswith("Primitives:") for line in text.splitlines())
        if skill_file.parent.name in calculation_skills:
            assert "## Primitive modules" in text
            assert text.rstrip().splitlines()[-2] == ""


def test_generated_asset_preserves_schema_key_order_and_copy_bytes(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    skill = tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research"
    write(skill / "SKILL.md", "## Primitive modules\n\n`ai_quant_toolkit.fixture`\n")
    write_agent_bundle_config(
        tmp_path,
        "signal-researcher",
        ["signal-research"],
    )

    result = run_build(tmp_path)

    assert result.returncode == 0, result.stderr
    vertical = skill / "assets/primitives.json"
    agent = tmp_path / "plugins/agent-plugins/signal-researcher/skills/signal-research/assets/primitives.json"
    package = tmp_path / "src/ai_quant_toolkit/bundles/signal-researcher/skills/signal-research/assets/primitives.json"
    text = vertical.read_text()
    assert text.index('"module"') < text.index('"name"') < text.index('"description"')
    assert vertical.read_bytes() == agent.read_bytes() == package.read_bytes()


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ({"skills": ["signal-research"]}, "must contain a JSON array"),
        ([], "must contain at least one skill"),
        (["signal-research", 7], "skill entries must be non-empty strings"),
        (["signal-research", ""], "skill entries must be non-empty strings"),
        (["signal-research", "signal-research"], "duplicate agent bundle skill"),
        (["missing-skill"], "missing vertical source for skill 'missing-skill'"),
    ],
)
def test_build_rejects_invalid_agent_vertical_skills_config(
    tmp_path: Path,
    payload: object,
    message: str,
) -> None:
    seed_primitive_package(tmp_path)
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md",
        "signal\n",
    )
    write_agent_bundle_config(tmp_path, "signal-researcher", payload)

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert message in result.stderr


@pytest.mark.parametrize(
    "skill_dir",
    [
        ROOT / "plugins/vertical-plugins/signal-research/skills/signal-research",
        ROOT / "plugins/vertical-plugins/signal-research/skills/factor-research",
        ROOT / "plugins/vertical-plugins/signal-research/skills/quant-statistics",
        ROOT / "plugins/vertical-plugins/data-source/skills/data-access",
        ROOT / "plugins/vertical-plugins/strategy-research/skills/strategy-generate",
        ROOT / "plugins/vertical-plugins/strategy-research/skills/backtest-diagnose",
        ROOT / "plugins/vertical-plugins/portfolio-management/skills/portfolio-check",
    ],
)
def test_vertical_skills_include_subagent_prompt_templates(skill_dir: Path) -> None:
    text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    assert "Dispatch an Executor subagent using `executor-prompt.md`." in text
    assert "Dispatch a Reviewer subagent using `reviewer-prompt.md`." in text
    assert "## Prompt Templates" in text
    assert "- `./executor-prompt.md` - Dispatch Executor subagent." in text
    assert "- `./reviewer-prompt.md` - Dispatch Reviewer subagent." in text
    assert "Dispatch the appropriate named Executor agent" not in text
    assert "Dispatch the corresponding named Reviewer agent" not in text
    assert "signal-research-executor" not in text
    assert "strategy-build-executor" not in text
    assert "DONE_WITH_CONCERNS" in text
    assert "NEEDS_CONTEXT" in text
    assert "BLOCKED" in text
    assert (skill_dir / "executor-prompt.md").is_file()
    assert (skill_dir / "reviewer-prompt.md").is_file()


@pytest.mark.parametrize(
    ("skill_dir", "skill_name"),
    [
        (ROOT / "plugins/vertical-plugins/signal-research/skills/signal-research", "signal-research"),
        (ROOT / "plugins/vertical-plugins/signal-research/skills/factor-research", "factor-research"),
        (ROOT / "plugins/vertical-plugins/signal-research/skills/quant-statistics", "quant-statistics"),
        (ROOT / "plugins/vertical-plugins/data-source/skills/data-access", "data-access"),
        (ROOT / "plugins/vertical-plugins/strategy-research/skills/strategy-generate", "strategy-generate"),
        (ROOT / "plugins/vertical-plugins/strategy-research/skills/backtest-diagnose", "backtest-diagnose"),
        (ROOT / "plugins/vertical-plugins/portfolio-management/skills/portfolio-check", "portfolio-check"),
    ],
)
def test_vertical_prompt_templates_are_host_neutral(skill_dir: Path, skill_name: str) -> None:
    executor = (skill_dir / "executor-prompt.md").read_text(encoding="utf-8")
    reviewer = (skill_dir / "reviewer-prompt.md").read_text(encoding="utf-8")

    assert "# Executor Subagent Prompt Template" in executor
    assert "# Reviewer Subagent Prompt Template" in reviewer
    assert f"Load agent ({skill_name}):" in executor
    assert f"Load agent ({skill_name}):" in reviewer
    assert "Agent tool" not in executor
    assert "Agent tool" not in reviewer
    assert "Task tool" not in executor
    assert "Task tool" not in reviewer


def test_repository_executor_agents_define_structured_statuses() -> None:
    executor_files = sorted(
        (ROOT / "plugins/agent-plugins").glob("*/agents/*-executor.md")
    )
    assert executor_files
    for path in executor_files:
        text = path.read_text(encoding="utf-8")
        assert "DONE" in text
        assert "DONE_WITH_CONCERNS" in text
        assert "NEEDS_CONTEXT" in text
        assert "BLOCKED" in text
        assert "## Skills this agent uses" not in text


def test_repository_reviewer_agents_require_actual_evidence() -> None:
    reviewer_files = sorted(
        (ROOT / "plugins/agent-plugins").glob("*/agents/*-reviewer.md")
    )
    assert reviewer_files
    for path in reviewer_files:
        text = path.read_text(encoding="utf-8")
        assert "Do not trust the Executor report" in text
        assert "actual evidence" in text
        assert "PASS" in text
        assert "ISSUES:" in text


def test_build_copies_skill_prompt_templates(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    skill = tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research"
    write(skill / "SKILL.md", "signal\n")
    write(skill / "executor-prompt.md", "executor prompt\n")
    write(skill / "reviewer-prompt.md", "reviewer prompt\n")
    write_agent_bundle_config(
        tmp_path,
        "signal-researcher",
        ["signal-research"],
        agent_name="signal-research-executor",
    )

    result = run_build(tmp_path)

    assert result.returncode == 0, result.stderr
    agent_skill = tmp_path / "plugins/agent-plugins/signal-researcher/skills/signal-research"
    package_skill = tmp_path / "src/ai_quant_toolkit/bundles/signal-researcher/skills/signal-research"
    assert (agent_skill / "executor-prompt.md").read_text() == "executor prompt\n"
    assert (agent_skill / "reviewer-prompt.md").read_text() == "reviewer prompt\n"
    assert (package_skill / "executor-prompt.md").read_text() == "executor prompt\n"
    assert (package_skill / "reviewer-prompt.md").read_text() == "reviewer prompt\n"


def test_build_requires_agent_vertical_skills_config(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    write(
        tmp_path / "plugins/agent-plugins/signal-researcher/agents/executor.md",
        "---\nname: executor\ndescription: fixture\n---\n",
    )

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "agent vertical skills config not found" in result.stderr


def test_real_repo_build_bundles_smoke() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/build-bundles.py"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr + result.stdout

    portfolio_management = ROOT / "src/ai_quant_toolkit/bundles/portfolio-management"
    portfolio_management_manifest = json.loads(
        (portfolio_management / "bundle.json").read_text(encoding="utf-8")
    )
    assert portfolio_management_manifest["kind"] == "vertical"
    assert portfolio_management_manifest["skills"] == ["skills/portfolio-check/SKILL.md"]

    portfolio_manager = ROOT / "src/ai_quant_toolkit/bundles/portfolio-manager"
    portfolio_manager_manifest = json.loads(
        (portfolio_manager / "bundle.json").read_text(encoding="utf-8")
    )
    assert portfolio_manager_manifest["kind"] == "agent"
    assert portfolio_manager_manifest["agents"] == [
        "agents/portfolio-manager-executor.md",
        "agents/portfolio-manager-reviewer.md",
    ]
    assert portfolio_manager_manifest["skills"] == [
        "skills/portfolio-check/SKILL.md",
        "skills/data-access/SKILL.md",
    ]
    assert "skills/quant-statistics/SKILL.md" not in portfolio_manager_manifest["skills"]

    primitive_asset = (
        ROOT
        / "plugins/vertical-plugins/portfolio-management/skills/portfolio-check/assets/primitives.json"
    )
    assert primitive_asset.exists()
    modules = {entry["module"] for entry in json.loads(primitive_asset.read_text(encoding="utf-8"))}
    assert modules == {
        "ai_quant_toolkit.portfolio.composition",
        "ai_quant_toolkit.portfolio.correlation",
        "ai_quant_toolkit.portfolio.constraints",
    }
