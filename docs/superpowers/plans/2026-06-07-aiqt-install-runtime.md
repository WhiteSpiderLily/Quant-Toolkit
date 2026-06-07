# AIQT Install And Runtime Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add explicit Claude Code and Codex bundle installation, runtime discovery, primitive registry, diagnostics, and packaged AIQT bundle resources.

**Architecture:** `plugins/vertical-plugins/` remains the authoring SSOT. `scripts/build-bundles.py` generates reviewable agent skill copies plus wheel-packaged resources under `src/ai_quant_toolkit/bundles/`. Runtime commands are exposed through `python -m ai_quant_toolkit`, with platform-specific installers isolated under `src/ai_quant_toolkit/installer/`.

**Tech Stack:** Python 3.11 stdlib (`argparse`, `dataclasses`, `datetime`, `hashlib`, `importlib.resources`, `inspect`, `json`, `pathlib`, `re`, `shutil`, `subprocess`, `sys`, `tomllib`), pytest, Claude Code CLI, Codex custom agents/skills files.

---

## File Structure

Create or modify these files:

- Create: `docs/superpowers/spikes/2026-06-07-codex-relative-skill-path.md`
  - Records whether Codex project-scope `[[skills.config]].path` supports relative paths.
- Delete: `scripts/sync-agent-skills.py`
  - Replaced by bundle builder.
- Create: `scripts/build-bundles.py`
  - Reads vertical skills and agent manifests, syncs agent skills, writes package bundle resources.
- Modify: `.github/workflows/sync-agent-skills.yml`
  - Rename job intent to bundle drift gate and run `scripts/build-bundles.py`.
- Modify: `pyproject.toml`
  - Add setuptools package-data entries for bundle Markdown, JSON, and TOML resources.
- Create/modify: `.gitattributes`
  - Mark generated bundle and synced agent skill files.
- Delete: `plugins/vertical-plugins/signal-research/commands/factor-research.md`
- Delete: `plugins/vertical-plugins/signal-research/commands/signal-research.md`
- Delete: `plugins/vertical-plugins/strategy-research/commands/backtest-diagnose.md`
- Delete: `plugins/vertical-plugins/strategy-research/commands/strategy-generate.md`
- Modify: all `plugins/vertical-plugins/*/skills/*/SKILL.md`
  - Add shared Runtime block.
- Create: `src/ai_quant_toolkit/__main__.py`
  - `python -m ai_quant_toolkit` entry point.
- Create: `src/ai_quant_toolkit/_cli.py`
  - Argparse and subcommand dispatch.
- Create: `src/ai_quant_toolkit/_registry.py`
  - `PrimitiveEntry`, registry, and primitive JSON rendering.
- Create: `src/ai_quant_toolkit/_doctor.py`
  - Read-only diagnostics and JSON/human rendering.
- Create: `src/ai_quant_toolkit/installer/__init__.py`
- Create: `src/ai_quant_toolkit/installer/bundles.py`
  - Loads bundle resources from `ai_quant_toolkit.bundles`.
- Create: `src/ai_quant_toolkit/installer/markers.py`
  - Reads/writes AIQT managed markers.
- Create: `src/ai_quant_toolkit/installer/_util.py`
  - Shared resource tree copy helper for platform installers.
- Create: `src/ai_quant_toolkit/installer/claude.py`
  - Generates Claude marketplace and calls Claude CLI.
- Create: `src/ai_quant_toolkit/installer/codex.py`
  - Writes Codex agent TOML and bundled skill directories.
- Create: `src/ai_quant_toolkit/bundles/`
  - Generated bundle resource tree committed to git.
- Create: `tests/scripts/test_build_bundles.py`
- Create: `tests/test_registry.py`
- Create: `tests/test_cli.py`
- Create: `tests/installer/test_markers.py`
- Create: `tests/installer/test_bundles.py`
- Create: `tests/installer/test_claude.py`
- Create: `tests/installer/test_codex.py`
- Create: `tests/test_doctor.py`

---

### Task 1: Codex Relative Skill Path Spike

**Files:**
- Create: `docs/superpowers/spikes/2026-06-07-codex-relative-skill-path.md`

- [ ] **Step 1: Create a temporary Codex project fixture**

Run:

```bash
tmpdir="$(mktemp -d)"
mkdir -p "$tmpdir/.codex/agents" "$tmpdir/.codex/skills/aiqt-signal-researcher/signal-research"
cat > "$tmpdir/.codex/skills/aiqt-signal-researcher/signal-research/SKILL.md" <<'EOF'
---
name: signal-research
description: Relative path probe skill for AIQT.
---

# Probe Skill

Return the exact phrase: AIQT_RELATIVE_SKILL_PATH_OK.
EOF
cat > "$tmpdir/.codex/agents/aiqt-signal-researcher.toml" <<'EOF'
name = "aiqt-signal-researcher"
description = "Probe whether Codex project agents can bind relative skill paths."
developer_instructions = "Use the bound signal-research skill if available."

[[skills.config]]
path = ".codex/skills/aiqt-signal-researcher/signal-research/SKILL.md"
enabled = true
EOF
printf '%s\n' "$tmpdir"
```

Expected: prints a temp directory path.

- [ ] **Step 2: Run the Codex probe if Codex is available**

Run from the temp directory printed by Step 1:

```bash
cd "$tmpdir"
if command -v codex >/dev/null 2>&1; then
  codex --help >/tmp/aiqt-codex-help.txt 2>&1
  printf 'codex present\n'
else
  printf 'codex missing\n'
fi
```

Expected:

- If `codex present`, manually run one Codex session asking the `aiqt-signal-researcher` agent to use its bound skill and record whether it can read the relative skill path.
- If `codex missing`, record that project scope remains unsupported by local verification and implement hard fail for Codex `--scope project`.

- [ ] **Step 3: Record the spike result**

Create `docs/superpowers/spikes/2026-06-07-codex-relative-skill-path.md` with one of these exact outcomes:

```markdown
# Codex Relative Skill Path Spike

## Result

Unsupported in this implementation pass.

## Evidence

Codex CLI was not available in the local implementation environment, so project-scope relative `[[skills.config]].path` could not be verified.

## Product Decision

`python -m ai_quant_toolkit install --platform codex --bundle <bundle> --scope project` must fail with:

```text
ERROR: Codex project scope requires verified relative skills.config paths. Use --scope user.
```
```

or:

```markdown
# Codex Relative Skill Path Spike

## Result

Supported.

## Evidence

Codex loaded `.codex/agents/aiqt-signal-researcher.toml` and resolved `.codex/skills/aiqt-signal-researcher/signal-research/SKILL.md` relative to the project root.

## Product Decision

Codex project-scope install may write project-relative `[[skills.config]].path` values.
```

- [ ] **Step 4: Commit**

```bash
git add -f docs/superpowers/spikes/2026-06-07-codex-relative-skill-path.md
git commit -m "docs: record codex relative skill path spike"
```

---

### Task 2: Bundle Builder Tests

**Files:**
- Create: `tests/scripts/test_build_bundles.py`
- Test target: `scripts/build-bundles.py`

- [ ] **Step 1: Create failing build-bundles tests**

Create `tests/scripts/test_build_bundles.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify failure**

Run:

```bash
python -m pytest -q tests/scripts/test_build_bundles.py
```

Expected: FAIL because `scripts/build-bundles.py` does not exist.

- [ ] **Step 3: Commit failing tests**

```bash
git add tests/scripts/test_build_bundles.py
git commit -m "test: cover aiqt bundle builder"
```

---

### Task 3: Bundle Builder Implementation

**Files:**
- Create: `scripts/build-bundles.py`
- Delete: `scripts/sync-agent-skills.py`
- Delete: `plugins/vertical-plugins/signal-research/commands/factor-research.md`
- Delete: `plugins/vertical-plugins/signal-research/commands/signal-research.md`
- Delete: `plugins/vertical-plugins/strategy-research/commands/backtest-diagnose.md`
- Delete: `plugins/vertical-plugins/strategy-research/commands/strategy-generate.md`
- Modify: `.github/workflows/sync-agent-skills.yml`
- Modify: `.gitattributes`

- [ ] **Step 1: Implement `scripts/build-bundles.py`**

Create `scripts/build-bundles.py` by adapting the old sync code and adding package bundle output:

```python
#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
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
    vertical: str
    path: Path
    tree_hash: str


@dataclass(frozen=True)
class AgentManifest:
    bundle: str
    plugin_dir: Path
    skills: tuple[str, ...]
    warnings: tuple[str, ...]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build AIQT install bundles from plugin SSOT.")
    default_root = Path(__file__).resolve().parents[1]
    parser.add_argument("--root", type=Path, default=default_root)
    return parser.parse_args()


def fail(message: str) -> None:
    print(f"ERROR {message}", file=sys.stderr)
    raise SystemExit(1)


def get_version(root: Path) -> str:
    init_file = root / "src" / "ai_quant_toolkit" / "__init__.py"
    for line in init_file.read_text(encoding="utf-8").splitlines():
        if line.startswith("__version__"):
            return line.split('"')[1]
    fail("Cannot determine ai_quant_toolkit.__version__")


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
        return SKILL_RE.findall("\n".join(section))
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
    return AgentManifest(bundle=plugin_dir.name, plugin_dir=plugin_dir, skills=tuple(deduped), warnings=tuple(warnings))


def build_vertical_index(root: Path) -> tuple[dict[str, SkillSource], list[str]]:
    by_name: dict[str, list[SkillSource]] = {}
    for skill_dir in sorted((root / "plugins" / "vertical-plugins").glob("*/skills/*")):
        if not skill_dir.is_dir():
            continue
        source = SkillSource(skill_dir.name, skill_dir.parents[1].name, skill_dir, tree_hash(skill_dir))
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
    manifests: list[AgentManifest] = []
    for plugin_dir in sorted((root / "plugins" / "agent-plugins").glob("*")):
        if not plugin_dir.is_dir():
            continue
        manifest = read_agent_manifest(plugin_dir)
        manifests.append(manifest)
        warnings.extend(manifest.warnings)
        for skill in manifest.skills:
            if skill not in verticals:
                fail(f"missing vertical source for skill '{skill}' required by {plugin_dir}")
    return manifests, verticals, warnings


def reset_dir(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)


def copy_tree(source: Path, dest: Path) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(source, dest)


def write_json(path: Path, data: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def write_agent_bundle(root: Path, version: str, manifest: AgentManifest, verticals: dict[str, SkillSource]) -> int:
    skills_dir = manifest.plugin_dir / "skills"
    staging = manifest.plugin_dir / ".skills-staging"
    reset_dir(staging)
    for skill in manifest.skills:
        source = verticals[skill]
        destination = staging / skill
        shutil.copytree(source.path, destination)
        if tree_hash(destination) != source.tree_hash:
            fail(f"post-sync hash mismatch for {destination}")
    if skills_dir.exists():
        shutil.rmtree(skills_dir)
    staging.rename(skills_dir)

    bundle_dir = root / "src" / "ai_quant_toolkit" / "bundles" / manifest.bundle
    reset_dir(bundle_dir)
    shutil.copytree(manifest.plugin_dir / "agents", bundle_dir / "agents")
    shutil.copytree(skills_dir, bundle_dir / "skills")
    skill_paths = [f"skills/{skill}/SKILL.md" for skill in manifest.skills]
    agent_paths = [f"agents/{path.name}" for path in sorted((bundle_dir / "agents").glob("*.md"))]
    skill_sources = {skill: f"vertical://{verticals[skill].vertical}" for skill in manifest.skills}
    write_json(
        bundle_dir / "bundle.json",
        {
            "agents": agent_paths,
            "bundle": manifest.bundle,
            "kind": "agent",
            "plugin_name": f"aiqt-{manifest.bundle}",
            "skill_sources": skill_sources,
            "skills": skill_paths,
            "version": version,
        },
    )
    return len(manifest.skills)


def write_vertical_bundle(root: Path, version: str, vertical_dir: Path) -> int:
    bundle = vertical_dir.name
    source_skills = sorted((vertical_dir / "skills").glob("*"))
    bundle_dir = root / "src" / "ai_quant_toolkit" / "bundles" / bundle
    reset_dir(bundle_dir)
    (bundle_dir / "skills").mkdir(parents=True, exist_ok=True)
    skills: list[str] = []
    for skill_dir in source_skills:
        if not skill_dir.is_dir():
            continue
        copy_tree(skill_dir, bundle_dir / "skills" / skill_dir.name)
        skills.append(f"skills/{skill_dir.name}/SKILL.md")
    write_json(
        bundle_dir / "bundle.json",
        {
            "agents": [],
            "bundle": bundle,
            "kind": "vertical",
            "plugin_name": f"aiqt-{bundle}",
            "skill_sources": {Path(skill).parent.name: f"vertical://{bundle}" for skill in skills},
            "skills": skills,
            "version": version,
        },
    )
    return len(skills)


def build(root: Path) -> int:
    root = root.resolve()
    version = get_version(root)
    manifests, verticals, warnings = preflight(root)
    for warning in warnings:
        print(warning)

    bundles_root = root / "src" / "ai_quant_toolkit" / "bundles"
    reset_dir(bundles_root)
    (bundles_root / "__init__.py").write_text('"""Generated AIQT install bundles."""\n', encoding="utf-8")

    skill_count = 0
    for manifest in manifests:
        skill_count += write_agent_bundle(root, version, manifest, verticals)
    for vertical_dir in sorted((root / "plugins" / "vertical-plugins").glob("*")):
        if vertical_dir.is_dir():
            skill_count += write_vertical_bundle(root, version, vertical_dir)

    print(f"built {len(manifests)} agent bundle(s), {skill_count} skill copy/copies")
    return 0


def main() -> int:
    args = parse_args()
    return build(args.root)


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 2: Delete old commands directories**

Run:

```bash
rm -rf plugins/vertical-plugins/signal-research/commands plugins/vertical-plugins/strategy-research/commands
```

Expected: command exits 0.

- [ ] **Step 3: Replace old sync script**

Run:

```bash
rm scripts/sync-agent-skills.py
chmod +x scripts/build-bundles.py
```

Expected: `scripts/build-bundles.py` exists and `scripts/sync-agent-skills.py` is removed.

- [ ] **Step 4: Update CI workflow**

Modify `.github/workflows/sync-agent-skills.yml`:

```yaml
name: Build AIQT Bundles

on:
  pull_request:
  push:
    branches: [main, master]

jobs:
  build-aiqt-bundles:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - name: Build AIQT bundles
        run: python3 scripts/build-bundles.py
      - name: Verify generated bundles are committed
        run: git diff --exit-code src/ai_quant_toolkit/bundles plugins/agent-plugins
```

- [ ] **Step 5: Add generated file attributes**

Create or modify `.gitattributes`:

```gitattributes
src/ai_quant_toolkit/bundles/** linguist-generated=true
plugins/agent-plugins/*/skills/** linguist-generated=true
```

- [ ] **Step 6: Run build tests**

Run:

```bash
python -m pytest -q tests/scripts/test_build_bundles.py
```

Expected: PASS.

- [ ] **Step 7: Build real bundles**

Run:

```bash
python3 scripts/build-bundles.py
```

Expected: stdout includes `built 2 agent bundle(s)`.

- [ ] **Step 8: Verify generated bundle manifests exist**

Run:

```bash
python - <<'PY'
from pathlib import Path
for bundle in ["signal-researcher", "strategy-builder", "signal-research", "strategy-research"]:
    path = Path("src/ai_quant_toolkit/bundles") / bundle / "bundle.json"
    print(bundle, path.exists())
PY
```

Expected:

```text
signal-researcher True
strategy-builder True
signal-research True
strategy-research True
```

- [ ] **Step 9: Commit**

```bash
git add .github/workflows/sync-agent-skills.yml .gitattributes scripts/build-bundles.py src/ai_quant_toolkit/bundles plugins/agent-plugins plugins/vertical-plugins
git rm scripts/sync-agent-skills.py
git commit -m "build: generate aiqt install bundles"
```

---

### Task 4: Package Data And Runtime Blocks

**Files:**
- Modify: `pyproject.toml`
- Modify: `plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md`
- Modify: `plugins/vertical-plugins/signal-research/skills/factor-research/SKILL.md`
- Modify: `plugins/vertical-plugins/signal-research/skills/quant-statistics/SKILL.md`
- Modify: `plugins/vertical-plugins/strategy-research/skills/strategy-generate/SKILL.md`
- Modify: `plugins/vertical-plugins/strategy-research/skills/backtest-diagnose/SKILL.md`
- Modify: `plugins/vertical-plugins/strategy-research/skills/quant-statistics/SKILL.md`

- [ ] **Step 1: Add package-data config**

Append to `pyproject.toml`:

```toml
[tool.setuptools.package-data]
"ai_quant_toolkit.bundles" = ["**/*.md", "**/*.json", "**/*.toml"]
```

- [ ] **Step 2: Add Runtime block to every vertical skill**

Append this exact block to each `plugins/vertical-plugins/*/skills/*/SKILL.md` file if it is not already present:

```md

## Runtime

Resolve AIQT Python with:

`python -m ai_quant_toolkit env python`

Use that interpreter to import modules listed above. For available functions, run:

`python -m ai_quant_toolkit primitives list --json`

If runtime fails, run:

`python -m ai_quant_toolkit doctor`
```

- [ ] **Step 3: Rebuild bundles**

Run:

```bash
python3 scripts/build-bundles.py
```

Expected: agent skills and package bundle skills include the Runtime block.

- [ ] **Step 4: Verify commands and hooks are absent from bundles**

Run:

```bash
find src/ai_quant_toolkit/bundles -type d \( -name commands -o -name hooks \) -print
```

Expected: no output.

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml plugins/vertical-plugins plugins/agent-plugins src/ai_quant_toolkit/bundles
git commit -m "chore: package aiqt bundle resources"
```

---

### Task 5: Primitive Registry And CLI Skeleton

**Files:**
- Create: `src/ai_quant_toolkit/__main__.py`
- Create: `src/ai_quant_toolkit/_cli.py`
- Create: `src/ai_quant_toolkit/_registry.py`
- Create: `tests/test_registry.py`
- Create: `tests/test_cli.py`

- [ ] **Step 1: Write registry and CLI tests**

Create `tests/test_registry.py`:

```python
from __future__ import annotations

import importlib

from ai_quant_toolkit._registry import REGISTRY, primitives_as_dicts


def test_every_registry_entry_importable_callable_and_documented() -> None:
    assert REGISTRY
    for entry in REGISTRY:
        module = importlib.import_module(entry.module)
        function = getattr(module, entry.name)
        assert callable(function)
        assert function.__doc__


def test_primitives_as_dicts_has_minimal_schema() -> None:
    rows = primitives_as_dicts()
    assert rows
    assert {"name", "module", "description"} <= set(rows[0])
```

Create `tests/test_cli.py`:

```python
from __future__ import annotations

import json
import subprocess
import sys


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "ai_quant_toolkit", *args],
        text=True,
        capture_output=True,
        check=False,
    )


def test_primitives_list_json() -> None:
    result = run_cli("primitives", "list", "--json")
    assert result.returncode == 0, result.stderr
    rows = json.loads(result.stdout)
    assert rows
    assert {"name", "module", "description"} <= set(rows[0])


def test_env_python_falls_back_to_current_python(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("AIQT_HOME", str(tmp_path / "aiqt"))
    result = run_cli("env", "python")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == sys.executable


def test_install_requires_platform_and_bundle() -> None:
    missing_platform = run_cli("install", "--bundle", "signal-researcher")
    assert missing_platform.returncode != 0
    assert "--platform is required" in missing_platform.stderr

    missing_bundle = run_cli("install", "--platform", "claude-code")
    assert missing_bundle.returncode != 0
    assert "--bundle is required" in missing_bundle.stderr
```

- [ ] **Step 2: Run tests to verify failure**

Run:

```bash
python -m pytest -q tests/test_registry.py tests/test_cli.py
```

Expected: FAIL because `_registry.py`, `_cli.py`, and `__main__.py` do not exist.

- [ ] **Step 3: Add docstrings to registry primitives if missing**

Modify primitive functions listed in `REGISTRY` so each has a one-line docstring. For example in `src/ai_quant_toolkit/factors/ic.py`:

```python
def compute_ic_series(factor: pd.DataFrame, returns: pd.DataFrame, min_valid: int = 5) -> pd.Series:
    """Compute cross-sectional rank IC for each aligned date."""
```

Add equivalent docstrings for:

- `ic_summary`
- `quantile_returns`
- `detect_future_return_factor_name`
- `lookahead_perturbation_check`
- `turnover_cost`
- `cost_sensitivity`
- `diagnose_backtest`
- `performance_summary`
- `max_drawdown`

- [ ] **Step 4: Implement `_registry.py`**

Create `src/ai_quant_toolkit/_registry.py`:

```python
from __future__ import annotations

import importlib
import inspect
from typing import NamedTuple


class PrimitiveEntry(NamedTuple):
    module: str
    name: str


REGISTRY: list[PrimitiveEntry] = [
    PrimitiveEntry("ai_quant_toolkit.factors.ic", "compute_ic_series"),
    PrimitiveEntry("ai_quant_toolkit.factors.ic", "ic_summary"),
    PrimitiveEntry("ai_quant_toolkit.factors.quantiles", "quantile_returns"),
    PrimitiveEntry("ai_quant_toolkit.factors.leakage", "detect_future_return_factor_name"),
    PrimitiveEntry("ai_quant_toolkit.factors.leakage", "lookahead_perturbation_check"),
    PrimitiveEntry("ai_quant_toolkit.backtest.costs", "turnover_cost"),
    PrimitiveEntry("ai_quant_toolkit.backtest.costs", "cost_sensitivity"),
    PrimitiveEntry("ai_quant_toolkit.backtest.diagnostics", "diagnose_backtest"),
    PrimitiveEntry("ai_quant_toolkit.statistics.metrics", "performance_summary"),
    PrimitiveEntry("ai_quant_toolkit.statistics.drawdown", "max_drawdown"),
]


def primitive_description(entry: PrimitiveEntry) -> str:
    module = importlib.import_module(entry.module)
    function = getattr(module, entry.name)
    return inspect.getdoc(function) or ""


def primitives_as_dicts() -> list[dict[str, str]]:
    return [
        {"name": entry.name, "module": entry.module, "description": primitive_description(entry)}
        for entry in REGISTRY
    ]
```

- [ ] **Step 5: Implement CLI skeleton**

Create `src/ai_quant_toolkit/__main__.py`:

```python
from __future__ import annotations

from ai_quant_toolkit._cli import main


if __name__ == "__main__":
    raise SystemExit(main())
```

Create `src/ai_quant_toolkit/_cli.py`:

```python
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from ai_quant_toolkit._registry import primitives_as_dicts


PLATFORMS = ("claude-code", "codex")
BUNDLES = ("signal-researcher", "strategy-builder", "signal-research", "strategy-research")
SCOPES = ("user", "project")


def aiqt_home() -> Path:
    return Path(os.environ.get("AIQT_HOME", Path.home() / ".aiqt")).expanduser()


def runtime_python() -> str:
    path = aiqt_home() / "python_path"
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    return sys.executable


def require_option(value: str | None, name: str, choices: tuple[str, ...]) -> str:
    if value:
        return value
    print(f"ERROR: --{name} is required.", file=sys.stderr)
    print(f"Available {name}s:", file=sys.stderr)
    for choice in choices:
        print(f"  {choice}", file=sys.stderr)
    raise SystemExit(1)


def add_install_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--platform", choices=PLATFORMS)
    parser.add_argument("--bundle", choices=BUNDLES)
    parser.add_argument("--scope", choices=SCOPES, default="user")
    parser.add_argument("--dry-run", action="store_true")


def cmd_env(args: argparse.Namespace) -> int:
    if args.env_command != "python":
        print("ERROR: only 'python' is supported for env", file=sys.stderr)
        return 1
    print(runtime_python())
    return 0


def cmd_primitives(args: argparse.Namespace) -> int:
    if args.primitives_command != "list":
        print("ERROR: only 'list' is supported for primitives", file=sys.stderr)
        return 1
    rows = primitives_as_dicts()
    if args.json:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
    else:
        for row in rows:
            print(f"{row['module']}:{row['name']} - {row['description']}")
    return 0


def cmd_install(args: argparse.Namespace) -> int:
    require_option(args.platform, "platform", PLATFORMS)
    require_option(args.bundle, "bundle", BUNDLES)
    print("ERROR: install platform dispatch unavailable until platform installer task runs", file=sys.stderr)
    return 2


def cmd_uninstall(args: argparse.Namespace) -> int:
    require_option(args.platform, "platform", PLATFORMS)
    require_option(args.bundle, "bundle", BUNDLES)
    print("ERROR: uninstall platform dispatch unavailable until platform installer task runs", file=sys.stderr)
    return 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m ai_quant_toolkit")
    subparsers = parser.add_subparsers(dest="command", required=True)

    install = subparsers.add_parser("install")
    add_install_args(install)
    install.set_defaults(func=cmd_install)

    uninstall = subparsers.add_parser("uninstall")
    add_install_args(uninstall)
    uninstall.set_defaults(func=cmd_uninstall)

    doctor = subparsers.add_parser("doctor")
    doctor.add_argument("--json", action="store_true")
    doctor.set_defaults(func=lambda args: 2)

    env = subparsers.add_parser("env")
    env.add_argument("env_command")
    env.set_defaults(func=cmd_env)

    primitives = subparsers.add_parser("primitives")
    primitives_sub = primitives.add_subparsers(dest="primitives_command", required=True)
    primitives_list = primitives_sub.add_parser("list")
    primitives_list.add_argument("--json", action="store_true")
    primitives_list.set_defaults(func=cmd_primitives)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))
```

- [ ] **Step 6: Run registry and CLI tests**

Run:

```bash
python -m pytest -q tests/test_registry.py tests/test_cli.py
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add src/ai_quant_toolkit tests/test_registry.py tests/test_cli.py
git commit -m "feat: add aiqt module cli and primitive registry"
```

---

### Task 6: Bundle Loading And Marker Helpers

**Files:**
- Create: `src/ai_quant_toolkit/installer/__init__.py`
- Create: `src/ai_quant_toolkit/installer/_util.py`
- Create: `src/ai_quant_toolkit/installer/bundles.py`
- Create: `src/ai_quant_toolkit/installer/markers.py`
- Create: `tests/installer/test_bundles.py`
- Create: `tests/installer/test_markers.py`

- [ ] **Step 1: Write bundle and marker tests**

Create `tests/installer/test_bundles.py`:

```python
from __future__ import annotations

from ai_quant_toolkit.installer.bundles import load_bundle


def test_load_bundle_reads_packaged_manifest() -> None:
    bundle = load_bundle("signal-researcher")
    assert bundle.name == "signal-researcher"
    assert bundle.plugin_name == "aiqt-signal-researcher"
    assert bundle.kind == "agent"
    assert bundle.skills
```

Create `tests/installer/test_markers.py`:

```python
from __future__ import annotations

from datetime import datetime

from ai_quant_toolkit.installer.markers import ManagedMarker, is_managed_dir, read_marker, write_marker


def test_write_and_read_marker(tmp_path) -> None:
    marker = ManagedMarker(
        version="0.1.0",
        bundle="signal-researcher",
        platform="codex",
        scope="user",
        installed_at="2026-06-07T17:00:00+00:00",
    )
    write_marker(tmp_path, marker)
    loaded = read_marker(tmp_path)
    assert loaded == marker
    assert is_managed_dir(tmp_path)
    datetime.fromisoformat(loaded.installed_at)


def test_missing_marker_is_not_managed(tmp_path) -> None:
    assert not is_managed_dir(tmp_path)
    assert read_marker(tmp_path) is None
```

- [ ] **Step 2: Run tests to verify failure**

Run:

```bash
python -m pytest -q tests/installer/test_bundles.py tests/installer/test_markers.py
```

Expected: FAIL because installer modules do not exist.

- [ ] **Step 3: Implement bundle loader**

Create `src/ai_quant_toolkit/installer/__init__.py`:

```python
"""Installer support for AIQT platform bundles."""
```

Create `src/ai_quant_toolkit/installer/_util.py`:

```python
from __future__ import annotations

from importlib.resources.abc import Traversable
from pathlib import Path


def copy_resource_tree(source: Traversable, dest: Path) -> None:
    if source.is_dir():
        dest.mkdir(parents=True, exist_ok=True)
        for child in source.iterdir():
            copy_resource_tree(child, dest / child.name)
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(source.read_bytes())
```

Create `src/ai_quant_toolkit/installer/bundles.py`:

```python
from __future__ import annotations

import json
from dataclasses import dataclass
from importlib.resources import files


@dataclass(frozen=True)
class Bundle:
    name: str
    plugin_name: str
    kind: str
    version: str
    agents: tuple[str, ...]
    skills: tuple[str, ...]
    resource_package: str


def load_bundle(bundle: str) -> Bundle:
    root = files("ai_quant_toolkit.bundles").joinpath(bundle)
    manifest_path = root.joinpath("bundle.json")
    if not manifest_path.is_file():
        raise ValueError(f"unknown AIQT bundle: {bundle}")
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    return Bundle(
        name=data["bundle"],
        plugin_name=data["plugin_name"],
        kind=data["kind"],
        version=data["version"],
        agents=tuple(data["agents"]),
        skills=tuple(data["skills"]),
        resource_package=f"ai_quant_toolkit.bundles.{bundle}",
    )


def bundle_root(bundle: str):
    return files("ai_quant_toolkit.bundles").joinpath(bundle)
```

- [ ] **Step 4: Implement marker helpers**

Create `src/ai_quant_toolkit/installer/markers.py`:

```python
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path


MARKER_FILE = "AIQT_MANAGED"


@dataclass(frozen=True)
class ManagedMarker:
    version: str
    bundle: str
    platform: str
    scope: str
    installed_at: str
    managed: bool = True


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_marker(directory: Path, marker: ManagedMarker) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / MARKER_FILE).write_text(json.dumps(asdict(marker), indent=2, sort_keys=True) + "\n", encoding="utf-8")


def read_marker(directory: Path) -> ManagedMarker | None:
    path = directory / MARKER_FILE
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not data.get("managed"):
        return None
    return ManagedMarker(
        version=data["version"],
        bundle=data["bundle"],
        platform=data["platform"],
        scope=data["scope"],
        installed_at=data["installed_at"],
        managed=True,
    )


def is_managed_dir(directory: Path) -> bool:
    return read_marker(directory) is not None


def ensure_managed_or_absent(path: Path) -> None:
    if not path.exists():
        return
    if path.is_dir() and is_managed_dir(path):
        return
    raise FileExistsError(f"target exists but is not AIQT-managed: {path}")
```

- [ ] **Step 5: Run bundle and marker tests**

Run:

```bash
python -m pytest -q tests/installer/test_bundles.py tests/installer/test_markers.py
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/ai_quant_toolkit/installer tests/installer
git commit -m "feat: add aiqt bundle and marker helpers"
```

---

### Task 7: Claude Installer

**Files:**
- Create: `src/ai_quant_toolkit/installer/claude.py`
- Modify: `src/ai_quant_toolkit/_cli.py`
- Create: `tests/installer/test_claude.py`

- [ ] **Step 1: Write Claude installer tests**

Create `tests/installer/test_claude.py`:

```python
from __future__ import annotations

import os
import json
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


def test_claude_dry_run_generates_marketplace_and_skips_subprocess(tmp_path, monkeypatch) -> None:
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
```

- [ ] **Step 2: Run tests to verify failure**

Run:

```bash
python -m pytest -q tests/installer/test_claude.py
```

Expected: FAIL because `installer/claude.py` does not exist or CLI dispatch is incomplete.

- [ ] **Step 3: Implement Claude installer**

Create `src/ai_quant_toolkit/installer/claude.py`:

```python
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from ai_quant_toolkit.installer._util import copy_resource_tree
from ai_quant_toolkit.installer.bundles import bundle_root, load_bundle
from ai_quant_toolkit.installer.markers import ManagedMarker, now_utc_iso, write_marker


MARKETPLACE_NAME = "aiqt"


def generate_marketplace(aiqt_home: Path, scope: str) -> Path:
    marketplace = aiqt_home / "marketplace"
    if marketplace.exists():
        shutil.rmtree(marketplace)
    plugins_dir = marketplace / "plugins"
    plugins_dir.mkdir(parents=True, exist_ok=True)
    write_marker(
        marketplace,
        ManagedMarker(
            version=load_bundle("signal-researcher").version,
            bundle="all",
            platform="claude-code",
            scope=scope,
            installed_at=now_utc_iso(),
        ),
    )
    plugins: list[dict[str, str]] = []
    for bundle_name in ("signal-researcher", "strategy-builder", "signal-research", "strategy-research"):
        bundle = load_bundle(bundle_name)
        plugin_dir = plugins_dir / bundle.plugin_name
        copy_resource_tree(bundle_root(bundle_name), plugin_dir)
        plugin_manifest_dir = plugin_dir / ".claude-plugin"
        plugin_manifest_dir.mkdir(parents=True, exist_ok=True)
        (plugin_manifest_dir / "plugin.json").write_text(
            json.dumps(
                {
                    "name": bundle.plugin_name,
                    "version": bundle.version,
                    "description": f"AIQT {bundle.name} bundle",
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        plugins.append({"name": bundle.plugin_name, "source": f"./plugins/{bundle.plugin_name}"})
    (marketplace / ".claude-plugin").mkdir(parents=True, exist_ok=True)
    (marketplace / ".claude-plugin" / "marketplace.json").write_text(
        json.dumps({"name": MARKETPLACE_NAME, "plugins": plugins}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return marketplace


def command_strings(marketplace: Path, bundle: str, scope: str) -> list[list[str]]:
    plugin_name = load_bundle(bundle).plugin_name
    return [
        ["claude", "plugin", "marketplace", "add", str(marketplace)],
        ["claude", "plugin", "install", f"{plugin_name}@{MARKETPLACE_NAME}", "-s", scope],
    ]


def install(bundle: str, scope: str, aiqt_home: Path, dry_run: bool = False) -> int:
    marketplace = generate_marketplace(aiqt_home, scope)
    commands = command_strings(marketplace, bundle, scope)
    if dry_run:
        for command in commands:
            print(" ".join(command))
        return 0
    if shutil.which("claude") is None:
        print("ERROR: claude command not found.", file=sys.stderr)
        print(f"Marketplace generated at: {marketplace}", file=sys.stderr)
        for command in commands:
            print(" ".join(command), file=sys.stderr)
        return 1
    for command in commands:
        result = subprocess.run(command, text=True, capture_output=True, check=False)
        if result.returncode != 0:
            print(f"ERROR: failed command: {' '.join(command)}", file=sys.stderr)
            if result.stderr:
                print(result.stderr, file=sys.stderr)
            print(f"Marketplace generated at: {marketplace}", file=sys.stderr)
            for retry in commands:
                print(" ".join(retry), file=sys.stderr)
            return result.returncode
    return 0


def uninstall(bundle: str, scope: str) -> int:
    plugin_name = load_bundle(bundle).plugin_name
    command = ["claude", "plugin", "uninstall", plugin_name, "-s", scope]
    if shutil.which("claude") is None:
        print("ERROR: claude command not found.", file=sys.stderr)
        print(" ".join(command), file=sys.stderr)
        return 1
    result = subprocess.run(command, text=True, capture_output=True, check=False)
    if result.returncode != 0:
        print(f"ERROR: failed command: {' '.join(command)}", file=sys.stderr)
        if result.stderr:
            print(result.stderr, file=sys.stderr)
    return result.returncode
```

- [ ] **Step 4: Wire Claude install in CLI**

Modify `cmd_install` and `cmd_uninstall` in `src/ai_quant_toolkit/_cli.py`:

```python
def verify_importable() -> None:
    import ai_quant_toolkit  # noqa: F401


def write_runtime_registry() -> None:
    home = aiqt_home()
    home.mkdir(parents=True, exist_ok=True)
    (home / "python_path").write_text(sys.executable + "\n", encoding="utf-8")


def cmd_install(args: argparse.Namespace) -> int:
    platform = require_option(args.platform, "platform", PLATFORMS)
    bundle = require_option(args.bundle, "bundle", BUNDLES)
    verify_importable()
    write_runtime_registry()
    if platform == "claude-code":
        from ai_quant_toolkit.installer.claude import install

        return install(bundle, args.scope, aiqt_home(), dry_run=args.dry_run)
    print(f"ERROR: unsupported install platform: {platform}", file=sys.stderr)
    return 2


def cmd_uninstall(args: argparse.Namespace) -> int:
    platform = require_option(args.platform, "platform", PLATFORMS)
    bundle = require_option(args.bundle, "bundle", BUNDLES)
    if platform == "claude-code":
        from ai_quant_toolkit.installer.claude import uninstall

        return uninstall(bundle, args.scope)
    print(f"ERROR: unsupported uninstall platform: {platform}", file=sys.stderr)
    return 2
```

- [ ] **Step 5: Run Claude tests**

Run:

```bash
python -m pytest -q tests/installer/test_claude.py tests/test_cli.py
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/ai_quant_toolkit tests/installer/test_claude.py tests/test_cli.py
git commit -m "feat: install aiqt bundles into claude code"
```

---

### Task 8: Codex Installer

**Files:**
- Create: `src/ai_quant_toolkit/installer/codex.py`
- Modify: `src/ai_quant_toolkit/_cli.py`
- Create: `tests/installer/test_codex.py`

- [ ] **Step 1: Write Codex installer tests**

Create `tests/installer/test_codex.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify failure**

Run:

```bash
python -m pytest -q tests/installer/test_codex.py
```

Expected: FAIL because `installer/codex.py` does not exist or CLI dispatch is incomplete.

- [ ] **Step 3: Check the Codex project-scope spike result**

Read `docs/superpowers/spikes/2026-06-07-codex-relative-skill-path.md`.

Expected implementation setting:

- If the file says `## Result` then `Supported.`, set `PROJECT_SCOPE_SUPPORTED = True`.
- If the file says `Unsupported in this implementation pass.`, set `PROJECT_SCOPE_SUPPORTED = False`.

- [ ] **Step 4: Implement Codex installer**

Create `src/ai_quant_toolkit/installer/codex.py`:

```python
from __future__ import annotations

import shutil
import sys
from pathlib import Path

from ai_quant_toolkit.installer._util import copy_resource_tree
from ai_quant_toolkit.installer.bundles import bundle_root, load_bundle
from ai_quant_toolkit.installer.markers import ManagedMarker, ensure_managed_or_absent, now_utc_iso, write_marker


PROJECT_SCOPE_SUPPORTED = False


def user_paths(bundle: str) -> tuple[Path, Path]:
    home = Path.home()
    return home / ".codex" / "agents" / f"aiqt-{bundle}.toml", home / ".agents" / "skills" / f"aiqt-{bundle}"


def project_paths(bundle: str) -> tuple[Path, Path]:
    return Path(".codex") / "agents" / f"aiqt-{bundle}.toml", Path(".codex") / "skills" / f"aiqt-{bundle}"


def marker_for(bundle: str, version: str, scope: str) -> ManagedMarker:
    return ManagedMarker(
        version=version,
        bundle=bundle,
        platform="codex",
        scope=scope,
        installed_at=now_utc_iso(),
    )


def render_agent_toml(bundle_name: str, skills_dir: Path, scope: str, marker: ManagedMarker) -> str:
    bundle = load_bundle(bundle_name)
    skill_paths = []
    for skill in bundle.skills:
        skill_path = skills_dir / Path(skill).relative_to("skills")
        path_value = str(skill_path if scope == "user" else Path(".codex") / "skills" / f"aiqt-{bundle_name}" / Path(skill).relative_to("skills"))
        skill_paths.append(path_value)
    blocks = "\n\n".join(f'[[skills.config]]\npath = "{path}"\nenabled = true' for path in skill_paths)
    return (
        f'name = "{bundle.plugin_name}"\n'
        f'description = "AIQT {bundle.name} bundle"\n'
        'developer_instructions = """Use AIQT stage boundaries and bundled skills. '
        'Use python -m ai_quant_toolkit env python before running AIQT primitives."""\n\n'
        "[aiqt]\n"
        "managed = true\n"
        f'version = "{marker.version}"\n'
        f'bundle = "{marker.bundle}"\n'
        f'platform = "{marker.platform}"\n'
        f'scope = "{marker.scope}"\n'
        f'installed_at = "{marker.installed_at}"\n\n'
        f"{blocks}\n"
    )


def install(bundle_name: str, scope: str, dry_run: bool = False) -> int:
    if scope == "project" and not PROJECT_SCOPE_SUPPORTED:
        print("ERROR: Codex project scope requires verified relative skills.config paths. Use --scope user.", file=sys.stderr)
        return 1
    bundle = load_bundle(bundle_name)
    agent_path, skills_dir = user_paths(bundle_name) if scope == "user" else project_paths(bundle_name)
    marker = marker_for(bundle_name, bundle.version, scope)
    if dry_run:
        print(f"Codex agent: {agent_path if bundle.kind == 'agent' else '(none)'}")
        print(f"Codex skills: {skills_dir}")
        return 0
    ensure_managed_or_absent(skills_dir)
    if agent_path.exists() and bundle.kind == "agent":
        text = agent_path.read_text(encoding="utf-8")
        if "[aiqt]" not in text or "managed = true" not in text:
            raise FileExistsError(f"target exists but is not AIQT-managed: {agent_path}")
    if skills_dir.exists():
        shutil.rmtree(skills_dir)
    skills_dir.mkdir(parents=True, exist_ok=True)
    source_root = bundle_root(bundle_name).joinpath("skills")
    copy_resource_tree(source_root, skills_dir)
    write_marker(skills_dir, marker)
    if bundle.kind == "agent":
        agent_path.parent.mkdir(parents=True, exist_ok=True)
        agent_path.write_text(render_agent_toml(bundle_name, skills_dir, scope, marker), encoding="utf-8")
    return 0


def uninstall(bundle_name: str, scope: str) -> int:
    bundle = load_bundle(bundle_name)
    agent_path, skills_dir = user_paths(bundle_name) if scope == "user" else project_paths(bundle_name)
    if skills_dir.exists():
        from ai_quant_toolkit.installer.markers import is_managed_dir

        if is_managed_dir(skills_dir):
            shutil.rmtree(skills_dir)
        else:
            print(f"WARN skipping unmanaged target: {skills_dir}", file=sys.stderr)
    if bundle.kind == "agent" and agent_path.exists():
        text = agent_path.read_text(encoding="utf-8")
        if "[aiqt]" in text and "managed = true" in text:
            agent_path.unlink()
        else:
            print(f"WARN skipping unmanaged target: {agent_path}", file=sys.stderr)
    return 0
```

- [ ] **Step 5: Wire Codex install in CLI**

Modify `cmd_install` and `cmd_uninstall` in `src/ai_quant_toolkit/_cli.py` so the Codex branch calls the new module:

```python
    if platform == "codex":
        from ai_quant_toolkit.installer.codex import install

        return install(bundle, args.scope, dry_run=args.dry_run)
```

and:

```python
    if platform == "codex":
        from ai_quant_toolkit.installer.codex import uninstall

        return uninstall(bundle, args.scope)
```

- [ ] **Step 6: Run Codex tests**

Run:

```bash
python -m pytest -q tests/installer/test_codex.py tests/test_cli.py
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add src/ai_quant_toolkit tests/installer/test_codex.py
git commit -m "feat: install aiqt bundles into codex"
```

---

### Task 9: Doctor Diagnostics

**Files:**
- Create: `src/ai_quant_toolkit/_doctor.py`
- Modify: `src/ai_quant_toolkit/_cli.py`
- Create: `tests/test_doctor.py`

- [ ] **Step 1: Write doctor tests**

Create `tests/test_doctor.py`:

```python
from __future__ import annotations

import json
import os
import subprocess
import sys


def run_cli(env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "ai_quant_toolkit", *args],
        text=True,
        capture_output=True,
        check=False,
        env=env,
    )


def test_doctor_json_clean_state(tmp_path) -> None:
    env = os.environ.copy()
    env["HOME"] = str(tmp_path / "home")
    env["AIQT_HOME"] = str(tmp_path / "aiqt")
    result = run_cli(env, "doctor", "--json")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["runtime_registry"]["valid"] is False
    assert data["platforms"]["claude-code"]["detected"] is False
    assert data["platforms"]["codex"]["detected"] is False


def test_doctor_reports_runtime_registry(tmp_path) -> None:
    env = os.environ.copy()
    env["HOME"] = str(tmp_path / "home")
    aiqt_home = tmp_path / "aiqt"
    aiqt_home.mkdir()
    (aiqt_home / "python_path").write_text(sys.executable + "\n", encoding="utf-8")
    env["AIQT_HOME"] = str(aiqt_home)
    result = run_cli(env, "doctor", "--json")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["runtime_registry"]["valid"] is True
    assert data["runtime_registry"]["python"] == sys.executable


def test_doctor_reports_installed_codex_bundle(tmp_path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["AIQT_HOME"] = str(tmp_path / "aiqt")
    install = run_cli(env, "install", "--platform", "codex", "--bundle", "signal-researcher")
    assert install.returncode == 0, install.stderr

    result = run_cli(env, "doctor", "--json")

    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    bundle = data["platforms"]["codex"]["bundles"]["signal-researcher"]
    assert bundle["status"] == "installed"
    assert bundle["installed_version"] == data["python"]["version"]
    assert bundle["scope"] == "user"
    assert bundle["stale"] is False


def test_doctor_reports_installed_claude_bundle(tmp_path) -> None:
    home = tmp_path / "home"
    plugins_dir = home / ".claude" / "plugins"
    plugins_dir.mkdir(parents=True)
    (plugins_dir / "installed_plugins.json").write_text(
        json.dumps(
            {
                "plugins": [
                    {
                        "name": "aiqt-signal-researcher",
                        "marketplace": "aiqt",
                        "version": "0.1.0",
                        "scope": "user",
                        "installed_at": "2026-06-07T17:00:00+00:00",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["AIQT_HOME"] = str(tmp_path / "aiqt")

    result = run_cli(env, "doctor", "--json")

    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    bundle = data["platforms"]["claude-code"]["bundles"]["signal-researcher"]
    assert bundle["status"] == "installed"
    assert bundle["installed_version"] == "0.1.0"
    assert bundle["scope"] == "user"
```

- [ ] **Step 2: Run tests to verify failure**

Run:

```bash
python -m pytest -q tests/test_doctor.py
```

Expected: FAIL because doctor CLI returns skeleton code.

- [ ] **Step 3: Implement `_doctor.py`**

Create `src/ai_quant_toolkit/_doctor.py`:

```python
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import ai_quant_toolkit

from ai_quant_toolkit._cli import BUNDLES, aiqt_home
from ai_quant_toolkit.installer.markers import ManagedMarker, read_marker


def dependency_status(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def runtime_status() -> dict[str, object]:
    path = aiqt_home() / "python_path"
    if not path.exists():
        return {"path": str(path), "python": None, "valid": False}
    python = path.read_text(encoding="utf-8").strip()
    return {"path": str(path), "python": python, "valid": Path(python).exists()}


def bundle_status(marker: ManagedMarker | None) -> dict[str, object]:
    if marker is None:
        return {
            "status": "not_installed",
            "scope": None,
            "installed_version": None,
            "current_version": ai_quant_toolkit.__version__,
            "installed_at": None,
            "stale": False,
        }
    return {
        "status": "installed",
        "scope": marker.scope,
        "installed_version": marker.version,
        "current_version": ai_quant_toolkit.__version__,
        "installed_at": marker.installed_at,
        "stale": marker.version != ai_quant_toolkit.__version__,
    }


def codex_marker_for_bundle(home: Path, bundle: str) -> ManagedMarker | None:
    for skills_dir in (
        home / ".agents" / "skills" / f"aiqt-{bundle}",
        Path(".codex") / "skills" / f"aiqt-{bundle}",
    ):
        marker = read_marker(skills_dir)
        if marker is not None:
            return marker
    return None


def dict_values(obj: object):
    if isinstance(obj, dict):
        yield obj
        for value in obj.values():
            yield from dict_values(value)
    elif isinstance(obj, list):
        for item in obj:
            yield from dict_values(item)


def claude_marker_for_bundle(home: Path, bundle: str) -> ManagedMarker | None:
    installed_plugins = home / ".claude" / "plugins" / "installed_plugins.json"
    if not installed_plugins.exists():
        return None
    data = json.loads(installed_plugins.read_text(encoding="utf-8"))
    plugin_name = f"aiqt-{bundle}"
    for item in dict_values(data):
        text_values = {str(value) for value in item.values()}
        if plugin_name in text_values or f"{plugin_name}@aiqt" in text_values:
            return ManagedMarker(
                version=str(item.get("version") or ai_quant_toolkit.__version__),
                bundle=bundle,
                platform="claude-code",
                scope=str(item.get("scope") or "unknown"),
                installed_at=str(item.get("installed_at") or ""),
            )
    return None


def platform_status() -> dict[str, object]:
    home = Path.home()
    return {
        "claude-code": {
            "detected": (home / ".claude").exists(),
            "bundles": {bundle: bundle_status(claude_marker_for_bundle(home, bundle)) for bundle in BUNDLES},
        },
        "codex": {
            "detected": (home / ".codex").exists() or (home / ".agents").exists() or Path(".codex").exists(),
            "bundles": {bundle: bundle_status(codex_marker_for_bundle(home, bundle)) for bundle in BUNDLES},
        },
    }


def doctor_data() -> dict[str, object]:
    return {
        "python": {
            "executable": sys.executable,
            "aiqt_importable": True,
            "version": ai_quant_toolkit.__version__,
        },
        "runtime_registry": runtime_status(),
        "dependencies": {
            "numpy": dependency_status("numpy"),
            "pandas": dependency_status("pandas"),
            "akshare": dependency_status("akshare"),
            "pyarrow": dependency_status("pyarrow"),
        },
        "platforms": platform_status(),
    }


def print_human(data: dict[str, object]) -> None:
    print(f"AIQT: {data['python']['version']}")
    print(f"Python: {data['python']['executable']}")
    runtime = data["runtime_registry"]
    print(f"Runtime registry: {runtime['python'] or 'missing'}")
    deps = data["dependencies"]
    for name, ok in deps.items():
        print(f"{name}: {'ok' if ok else 'missing'}")


def run(json_output: bool = False) -> int:
    data = doctor_data()
    if json_output:
        print(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True))
    else:
        print_human(data)
    return 0
```

- [ ] **Step 4: Wire doctor CLI**

Modify doctor setup in `src/ai_quant_toolkit/_cli.py`:

```python
def cmd_doctor(args: argparse.Namespace) -> int:
    from ai_quant_toolkit._doctor import run

    return run(json_output=args.json)
```

and:

```python
    doctor = subparsers.add_parser("doctor")
    doctor.add_argument("--json", action="store_true")
    doctor.set_defaults(func=cmd_doctor)
```

- [ ] **Step 5: Run doctor tests**

Run:

```bash
python -m pytest -q tests/test_doctor.py
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/ai_quant_toolkit/_doctor.py src/ai_quant_toolkit/_cli.py tests/test_doctor.py
git commit -m "feat: add aiqt doctor diagnostics"
```

---

### Task 10: Importability Failure And Full Installer Regression

**Files:**
- Modify: `tests/test_cli.py`
- Modify: `src/ai_quant_toolkit/_cli.py`

- [ ] **Step 1: Add importability failure test**

Append to `tests/test_cli.py`:

```python
def test_install_reports_importability_failure(monkeypatch) -> None:
    import ai_quant_toolkit._cli as cli

    def fail_importable() -> None:
        raise ModuleNotFoundError("No module named ai_quant_toolkit")

    monkeypatch.setattr(cli, "verify_importable", fail_importable)
    result = cli.main(["install", "--platform", "codex", "--bundle", "signal-research"])
    assert result == 1
```

- [ ] **Step 2: Update CLI importability handling**

Modify `cmd_install` in `src/ai_quant_toolkit/_cli.py`:

```python
    try:
        verify_importable()
    except ModuleNotFoundError:
        print("ERROR: ai_quant_toolkit is not importable from current Python.", file=sys.stderr)
        print('Fix: python -m pip install "ai-quant-toolkit[data]"', file=sys.stderr)
        print(f"Then re-run: python -m ai_quant_toolkit install --platform {platform} --bundle {bundle}", file=sys.stderr)
        return 1
```

- [ ] **Step 3: Run targeted tests**

Run:

```bash
python -m pytest -q tests/test_cli.py tests/installer tests/test_doctor.py tests/test_registry.py
```

Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add src/ai_quant_toolkit/_cli.py tests/test_cli.py
git commit -m "fix: report aiqt install importability failures"
```

---

### Task 11: Full Verification And Drift Gate

**Files:**
- No new source files expected.

- [ ] **Step 1: Rebuild bundles**

Run:

```bash
python3 scripts/build-bundles.py
```

Expected: exits 0.

- [ ] **Step 2: Run full test suite**

Run:

```bash
python -m pytest -q
```

Expected: all non-integration tests pass.

- [ ] **Step 3: Verify bundle drift**

Run:

```bash
git diff --exit-code src/ai_quant_toolkit/bundles plugins/agent-plugins
```

Expected: exits 0.

- [ ] **Step 4: Verify CLI commands manually**

Run:

```bash
python -m ai_quant_toolkit primitives list --json
python -m ai_quant_toolkit doctor --json
python -m ai_quant_toolkit env python
```

Expected:

- `primitives list --json` prints JSON list with `name`, `module`, `description`.
- `doctor --json` prints JSON object and exits 0.
- `env python` prints a Python executable path.

- [ ] **Step 5: Commit verification fixes if any**

If Steps 1-4 changed tracked files or revealed small issues, fix only the affected implementation files, then run:

```bash
git add scripts/build-bundles.py src tests plugins/agent-plugins pyproject.toml .github/workflows/sync-agent-skills.yml .gitattributes
git commit -m "fix: stabilize aiqt install runtime"
```

Skip this commit when there are no changes.
