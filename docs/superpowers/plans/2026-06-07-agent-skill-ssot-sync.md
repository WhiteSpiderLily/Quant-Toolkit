# Agent Skill SSOT Sync Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a manifest-driven sync mechanism that vendors agent plugin skills from vertical plugin skill directories as the single source of truth.

**Architecture:** Agent markdown files declare plugin-level skill needs in `## Skills this agent uses`. A standalone Python script preflights all manifests and vertical sources, then replaces each agent plugin's bundled `skills/` directory from the vertical SSOT. Fixture tests cover normal sync, hard failures, warnings, orphan deletion, and post-sync hash verification.

**Tech Stack:** Python 3.11 stdlib (`argparse`, `hashlib`, `pathlib`, `re`, `shutil`, `subprocess`), pytest, GitHub Actions.

---

## File Structure

- Create `scripts/sync-agent-skills.py`
  - Owns manifest parsing, vertical skill indexing, tree hashing, preflight validation, sync mutation, and CLI.
- Create `tests/scripts/test_sync_agent_skills.py`
  - Owns fixture repository creation and end-to-end subprocess tests for the script.
- Modify `plugins/agent-plugins/signal-researcher/agents/signal-researcher.md`
  - Adds explicit `## Skills this agent uses` manifest.
- Modify `plugins/agent-plugins/strategy-builder/agents/strategy-builder.md`
  - Adds explicit `## Skills this agent uses` manifest.
- Replace agent-bundled skills under `plugins/agent-plugins/*/skills/`
  - Produced by running the sync script after implementation.
- Create `.github/workflows/sync-agent-skills.yml`
  - Adds CI drift gate.

## Task 1: Add Script Skeleton and Tree Hash

**Files:**
- Create: `scripts/sync-agent-skills.py`
- Test: `tests/scripts/test_sync_agent_skills.py`

- [ ] **Step 1: Create test file with tree hash coverage**

Create `tests/scripts/test_sync_agent_skills.py` with:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
pytest -q tests/scripts/test_sync_agent_skills.py::test_tree_hash_verifies_copied_agent_skill_matches_vertical_source
```

Expected: FAIL because `scripts/sync-agent-skills.py` does not exist.

- [ ] **Step 3: Create minimal script with CLI, manifest parsing, tree hash, and sync**

Create `scripts/sync-agent-skills.py` with:

```python
#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path


MANIFEST_HEADING = "## Skills this agent uses"
SKILL_RE = re.compile(r"`([^`]+)`")


@dataclass(frozen=True)
class SkillSource:
    name: str
    path: Path
    tree_hash: str


@dataclass(frozen=True)
class AgentManifest:
    plugin_dir: Path
    skills: tuple[str, ...]
    warnings: tuple[str, ...]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Sync agent plugin skills from vertical plugin SSOT.")
    default_root = Path(__file__).resolve().parents[1]
    parser.add_argument("--root", type=Path, default=default_root)
    return parser.parse_args()


def fail(message: str) -> None:
    print(f"ERROR {message}", file=sys.stderr)
    raise SystemExit(1)


def tree_hash(directory: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(directory.rglob("*")):
        rel = path.relative_to(directory).as_posix()
        if path.is_symlink():
            fail(f"symlink not allowed in skill directory: {path}")
        if path.is_dir():
            continue
        if not path.is_file():
            fail(f"unsupported path in skill directory: {path}")
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def parse_manifest_file(path: Path) -> list[str] | None:
    lines = path.read_text(encoding="utf-8").splitlines()
    for idx, line in enumerate(lines):
        if line.strip() != MANIFEST_HEADING:
            continue
        section: list[str] = []
        for next_line in lines[idx + 1 :]:
            if next_line.startswith("## "):
                break
            section.append(next_line)
        text = "\n".join(section)
        return SKILL_RE.findall(text)
    return None


def read_agent_manifest(plugin_dir: Path) -> AgentManifest:
    agent_files = sorted((plugin_dir / "agents").glob("*.md"))
    if not agent_files:
        fail(f"agent plugin has no agents/*.md files: {plugin_dir}")

    raw_skills: list[str] = []
    saw_section = False
    for agent_file in agent_files:
        skills = parse_manifest_file(agent_file)
        if skills is None:
            continue
        saw_section = True
        raw_skills.extend(skills)

    if not saw_section:
        fail(f"agent plugin missing manifest section '{MANIFEST_HEADING}': {plugin_dir}")
    if not raw_skills:
        fail(f"agent plugin manifest is empty: {plugin_dir}")

    seen: set[str] = set()
    deduped: list[str] = []
    warnings: list[str] = []
    for skill in raw_skills:
        if skill in seen:
            warnings.append(f"WARN duplicate manifest skill '{skill}' in {plugin_dir}; using first occurrence")
            continue
        seen.add(skill)
        deduped.append(skill)
    return AgentManifest(plugin_dir=plugin_dir, skills=tuple(deduped), warnings=tuple(warnings))


def build_vertical_index(root: Path) -> tuple[dict[str, SkillSource], list[str]]:
    by_name: dict[str, list[SkillSource]] = {}
    for skill_dir in sorted((root / "plugins" / "vertical-plugins").glob("*/skills/*")):
        if not skill_dir.is_dir():
            continue
        source = SkillSource(skill_dir.name, skill_dir, tree_hash(skill_dir))
        by_name.setdefault(skill_dir.name, []).append(source)

    selected: dict[str, SkillSource] = {}
    warnings: list[str] = []
    for name, sources in sorted(by_name.items()):
        sources = sorted(sources, key=lambda item: item.path.as_posix())
        hashes = {source.tree_hash for source in sources}
        if len(hashes) > 1:
            details = ", ".join(f"{source.path} {source.tree_hash[:12]}" for source in sources)
            fail(f"conflicting vertical skill '{name}': {details}")
        if len(sources) > 1:
            details = ", ".join(f"{source.path} {source.tree_hash[:12]}" for source in sources)
            warnings.append(f"WARN duplicate skill '{name}' identical in {details}; using {sources[0].path}")
        selected[name] = sources[0]
    return selected, warnings


def preflight(root: Path) -> tuple[list[AgentManifest], dict[str, SkillSource], list[str]]:
    verticals, warnings = build_vertical_index(root)
    agent_dirs = sorted((root / "plugins" / "agent-plugins").glob("*"))
    manifests: list[AgentManifest] = []
    for plugin_dir in agent_dirs:
        if not plugin_dir.is_dir():
            continue
        manifest = read_agent_manifest(plugin_dir)
        manifests.append(manifest)
        warnings.extend(manifest.warnings)
        for skill in manifest.skills:
            if skill not in verticals:
                fail(f"missing vertical source for skill '{skill}' required by {plugin_dir}")
        existing = sorted((plugin_dir / "skills").glob("*")) if (plugin_dir / "skills").exists() else []
        manifest_skills = set(manifest.skills)
        for bundled in existing:
            if bundled.is_dir() and bundled.name not in manifest_skills:
                rel = bundled.relative_to(root).as_posix()
                warnings.append(f"WARN orphan bundled skill {rel} not listed in manifest; removing")
    return manifests, verticals, warnings


def sync(root: Path) -> int:
    manifests, verticals, warnings = preflight(root)
    for warning in warnings:
        print(warning)

    synced = 0
    for manifest in manifests:
        skills_dir = manifest.plugin_dir / "skills"
        if skills_dir.exists():
            shutil.rmtree(skills_dir)
        skills_dir.mkdir(parents=True, exist_ok=True)
        for skill in manifest.skills:
            source = verticals[skill]
            destination = skills_dir / skill
            shutil.copytree(source.path, destination)
            copied_hash = tree_hash(destination)
            if copied_hash != source.tree_hash:
                fail(f"post-sync hash mismatch for {destination}")
            synced += 1

    print(f"synced {synced} skill dir(s) for {len(manifests)} agent plugin(s)")
    return 0


def main() -> int:
    args = parse_args()
    return sync(args.root.resolve())


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run test to verify it passes**

Run:

```bash
pytest -q tests/scripts/test_sync_agent_skills.py::test_tree_hash_verifies_copied_agent_skill_matches_vertical_source
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/sync-agent-skills.py tests/scripts/test_sync_agent_skills.py
git commit -m "test: cover agent skill sync hash"
```

## Task 2: Add Sync Behavior Tests

**Files:**
- Modify: `tests/scripts/test_sync_agent_skills.py`

- [ ] **Step 1: Add normal sync and orphan tests**

Append:

```python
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
```

- [ ] **Step 2: Run new tests**

Run:

```bash
pytest -q tests/scripts/test_sync_agent_skills.py::test_normal_sync_overwrites_stale_copy_and_creates_missing_skill tests/scripts/test_sync_agent_skills.py::test_orphan_bundled_skill_warns_and_is_removed
```

Expected: PASS.

- [ ] **Step 3: Commit**

```bash
git add tests/scripts/test_sync_agent_skills.py
git commit -m "test: cover agent skill sync behavior"
```

## Task 3: Add Failure and Duplicate Tests

**Files:**
- Modify: `tests/scripts/test_sync_agent_skills.py`

- [ ] **Step 1: Add missing source and duplicate source tests**

Append:

```python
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
```

- [ ] **Step 2: Run failure and duplicate tests**

Run:

```bash
pytest -q tests/scripts/test_sync_agent_skills.py::test_missing_vertical_source_hard_fails_before_mutation tests/scripts/test_sync_agent_skills.py::test_duplicate_vertical_skill_identical_warns_and_succeeds tests/scripts/test_sync_agent_skills.py::test_duplicate_vertical_skill_different_content_hard_fails
```

Expected: PASS.

- [ ] **Step 3: Commit**

```bash
git add tests/scripts/test_sync_agent_skills.py
git commit -m "test: cover sync failure modes"
```

## Task 4: Add Manifest Sections and Run Real Sync

**Files:**
- Modify: `plugins/agent-plugins/signal-researcher/agents/signal-researcher.md`
- Modify: `plugins/agent-plugins/strategy-builder/agents/strategy-builder.md`
- Modify: `plugins/agent-plugins/signal-researcher/skills/*`
- Modify: `plugins/agent-plugins/strategy-builder/skills/*`

- [ ] **Step 1: Update signal researcher manifest**

Edit `plugins/agent-plugins/signal-researcher/agents/signal-researcher.md` by appending:

```md

## Skills this agent uses

`signal-research` · `factor-research` · `quant-statistics`
```

- [ ] **Step 2: Update strategy builder manifest**

Edit `plugins/agent-plugins/strategy-builder/agents/strategy-builder.md` by appending:

```md

## Skills this agent uses

`strategy-generate` · `backtest-diagnose` · `quant-statistics`
```

- [ ] **Step 3: Run real sync**

Run:

```bash
python3 scripts/sync-agent-skills.py
```

Expected: exit 0. Expected stdout includes duplicate-identical warning for `quant-statistics` and:

```text
synced 6 skill dir(s) for 2 agent plugin(s)
```

- [ ] **Step 4: Inspect expected drift resolution**

Run:

```bash
diff -u plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md plugins/agent-plugins/signal-researcher/skills/signal-research/SKILL.md
diff -u plugins/vertical-plugins/strategy-research/skills/strategy-generate/SKILL.md plugins/agent-plugins/strategy-builder/skills/strategy-generate/SKILL.md
```

Expected: both commands exit 0 with no output.

- [ ] **Step 5: Commit**

```bash
git add plugins/agent-plugins
git commit -m "chore: sync agent skills from vertical ssot"
```

## Task 5: Add CI Drift Gate

**Files:**
- Create: `.github/workflows/sync-agent-skills.yml`

- [ ] **Step 1: Create workflow**

Create `.github/workflows/sync-agent-skills.yml`:

```yaml
name: Sync Agent Skills

on:
  pull_request:
  push:

jobs:
  sync-agent-skills:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - name: Sync agent skills
        run: python3 scripts/sync-agent-skills.py
      - name: Verify agent skills are committed
        run: git diff --exit-code plugins/agent-plugins
```

- [ ] **Step 2: Run local CI command pair**

Run:

```bash
python3 scripts/sync-agent-skills.py
git diff --exit-code plugins/agent-plugins
```

Expected: sync exits 0. `git diff --exit-code plugins/agent-plugins` exits 0 after synced files are committed or staged cleanly.

- [ ] **Step 3: Commit**

```bash
git add .github/workflows/sync-agent-skills.yml
git commit -m "ci: gate agent skill sync drift"
```

## Task 6: Full Verification

**Files:**
- No code changes expected.

- [ ] **Step 1: Run script tests**

Run:

```bash
pytest -q tests/scripts/test_sync_agent_skills.py
```

Expected: all tests pass.

- [ ] **Step 2: Run full test suite**

Run:

```bash
pytest -q
```

Expected: all non-integration tests pass.

- [ ] **Step 3: Verify sync idempotence**

Run:

```bash
python3 scripts/sync-agent-skills.py
git diff --exit-code plugins/agent-plugins
```

Expected: sync exits 0 and diff exits 0.

- [ ] **Step 4: Commit any verification-only fixes**

If commands reveal small issues, fix them in the smallest relevant file and commit:

```bash
git add scripts/sync-agent-skills.py tests/scripts/test_sync_agent_skills.py plugins/agent-plugins .github/workflows/sync-agent-skills.yml
git commit -m "fix: stabilize agent skill sync"
```

Skip this commit if no fixes are needed.
