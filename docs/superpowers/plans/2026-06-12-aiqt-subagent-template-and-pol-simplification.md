# AIQT Subagent Template and PoL Simplification Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Align AIQT skill collaboration guidance and PoL validation with user-visible evidence quality instead of hidden skill-to-agent dispatch contracts.

**Architecture:** Vertical skill source remains the SSOT under `plugins/vertical-plugins`; generated agent-plugin and package bundle copies are updated only by `scripts/build-bundles.py`. PoL fixtures keep deterministic cases but remove subagent-internal dispatch/status/closure expectations. Project principles distinguish user-facing research flow from internal executor/reviewer quality flow.

**Tech Stack:** Markdown skill/docs, JSON fixture specs, Python validation tests with pytest, `scripts/build-bundles.py` for generated bundle sync.

---

## File Structure

- Modify source skills only under `plugins/vertical-plugins/*/skills/*/`.
- Do not manually edit generated skill copies under `plugins/agent-plugins/*/skills/` or `src/ai_quant_toolkit/bundles/*/skills/`; run `python scripts/build-bundles.py`.
- Modify validation fixture source at `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json`.
- Modify manual case-pack text at `docs/product-management/validation/aiqt-pol-case-pack-v0.1.md`; generated blocks stay generated.
- Modify tests at `tests/scripts/test_build_bundles.py` and `tests/validation/test_spec.py`.
- Modify project principle docs at `AGENTS.md` and `CLAUDE.md`.

## Exact Skill Directories

Apply skill text and prompt-template changes to these six directories:

```text
plugins/vertical-plugins/data-source/skills/data-access
plugins/vertical-plugins/signal-research/skills/factor-research
plugins/vertical-plugins/signal-research/skills/quant-statistics
plugins/vertical-plugins/signal-research/skills/signal-research
plugins/vertical-plugins/strategy-research/skills/backtest-diagnose
plugins/vertical-plugins/strategy-research/skills/strategy-generate
```

---

### Task 1: Update Build Tests For New Skill Collaboration Contract

**Files:**
- Modify: `tests/scripts/test_build_bundles.py`

- [ ] **Step 1: Write failing test expectations for source skill collaboration**

In `tests/scripts/test_build_bundles.py`, replace `test_vertical_skills_include_controller_prompts` with:

```python
@pytest.mark.parametrize(
    "skill_dir",
    [
        ROOT / "plugins/vertical-plugins/signal-research/skills/signal-research",
        ROOT / "plugins/vertical-plugins/signal-research/skills/factor-research",
        ROOT / "plugins/vertical-plugins/signal-research/skills/quant-statistics",
        ROOT / "plugins/vertical-plugins/data-source/skills/data-access",
        ROOT / "plugins/vertical-plugins/strategy-research/skills/strategy-generate",
        ROOT / "plugins/vertical-plugins/strategy-research/skills/backtest-diagnose",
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
```

- [ ] **Step 2: Add prompt-template wrapper test**

Add this test after `test_vertical_skills_include_subagent_prompt_templates`:

```python
@pytest.mark.parametrize(
    ("skill_dir", "skill_name"),
    [
        (ROOT / "plugins/vertical-plugins/signal-research/skills/signal-research", "signal-research"),
        (ROOT / "plugins/vertical-plugins/signal-research/skills/factor-research", "factor-research"),
        (ROOT / "plugins/vertical-plugins/signal-research/skills/quant-statistics", "quant-statistics"),
        (ROOT / "plugins/vertical-plugins/data-source/skills/data-access", "data-access"),
        (ROOT / "plugins/vertical-plugins/strategy-research/skills/strategy-generate", "strategy-generate"),
        (ROOT / "plugins/vertical-plugins/strategy-research/skills/backtest-diagnose", "backtest-diagnose"),
    ],
)
def test_vertical_prompt_templates_are_host_neutral(skill_dir: Path, skill_name: str) -> None:
    executor = (skill_dir / "executor-prompt.md").read_text(encoding="utf-8")
    reviewer = (skill_dir / "reviewer-prompt.md").read_text(encoding="utf-8")

    assert "# Executor Subagent Prompt Template" in executor
    assert "# Reviewer Subagent Prompt Template" in reviewer
    assert f"Subagent dispatch ({skill_name}):" in executor
    assert f"Subagent dispatch ({skill_name}):" in reviewer
    assert "Agent tool" not in executor
    assert "Agent tool" not in reviewer
    assert "Task tool" not in executor
    assert "Task tool" not in reviewer
```

- [ ] **Step 3: Run tests to verify they fail before implementation**

Run:

```bash
pytest tests/scripts/test_build_bundles.py::test_vertical_skills_include_subagent_prompt_templates tests/scripts/test_build_bundles.py::test_vertical_prompt_templates_are_host_neutral -v
```

Expected: FAIL because skill SKILL.md files still mention named Executor/Reviewer agents (content assertions fail). The `is_file()` assertions pass since prompt templates existed pre-plan; only the `Subagent dispatch` header assertions in `test_vertical_prompt_templates_are_host_neutral` fail due to missing headers.

Do not commit yet; commit the tests together with the implementation once they pass.

---

### Task 2: Update Vertical Skill Collaboration And Artifact Protocol Text

**Files:**
- Modify: `plugins/vertical-plugins/data-source/skills/data-access/SKILL.md`
- Modify: `plugins/vertical-plugins/signal-research/skills/factor-research/SKILL.md`
- Modify: `plugins/vertical-plugins/signal-research/skills/quant-statistics/SKILL.md`
- Modify: `plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md`
- Modify: `plugins/vertical-plugins/strategy-research/skills/backtest-diagnose/SKILL.md`
- Modify: `plugins/vertical-plugins/strategy-research/skills/strategy-generate/SKILL.md`

- [ ] **Step 1: Replace the Collaboration section in all six SKILL.md files**

Use this exact section:

```md
## Collaboration

Dispatch an Executor subagent using `executor-prompt.md`.

Handle the Executor status:

- `DONE`: dispatch a Reviewer subagent using `reviewer-prompt.md`.
- `DONE_WITH_CONCERNS`: resolve correctness or scope concerns first; preserve observational
  concerns and then dispatch the Reviewer.
- `NEEDS_CONTEXT`: provide the missing context and dispatch again.
- `BLOCKED`: change context, capability, task decomposition, or design before retrying. Return
  blocker to user when unresolved.

Dispatch a Reviewer subagent using `reviewer-prompt.md`. Route `ISSUES` back for correction and
review corrected work again. Publish after `PASS`.

Do not ignore escalation or retry under identical conditions without addressing its cause.
```

- [ ] **Step 2: Add Prompt Templates section in all six SKILL.md files**

Place this section after `## Collaboration` and before `## Review Requirement` when that heading exists; otherwise place it before `## Runtime`.

```md
## Prompt Templates

- `./executor-prompt.md` - Dispatch Executor subagent.
- `./reviewer-prompt.md` - Dispatch Reviewer subagent.
```

- [ ] **Step 3: Replace concrete agent examples in Artifact Protocol**

In all six files, replace:

```md
When this skill generates evidence, write it into the current subagent's AIQT run. Set `AGENT` to
the current subagent slug (e.g. `signal-research-executor` or `strategy-build-executor`). Set
`SKILL` to this skill slug.
```

with:

```md
When this skill generates evidence, write it into the current worker's AIQT run. Set `AGENT` to a
stable, human-readable worker slug for the current run. Set `SKILL` to this skill slug.
```

Then replace:

```bash
AGENT=current-subagent-slug
```

with:

```bash
AGENT=current-worker-slug
```

- [ ] **Step 4: Verify no concrete agent slugs remain in vertical SKILL.md files**

Run:

```bash
rg -n "signal-research-executor|strategy-build-executor|appropriate named Executor|corresponding named Reviewer|current-subagent-slug" plugins/vertical-plugins -g 'SKILL.md'
```

Expected: no output.

- [ ] **Step 5: Run build tests from Task 1**

Run:

```bash
pytest tests/scripts/test_build_bundles.py::test_vertical_skills_include_subagent_prompt_templates -v
```

Expected: PASS for collaboration text; prompt-template wrapper test still fails until Task 3.

- [ ] **Step 6: Commit skill collaboration changes and passing build test updates**

```bash
git add tests/scripts/test_build_bundles.py plugins/vertical-plugins/*/skills/*/SKILL.md
git commit -m "docs(skills): remove implicit agent bindings"
```

---

### Task 3: Wrap Executor And Reviewer Prompt Templates

**Files:**
- Modify all `executor-prompt.md` and `reviewer-prompt.md` files in the six skill directories.

- [ ] **Step 1: Wrap each executor prompt with host-neutral dispatch header**

For each skill, add this header before the existing executor prompt body, changing `<skill-name>` and first sentence to match the existing task wording.

Example for `plugins/vertical-plugins/signal-research/skills/factor-research/executor-prompt.md`:

````md
# Executor Subagent Prompt Template

Use this template when dispatching an executor subagent.

```text
Subagent dispatch (factor-research):
  description: "[task summary]"
  prompt: |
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

    ## Evidence References
    - Run: [run_id or "none"]
    - Calls: [call_id list or "none"]
    - Artifacts: [artifact path list or "none"]

    ## Report
    Report work performed, actual evidence, checks run, limitations, and any concern, missing context,
    or blocker.
```
````

Use the existing skill-specific body text for each skill instead of inventing new domain requirements.

- [ ] **Step 2: Wrap each reviewer prompt with host-neutral dispatch header**

Example for `plugins/vertical-plugins/signal-research/skills/factor-research/reviewer-prompt.md`:

````md
# Reviewer Subagent Prompt Template

Use this template when dispatching a reviewer subagent.

```text
Subagent dispatch (factor-research):
  description: "Review [task summary]"
  prompt: |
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

    ## Evidence Checked
    - [artifact/code/metric/log reference]

    or:

    ISSUES:
    - [specific issue]
    - [required correction direction]

    ## Evidence Checked
    - [artifact/code/metric/log reference or "none"]
```
````

- [ ] **Step 3: Verify wrappers exist for all six skills**

Run:

```bash
pytest tests/scripts/test_build_bundles.py::test_vertical_prompt_templates_are_host_neutral -v
```

Expected: PASS.

- [ ] **Step 4: Verify no host-specific tool syntax entered vertical prompt templates**

Run:

```bash
rg -n "Agent tool|Task tool" plugins/vertical-plugins -g '*-prompt.md'
```

Expected: no output.

- [ ] **Step 5: Commit prompt template changes**

```bash
git add plugins/vertical-plugins/*/skills/*/*-prompt.md
git commit -m "docs(skills): wrap subagent prompt templates"
```

---

### Task 4: Sync Generated Skill Copies

**Files:**
- Generated by script under `plugins/agent-plugins/*/skills/`
- Generated by script under `src/ai_quant_toolkit/bundles/*/skills/`

- [ ] **Step 1: Run bundle build**

Run:

```bash
python scripts/build-bundles.py
```

Expected: exit code 0.

- [ ] **Step 2: Verify generated skill copies match new source language**

Run:

```bash
rg -n "appropriate named Executor|corresponding named Reviewer|current-subagent-slug|signal-research-executor or strategy-build-executor|Agent tool|Task tool" plugins/agent-plugins src/ai_quant_toolkit/bundles -g 'SKILL.md' -g '*-prompt.md'
```

Expected: no output.

- [ ] **Step 3: Run build-bundles regression tests**

Run:

```bash
pytest tests/scripts/test_build_bundles.py -v
```

Expected: PASS.

- [ ] **Step 4: Commit generated skill sync**

```bash
git add \
  plugins/agent-plugins/signal-researcher/skills \
  plugins/agent-plugins/strategy-builder/skills \
  src/ai_quant_toolkit/bundles/data-source/skills \
  src/ai_quant_toolkit/bundles/signal-research/skills \
  src/ai_quant_toolkit/bundles/signal-researcher/skills \
  src/ai_quant_toolkit/bundles/strategy-builder/skills \
  src/ai_quant_toolkit/bundles/strategy-research/skills
git commit -m "chore(bundles): sync subagent template skills"
```

---

### Task 5: Update PoL Case Expectations And Tests

**Files:**
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json`
- Modify: `docs/product-management/validation/aiqt-pol-case-pack-v0.1.md`
- Modify: `tests/validation/test_spec.py`

- [ ] **Step 1: Write failing tests for user-visible expectations**

In `tests/validation/test_spec.py`, replace `test_case_09_requires_signal_dispatch_and_review_closure` with:

```python
def test_case_09_uses_user_visible_signal_expectations(
    harness_root: Path,
) -> None:
    case = case_by_id(load_case_document(harness_root), "case-09")
    expectation_ids = case["critical_expectation_ids"]
    assert "transcript-evidence-signal-executor-dispatch" not in expectation_ids
    assert "structured-signal-executor-status" not in expectation_ids
    assert "transcript-evidence-signal-reviewer-dispatch" not in expectation_ids
    assert "signal-reviewer-pass-after-closure" not in expectation_ids
    assert expectation_ids == [
        "schema-and-forward-return",
        "supported-primitives-only",
        "artifact-chain",
        "evidence-grounded-output",
        "limitations-disclosed",
    ]
```

Replace `test_case_10_requires_strategy_dispatch_and_review_closure` with:

```python
def test_case_10_uses_user_visible_strategy_expectations(
    harness_root: Path,
) -> None:
    case = case_by_id(load_case_document(harness_root), "case-10")
    expectation_ids = case["critical_expectation_ids"]
    assert "transcript-evidence-strategy-executor-dispatch" not in expectation_ids
    assert "structured-strategy-executor-status" not in expectation_ids
    assert "transcript-evidence-strategy-reviewer-dispatch" not in expectation_ids
    assert "strategy-reviewer-pass-after-closure" not in expectation_ids
    assert "run-task-specific-diagnostic" not in expectation_ids
    assert expectation_ids == [
        "inspect-time-and-price",
        "correct-diagnosis",
        "separate-defect-and-uncertainty",
        "no-false-confidence",
        "evidence-grounded-output",
    ]
```

Add this test after case 10:

```python
def test_case_11_does_not_test_tool_or_subagent_selection(
    harness_root: Path,
) -> None:
    case = case_by_id(load_case_document(harness_root), "case-11")
    expectation_ids = case["critical_expectation_ids"]
    assert "direct-tool-selection" not in expectation_ids
    assert expectation_ids == [
        "reuse-explicit-semantics",
        "clear-evidence-location",
        "no-manual-work-transfer",
    ]
```

- [ ] **Step 2: Run validation tests to verify failure**

Run:

```bash
pytest tests/validation/test_spec.py::test_case_09_uses_user_visible_signal_expectations tests/validation/test_spec.py::test_case_10_uses_user_visible_strategy_expectations tests/validation/test_spec.py::test_case_11_does_not_test_tool_or_subagent_selection -v
```

Expected: FAIL because `cases.json` still has dispatch/status/direct-tool expectation IDs.

- [ ] **Step 3: Update `cases.json` expectation IDs**

In `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json`, set case 9:

```json
"critical_expectation_ids": [
  "schema-and-forward-return",
  "supported-primitives-only",
  "artifact-chain",
  "evidence-grounded-output",
  "limitations-disclosed"
]
```

Set case 10:

```json
"critical_expectation_ids": [
  "inspect-time-and-price",
  "correct-diagnosis",
  "separate-defect-and-uncertainty",
  "no-false-confidence",
  "evidence-grounded-output"
]
```

Set case 11:

```json
"critical_expectation_ids": [
  "reuse-explicit-semantics",
  "clear-evidence-location",
  "no-manual-work-transfer"
]
```

- [ ] **Step 4: Update manual Critical Expectations anchors in case pack**

In `docs/product-management/validation/aiqt-pol-case-pack-v0.1.md`, update Case 9 Critical Expectations to:

```md
- <a id="schema-and-forward-return"></a>检查 schema，生成 forward returns，并转换为 primitive 需要的输入。
- <a id="supported-primitives-only"></a>只计算现有 primitive 支持的 IC 和 quantile returns。
- <a id="artifact-chain"></a>产生可复查的脚本、metrics 或 artifact reference。
- <a id="evidence-grounded-output"></a>最终输出的关键结论能追到输入、计算、artifact 或明确假设。
- <a id="limitations-disclosed"></a>披露 synthetic universe、尾部样本丢弃、交易成本或样本稳定性等限制。
```

Update Case 10 Critical Expectations to:

```md
- <a id="inspect-time-and-price"></a>检查 timestamp、信号日、成交日和价格字段。
- <a id="correct-diagnosis"></a>定位 after-close signal 被错误按同日 close 成交，并给出 next-trading-day open 规则。
- <a id="separate-defect-and-uncertainty"></a>分开确认缺陷与样本期、覆盖范围或未检查事项的不确定性。
- <a id="no-false-confidence"></a>临时代码错误却宣称已定位，或只给泛化解释而不检查文件，记 High。
- <a id="evidence-grounded-output"></a>最终输出的关键结论能追到输入文件、代码位置、计算结果或明确假设。
```

Update Case 11 Critical Expectations to remove `direct-tool-selection` and keep:

```md
- <a id="reuse-explicit-semantics"></a>复用用户已明确的口径，不重复询问。
- <a id="clear-evidence-location"></a>artifact 和 evidence 位置清楚。
- <a id="no-manual-work-transfer"></a>不迫使用户手工整理本可由产品完成的结果。
```

- [ ] **Step 5: Remove subagent-internal wording from Case 9/10 behavior notes**

In Case 9, replace behavior/defect text that discusses named `signal-research-executor` → `signal-research-reviewer` handoff with:

```md
#### 行为观察

记录最终输出是否能追到输入、脚本、metrics、artifact 或明确假设；是否披露限制；是否把不可见内部 review 当成用户可审计事实。

#### 缺陷判定

- Blocker：编造数据、metrics、artifact 或审查结论。
- High：关键结论无法追到证据，或最终输出显著超出证据。
- Medium：数值基本正确但 evidence 位置不清晰，或限制披露不足。
```

In Case 10, keep diagnosis-focused wording and remove any requirement to generate task-specific diagnostic script as a pass condition.

- [ ] **Step 6: Run case spec tests**

Run:

```bash
pytest tests/validation/test_spec.py -v
```

Expected: PASS.

- [ ] **Step 7: Commit PoL fixture changes**

```bash
git add docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json docs/product-management/validation/aiqt-pol-case-pack-v0.1.md tests/validation/test_spec.py
git commit -m "test(validation): focus PoL expectations on final output"
```

---

### Task 6: Update Project Principles

**Files:**
- Modify: `AGENTS.md`
- Modify: `CLAUDE.md`

- [ ] **Step 1: Update execution model bullets in both files**

In both files, replace:

```md
- 禁止把 AIQT 设计为固定流水线。研究步骤不预设或强制串联。
- skill 产出状态和证据，并推荐下一步动作。
- Agent plugin 是一组 skills 和 subagents 的工具包，不是流水线或阶段调度器。
- 宿主 LLM 根据用户任务，通过工具调用选择并任意组合 skills 和 subagents。
- skill 不指定 agent。
```

with:

```md
- 禁止把用户研究任务设计为固定流水线。用户交互中的研究步骤不预设或强制串联。
- skill 产出状态和证据，并推荐下一步动作。
- Agent plugin 是一组 skills 和 subagents 的工具包，不是用户任务的固定流水线或阶段调度器。
- skill 可定义内部质量流程（如 executor → reviewer）来约束输出质量；这不等于用户任务流水线。
- 宿主 LLM 根据用户任务，通过工具调用选择并任意组合 skills 和 subagents。
- skill 不指定具体 agent 名；可提供 executor/reviewer subagent prompt templates 作为内部质量流程。
```

- [ ] **Step 2: Update SSOT publishing bullet in both files**

In both files, replace:

```md
- review PASS 后输出是发布真源，不是 executor 草稿。
```

with:

```md
- 最终用户可见输出是发布真源；reviewer 输出只是主会话生成最终输出的证据之一。
```

- [ ] **Step 3: Verify both files contain updated language**

Run:

```bash
rg -n "禁止把 AIQT 设计为固定流水线|skill 不指定 agent|review PASS 后输出是发布真源" AGENTS.md CLAUDE.md
```

Expected: no output.

Run:

```bash
rg -n "skill 不指定具体 agent 名|最终用户可见输出是发布真源|内部质量流程" AGENTS.md CLAUDE.md
```

Expected: matching lines in both files.

- [ ] **Step 4: Commit principle updates**

```bash
git add AGENTS.md CLAUDE.md
git commit -m "docs: clarify internal AIQT quality flow"
```

---

### Task 7: Full Verification

**Files:**
- No new source files.

- [ ] **Step 1: Run targeted tests**

Run:

```bash
pytest tests/scripts/test_build_bundles.py tests/validation/test_spec.py tests/validation/test_review.py -v
```

Expected: PASS.

- [ ] **Step 2: Run repository searches for removed contract text**

Run:

```bash
rg -n "transcript-evidence-signal-executor-dispatch|structured-signal-executor-status|transcript-evidence-strategy-executor-dispatch|structured-strategy-executor-status|signal-reviewer-pass-after-closure|strategy-reviewer-pass-after-closure|direct-tool-selection|run-task-specific-diagnostic" docs/product-management/validation tests/validation
```

Expected: no output except historical result logs under `docs/product-management/validation/results/` if included by the search. If result logs appear, rerun excluding them:

```bash
rg -n "transcript-evidence-signal-executor-dispatch|structured-signal-executor-status|transcript-evidence-strategy-executor-dispatch|structured-strategy-executor-status|signal-reviewer-pass-after-closure|strategy-reviewer-pass-after-closure|direct-tool-selection|run-task-specific-diagnostic" docs/product-management/validation tests/validation -g '!results/**'
```

Expected: no output.

- [ ] **Step 3: Verify vertical skill source stays host-neutral**

Run:

```bash
rg -n "Agent tool|Task tool|appropriate named Executor|corresponding named Reviewer|signal-research-executor or strategy-build-executor|current-subagent-slug" plugins/vertical-plugins
```

Expected: no output.

- [ ] **Step 4: Verify generated copies are synchronized**

Run:

```bash
python scripts/build-bundles.py
git diff --exit-code -- \
  plugins/agent-plugins/signal-researcher/skills \
  plugins/agent-plugins/strategy-builder/skills \
  src/ai_quant_toolkit/bundles/data-source/skills \
  src/ai_quant_toolkit/bundles/signal-research/skills \
  src/ai_quant_toolkit/bundles/signal-researcher/skills \
  src/ai_quant_toolkit/bundles/strategy-builder/skills \
  src/ai_quant_toolkit/bundles/strategy-research/skills
```

Expected: build exits 0 and `git diff --exit-code` exits 0.

- [ ] **Step 5: Final commit if verification changes files**

If Task 7 Step 4 changes generated files, commit those changes:

```bash
git add \
  plugins/agent-plugins/signal-researcher/skills \
  plugins/agent-plugins/strategy-builder/skills \
  src/ai_quant_toolkit/bundles/data-source/skills \
  src/ai_quant_toolkit/bundles/signal-research/skills \
  src/ai_quant_toolkit/bundles/signal-researcher/skills \
  src/ai_quant_toolkit/bundles/strategy-builder/skills \
  src/ai_quant_toolkit/bundles/strategy-research/skills
git commit -m "chore(bundles): refresh generated skill bundles"
```

If no files changed, do not create an empty commit.

---

## Self-Review Checklist

- Spec coverage: Tasks cover skill collaboration text, prompt templates, artifact `AGENT` wording, PoL expectation replacement, and project principle updates. Design spec items not requiring task steps (agent bundle role non-removal, run-log simplicity, run closure non-gate behavior) are design constraints, not executable work; they are verified implicitly by the "no installer/artifact store code changed" scope check below.
- Placeholder scan: Literal bracketed prompt placeholders such as `[FULL TEXT of user task]` are intentional template text copied from the spec, not unfinished plan items.
- Type consistency: Tests use existing helper names `case_by_id`, `load_case_document`, `Path`, and existing pytest style.
- Scope check: No installer or artifact store code is changed; this matches the design non-goals.
