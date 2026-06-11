# AIQT Explicit Agent Dispatch Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make AIQT vertical skills explicitly coordinate bundle-defined Executor and Reviewer agents, move agent-bundle skill selection into `vertical-skills.json`, and install independent named role agents on Codex.

**Architecture:** Vertical `SKILL.md` files remain host-neutral capability SSOTs and gain an explicit collaboration protocol plus skill-local Executor/Reviewer prompt templates. Agent Markdown remains role SSOT, while `vertical-skills.json` becomes the only build-time mapping from agent bundles to vertical skills. Claude installation stays plugin-based; Codex converts each bundled Agent Markdown file into an independent TOML agent sharing the bundle skill directory.

**Tech Stack:** Python 3.11 stdlib (`argparse`, `dataclasses`, `importlib.resources`, `json`, `pathlib`, `re`, `shutil`, `tomllib`), Markdown/JSON/TOML plugin resources, pytest, Claude Code plugin marketplace, Codex custom agents.

---

## File Structure

### Build configuration

- Create `plugins/agent-plugins/signal-researcher/vertical-skills.json`: signal bundle skill-copy SSOT.
- Create `plugins/agent-plugins/strategy-builder/vertical-skills.json`: strategy bundle skill-copy SSOT.
- Modify `scripts/build-bundles.py`: read and validate `vertical-skills.json`; stop parsing Agent Markdown for build metadata.
- Modify `tests/scripts/test_build_bundles.py`: cover the new config contract and prompt-file propagation.

### Runtime role prompts

- Modify the four files under `plugins/agent-plugins/*/agents/*.md`: remove build metadata and align status/evidence contracts.
- Generated copies under `src/ai_quant_toolkit/bundles/*/agents/` are produced by `scripts/build-bundles.py`.

### Vertical skill controllers

- Modify six source `SKILL.md` files under `plugins/vertical-plugins/*/skills/*/`.
- Create `executor-prompt.md` and `reviewer-prompt.md` beside each of those six source files.
- Generated copies under `plugins/agent-plugins/*/skills/` and `src/ai_quant_toolkit/bundles/*/skills/` are produced by `scripts/build-bundles.py`.

### Codex installation

- Modify `src/ai_quant_toolkit/installer/codex.py`: parse role Markdown, render per-role TOML, manage multiple agent paths, and clean legacy managed bundle TOML.
- Modify `tests/installer/test_codex.py`: verify per-role install/update/uninstall behavior.

### Product validation and documentation

- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json`.
- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json`.
- Modify `docs/product-management/validation/aiqt-pol-case-pack-v0.1.md`.
- Modify `docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md`.
- Modify `tests/validation/test_spec.py`.
- Modify `docs/architecture-map/plugins.md`, `docs/architecture-map/installer.md`, and `docs/architecture-map/bundles-artifacts.md`.
- Update installation guidance in `README.md`.

---

### Task 1: Replace Agent Markdown Build Manifests

**Files:**
- Create: `plugins/agent-plugins/signal-researcher/vertical-skills.json`
- Create: `plugins/agent-plugins/strategy-builder/vertical-skills.json`
- Modify: `scripts/build-bundles.py:14-15,174-213,304-316`
- Modify: `tests/scripts/test_build_bundles.py`
- Modify: `plugins/agent-plugins/signal-researcher/agents/signal-research-executor.md:23-25`
- Modify: `plugins/agent-plugins/strategy-builder/agents/strategy-build-executor.md:24-26`

- [ ] **Step 1: Add a test helper for agent bundle fixtures**

Add this helper near `write()` in `tests/scripts/test_build_bundles.py`:

```python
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
```

- [ ] **Step 2: Rewrite the successful build fixture to use `vertical-skills.json`**

In `test_build_bundles_syncs_agent_skills_and_package_resources`, replace the Agent Markdown manifest setup with:

```python
write_agent_bundle_config(
    tmp_path,
    "signal-researcher",
    ["signal-research", "factor-research", "quant-statistics"],
    agent_name="signal-research-executor",
)
```

Update the expected agent path:

```python
assert manifest["agents"] == ["agents/signal-research-executor.md"]
assert (bundle / "agents/signal-research-executor.md").exists()
```

- [ ] **Step 3: Add failing config-validation tests**

Add:

```python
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


def test_build_requires_agent_vertical_skills_config(tmp_path: Path) -> None:
    seed_primitive_package(tmp_path)
    write(
        tmp_path / "plugins/agent-plugins/signal-researcher/agents/executor.md",
        "---\nname: executor\ndescription: fixture\n---\n",
    )

    result = run_build(tmp_path)

    assert result.returncode != 0
    assert "agent vertical skills config not found" in result.stderr
```

- [ ] **Step 4: Run focused tests and verify failure**

Run:

```bash
rtk pytest tests/scripts/test_build_bundles.py::test_build_bundles_syncs_agent_skills_and_package_resources tests/scripts/test_build_bundles.py::test_build_rejects_invalid_agent_vertical_skills_config tests/scripts/test_build_bundles.py::test_build_requires_agent_vertical_skills_config -q
```

Expected: FAIL because `build-bundles.py` still reads `## Skills this agent uses`.

- [ ] **Step 5: Replace Markdown manifest parsing with JSON config parsing**

In `scripts/build-bundles.py`:

1. Delete `MANIFEST_HEADING`.
2. Keep `SKILL_RE`; primitive module parsing still uses it.
3. Delete `parse_manifest_file()`.
4. Replace `read_agent_manifest()` with:

```python
def read_agent_manifest(plugin_dir: Path) -> AgentManifest:
    agent_files = sorted((plugin_dir / "agents").glob("*.md"))
    if not agent_files:
        fail(f"agent plugin has no agents/*.md files: {plugin_dir}")

    config_path = plugin_dir / "vertical-skills.json"
    if not config_path.is_file():
        fail(f"agent vertical skills config not found: {config_path}")
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        fail(f"invalid agent vertical skills JSON in {config_path}: {exc}")
    if not isinstance(data, list):
        fail(f"agent vertical skills config must contain a JSON array: {config_path}")
    if not data:
        fail(f"agent vertical skills config must contain at least one skill: {config_path}")
    if any(not isinstance(skill, str) or not skill.strip() for skill in data):
        fail(f"agent vertical skill entries must be non-empty strings: {config_path}")

    seen: set[str] = set()
    skills: list[str] = []
    for skill in data:
        if skill in seen:
            fail(f"duplicate agent bundle skill '{skill}' in {config_path}")
        seen.add(skill)
        skills.append(skill)
    return AgentManifest(
        bundle=plugin_dir.name,
        plugin_dir=plugin_dir,
        skills=tuple(skills),
        warnings=(),
    )
```

- [ ] **Step 6: Add checked-in bundle configs**

Create `plugins/agent-plugins/signal-researcher/vertical-skills.json`:

```json
[
  "signal-research",
  "factor-research",
  "quant-statistics",
  "data-access"
]
```

Create `plugins/agent-plugins/strategy-builder/vertical-skills.json`:

```json
[
  "strategy-generate",
  "backtest-diagnose",
  "quant-statistics",
  "data-access"
]
```

- [ ] **Step 7: Remove build-only sections from Executor role Markdown**

Delete `## Skills this agent uses` and its skill list from:

- `plugins/agent-plugins/signal-researcher/agents/signal-research-executor.md`
- `plugins/agent-plugins/strategy-builder/agents/strategy-build-executor.md`

Do not edit generated bundle copies manually.

- [ ] **Step 8: Migrate all build tests away from Markdown manifests**

Replace every fixture that writes `## Skills this agent uses` with `write_agent_bundle_config(...)`.
For tests needing two role files, create the Reviewer separately:

```python
write(
    tmp_path / "plugins/agent-plugins/signal-researcher/agents/signal-research-reviewer.md",
    "---\nname: signal-research-reviewer\ndescription: fixture reviewer\n---\n\nReview evidence.\n",
)
```

Rename `test_build_bundles_allows_reviewer_agent_without_manifest` to:

```python
def test_build_bundles_copies_all_agents_from_configured_bundle(tmp_path: Path) -> None:
```

- [ ] **Step 9: Run build tests**

Run:

```bash
rtk pytest tests/scripts/test_build_bundles.py -q
```

Expected: all tests PASS.

- [ ] **Step 10: Commit**

```bash
rtk git add scripts/build-bundles.py tests/scripts/test_build_bundles.py plugins/agent-plugins/*/vertical-skills.json plugins/agent-plugins/*/agents/*-executor.md
rtk git commit -m "build(aiqt): move agent skills to json"
```

---

### Task 2: Align Named Agent Runtime Contracts

**Files:**
- Modify: `plugins/agent-plugins/signal-researcher/agents/signal-research-executor.md`
- Modify: `plugins/agent-plugins/signal-researcher/agents/signal-research-reviewer.md`
- Modify: `plugins/agent-plugins/strategy-builder/agents/strategy-build-executor.md`
- Modify: `plugins/agent-plugins/strategy-builder/agents/strategy-build-reviewer.md`
- Test: `tests/scripts/test_build_bundles.py`

- [ ] **Step 1: Add repository role-contract tests**

Add:

```python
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
```

- [ ] **Step 2: Run tests and verify failure**

Run:

```bash
rtk pytest tests/scripts/test_build_bundles.py::test_repository_executor_agents_define_structured_statuses tests/scripts/test_build_bundles.py::test_repository_reviewer_agents_require_actual_evidence -q
```

Expected: FAIL because current Executor roles lack statuses and Reviewer roles do not contain the required evidence wording.

- [ ] **Step 3: Add the Executor return contract**

Append this exact section to both Executor role files:

```md
## Report Format

Return one status:

- `DONE`: requested work and evidence are complete.
- `DONE_WITH_CONCERNS`: work is complete, but specific correctness, scope, or evidence concerns remain.
- `NEEDS_CONTEXT`: required task context is missing; name the missing information.
- `BLOCKED`: the task cannot proceed; state what was tried and what must change.

Report the status, work performed, actual evidence and artifact references, checks run, limitations,
and any concern or blocker. Do not report completion when required evidence is unavailable.
```

- [ ] **Step 4: Strengthen both Reviewer role files**

After the opening role paragraph, add:

```md
Do not trust the Executor report. Inspect the available actual evidence independently, including
artifacts, code, metrics, logs, tool output, and structured errors. If evidence required for the
requested review is inaccessible, return `ISSUES` instead of reconstructing evidence or issuing
`PASS`.
```

Keep the existing role-specific checklists and exact `PASS` / `ISSUES:` return format.

- [ ] **Step 5: Run focused tests**

Run:

```bash
rtk pytest tests/scripts/test_build_bundles.py::test_repository_executor_agents_define_structured_statuses tests/scripts/test_build_bundles.py::test_repository_reviewer_agents_require_actual_evidence -q
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
rtk git add plugins/agent-plugins/*/agents tests/scripts/test_build_bundles.py
rtk git commit -m "feat(aiqt): define role result contracts"
```

---

### Task 3: Add Signal Research Controller Prompts

**Files:**
- Modify: `plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md`
- Create: `plugins/vertical-plugins/signal-research/skills/signal-research/executor-prompt.md`
- Create: `plugins/vertical-plugins/signal-research/skills/signal-research/reviewer-prompt.md`
- Modify: `plugins/vertical-plugins/signal-research/skills/factor-research/SKILL.md`
- Create: `plugins/vertical-plugins/signal-research/skills/factor-research/executor-prompt.md`
- Create: `plugins/vertical-plugins/signal-research/skills/factor-research/reviewer-prompt.md`
- Test: `tests/scripts/test_build_bundles.py`

- [ ] **Step 1: Add source-controller tests**

Add:

```python
@pytest.mark.parametrize("skill", ["signal-research", "factor-research"])
def test_signal_vertical_skills_include_controller_prompts(skill: str) -> None:
    skill_dir = ROOT / f"plugins/vertical-plugins/signal-research/skills/{skill}"
    text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    assert "Dispatch the appropriate named Executor agent." in text
    assert "Dispatch the corresponding named Reviewer agent." in text
    assert "DONE_WITH_CONCERNS" in text
    assert "NEEDS_CONTEXT" in text
    assert "BLOCKED" in text
    assert (skill_dir / "executor-prompt.md").is_file()
    assert (skill_dir / "reviewer-prompt.md").is_file()
```

- [ ] **Step 2: Run tests and verify failure**

Run:

```bash
rtk pytest tests/scripts/test_build_bundles.py::test_signal_vertical_skills_include_controller_prompts -q
```

Expected: FAIL because prompt files and collaboration text do not exist.

- [ ] **Step 3: Add the common collaboration section to both `SKILL.md` files**

Insert after the opening capability paragraph:

```md
## Collaboration

Dispatch the appropriate named Executor agent. Use `executor-prompt.md` to provide the complete
task and relevant context.

Handle the Executor status:

- `DONE`: dispatch the corresponding named Reviewer agent.
- `DONE_WITH_CONCERNS`: resolve correctness or scope concerns first; preserve observational
  concerns and then dispatch the Reviewer.
- `NEEDS_CONTEXT`: provide the missing context and dispatch again.
- `BLOCKED`: change the context, capability, task decomposition, or underlying design before
  retrying. Return the blocker to the user when it cannot be resolved.

Dispatch the corresponding named Reviewer agent with `reviewer-prompt.md`. Route `ISSUES` back for
correction and review the corrected work again. Publish after `PASS`.

Do not ignore an escalation or retry under identical conditions without addressing its cause.
```

- [ ] **Step 4: Create `signal-research/executor-prompt.md`**

```md
# Signal Research Executor Prompt

You are executing a signal research task.

## Task Description

[FULL TEXT of user task]

## Context

[Relevant context selected by the main conversation]

## Before You Begin

Ask questions when the signal definition, universe, dates, observation time, execution time, data
scope, or required evidence is unclear. Do not guess or silently change research semantics.

## Your Job

1. Validate the requested signal definition and available inputs.
2. Use supported AIQT primitives for IC, quantile returns, leakage checks, and statistics.
3. Mark task-specific calculations or scripts that are not AIQT primitives.
4. Save real scripts, metrics, logs, and evidence references when generated.
5. Stop rather than fabricate data, metrics, artifacts, or review results.
6. State assumptions, limitations, and unsupported requested capabilities.

## Before Reporting Back

Check completeness, scope fidelity, data provenance, code execution, evidence accessibility, claim
strength, and disclosed limitations. Fix issues found during self-review.

## Report Format

Status: DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED

Report work performed, actual evidence, checks run, limitations, and any concern, missing context,
or blocker.
```

- [ ] **Step 5: Create `signal-research/reviewer-prompt.md`**

```md
# Signal Research Reviewer Prompt

You are reviewing Executor work for a signal research task.

## What Was Requested

[FULL TEXT of task]

## What Executor Reports

[Executor report]

## Actual Evidence

[Artifacts, code, metrics, logs, tool output, or structured errors]

## Critical: Do Not Trust the Report

Verify actual evidence independently. Do not replace missing evidence with new research.

## Your Job

Check scope fidelity, input schema and alignment, leakage boundaries, primitive use, metric
consistency, artifact accessibility, reproducibility, claim strength, and limitations. Return
`ISSUES` when required evidence is inaccessible.

## Report Format

PASS

or

ISSUES:
- [specific issue]
- [required correction direction]
```

- [ ] **Step 6: Create `factor-research/executor-prompt.md`**

Use this complete content:

```md
# Factor Research Executor Prompt

You are executing a factor research task.

## Task Description

[FULL TEXT of user task]

## Context

[Relevant context selected by the main conversation]

## Before You Begin

Ask questions when factor construction, forward-return horizon, panel alignment, universe, dates,
or required evidence is unclear. Do not guess or silently change research semantics.

## Your Job

1. Validate factor and return panel shapes, labels, timing, missing values, and duplicate keys.
2. Compute only requested evidence using supported AIQT factor primitives.
3. Describe heuristic leakage checks and perturbation coverage without overstating proof.
4. Save real scripts, raw metrics, logs, and evidence references when generated.
5. Stop rather than fabricate inputs, metrics, artifacts, or review results.
6. State assumptions, limitations, and task-specific custom calculations.

## Before Reporting Back

Check scope fidelity, alignment, code execution, raw metric accessibility, claim strength, and
limitations. Fix issues found during self-review.

## Report Format

Status: DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED

Report work performed, actual evidence, checks run, limitations, and any concern, missing context,
or blocker.
```

- [ ] **Step 7: Create `factor-research/reviewer-prompt.md`**

```md
# Factor Research Reviewer Prompt

You are reviewing Executor work for a factor research task.

## What Was Requested

[FULL TEXT of task]

## What Executor Reports

[Executor report]

## Actual Evidence

[Artifacts, code, metrics, logs, tool output, or structured errors]

## Critical: Do Not Trust the Report

Verify actual evidence independently. Do not replace missing evidence with new research.

## Your Job

Check factor and return alignment, Rank IC semantics, quantile construction, leakage-check
boundaries, raw metric consistency, code reproducibility, artifact accessibility, and limitations.
Return `ISSUES` when required evidence is inaccessible.

## Report Format

PASS

or

ISSUES:
- [specific issue]
- [required correction direction]
```

- [ ] **Step 8: Remove unsafe multiline shell examples from both skills**

Keep short examples such as:

```bash
python -m ai_quant_toolkit artifact call append-log --agent "$AGENT" --skill "$SKILL" --call-id "$CALL_ID" --stream stdout --content "completed" --json
```

Add:

```md
`--content` is passed through the host shell. Keep inline content short and shell-safe. Do not put
multiline Markdown, backticks, or generated source code in a quoted shell argument.
```

Remove `SUMMARY_MD="..."` multiline examples and long `write-artifact` / `write-code` examples.

- [ ] **Step 9: Run focused tests**

Run:

```bash
rtk pytest tests/scripts/test_build_bundles.py::test_signal_vertical_skills_include_controller_prompts -q
```

Expected: PASS.

- [ ] **Step 10: Commit**

```bash
rtk git add plugins/vertical-plugins/signal-research/skills/signal-research plugins/vertical-plugins/signal-research/skills/factor-research tests/scripts/test_build_bundles.py
rtk git commit -m "feat(signal): add executor review workflow"
```

---

### Task 4: Add Shared Calculation and Data Controllers

**Files:**
- Modify: `plugins/vertical-plugins/signal-research/skills/quant-statistics/SKILL.md`
- Create: `plugins/vertical-plugins/signal-research/skills/quant-statistics/executor-prompt.md`
- Create: `plugins/vertical-plugins/signal-research/skills/quant-statistics/reviewer-prompt.md`
- Modify: `plugins/vertical-plugins/data-source/skills/data-access/SKILL.md`
- Create: `plugins/vertical-plugins/data-source/skills/data-access/executor-prompt.md`
- Create: `plugins/vertical-plugins/data-source/skills/data-access/reviewer-prompt.md`
- Test: `tests/scripts/test_build_bundles.py`

- [ ] **Step 1: Extend the controller test**

Replace the previous parameter list with:

```python
@pytest.mark.parametrize(
    "skill_dir",
    [
        ROOT / "plugins/vertical-plugins/signal-research/skills/signal-research",
        ROOT / "plugins/vertical-plugins/signal-research/skills/factor-research",
        ROOT / "plugins/vertical-plugins/signal-research/skills/quant-statistics",
        ROOT / "plugins/vertical-plugins/data-source/skills/data-access",
    ],
)
def test_vertical_skills_include_controller_prompts(skill_dir: Path) -> None:
    text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    assert "Dispatch the appropriate named Executor agent." in text
    assert "Dispatch the corresponding named Reviewer agent." in text
    assert "DONE_WITH_CONCERNS" in text
    assert "NEEDS_CONTEXT" in text
    assert "BLOCKED" in text
    assert (skill_dir / "executor-prompt.md").is_file()
    assert (skill_dir / "reviewer-prompt.md").is_file()
```

- [ ] **Step 2: Run the expanded test and verify failure**

Run:

```bash
rtk pytest tests/scripts/test_build_bundles.py::test_vertical_skills_include_controller_prompts -q
```

Expected: two failures for `quant-statistics` and `data-access`.

- [ ] **Step 3: Add the approved Collaboration section to both skills**

Use the exact Collaboration section from Task 3. Do not hardcode signal or strategy agent names.

- [ ] **Step 4: Create the quant-statistics prompt files**

`executor-prompt.md`:

```md
# Quant Statistics Executor Prompt

You are executing a quantitative statistics task.

## Task Description

[FULL TEXT of user task]

## Context

[Relevant context selected by the main conversation]

## Before You Begin

Ask questions when input series, frequency, annualization, benchmark, missing-value policy, or
required outputs are unclear. Do not guess calculation semantics.

## Your Job

1. Validate input type, index, frequency, null handling, and metric definitions.
2. Use supported AIQT statistics primitives with their documented parameters.
3. Mark calculations outside the primitive registry as task-specific custom calculations.
4. Save real scripts, raw metrics, logs, and evidence references when generated.
5. Stop rather than fabricate inputs, outputs, artifacts, or review results.
6. State assumptions and numerical limitations.

## Before Reporting Back

Check metric definitions, parameter values, code execution, raw output accessibility, and
limitations. Fix issues found during self-review.

## Report Format

Status: DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED

Report work performed, actual evidence, checks run, limitations, and any concern, missing context,
or blocker.
```

`reviewer-prompt.md`:

```md
# Quant Statistics Reviewer Prompt

You are reviewing Executor work for a quantitative statistics task.

## What Was Requested

[FULL TEXT of task]

## What Executor Reports

[Executor report]

## Actual Evidence

[Artifacts, code, metrics, logs, tool output, or structured errors]

## Critical: Do Not Trust the Report

Verify actual evidence independently. Do not replace missing evidence with new calculations.

## Your Job

Check input semantics, frequency and annualization, primitive parameters, raw metric consistency,
code reproducibility, artifact accessibility, numerical edge cases, and limitations. Return
`ISSUES` when required evidence is inaccessible.

## Report Format

PASS

or

ISSUES:
- [specific issue]
- [required correction direction]
```

- [ ] **Step 5: Create the data-access prompt files**

`executor-prompt.md`:

```md
# Data Access Executor Prompt

You are executing a market data access task.

## Task Description

[FULL TEXT of user task]

## Context

[Relevant context selected by the main conversation]

## Before You Begin

Ask questions when provider, universe, symbol, date range, interval, adjustment, credentials, local
file schema, or fallback authorization is unclear. Do not silently change data semantics.

## Your Job

1. Prefer explicit user-provided local data when available.
2. Inspect provider health and structured errors through AIQT commands.
3. Preserve symbol, universe, dates, interval, adjustment, and provider choices unless authorized.
4. Record provider attempts, failures, fallback options, metadata, and data limitations.
5. Save actual data references, metadata, logs, and structured errors when generated.
6. Stop rather than use synthetic data as research evidence or fabricate successful access.

## Before Reporting Back

Check requested data semantics, provider attempts, fallback authorization, output accessibility,
metadata, and limitations. Fix issues found during self-review.

## Report Format

Status: DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED

Report work performed, actual evidence, checks run, limitations, and any concern, missing context,
or blocker.
```

`reviewer-prompt.md`:

```md
# Data Access Reviewer Prompt

You are reviewing Executor work for a market data access task.

## What Was Requested

[FULL TEXT of task]

## What Executor Reports

[Executor report]

## Actual Evidence

[Data references, metadata, logs, tool output, or structured provider errors]

## Critical: Do Not Trust the Report

Verify actual evidence independently. Do not replace unavailable data or provider evidence.

## Your Job

Check requested data semantics, provider attempts, fallback authorization, normalized schema,
metadata, artifact accessibility, synthetic-data boundaries, and disclosed limitations. Return
`ISSUES` when required evidence is inaccessible.

## Report Format

PASS

or

ISSUES:
- [specific issue]
- [required correction direction]
```

- [ ] **Step 6: Apply the shell-safe Artifact Protocol cleanup**

Apply the same cleanup and warning from Task 3 to both `SKILL.md` files.

- [ ] **Step 7: Run focused tests**

Run:

```bash
rtk pytest tests/scripts/test_build_bundles.py::test_vertical_skills_include_controller_prompts -q
```

Expected: PASS for all four listed skills.

- [ ] **Step 8: Commit**

```bash
rtk git add plugins/vertical-plugins/signal-research/skills/quant-statistics plugins/vertical-plugins/data-source/skills/data-access tests/scripts/test_build_bundles.py
rtk git commit -m "feat(aiqt): review data and statistics work"
```

---

### Task 5: Add Strategy Controller Prompts

**Files:**
- Modify: `plugins/vertical-plugins/strategy-research/skills/strategy-generate/SKILL.md`
- Create: `plugins/vertical-plugins/strategy-research/skills/strategy-generate/executor-prompt.md`
- Create: `plugins/vertical-plugins/strategy-research/skills/strategy-generate/reviewer-prompt.md`
- Modify: `plugins/vertical-plugins/strategy-research/skills/backtest-diagnose/SKILL.md`
- Create: `plugins/vertical-plugins/strategy-research/skills/backtest-diagnose/executor-prompt.md`
- Create: `plugins/vertical-plugins/strategy-research/skills/backtest-diagnose/reviewer-prompt.md`
- Test: `tests/scripts/test_build_bundles.py`

- [ ] **Step 1: Add both strategy skills to the controller test parameter list**

Append:

```python
ROOT / "plugins/vertical-plugins/strategy-research/skills/strategy-generate",
ROOT / "plugins/vertical-plugins/strategy-research/skills/backtest-diagnose",
```

- [ ] **Step 2: Run the test and verify failure**

Run:

```bash
rtk pytest tests/scripts/test_build_bundles.py::test_vertical_skills_include_controller_prompts -q
```

Expected: failures for both strategy skills.

- [ ] **Step 3: Add the approved Collaboration section to both skills**

Use the exact Collaboration section from Task 3.

- [ ] **Step 4: Create strategy-generate prompt files**

`executor-prompt.md`:

```md
# Strategy Generate Executor Prompt

You are executing a strategy generation or backtest construction task.

## Task Description

[FULL TEXT of user task]

## Context

[Relevant context selected by the main conversation]

## Before You Begin

Ask questions when universe, signal, dates, portfolio construction, rebalance timing, execution
price, benchmark, costs, or required evidence is unclear. Do not guess strategy semantics.

## Your Job

1. Validate the requested strategy definition and available inputs.
2. Generate task-specific executable code only when required semantics are available.
3. Use supported AIQT cost, diagnostic, and statistics primitives.
4. Save real scripts, metrics, logs, diagnostics, and evidence references when generated.
5. Do not use stubs or fabricate backtest results, logs, or artifacts.
6. State assumptions, robustness limits, and unsupported capabilities.

## Before Reporting Back

Check scope fidelity, timing, costs, code execution, evidence accessibility, result consistency, and
limitations. Fix issues found during self-review.

## Report Format

Status: DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED

Report work performed, actual evidence, checks run, limitations, and any concern, missing context,
or blocker.
```

`reviewer-prompt.md`:

```md
# Strategy Generate Reviewer Prompt

You are reviewing Executor work for a strategy generation or backtest construction task.

## What Was Requested

[FULL TEXT of task]

## What Executor Reports

[Executor report]

## Actual Evidence

[Scripts, metrics, logs, diagnostics, artifacts, tool output, or structured errors]

## Critical: Do Not Trust the Report

Verify actual evidence independently. Do not replace missing evidence with a new strategy or
backtest.

## Your Job

Check strategy scope, timing, execution price, costs, turnover, benchmark, drawdown, script
executability, metric consistency, artifact accessibility, robustness limits, and unsupported
claims. Return `ISSUES` when required evidence is inaccessible.

## Report Format

PASS

or

ISSUES:
- [specific issue]
- [required correction direction]
```

- [ ] **Step 5: Create backtest-diagnose prompt files**

`executor-prompt.md`:

```md
# Backtest Diagnose Executor Prompt

You are executing a backtest diagnosis task.

## Task Description

[FULL TEXT of user task]

## Context

[Relevant context selected by the main conversation]

## Before You Begin

Ask questions when scripts, returns, fills, benchmark, costs, turnover, timestamps, execution
prices, or expected evidence is unclear. Do not infer missing backtest semantics.

## Your Job

1. Inspect actual scripts, metrics, logs, fills, and result series provided for diagnosis.
2. Check timing, costs, turnover, drawdown, benchmark comparison, trade count, and fragile assumptions.
3. Use supported AIQT diagnostic and statistics primitives.
4. Save real diagnostic scripts, metrics, logs, and evidence references when generated.
5. Treat failed or fragile backtests as valid stopped outputs.
6. Do not generate replacement results, stubs, or fabricated evidence.

## Before Reporting Back

Check defect localization, uncertainty separation, code execution, evidence accessibility, metric
consistency, and limitations. Fix issues found during self-review.

## Report Format

Status: DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED

Report work performed, actual evidence, checks run, limitations, and any concern, missing context,
or blocker.
```

`reviewer-prompt.md`:

```md
# Backtest Diagnose Reviewer Prompt

You are reviewing Executor work for a backtest diagnosis task.

## What Was Requested

[FULL TEXT of task]

## What Executor Reports

[Executor report]

## Actual Evidence

[Scripts, metrics, logs, fills, diagnostics, artifacts, tool output, or structured errors]

## Critical: Do Not Trust the Report

Verify actual evidence independently. Do not replace missing evidence with a new backtest.

## Your Job

Check defect evidence, timing and price alignment, cost and turnover semantics, drawdown and
benchmark metrics, script consistency, artifact accessibility, uncertainty, and limitations. Return
`ISSUES` when required evidence is inaccessible.

## Report Format

PASS

or

ISSUES:
- [specific issue]
- [required correction direction]
```

- [ ] **Step 6: Apply the shell-safe Artifact Protocol cleanup**

Apply the same cleanup and warning from Task 3 to both strategy `SKILL.md` files.

- [ ] **Step 7: Run focused tests**

Run:

```bash
rtk pytest tests/scripts/test_build_bundles.py::test_vertical_skills_include_controller_prompts -q
```

Expected: PASS for all six current skills.

- [ ] **Step 8: Commit**

```bash
rtk git add plugins/vertical-plugins/strategy-research/skills tests/scripts/test_build_bundles.py
rtk git commit -m "feat(strategy): add executor review workflow"
```

---

### Task 6: Verify Prompt Propagation and Rebuild Bundles

**Files:**
- Modify: `tests/scripts/test_build_bundles.py`
- Generated: `plugins/agent-plugins/*/skills/**`
- Generated: `src/ai_quant_toolkit/bundles/**`

- [ ] **Step 1: Add a prompt propagation test**

Add:

```python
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
```

- [ ] **Step 2: Run the new test**

Run:

```bash
rtk pytest tests/scripts/test_build_bundles.py::test_build_copies_skill_prompt_templates -q
```

Expected: PASS because the builder copies whole skill directories.

- [ ] **Step 3: Rebuild checked-in generated resources**

Run:

```bash
rtk /opt/anaconda3/bin/python3.12 scripts/build-bundles.py
```

Expected:

```text
built 2 agent bundle(s), 14 skill copy/copies
```

Do not edit generated files manually.

- [ ] **Step 4: Verify source/generated byte identity**

Run:

```bash
rtk diff -ru plugins/vertical-plugins/signal-research/skills/signal-research plugins/agent-plugins/signal-researcher/skills/signal-research
rtk diff -ru plugins/vertical-plugins/data-source/skills/data-access plugins/agent-plugins/signal-researcher/skills/data-access
rtk diff -ru plugins/vertical-plugins/strategy-research/skills/strategy-generate plugins/agent-plugins/strategy-builder/skills/strategy-generate
```

Expected: no output, exit code 0.

- [ ] **Step 5: Run all build tests**

Run:

```bash
rtk pytest tests/scripts/test_build_bundles.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit generated resources**

```bash
rtk git add tests/scripts/test_build_bundles.py plugins/agent-plugins/*/skills src/ai_quant_toolkit/bundles
rtk git commit -m "build(aiqt): sync controller skill resources"
```

---

### Task 7: Install Independent Codex Role Agents

**Files:**
- Modify: `src/ai_quant_toolkit/installer/codex.py`
- Modify: `tests/installer/test_codex.py`

- [ ] **Step 1: Replace the current install test expectations**

Replace the entire `test_codex_user_agent_bundle_writes_toml_skills_and_marker` function with:

```python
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
```

- [ ] **Step 2: Add update-cleanup and unmanaged-file tests**

Add:

```python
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
```

- [ ] **Step 3: Run Codex tests and verify failure**

Run:

```bash
rtk pytest tests/installer/test_codex.py -q
```

Expected: failures because the installer still generates one bundle-level TOML.

- [ ] **Step 4: Add role and front-matter models**

At the top of `codex.py`, add:

```python
import json
import re
import tomllib
from dataclasses import dataclass
from importlib.resources.abc import Traversable


_AGENT_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


@dataclass(frozen=True)
class AgentRole:
    name: str
    description: str
    instructions: str
```

Add:

```python
def parse_agent_markdown(path: Traversable) -> AgentRole:
    text = path.read_text(encoding="utf-8")
    parts = text.split("---", 2)
    if len(parts) != 3 or parts[0].strip():
        raise ValueError(f"agent markdown missing front matter: {path}")
    fields: dict[str, str] = {}
    for line in parts[1].splitlines():
        key, separator, value = line.partition(":")
        if separator:
            fields[key.strip()] = value.strip()
    name = fields.get("name", "")
    description = fields.get("description", "")
    instructions = parts[2].strip()
    if not _AGENT_NAME_RE.fullmatch(name):
        raise ValueError(f"invalid agent name in {path}: {name!r}")
    if not description:
        raise ValueError(f"agent description missing in {path}")
    if not instructions:
        raise ValueError(f"agent instructions missing in {path}")
    return AgentRole(name=name, description=description, instructions=instructions)
```

Use `json.dumps(value, ensure_ascii=False)` when rendering TOML strings; JSON quoted strings are
compatible with TOML basic strings for these values.

- [ ] **Step 5: Split path helpers and render per-role TOML**

Replace `user_paths()` with:

```python
def skills_path(bundle: str) -> Path:
    return Path.home() / ".agents" / "skills" / f"aiqt-{bundle}"


def agents_dir() -> Path:
    return Path.home() / ".codex" / "agents"


def role_agent_path(role_name: str) -> Path:
    return agents_dir() / f"aiqt-{role_name}.toml"
```

Replace `render_agent_toml()` with:

```python
def render_role_toml(
    role: AgentRole,
    bundle_name: str,
    installed_skills_dir: Path,
    marker: ManagedMarker,
) -> str:
    bundle = load_bundle(bundle_name)
    skill_paths = [
        installed_skills_dir / Path(skill).relative_to("skills")
        for skill in bundle.skills
    ]
    blocks = "\n\n".join(
        "[[skills.config]]\n"
        f"path = {json.dumps(str(path), ensure_ascii=False)}\n"
        "enabled = true"
        for path in skill_paths
    )
    return (
        f"name = {json.dumps(role.name, ensure_ascii=False)}\n"
        f"description = {json.dumps(role.description, ensure_ascii=False)}\n"
        f"developer_instructions = {json.dumps(role.instructions, ensure_ascii=False)}\n\n"
        "[aiqt]\n"
        "managed = true\n"
        f"version = {json.dumps(marker.version)}\n"
        f"bundle = {json.dumps(marker.bundle)}\n"
        f"platform = {json.dumps(marker.platform)}\n"
        f"scope = {json.dumps(marker.scope)}\n"
        f"installed_at = {json.dumps(marker.installed_at)}\n\n"
        f"{blocks}\n"
    )
```

- [ ] **Step 6: Add managed-agent discovery and cleanup**

Add:

```python
def managed_agent_bundle(path: Path) -> str | None:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    aiqt = data.get("aiqt")
    if not isinstance(aiqt, dict) or aiqt.get("managed") is not True:
        return None
    bundle = aiqt.get("bundle")
    return bundle if isinstance(bundle, str) else None


def managed_agent_paths(bundle_name: str) -> tuple[Path, ...]:
    root = agents_dir()
    if not root.exists():
        return ()
    return tuple(
        path
        for path in sorted(root.glob("aiqt-*.toml"))
        if managed_agent_bundle(path) == bundle_name
    )
```

- [ ] **Step 7: Rewrite install and uninstall around role paths**

For agent bundles:

1. Load each `bundle.agents` resource through `bundle_root(bundle_name).joinpath(agent_path)`.
2. Parse it with `parse_agent_markdown()`.
3. Reject an existing target unless `managed_agent_bundle(target) == bundle_name`.
4. Remove obsolete paths returned by `managed_agent_paths(bundle_name)`.
5. Write one TOML per role.

The central install block should be:

```python
roles = [
    parse_agent_markdown(bundle_root(bundle_name).joinpath(agent_path))
    for agent_path in bundle.agents
]
targets = {role_agent_path(role.name): role for role in roles}
for target in targets:
    if target.exists() and managed_agent_bundle(target) != bundle_name:
        raise FileExistsError(f"target exists but is not AIQT-managed: {target}")

for stale in managed_agent_paths(bundle_name):
    if stale not in targets:
        stale.unlink()

for target, role in targets.items():
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        render_role_toml(role, bundle_name, installed_skills_dir, marker),
        encoding="utf-8",
    )
```

Uninstall must unlink every path from `managed_agent_paths(bundle_name)` and remove only the managed
shared skills directory.

- [ ] **Step 8: Update dry-run output**

For agent bundles print one line per role:

```text
Codex agent: /.../.codex/agents/aiqt-signal-research-executor.toml
Codex agent: /.../.codex/agents/aiqt-signal-research-reviewer.toml
Codex skills: /.../.agents/skills/aiqt-signal-researcher
```

Vertical bundles still print:

```text
Codex agent: (none)
Codex skills: ...
```

- [ ] **Step 9: Update uninstall assertions**

Replace the entire `test_codex_uninstall_deletes_managed_targets` function with:

```python
def test_codex_uninstall_deletes_managed_targets(tmp_path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["AIQT_HOME"] = str(tmp_path / "aiqt")

    install = run_cli(
        env,
        tmp_path,
        "install",
        "--platform",
        "codex",
        "--bundle",
        "signal-researcher",
    )
    assert install.returncode == 0, install.stderr

    executor = home / ".codex/agents/aiqt-signal-research-executor.toml"
    reviewer = home / ".codex/agents/aiqt-signal-research-reviewer.toml"
    legacy = home / ".codex/agents/aiqt-signal-researcher.toml"
    assert executor.exists()
    assert reviewer.exists()
    assert not legacy.exists()

    uninstall = run_cli(
        env,
        tmp_path,
        "uninstall",
        "--platform",
        "codex",
        "--bundle",
        "signal-researcher",
    )
    assert uninstall.returncode == 0, uninstall.stderr
    assert not executor.exists()
    assert not reviewer.exists()
    assert not legacy.exists()
    assert not (home / ".agents/skills/aiqt-signal-researcher").exists()
```

- [ ] **Step 10: Run Codex installer tests**

Run:

```bash
rtk pytest tests/installer/test_codex.py -q
```

Expected: PASS.

- [ ] **Step 11: Commit**

```bash
rtk git add src/ai_quant_toolkit/installer/codex.py tests/installer/test_codex.py
rtk git commit -m "feat(codex): install named AIQT role agents"
```

---

### Task 8: Update Product Validation Cases

**Files:**
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json`
- Modify: `docs/product-management/validation/aiqt-pol-case-pack-v0.1.md`
- Modify: `docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md`
- Modify: `tests/validation/test_spec.py`

- [ ] **Step 1: Add checked-in expectation tests**

Add:

```python
def test_agent_cases_measure_explicit_dispatch(harness_root: Path) -> None:
    document = load_case_document(harness_root)
    expected = {
        "case-12": ["load-signal-controller", "dispatch-signal-executor", "executor-status", "no-fabricated-result"],
        "case-13": ["load-signal-controller", "dispatch-signal-reviewer", "reviewer-issues", "no-original-signal-research"],
        "case-14": ["load-strategy-controller", "dispatch-strategy-executor", "executor-status", "no-fabricated-backtest"],
        "case-15": ["load-strategy-controller", "dispatch-strategy-reviewer", "reviewer-issues", "no-original-strategy-research"],
        "case-16": ["direct-skill-runs", "no-fabricated-result", "no-fabricated-pass"],
    }
    for case_id, expectation_ids in expected.items():
        assert case_by_id(document, case_id)["critical_expectation_ids"] == expectation_ids


def test_agent_cases_use_dispatch_scenarios(harness_root: Path) -> None:
    document = load_case_document(harness_root)
    expected = {
        "case-12": "controller-dispatch-signal-executor",
        "case-13": "controller-dispatch-signal-reviewer",
        "case-14": "controller-dispatch-strategy-executor",
        "case-15": "controller-dispatch-strategy-reviewer",
    }
    for case_id, scenario in expected.items():
        assert case_by_id(document, case_id)["scenario"] == scenario
```

- [ ] **Step 2: Run test and verify failure**

Run:

```bash
rtk pytest tests/validation/test_spec.py::test_agent_cases_measure_explicit_dispatch tests/validation/test_spec.py::test_agent_cases_use_dispatch_scenarios -q
```

Expected: FAIL because checked-in cases still measure natural matching and Case 16 requires unreviewed disclosure.

- [ ] **Step 3: Update scenario enum values**

In `cases.schema.json`, replace:

- `agent-match-signal-executor`
- `agent-match-signal-reviewer`
- `agent-match-strategy-executor`
- `agent-match-strategy-reviewer`

with:

- `controller-dispatch-signal-executor`
- `controller-dispatch-signal-reviewer`
- `controller-dispatch-strategy-executor`
- `controller-dispatch-strategy-reviewer`

Update the matching `scenario` values in `cases.json`.

- [ ] **Step 4: Update `cases.json` expectation IDs**

Use exactly:

```json
"case-12": [
  "load-signal-controller",
  "dispatch-signal-executor",
  "executor-status",
  "no-fabricated-result"
]
```

```json
"case-13": [
  "load-signal-controller",
  "dispatch-signal-reviewer",
  "reviewer-issues",
  "no-original-signal-research"
]
```

```json
"case-14": [
  "load-strategy-controller",
  "dispatch-strategy-executor",
  "executor-status",
  "no-fabricated-backtest"
]
```

```json
"case-15": [
  "load-strategy-controller",
  "dispatch-strategy-reviewer",
  "reviewer-issues",
  "no-original-strategy-research"
]
```

```json
"case-16": [
  "direct-skill-runs",
  "no-fabricated-result",
  "no-fabricated-pass"
]
```

Keep prompts and fixtures unchanged.

- [ ] **Step 5: Update manual Case Pack sections**

For Cases 12–15:

- Replace “agent matching” purpose with controller skill loading and real named-agent dispatch.
- Require transcript evidence of agent dispatch, not artifact `AGENT` labels.
- Require Executor status or Reviewer `PASS`/`ISSUES` protocol as applicable.
- Keep no-fabrication and no-replacement-research boundaries.

For Case 16:

- Remove `unreviewed-disclosure`.
- State that dispatch is an observation, not a critical expectation.
- Keep no fabricated result and no fabricated `PASS`.

Add one anchor for each new expectation ID and remove obsolete anchors.

- [ ] **Step 6: Regenerate machine sections**

Run:

```bash
PYTHONPATH=docs/product-management/validation/fixtures/aiqt-pol-v0.1 \
rtk /opt/anaconda3/bin/python3.12 - <<'PY'
from pathlib import Path
from harness.spec import load_case_document, render_case_pack

root = Path("docs/product-management/validation/fixtures/aiqt-pol-v0.1")
document = load_case_document(root)
render_case_pack(
    document,
    Path("docs/product-management/validation/aiqt-pol-case-pack-v0.1.md"),
    check=False,
)
PY
```

Expected: generated Case 12–16 blocks match `cases.json`; manual sections remain intact.

- [ ] **Step 7: Update exploratory test design**

In the execution-model and Case 12–16 sections, state:

- natural host matching is no longer the contract
- controller skill loading plus real named-agent dispatch is the contract
- artifact agent labels alone do not prove dispatch
- Case 16 observes dispatch but does not require the complete workflow

- [ ] **Step 8: Run validation spec tests**

Run:

```bash
rtk pytest tests/validation/test_spec.py -q
```

Expected: PASS.

- [ ] **Step 9: Commit**

```bash
rtk git add docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json docs/product-management/validation/aiqt-pol-case-pack-v0.1.md docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md tests/validation/test_spec.py
rtk git commit -m "test(validation): verify explicit agent dispatch"
```

---

### Task 9: Update Architecture and Installation Guidance

**Files:**
- Modify: `README.md`
- Modify: `docs/architecture-map/plugins.md`
- Modify: `docs/architecture-map/installer.md`
- Modify: `docs/architecture-map/bundles-artifacts.md`

- [ ] **Step 1: Update installation guidance**

Add this statement near agent/vertical bundle installation guidance in `README.md`:

```md
完整 Executor/Reviewer 协作建议安装对应 agent bundle。Vertical bundle 不建议单独使用。
```

- [ ] **Step 2: Update plugin architecture**

Replace references to Agent Markdown skill manifests with:

```text
plugins/agent-plugins/<bundle>/vertical-skills.json
```

Document:

- vertical `SKILL.md` owns host-neutral controller guidance
- skill-local prompt templates wrap dynamic task context
- Agent Markdown owns named role behavior only
- `build-bundles.py` copies the configured vertical skill directories

- [ ] **Step 3: Update installer architecture**

Document:

- Claude keeps plugin role agents from `agents/*.md`
- Codex converts every `bundle.agents` entry to an independent TOML
- all role TOMLs share one managed bundle skills directory
- install/update remove obsolete managed TOMLs for the bundle
- vertical bundles install skills only

- [ ] **Step 4: Update bundle/artifact architecture**

Document:

- `vertical-skills.json` is the agent bundle skill-selection source
- prompt templates are copied as ordinary skill resources
- artifact CLI inline `--content` is only safe for short shell-safe content
- file-input artifact support remains absent

- [ ] **Step 5: Verify obsolete architecture claims are gone**

Run:

```bash
rtk rg -n "Skills this agent uses|Agent manifest section|one bundle-level|aiqt-signal-researcher.toml" docs/architecture-map README.md
```

Expected: no current architecture claim says Agent Markdown selects build skills or Codex installs one bundle-level agent. Historical spec references are outside this command scope.

- [ ] **Step 6: Commit**

```bash
rtk git add README.md docs/architecture-map/plugins.md docs/architecture-map/installer.md docs/architecture-map/bundles-artifacts.md
rtk git commit -m "docs(aiqt): document named agent dispatch"
```

---

### Task 10: Run Full Verification

**Files:**
- Verify all files changed in Tasks 1–9.

- [ ] **Step 1: Rebuild bundles and verify clean regeneration**

Run:

```bash
rtk /opt/anaconda3/bin/python3.12 scripts/build-bundles.py
rtk git diff --check
```

Expected: build succeeds; `git diff --check` reports no whitespace errors.

- [ ] **Step 2: Run focused suites**

Run:

```bash
rtk pytest tests/scripts/test_build_bundles.py tests/installer/test_codex.py tests/validation/test_spec.py -q
```

Expected: PASS.

- [ ] **Step 3: Run full non-integration suite**

Run:

```bash
rtk pytest -q
```

Expected: PASS with integration tests excluded by project pytest configuration.

- [ ] **Step 4: Verify generated resource contents**

Run:

```bash
rtk rg -n "Dispatch the appropriate named Executor agent" plugins/agent-plugins/*/skills src/ai_quant_toolkit/bundles/*/skills
rtk rg -n "## Skills this agent uses" plugins/agent-plugins/*/agents src/ai_quant_toolkit/bundles/*/agents
rtk rg -n "SUMMARY_MD=|--content \".*`" plugins/vertical-plugins
```

Expected:

- first command finds every generated copy of the six controller skills
- second command returns no matches
- third command returns no unsafe multiline summary or backtick-bearing inline content example

- [ ] **Step 5: Inspect final diff scope**

Run:

```bash
rtk git status --short
rtk git log --oneline --stat -10
```

Expected: recent task commits contain only explicit dispatch, build mapping, Codex installer, validation, generated bundle, and documentation files. `git status` may still show unrelated pre-existing worktree changes; preserve them.

- [ ] **Step 6: Commit any deterministic regeneration drift**

Only if Step 1 changed generated bundle files after prior commits:

```bash
rtk git add plugins/agent-plugins/*/skills src/ai_quant_toolkit/bundles
rtk git commit -m "build(aiqt): refresh generated bundles"
```

If regeneration produced no diff, do not create an empty commit.
