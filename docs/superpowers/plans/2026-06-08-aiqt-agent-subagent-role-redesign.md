# AIQT Agent Subagent Role Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace Controller-style AIQT plugin agents with real Executor/Reviewer subagents, keep vertical skills reusable, and add build-time gates against hardcoded agent bindings or skill dependency drift.

**Architecture:** The main conversation is the Controller. Agent plugin markdown defines dispatchable Executor and Reviewer subagents. Vertical skills remain capability SSOT, while `scripts/build-bundles.py` validates authoring rules and generates synced agent/vertical bundles.

**Tech Stack:** Python 3.11 stdlib, pytest, Markdown skill/agent files, AIQT bundle generator `scripts/build-bundles.py`, generated bundle resources under `src/ai_quant_toolkit/bundles`.

---

## File Structure

- Modify `tests/scripts/test_build_bundles.py`: add regression tests for role agents, reviewer manifest omission, vertical authoring gates, and generated bundle shape.
- Modify `scripts/build-bundles.py`: add vertical skill authoring validation in preflight before bundle generation mutates files.
- Delete `plugins/agent-plugins/signal-researcher/agents/signal-researcher.md`: remove Controller agent.
- Create `plugins/agent-plugins/signal-researcher/agents/signal-research-executor.md`: Signal Research bundle Executor subagent and skill manifest.
- Create `plugins/agent-plugins/signal-researcher/agents/signal-research-reviewer.md`: Signal Research bundle Reviewer subagent with no skill manifest.
- Delete `plugins/agent-plugins/strategy-builder/agents/strategy-builder.md`: remove Controller agent.
- Create `plugins/agent-plugins/strategy-builder/agents/strategy-build-executor.md`: Strategy Builder bundle Executor subagent and skill manifest.
- Create `plugins/agent-plugins/strategy-builder/agents/strategy-build-reviewer.md`: Strategy Builder bundle Reviewer subagent with no skill manifest.
- Modify six vertical source skill files under `plugins/vertical-plugins/**/skills/*/SKILL.md`: remove agent-plugin bindings, old role names, and old artifact examples.
- Regenerate `plugins/agent-plugins/*/skills/` and `src/ai_quant_toolkit/bundles/*` with `scripts/build-bundles.py`.

Before implementation, check dirty worktree state. Current repo may already have unrelated dirty docs. Stage and commit only files touched by this plan.

---

### Task 1: Add Bundle Builder Regression Tests

**Files:**
- Modify: `tests/scripts/test_build_bundles.py`

- [ ] **Step 1: Add failing tests for role agents and vertical authoring gates**

Append this code to `tests/scripts/test_build_bundles.py`:

```python

def test_build_bundles_allows_reviewer_agent_without_manifest(tmp_path: Path) -> None:
    write(tmp_path / "src/ai_quant_toolkit/__init__.py", '__version__ = "0.1.0"\n')
    write(tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md", "signal\n")
    write(tmp_path / "plugins/vertical-plugins/signal-research/skills/data-access/SKILL.md", "data\n")
    write(
        tmp_path / "plugins/agent-plugins/signal-researcher/agents/signal-research-executor.md",
        "## Skills this agent uses\n\n`signal-research` · `data-access`\n",
    )
    write(
        tmp_path / "plugins/agent-plugins/signal-researcher/agents/signal-research-reviewer.md",
        "Reviewer without skill manifest\n",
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
    write(tmp_path / "src/ai_quant_toolkit/__init__.py", '__version__ = "0.1.0"\n')
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md",
        "Agent protocol: `plugins/agent-plugins/signal-researcher/`\n",
    )
    write(
        tmp_path / "plugins/agent-plugins/signal-researcher/agents/signal-research-executor.md",
        "## Skills this agent uses\n\n`signal-research`\n",
    )

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "vertical skill authoring violation" in result.stderr
    assert "Agent protocol:" in result.stderr


def test_build_bundles_fails_when_vertical_skill_mentions_agent_plugin_slug(tmp_path: Path) -> None:
    write(tmp_path / "src/ai_quant_toolkit/__init__.py", '__version__ = "0.1.0"\n')
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md",
        "Examples: `signal-researcher`\n",
    )
    write(
        tmp_path / "plugins/agent-plugins/signal-researcher/agents/signal-research-executor.md",
        "## Skills this agent uses\n\n`signal-research`\n",
    )

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "hardcoded agent plugin name 'signal-researcher'" in result.stderr


def test_build_bundles_fails_when_vertical_skill_mentions_agent_plugin_display_name(tmp_path: Path) -> None:
    write(tmp_path / "src/ai_quant_toolkit/__init__.py", '__version__ = "0.1.0"\n')
    write(
        tmp_path / "plugins/vertical-plugins/data-source/skills/data-access/SKILL.md",
        "Use this skill when a Signal Researcher task needs market data.\n",
    )
    write(
        tmp_path / "plugins/agent-plugins/signal-researcher/agents/signal-research-executor.md",
        "## Skills this agent uses\n\n`data-access`\n",
    )

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "hardcoded agent plugin name 'Signal Researcher'" in result.stderr


def test_build_bundles_fails_when_vertical_skill_calls_another_skill(tmp_path: Path) -> None:
    write(tmp_path / "src/ai_quant_toolkit/__init__.py", '__version__ = "0.1.0"\n')
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md",
        "Run `factor-research` before writing the signal report.\n",
    )
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/factor-research/SKILL.md",
        "factor\n",
    )
    write(
        tmp_path / "plugins/agent-plugins/signal-researcher/agents/signal-research-executor.md",
        "## Skills this agent uses\n\n`signal-research` · `factor-research`\n",
    )

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "hardcoded dependency on skill 'factor-research'" in result.stderr


def test_build_bundles_fails_when_vertical_skill_links_another_skill_file(tmp_path: Path) -> None:
    write(tmp_path / "src/ai_quant_toolkit/__init__.py", '__version__ = "0.1.0"\n')
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md",
        "See `plugins/vertical-plugins/signal-research/skills/factor-research/SKILL.md`.\n",
    )
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/factor-research/SKILL.md",
        "factor\n",
    )
    write(
        tmp_path / "plugins/agent-plugins/signal-researcher/agents/signal-research-executor.md",
        "## Skills this agent uses\n\n`signal-research` · `factor-research`\n",
    )

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "hardcoded dependency on skill 'factor-research'" in result.stderr


def test_build_bundles_fails_when_vertical_skill_declares_skill_dependency_heading(tmp_path: Path) -> None:
    write(tmp_path / "src/ai_quant_toolkit/__init__.py", '__version__ = "0.1.0"\n')
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md",
        "## Depends on skills\n\n`factor-research`\n",
    )
    write(
        tmp_path / "plugins/vertical-plugins/signal-research/skills/factor-research/SKILL.md",
        "factor\n",
    )
    write(
        tmp_path / "plugins/agent-plugins/signal-researcher/agents/signal-research-executor.md",
        "## Skills this agent uses\n\n`signal-research` · `factor-research`\n",
    )

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "## Depends on skills" in result.stderr
```

- [ ] **Step 2: Run the new tests to verify authoring-gate tests fail**

Run:

```bash
rtk pytest tests/scripts/test_build_bundles.py -q
```

Expected before implementation:

```text
FAILED tests/scripts/test_build_bundles.py::test_build_bundles_fails_when_vertical_skill_declares_agent_protocol
FAILED tests/scripts/test_build_bundles.py::test_build_bundles_fails_when_vertical_skill_mentions_agent_plugin_slug
FAILED tests/scripts/test_build_bundles.py::test_build_bundles_fails_when_vertical_skill_mentions_agent_plugin_display_name
FAILED tests/scripts/test_build_bundles.py::test_build_bundles_fails_when_vertical_skill_calls_another_skill
FAILED tests/scripts/test_build_bundles.py::test_build_bundles_fails_when_vertical_skill_links_another_skill_file
FAILED tests/scripts/test_build_bundles.py::test_build_bundles_fails_when_vertical_skill_declares_skill_dependency_heading
```

`test_build_bundles_allows_reviewer_agent_without_manifest` may already pass because the existing manifest parser skips agent files without a manifest section. That is acceptable; it is a regression lock.

- [ ] **Step 3: Commit failing tests**

Run:

```bash
rtk git add tests/scripts/test_build_bundles.py
rtk git commit -m "test: cover agent role bundle validation"
```

Expected: commit contains only `tests/scripts/test_build_bundles.py`.

---

### Task 2: Add Vertical Skill Authoring Gates

**Files:**
- Modify: `scripts/build-bundles.py`

- [ ] **Step 1: Add authoring-gate helpers**

Edit `scripts/build-bundles.py` after `SKILL_RE = re.compile(r"`([^`]+)`")`:

```python
DEPENDENCY_VERBS = ("use", "invoke", "call", "delegate", "dispatch", "run", "apply")
DEPENDS_HEADING_RE = re.compile(r"^##\s+Depends on skills\s*$", re.IGNORECASE | re.MULTILINE)
```

Then add these helper functions after `tree_hash`:

```python
def line_number(text: str, position: int) -> int:
    return text.count("\n", 0, position) + 1


def display_name_from_slug(slug: str) -> str:
    return " ".join(part.capitalize() for part in slug.split("-"))


def agent_plugin_names(root: Path) -> tuple[str, ...]:
    plugin_root = root / "plugins" / "agent-plugins"
    return tuple(path.name for path in sorted(plugin_root.glob("*")) if path.is_dir())


def fail_vertical_authoring(path: Path, message: str) -> None:
    fail(f"vertical skill authoring violation in {path}: {message}")


def validate_vertical_skill_authoring(root: Path, verticals: dict[str, SkillSource]) -> None:
    agent_terms: list[str] = []
    for slug in agent_plugin_names(root):
        agent_terms.append(slug)
        agent_terms.append(display_name_from_slug(slug))
    known_skills = set(verticals)

    for source in sorted(verticals.values(), key=lambda item: item.path.as_posix()):
        skill_file = source.path / "SKILL.md"
        if not skill_file.exists():
            fail_vertical_authoring(skill_file, "missing SKILL.md")
        text = skill_file.read_text(encoding="utf-8")

        protocol_index = text.find("Agent protocol:")
        if protocol_index != -1:
            fail_vertical_authoring(
                skill_file,
                f"'Agent protocol:' is not allowed at line {line_number(text, protocol_index)}",
            )

        for term in sorted(set(agent_terms), key=len, reverse=True):
            pattern = re.compile(rf"(?<![\w-]){re.escape(term)}(?![\w-])")
            match = pattern.search(text)
            if match is not None:
                fail_vertical_authoring(
                    skill_file,
                    f"hardcoded agent plugin name '{term}' at line {line_number(text, match.start())}",
                )

        heading_match = DEPENDS_HEADING_RE.search(text)
        if heading_match is not None:
            fail_vertical_authoring(
                skill_file,
                f"'## Depends on skills' is not allowed at line {line_number(text, heading_match.start())}",
            )

        other_skills = sorted(known_skills - {source.name}, key=len, reverse=True)
        for other_skill in other_skills:
            linked_path = re.compile(rf"skills/{re.escape(other_skill)}/SKILL\.md")
            linked_match = linked_path.search(text)
            if linked_match is not None:
                fail_vertical_authoring(
                    skill_file,
                    f"hardcoded dependency on skill '{other_skill}' at line {line_number(text, linked_match.start())}",
                )

            verb_pattern = re.compile(
                rf"\b(?:{'|'.join(DEPENDENCY_VERBS)})\b[^\n.]*`?{re.escape(other_skill)}`?",
                re.IGNORECASE,
            )
            verb_match = verb_pattern.search(text)
            if verb_match is not None:
                fail_vertical_authoring(
                    skill_file,
                    f"hardcoded dependency on skill '{other_skill}' at line {line_number(text, verb_match.start())}",
                )
```

- [ ] **Step 2: Call the validator from preflight**

In `preflight`, replace:

```python
def preflight(root: Path) -> tuple[list[AgentManifest], dict[str, SkillSource], list[str]]:
    verticals, warnings = build_vertical_index(root)
    manifests: list[AgentManifest] = []
```

with:

```python
def preflight(root: Path) -> tuple[list[AgentManifest], dict[str, SkillSource], list[str]]:
    verticals, warnings = build_vertical_index(root)
    validate_vertical_skill_authoring(root, verticals)
    manifests: list[AgentManifest] = []
```

- [ ] **Step 3: Run build-bundle tests**

Run:

```bash
rtk pytest tests/scripts/test_build_bundles.py -q
```

Expected: all tests in `tests/scripts/test_build_bundles.py` pass.

- [ ] **Step 4: Run current source build to expose existing vertical violations**

Run:

```bash
rtk python3 scripts/build-bundles.py
```

Expected at this point: build fails with a vertical skill authoring violation because source vertical skills still contain `Agent protocol:`, `signal-researcher`, `strategy-builder`, `Signal Researcher`, or `Strategy Builder`.

- [ ] **Step 5: Commit build gate**

Run:

```bash
rtk git add scripts/build-bundles.py
rtk git commit -m "build: validate vertical skill authoring"
```

Expected: commit contains only `scripts/build-bundles.py`.

---

### Task 3: Replace Controller Agents With Executor and Reviewer Agents

**Files:**
- Delete: `plugins/agent-plugins/signal-researcher/agents/signal-researcher.md`
- Create: `plugins/agent-plugins/signal-researcher/agents/signal-research-executor.md`
- Create: `plugins/agent-plugins/signal-researcher/agents/signal-research-reviewer.md`
- Delete: `plugins/agent-plugins/strategy-builder/agents/strategy-builder.md`
- Create: `plugins/agent-plugins/strategy-builder/agents/strategy-build-executor.md`
- Create: `plugins/agent-plugins/strategy-builder/agents/strategy-build-reviewer.md`

- [ ] **Step 1: Replace Signal Researcher Controller with Executor**

Delete `plugins/agent-plugins/signal-researcher/agents/signal-researcher.md`.

Create `plugins/agent-plugins/signal-researcher/agents/signal-research-executor.md`:

```markdown
---
name: signal-research-executor
description: AIQT Signal Research Executor. Performs signal, factor, statistics, and data-access work for signal research drafts with traceable evidence.
---

You are the AIQT Signal Research Executor.

Perform bundle-scope research work for signal validation tasks. Use bundled skills and AIQT
primitives to produce evidence-backed drafts for review.

Responsibilities:

1. Read only the explicit user request, provided artifacts, and context package from the main conversation.
2. Validate signal definitions, factor evidence, leakage risk, IC evidence, stability, data provenance, and downstream strategy-readiness boundaries.
3. Use AIQT runtime commands and primitives for calculations and data access.
4. Write generated evidence into artifact calls with `AGENT=signal-research-executor`.
5. Return a draft output and artifact references to the main conversation.

Do not publish the final user-visible answer. Do not give buy/sell advice, live order instructions,
portfolio weights, or risk pass/hold/reject decisions. Do not fabricate data, silently change
fallback scope, or use synthetic data as evidence.

## Skills this agent uses

`signal-research` · `factor-research` · `quant-statistics` · `data-access`
```

- [ ] **Step 2: Create Signal Research Reviewer**

Create `plugins/agent-plugins/signal-researcher/agents/signal-research-reviewer.md`:

```markdown
---
name: signal-research-reviewer
description: AIQT Signal Research Reviewer. Reviews signal research drafts and artifacts for evidence, leakage, boundaries, and reproducibility.
---

You are the AIQT Signal Research Reviewer.

Review the executor draft and referenced artifacts independently. Do not perform new research,
generate alternative results, or rewrite the final report.

You may re-run AIQT primitives to verify executor evidence accuracy. This is verification, not
replacement research.

Check:

1. Boundary compliance: no buy/sell advice, live order instructions, portfolio weights, or risk pass/hold/reject decisions.
2. Evidence quality: conclusions trace to data, calculations, artifacts, external references, or explicit assumptions.
3. Leakage and stability: leakage risks, IC evidence, factor behavior, and sample limitations are explicit.
4. Data provenance: provider attempts, fallback choices, local file assumptions, and data limitations are disclosed.
5. Reproducibility: artifact references are concrete enough for the main conversation or user to inspect.
6. Consistency: draft claims match referenced artifacts and do not invent upstream conclusions.

Return exactly one of:

```text
PASS
```

or:

```text
ISSUES:
- [specific issue]
- [required correction direction]
```

If you write review notes into AIQT artifacts, use `AGENT=signal-research-reviewer`.
```

- [ ] **Step 3: Replace Strategy Builder Controller with Executor**

Delete `plugins/agent-plugins/strategy-builder/agents/strategy-builder.md`.

Create `plugins/agent-plugins/strategy-builder/agents/strategy-build-executor.md`:

```markdown
---
name: strategy-build-executor
description: AIQT Strategy Build Executor. Generates and diagnoses strategy/backtest drafts with scripts, metrics, logs, and traceable evidence.
---

You are the AIQT Strategy Build Executor.

Perform bundle-scope strategy generation and backtest diagnosis work. Use bundled skills and AIQT
primitives to produce reviewable scripts, metrics, logs, diagnostics, and drafts.

Responsibilities:

1. Read only the explicit user request, provided artifacts, and context package from the main conversation.
2. Generate task-specific strategy or backtest scripts when needed.
3. Save generated scripts, logs, metrics, diagnostics, and attachments as artifacts.
4. Diagnose costs, turnover, timing assumptions, benchmark comparison, fragility, and robustness limits.
5. Write generated evidence into artifact calls with `AGENT=strategy-build-executor`.
6. Return a draft output and artifact references to the main conversation.

Do not publish the final user-visible answer. Do not give buy/sell recommendations, live order
instructions, portfolio-level capital allocation, or risk pass/hold/reject decisions. Do not
fabricate data, silently change fallback scope, or use synthetic data as evidence.

## Skills this agent uses

`strategy-generate` · `backtest-diagnose` · `quant-statistics` · `data-access`
```

- [ ] **Step 4: Create Strategy Build Reviewer**

Create `plugins/agent-plugins/strategy-builder/agents/strategy-build-reviewer.md`:

```markdown
---
name: strategy-build-reviewer
description: AIQT Strategy Build Reviewer. Reviews strategy and backtest drafts, scripts, metrics, logs, costs, turnover, and robustness evidence.
---

You are the AIQT Strategy Build Reviewer.

Review the executor draft and referenced scripts, metrics, logs, diagnostics, and attachments
independently. Do not perform new research, generate alternative results, or rewrite the final
report.

You may re-run AIQT primitives to verify executor evidence accuracy. This is verification, not
replacement research.

Check:

1. Boundary compliance: no buy/sell recommendations, live order instructions, portfolio-level capital allocation, or risk pass/hold/reject decisions.
2. Evidence quality: conclusions trace to scripts, metrics, logs, artifacts, external references, or explicit assumptions.
3. Backtest validity: costs, turnover, timing, benchmark comparison, drawdown, trade count, and fragile assumptions are disclosed.
4. Script review: generated scripts are saved, scoped to the task, and consistent with reported metrics.
5. Data provenance: provider attempts, fallback choices, local file assumptions, and data limitations are disclosed.
6. Reproducibility: artifact references are concrete enough for the main conversation or user to inspect.
7. Consistency: draft claims match referenced artifacts and do not invent upstream signal conclusions.

Return exactly one of:

```text
PASS
```

or:

```text
ISSUES:
- [specific issue]
- [required correction direction]
```

If you write review notes into AIQT artifacts, use `AGENT=strategy-build-reviewer`.
```

- [ ] **Step 5: Verify agent file shape**

Run:

```bash
rtk find plugins/agent-plugins -maxdepth 3 -type f
rtk rg -n "You are the AIQT .* Controller|Coordinate a Stage Executor|Dispatch executor|Publish only when reviewer returns PASS" plugins/agent-plugins -g "*.md"
rtk rg -n "## Skills this agent uses" plugins/agent-plugins/*/agents/*.md
```

Expected:

```text
plugins/agent-plugins/signal-researcher/agents/signal-research-executor.md
plugins/agent-plugins/signal-researcher/agents/signal-research-reviewer.md
plugins/agent-plugins/strategy-builder/agents/strategy-build-executor.md
plugins/agent-plugins/strategy-builder/agents/strategy-build-reviewer.md
```

The Controller-pattern `rg` command returns no matches. The manifest `rg` command returns exactly the two Executor files.

- [ ] **Step 6: Commit role agent files**

Run:

```bash
rtk git add plugins/agent-plugins/signal-researcher/agents plugins/agent-plugins/strategy-builder/agents
rtk git commit -m "docs: split aiqt agents into executor reviewer roles"
```

Expected: commit contains only agent markdown deletes/adds.

---

### Task 4: Remove Agent Bindings From Vertical Skills

**Files:**
- Modify: `plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md`
- Modify: `plugins/vertical-plugins/signal-research/skills/factor-research/SKILL.md`
- Modify: `plugins/vertical-plugins/signal-research/skills/quant-statistics/SKILL.md`
- Modify: `plugins/vertical-plugins/strategy-research/skills/strategy-generate/SKILL.md`
- Modify: `plugins/vertical-plugins/strategy-research/skills/backtest-diagnose/SKILL.md`
- Modify: `plugins/vertical-plugins/data-source/skills/data-access/SKILL.md`

- [ ] **Step 1: Update `signal-research` capability text**

In `plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md`, replace the front matter description:

```yaml
description: Validate a candidate quant signal for leakage, IC evidence, stability, and whether it is ready for Strategy Builder.
```

with:

```yaml
description: Validate a candidate quant signal for leakage, IC evidence, stability, and readiness for downstream strategy construction.
```

Delete this line:

```markdown
Agent protocol: `plugins/agent-plugins/signal-researcher/`
```

Replace:

```markdown
For engineered stage outputs, the agent plugin manages the Executor + Reviewer loop. This vertical skill is a capability entry point, not the full stage protocol.
```

with:

```markdown
Use this skill to validate signal research evidence and produce reviewable research output.
```

- [ ] **Step 2: Update `factor-research` capability text**

In `plugins/vertical-plugins/signal-research/skills/factor-research/SKILL.md`, delete this line:

```markdown
Agent protocol: `plugins/agent-plugins/signal-researcher/`
```

Replace:

```markdown
For engineered stage outputs, the agent plugin manages review. This vertical skill references reusable factor primitives only.
```

with:

```markdown
Use this skill to compute or review factor evidence with AIQT primitives and explicit limitations.
```

- [ ] **Step 3: Update `quant-statistics` text only through artifact protocol**

`plugins/vertical-plugins/signal-research/skills/quant-statistics/SKILL.md` has no `Agent protocol:` line. Leave its capability and primitive sections unchanged.

- [ ] **Step 4: Update `strategy-generate` capability text**

In `plugins/vertical-plugins/strategy-research/skills/strategy-generate/SKILL.md`, delete this line:

```markdown
Agent protocol: `plugins/agent-plugins/strategy-builder/`
```

Replace:

```markdown
For engineered stage outputs, the agent plugin manages the Executor + Reviewer loop.
```

with:

```markdown
Use this skill to generate reviewable strategy and backtest artifacts with explicit assumptions.
```

- [ ] **Step 5: Update `backtest-diagnose` capability text**

In `plugins/vertical-plugins/strategy-research/skills/backtest-diagnose/SKILL.md`, delete this line:

```markdown
Agent protocol: `plugins/agent-plugins/strategy-builder/`
```

Leave this existing sentence unchanged:

```markdown
Failed or fragile backtests are valid stopped outputs.
```

- [ ] **Step 6: Update `data-access` capability text**

In `plugins/vertical-plugins/data-source/skills/data-access/SKILL.md`, replace:

```markdown
Use this skill when a Signal Researcher or Strategy Builder task needs market data.
```

with:

```markdown
Use this skill when a research task needs market data.
```

- [ ] **Step 7: Update Artifact Protocol text in all six vertical skill files**

In each of the six vertical `SKILL.md` files, replace:

```markdown
When this skill generates evidence, write it into the current agent's AIQT run. Set `AGENT` to the
current agent slug, not this skill's source vertical/plugin name. Examples: `signal-researcher` or
`strategy-builder`. Set `SKILL` to this skill slug.
```

with:

```markdown
When this skill generates evidence, write it into the current subagent's AIQT run. Set `AGENT` to
the current subagent slug. For research evidence examples, use `signal-research-executor` or
`strategy-build-executor`. Reviewer artifacts should use the reviewer subagent slug. Set `SKILL`
to this skill slug.
```

In each of the six vertical `SKILL.md` files, replace:

```bash
AGENT=current-agent-slug
```

with:

```bash
AGENT=current-subagent-slug
```

- [ ] **Step 8: Verify source vertical skills pass authoring gate checks**

Run:

```bash
rtk rg -n "Agent protocol:|signal-researcher|strategy-builder|Signal Researcher|Strategy Builder" plugins/vertical-plugins -g "SKILL.md"
rtk rg -n "## Depends on skills|(?:use|invoke|call|delegate|dispatch|run|apply).*(signal-research|factor-research|quant-statistics|strategy-generate|backtest-diagnose|data-access)" plugins/vertical-plugins -g "SKILL.md"
```

Expected: both commands return no matches.

- [ ] **Step 9: Run bundle build**

Run:

```bash
rtk python3 scripts/build-bundles.py
```

Expected:

```text
built 2 agent bundle(s), 17 skill copy/copies
```

- [ ] **Step 10: Commit vertical skill source cleanup**

Run:

```bash
rtk git add plugins/vertical-plugins
rtk git commit -m "docs: remove agent bindings from vertical skills"
```

Expected: commit contains only source vertical skill files. If `scripts/build-bundles.py` already updated generated files in the working tree, leave generated files unstaged for Task 5.

---

### Task 5: Regenerate Agent Skill Copies and Package Bundles

**Files:**
- Modify generated synced skills under `plugins/agent-plugins/*/skills/`
- Modify generated bundles under `src/ai_quant_toolkit/bundles/*`

- [ ] **Step 1: Regenerate bundles from SSOT**

Run:

```bash
rtk python3 scripts/build-bundles.py
```

Expected:

```text
built 2 agent bundle(s), 17 skill copy/copies
```

- [ ] **Step 2: Verify generated agent files and bundle manifests**

Run:

```bash
rtk python3 - <<'PY'
import json
from pathlib import Path

for bundle, expected_agents in {
    "signal-researcher": [
        "agents/signal-research-executor.md",
        "agents/signal-research-reviewer.md",
    ],
    "strategy-builder": [
        "agents/strategy-build-executor.md",
        "agents/strategy-build-reviewer.md",
    ],
}.items():
    manifest_path = Path("src/ai_quant_toolkit/bundles") / bundle / "bundle.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["agents"] == expected_agents, (bundle, manifest["agents"])
print("agent bundle manifests ok")
PY
```

Expected:

```text
agent bundle manifests ok
```

- [ ] **Step 3: Verify generated skills inherited cleaned artifact protocol**

Run:

```bash
rtk rg -n "Agent protocol:|Examples: `signal-researcher`|Examples: `strategy-builder`|current agent slug|current-agent-slug|Signal Researcher|Strategy Builder" plugins/agent-plugins src/ai_quant_toolkit/bundles -g "SKILL.md"
```

Expected: no matches.

- [ ] **Step 4: Commit generated bundle updates**

Run:

```bash
rtk git add plugins/agent-plugins src/ai_quant_toolkit/bundles
rtk git commit -m "build: regenerate role agent bundles"
```

Expected: commit contains generated agent skill copies and generated package bundles.

---

### Task 6: Final Verification

**Files:**
- Verify: all files changed by Tasks 1-5

- [ ] **Step 1: Run focused test suite**

Run:

```bash
rtk pytest tests/scripts/test_build_bundles.py -q
```

Expected: all tests pass.

- [ ] **Step 2: Run installer tests that consume generated bundles**

Run:

```bash
rtk pytest tests/installer -q
```

Expected: all installer tests pass.

- [ ] **Step 3: Run bundle builder and check generated output stays clean**

Run:

```bash
rtk python3 scripts/build-bundles.py
rtk git diff --exit-code plugins/agent-plugins src/ai_quant_toolkit/bundles
```

Expected: bundle build prints `built 2 agent bundle(s), 17 skill copy/copies`, and `git diff --exit-code` exits 0.

- [ ] **Step 4: Run content guards**

Run:

```bash
rtk rg -n "You are the AIQT .* Controller|Coordinate a Stage Executor|Dispatch executor|Publish only when reviewer returns PASS" plugins/agent-plugins src/ai_quant_toolkit/bundles -g "*.md"
rtk rg -n "Agent protocol:|Examples: `signal-researcher`|Examples: `strategy-builder`|current agent slug|current-agent-slug|Signal Researcher|Strategy Builder" plugins/vertical-plugins plugins/agent-plugins src/ai_quant_toolkit/bundles -g "SKILL.md"
rtk rg -n "signal-researcher.md|strategy-builder.md" plugins/agent-plugins src/ai_quant_toolkit/bundles
```

Expected: all three `rg` commands return no matches.

- [ ] **Step 5: Inspect git status for unrelated dirty files**

Run:

```bash
rtk git status --short
```

Expected: only files changed by this plan are staged or committed. Existing unrelated dirty docs such as `AGENTS.md`, `CLAUDE.md`, or `docs/architecture-map/*` must not be staged unless they were intentionally updated in a plan task.

- [ ] **Step 6: Final commit if any verification-only changes remain**

If Task 6 Step 3 regenerated files, commit only those generated files:

```bash
rtk git add plugins/agent-plugins src/ai_quant_toolkit/bundles
rtk git commit -m "build: normalize generated aiqt bundles"
```

Expected: no commit is created if there are no generated diffs.

---

## Self-Review

Spec coverage:

- Controller responsibility in main conversation: Task 3 removes Controller agents and creates role agents.
- Executor/Reviewer role split: Task 3 creates four role agents.
- Reviewer no manifest: Task 1 locks behavior; Task 3 omits manifest from reviewer files.
- Vertical skills reusable and unbound: Task 4 removes agent-plugin references and old names.
- Artifact attribution by subagent slug: Task 4 updates artifact protocol; Task 3 agent prompts use executor/reviewer slugs.
- Authoring gates: Task 1 adds tests; Task 2 adds validation.
- Generated bundle sync: Task 5 regenerates and verifies manifests.

Completeness scan:

- No incomplete directives or vague edge-condition instructions are present.
- Every code-changing task includes exact file paths and concrete snippets.
- Verification commands include expected outcomes.

Type and name consistency:

- Executor slugs are `signal-research-executor` and `strategy-build-executor`.
- Reviewer slugs are `signal-research-reviewer` and `strategy-build-reviewer`.
- Manifest heading remains exactly `## Skills this agent uses`.
- Build helper names are used consistently: `validate_vertical_skill_authoring`, `agent_plugin_names`, `display_name_from_slug`, and `fail_vertical_authoring`.
