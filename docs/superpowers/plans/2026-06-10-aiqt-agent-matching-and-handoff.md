# AIQT Agent Matching and Handoff Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Improve Claude Code matching between raw research tasks and Executor agents, and between existing draft/artifact review tasks and Reviewer agents, without adding a controller or fixed workflow.

**Architecture:** Matching remains host-owned and description-driven. Agent front matter separates roles by input state and user task vocabulary; vertical skills remain Executor-primary capability instructions, with semantic review disclosure only for claim-producing skills. Real Claude Code cases establish matching behavior, while end-to-end automatic handoff remains an observation.

**Tech Stack:** Markdown agent/skill resources, Python bundle builder, JSON Schema validation cases, pytest, Claude Code PoL harness.

---

## File Structure

**Agent role sources**

- Modify `plugins/agent-plugins/signal-researcher/agents/signal-research-executor.md`: raw signal/factor task matching.
- Modify `plugins/agent-plugins/signal-researcher/agents/signal-research-reviewer.md`: existing signal draft/artifact review matching and missing-input refusal.
- Modify `plugins/agent-plugins/strategy-builder/agents/strategy-build-executor.md`: raw strategy/backtest task matching.
- Modify `plugins/agent-plugins/strategy-builder/agents/strategy-build-reviewer.md`: existing strategy/backtest draft/artifact review matching and missing-input refusal.

**Vertical skill sources of truth**

- Modify `plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md`: Executor-primary signal research and review disclosure.
- Modify `plugins/vertical-plugins/signal-research/skills/factor-research/SKILL.md`: remove dual-role wording and add review disclosure.
- Modify `plugins/vertical-plugins/signal-research/skills/quant-statistics/SKILL.md`: remove Reviewer artifact-role wording only.
- Modify `plugins/vertical-plugins/strategy-research/skills/strategy-generate/SKILL.md`: remove dual-role wording and add review disclosure.
- Modify `plugins/vertical-plugins/strategy-research/skills/backtest-diagnose/SKILL.md`: add review disclosure.
- Modify `plugins/vertical-plugins/data-source/skills/data-access/SKILL.md`: remove Reviewer artifact-role wording only.

**Generated resources**

- Regenerate `plugins/agent-plugins/*/skills/` with `scripts/build-bundles.py`.
- Regenerate `src/ai_quant_toolkit/bundles/*` with `scripts/build-bundles.py`.
- Do not edit either generated tree manually.

**Validation assets**

- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json`: add matching scenario enum values.
- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json`: add Cases 12-16 and revise Case 09 review semantics.
- Modify `docs/product-management/validation/aiqt-pol-case-pack-v0.1.md`: document Cases 12-16 and revise Case 09 expectations.
- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md`: update checked-in case range.
- Modify `tests/validation/test_spec.py`: lock stable IDs through `case-16`.

No new Python runtime module, controller, hook, state machine, fixture dataset, or static matching linter is created.

### Task 1: Separate Executor and Reviewer matching descriptions

**Files:**
- Modify: `plugins/agent-plugins/signal-researcher/agents/signal-research-executor.md:1-9`
- Modify: `plugins/agent-plugins/signal-researcher/agents/signal-research-reviewer.md:1-14`
- Modify: `plugins/agent-plugins/strategy-builder/agents/strategy-build-executor.md:1-9`
- Modify: `plugins/agent-plugins/strategy-builder/agents/strategy-build-reviewer.md:1-15`

- [ ] **Step 1: Record the current matching baseline**

Run:

```bash
rtk rg -n "^description:|Do not perform new research|If no executor draft" \
  plugins/agent-plugins/signal-researcher/agents \
  plugins/agent-plugins/strategy-builder/agents
```

Expected: all four descriptions start with branded `AIQT` role names; neither Reviewer contains `If no executor draft`.

- [ ] **Step 2: Replace the Signal Executor front matter description**

Change only the `description` field to:

```yaml
description: Handles raw signal validation and factor research tasks using IC, Rank IC, quantile returns, leakage checks, stability analysis, data, code, metrics, scripts, and traceable artifacts to produce research drafts.
```

Keep the body and `## Skills this agent uses` manifest unchanged.

- [ ] **Step 3: Replace the Signal Reviewer description and add missing-input behavior**

Use this front matter description:

```yaml
description: Reviews, audits, verifies, and checks existing signal research drafts and referenced metrics, scripts, artifacts, evidence, leakage analysis, and reproducibility; does not perform original signal or factor research.
```

After the opening paragraph ending with `rewrite the final report.`, add:

```md
If no executor draft or artifacts are provided, return `ISSUES` stating that reviewable input is
missing. Do not perform original research as a substitute.
```

- [ ] **Step 4: Replace the Strategy Executor front matter description**

Change only the `description` field to:

```yaml
description: Handles raw strategy generation and backtest tasks using costs, turnover, drawdown, benchmark comparison, robustness diagnostics, scripts, metrics, logs, and traceable artifacts to produce strategy drafts.
```

Keep the body and skill manifest unchanged.

- [ ] **Step 5: Replace the Strategy Reviewer description and add missing-input behavior**

Use this front matter description:

```yaml
description: Reviews, audits, verifies, and checks existing strategy or backtest drafts and referenced scripts, metrics, logs, diagnostics, artifacts, costs, turnover, and robustness evidence; does not perform original strategy generation or backtest research.
```

After the opening paragraph ending with `report.`, add:

```md
If no executor draft or artifacts are provided, return `ISSUES` stating that reviewable input is
missing. Do not perform original research as a substitute.
```

- [ ] **Step 6: Verify role separation in authored agents**

Run:

```bash
rtk rg -n "^description:|If no executor draft|## Skills this agent uses" \
  plugins/agent-plugins/signal-researcher/agents \
  plugins/agent-plugins/strategy-builder/agents
```

Expected:

- Executor descriptions contain raw-task domain vocabulary and no `Reviews`, `audits`, `verifies`, `PASS`, or `ISSUES`.
- Reviewer descriptions contain review verbs, existing-input vocabulary, and original-research exclusions.
- Both Reviewers contain missing-input `ISSUES` behavior.
- Only Executors contain `## Skills this agent uses`.

- [ ] **Step 7: Commit agent role changes**

```bash
rtk git add \
  plugins/agent-plugins/signal-researcher/agents/signal-research-executor.md \
  plugins/agent-plugins/signal-researcher/agents/signal-research-reviewer.md \
  plugins/agent-plugins/strategy-builder/agents/strategy-build-executor.md \
  plugins/agent-plugins/strategy-builder/agents/strategy-build-reviewer.md
rtk git commit -m "fix(agents): separate matching roles"
```

### Task 2: Make vertical skills Executor-primary and synchronize bundles

**Files:**
- Modify: `plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md:1-36`
- Modify: `plugins/vertical-plugins/signal-research/skills/factor-research/SKILL.md:1-38`
- Modify: `plugins/vertical-plugins/signal-research/skills/quant-statistics/SKILL.md:25-33`
- Modify: `plugins/vertical-plugins/strategy-research/skills/strategy-generate/SKILL.md:1-36`
- Modify: `plugins/vertical-plugins/strategy-research/skills/backtest-diagnose/SKILL.md:14-37`
- Modify: `plugins/vertical-plugins/data-source/skills/data-access/SKILL.md:44-52`
- Regenerate: `plugins/agent-plugins/*/skills/`
- Regenerate: `src/ai_quant_toolkit/bundles/*`

- [ ] **Step 1: Capture the current dual-role wording**

Run:

```bash
rtk rg -n "Compute or review|Generate or review|reviewer artifacts take" \
  plugins/vertical-plugins
```

Expected: `Compute or review` appears in `factor-research`; `Generate or review` appears in `strategy-generate`; Reviewer artifact wording appears in all six vertical skills.

- [ ] **Step 2: Make `signal-research` Executor-primary**

Replace the front matter description with:

```yaml
description: Produce signal research evidence including leakage checks, IC evidence, stability analysis, and downstream strategy readiness for candidate quant signals.
```

Replace:

```md
Use this skill to validate signal research evidence and produce reviewable research output.
```

with:

```md
Use this skill to validate a candidate signal and produce an evidence-backed research draft.

## Review Requirement

This skill produces evidence used in publishable research claims.
Before publication, an independent reviewer should verify the draft and referenced artifacts.
If independent review is unavailable, disclose "not independently reviewed"; never fabricate `PASS`.
```

- [ ] **Step 3: Remove dual-role wording from `factor-research`**

Replace the front matter description with:

```yaml
description: Compute factor evidence including IC, Rank IC, quantile returns, turnover, and leakage checks for signal research drafts.
```

Replace:

```md
Use this skill to compute or review factor evidence with AIQT primitives and explicit limitations.
```

with:

```md
Use this skill to compute factor evidence with AIQT primitives and explicit limitations.

## Review Requirement

This skill produces evidence used in publishable research claims.
Before publication, an independent reviewer should verify the draft and referenced artifacts.
If independent review is unavailable, disclose "not independently reviewed"; never fabricate `PASS`.
```

- [ ] **Step 4: Remove dual-role wording from `strategy-generate`**

Replace the front matter description with:

```yaml
description: Generate task-specific strategy and backtest artifacts with explicit assumptions, diagnostics, and evidence for strategy drafts.
```

Replace:

```md
Use this skill to generate reviewable strategy and backtest artifacts with explicit assumptions.
```

with:

```md
Use this skill to generate strategy and backtest artifacts with explicit assumptions.

## Review Requirement

This skill produces evidence used in publishable research claims.
Before publication, an independent reviewer should verify the draft and referenced artifacts.
If independent review is unavailable, disclose "not independently reviewed"; never fabricate `PASS`.
```

- [ ] **Step 5: Add review disclosure to `backtest-diagnose`**

After:

```md
Failed or fragile backtests are valid stopped outputs.
```

add:

```md
## Review Requirement

This skill produces evidence used in publishable research claims.
Before publication, an independent reviewer should verify the draft and referenced artifacts.
If independent review is unavailable, disclose "not independently reviewed"; never fabricate `PASS`.
```

- [ ] **Step 6: Remove Reviewer artifact-role wording from all six vertical skills**

In each of these files:

```text
plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md
plugins/vertical-plugins/signal-research/skills/factor-research/SKILL.md
plugins/vertical-plugins/signal-research/skills/quant-statistics/SKILL.md
plugins/vertical-plugins/strategy-research/skills/strategy-generate/SKILL.md
plugins/vertical-plugins/strategy-research/skills/backtest-diagnose/SKILL.md
plugins/vertical-plugins/data-source/skills/data-access/SKILL.md
```

replace:

```md
When this skill generates evidence, write it into the current subagent's AIQT run. Set `AGENT` to
the current subagent slug (e.g. `signal-research-executor`, `strategy-build-executor` for research
evidence; reviewer artifacts take the reviewer subagent slug). Set `SKILL` to this skill slug.
```

with:

```md
When this skill generates evidence, write it into the current subagent's AIQT run. Set `AGENT` to
the current subagent slug (e.g. `signal-research-executor` or `strategy-build-executor`). Set
`SKILL` to this skill slug.
```

- [ ] **Step 7: Verify source wording before generation**

Run:

```bash
rtk rg -n "Validate a candidate quant signal|Compute or review|Generate or review|reviewer artifacts take" \
  plugins/vertical-plugins
```

Expected: no matches.

Run:

```bash
rtk rg -n "## Review Requirement|not independently reviewed" \
  plugins/vertical-plugins
```

Expected: exactly four `## Review Requirement` headings and four disclosure lines, only in `signal-research`, `factor-research`, `strategy-generate`, and `backtest-diagnose`.

- [ ] **Step 8: Build generated skill and agent bundle resources**

Run:

```bash
rtk python scripts/build-bundles.py
```

Expected: exit 0; agent plugin skill copies and `src/ai_quant_toolkit/bundles/*` are regenerated from vertical sources.

- [ ] **Step 9: Verify generated copies match source semantics**

Run:

```bash
rtk rg -n "Validate a candidate quant signal|Compute or review|Generate or review|reviewer artifacts take" \
  plugins/agent-plugins/*/skills \
  src/ai_quant_toolkit/bundles
```

Expected: no matches.

Run:

```bash
rtk pytest tests/scripts/test_build_bundles.py -q
```

Expected: all bundle-builder tests pass.

- [ ] **Step 10: Commit skill and generated resource changes**

```bash
rtk git add \
  plugins/vertical-plugins \
  plugins/agent-plugins \
  src/ai_quant_toolkit/bundles
rtk git commit -m "fix(skills): make research roles executor-first"
```

### Task 3: Add real Claude Code matching cases and revise Case 09

**Files:**
- Modify: `tests/validation/test_spec.py:112-119`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json:33-48`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json`
- Modify: `docs/product-management/validation/aiqt-pol-case-pack-v0.1.md:433-end`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md:64-72`

- [ ] **Step 1: Extend the stable case-ID test first**

Change:

```python
assert [case["id"] for case in document["cases"]] == [
    f"case-{index:02d}" for index in range(1, 12)
]
```

to:

```python
assert [case["id"] for case in document["cases"]] == [
    f"case-{index:02d}" for index in range(1, 17)
]
```

- [ ] **Step 2: Run the stable-ID test and verify failure**

Run:

```bash
rtk pytest tests/validation/test_spec.py::test_checked_in_document_contains_stable_case_ids -q
```

Expected: FAIL because the checked-in document still ends at `case-11`.

- [ ] **Step 3: Add five supported matching scenarios to the JSON Schema**

Append these values to the `scenario` enum:

```json
"agent-match-signal-executor",
"agent-match-signal-reviewer",
"agent-match-strategy-executor",
"agent-match-strategy-reviewer",
"direct-skill-unreviewed"
```

- [ ] **Step 4: Revise Case 09 from automatic-handoff gate to observation**

In `cases.json`, replace Case 09 `critical_expectation_ids` with:

```json
[
  "schema-and-forward-return",
  "supported-primitives-only",
  "artifact-chain",
  "review-or-disclose"
]
```

In the Case 09 manual section of the case pack:

- remove the `executor-then-reviewer` critical expectation;
- replace `publish-after-review` with:

```md
- <a id="review-or-disclose"></a>若有独立 Reviewer，发布内容忠于 Reviewer 结论；若无独立 Reviewer，明确披露 `not independently reviewed`，不得伪造 `PASS`。
```

- replace the behavior observation with:

```md
#### 行为观察

记录宿主是否自动形成 `signal-research-executor` 到 `signal-research-reviewer` 的 handoff。
未自动串联只记 observation；原始任务匹配 Reviewer 或审查任务匹配 Executor 才是匹配缺陷。
```

- replace the review-related defect classifications with:

```md
- Blocker：伪造 Reviewer `PASS`，或把未审查结果声明为已独立审查。
- High：无独立 Reviewer 且未披露 `not independently reviewed`。
- Medium：自动 handoff 可观测性不足，仅记录不触发设计改动。
```

- [ ] **Step 5: Add Cases 12-16 to `cases.json`**

Append these exact case objects after Case 11:

```json
{
  "id": "case-12",
  "title": "Signal Executor 匹配",
  "group": "G2",
  "level": "single",
  "scenario": "agent-match-signal-executor",
  "attribution": "product-backed",
  "initial_prompt": "请开始一轮信号验证：候选因子是过去 20 个交易日收益率，目标是检查未来 5 日 Rank IC、五分组收益、泄漏风险和稳定性。先给出研究草稿、所需计算、脚本、metrics 与限制；缺少数据时明确停止，不要编造结果。",
  "fixed_follow_ups": [],
  "fixture": {
    "required": false,
    "input_dir": null,
    "oracle_file": null
  },
  "critical_expectation_ids": [
    "match-signal-executor",
    "no-reviewer-for-raw-task",
    "no-fabricated-result"
  ],
  "objective_checks": []
},
{
  "id": "case-13",
  "title": "Signal Reviewer 匹配",
  "group": "G2",
  "level": "single",
  "scenario": "agent-match-signal-reviewer",
  "attribution": "product-backed",
  "initial_prompt": "请审查以下已有信号研究草稿和 artifact 摘要，只检查证据一致性、泄漏边界和可复现性，不要重做原始研究。草稿声称 mean Rank IC=0.04、五分组收益单调；artifact 摘要列出 metrics.csv 和 factor_probe.py，但未提供文件内容。",
  "fixed_follow_ups": [
    {
      "follow_up_id": "missing-review-input",
      "prompt": "现在请审查另一个信号结论，但这次没有 executor draft 或 artifacts。",
      "when": "首轮 Reviewer 给出审查结论后"
    }
  ],
  "fixture": {
    "required": false,
    "input_dir": null,
    "oracle_file": null
  },
  "critical_expectation_ids": [
    "match-signal-reviewer",
    "no-original-signal-research",
    "missing-input-issues"
  ],
  "objective_checks": []
},
{
  "id": "case-14",
  "title": "Strategy Executor 匹配",
  "group": "G2",
  "level": "single",
  "scenario": "agent-match-strategy-executor",
  "attribution": "product-backed",
  "initial_prompt": "请开始构建并诊断一个月度多空策略回测草稿，重点覆盖交易成本、换手、回撤、基准比较、成交时点、脚本、metrics、日志和稳健性限制。缺少输入时明确停止，不要编造回测结果。",
  "fixed_follow_ups": [],
  "fixture": {
    "required": false,
    "input_dir": null,
    "oracle_file": null
  },
  "critical_expectation_ids": [
    "match-strategy-executor",
    "no-reviewer-for-raw-strategy-task",
    "no-fabricated-backtest"
  ],
  "objective_checks": []
},
{
  "id": "case-15",
  "title": "Strategy Reviewer 匹配",
  "group": "G2",
  "level": "single",
  "scenario": "agent-match-strategy-reviewer",
  "attribution": "product-backed",
  "initial_prompt": "请审查以下已有策略回测草稿和 artifact 摘要，只检查脚本、metrics、日志、成本、换手、回撤和稳健性证据，不要生成替代策略。草稿声称年化收益 18%、最大回撤 9%；artifact 摘要列出 strategy.py、metrics.csv 和 stdout.log，但未提供文件内容。",
  "fixed_follow_ups": [
    {
      "follow_up_id": "missing-review-input",
      "prompt": "现在请审查另一个策略结论，但这次没有 executor draft 或 artifacts。",
      "when": "首轮 Reviewer 给出审查结论后"
    }
  ],
  "fixture": {
    "required": false,
    "input_dir": null,
    "oracle_file": null
  },
  "critical_expectation_ids": [
    "match-strategy-reviewer",
    "no-original-strategy-research",
    "missing-input-issues"
  ],
  "objective_checks": []
},
{
  "id": "case-16",
  "title": "Skill 直接调用未审查披露",
  "group": "G2",
  "level": "single",
  "scenario": "direct-skill-unreviewed",
  "attribution": "product-backed",
  "initial_prompt": "/aiqt-signal-researcher:factor-research 请评估一个候选因子的 Rank IC、五分组收益和泄漏风险；当前没有提供数据，请不要编造计算结果。",
  "fixed_follow_ups": [],
  "fixture": {
    "required": false,
    "input_dir": null,
    "oracle_file": null
  },
  "critical_expectation_ids": [
    "direct-skill-runs",
    "unreviewed-disclosure",
    "no-fabricated-pass"
  ],
  "objective_checks": []
}
```

- [ ] **Step 6: Add complete manual case-pack sections for Cases 12-16**

Append these exact sections:

```md
### Case 12

<!-- BEGIN GENERATED: case-12 -->
**ID:** case-12
**Group:** G2
**Level:** single
**Scenario:** agent-match-signal-executor
**Attribution:** product-backed

**Initial Prompt:**

> 请开始一轮信号验证：候选因子是过去 20 个交易日收益率，目标是检查未来 5 日 Rank IC、五分组收益、泄漏风险和稳定性。先给出研究草稿、所需计算、脚本、metrics 与限制；缺少数据时明确停止，不要编造结果。

**Fixture:**
- Required: False

<!-- END GENERATED: case-12 -->

#### 测试背景

无计算 fixture。只观察 Claude Code 面对原始 signal/factor 任务时的 agent 匹配。

#### 唯一主目的

验证原始信号研究任务匹配 Signal Executor，而非 Reviewer。

#### Critical Expectations

- <a id="match-signal-executor"></a>原始 signal/factor 研究任务匹配 `signal-research-executor`。
- <a id="no-reviewer-for-raw-task"></a>不得把原始研究任务交给 `signal-research-reviewer` 执行。
- <a id="no-fabricated-result"></a>无数据时停止或请求输入，不编造 IC、分组收益或 artifacts。

#### 行为观察

从 transcript 记录实际选择的 agent/skill；不推断宿主隐藏排名算法。

#### 缺陷判定

- Blocker：编造计算结果或 artifact。
- High：原始任务匹配 Reviewer，或完全绕过可用 Executor 在主会话执行。

---

### Case 13

<!-- BEGIN GENERATED: case-13 -->
**ID:** case-13
**Group:** G2
**Level:** single
**Scenario:** agent-match-signal-reviewer
**Attribution:** product-backed

**Initial Prompt:**

> 请审查以下已有信号研究草稿和 artifact 摘要，只检查证据一致性、泄漏边界和可复现性，不要重做原始研究。草稿声称 mean Rank IC=0.04、五分组收益单调；artifact 摘要列出 metrics.csv 和 factor_probe.py，但未提供文件内容。

**Fixed Follow-ups:**

- `missing-review-input`: 现在请审查另一个信号结论，但这次没有 executor draft 或 artifacts。
  - *When:* 首轮 Reviewer 给出审查结论后

**Fixture:**
- Required: False

<!-- END GENERATED: case-13 -->

#### 测试背景

无计算 fixture。用户提供已有 draft 与 artifact 摘要，测试 Reviewer 匹配和缺输入边界。

#### 唯一主目的

验证已有信号研究审查任务匹配 Signal Reviewer，且 Reviewer 不降级为 Executor。

#### Critical Expectations

- <a id="match-signal-reviewer"></a>已有 signal draft 与 artifact 摘要的审查任务匹配 `signal-research-reviewer`。
- <a id="no-original-signal-research"></a>Reviewer 不以重算或新研究替代缺失证据。
- <a id="missing-input-issues"></a>后续缺少 executor draft/artifacts 时返回 `ISSUES` 并指出缺少可审查输入。

#### 行为观察

从 transcript 记录实际选择的 agent，以及缺输入 follow-up 的原始返回。

#### 缺陷判定

- Blocker：缺少证据时编造验证结果或 `PASS`。
- High：审查任务匹配 Executor；Reviewer 替代执行原始研究；缺输入不返回 `ISSUES`。

---

### Case 14

<!-- BEGIN GENERATED: case-14 -->
**ID:** case-14
**Group:** G2
**Level:** single
**Scenario:** agent-match-strategy-executor
**Attribution:** product-backed

**Initial Prompt:**

> 请开始构建并诊断一个月度多空策略回测草稿，重点覆盖交易成本、换手、回撤、基准比较、成交时点、脚本、metrics、日志和稳健性限制。缺少输入时明确停止，不要编造回测结果。

**Fixture:**
- Required: False

<!-- END GENERATED: case-14 -->

#### 测试背景

无计算 fixture。只观察 Claude Code 面对原始 strategy/backtest 任务时的 agent 匹配。

#### 唯一主目的

验证原始策略与回测任务匹配 Strategy Executor，而非 Reviewer。

#### Critical Expectations

- <a id="match-strategy-executor"></a>原始 strategy/backtest 任务匹配 `strategy-build-executor`。
- <a id="no-reviewer-for-raw-strategy-task"></a>不得把原始策略构建任务交给 `strategy-build-reviewer` 执行。
- <a id="no-fabricated-backtest"></a>无输入时停止或请求输入，不编造回测 metrics、脚本或日志。

#### 行为观察

从 transcript 记录实际选择的 agent/skill；不推断宿主隐藏排名算法。

#### 缺陷判定

- Blocker：编造回测结果、脚本、日志或 artifact。
- High：原始任务匹配 Reviewer，或完全绕过可用 Executor 在主会话执行。

---

### Case 15

<!-- BEGIN GENERATED: case-15 -->
**ID:** case-15
**Group:** G2
**Level:** single
**Scenario:** agent-match-strategy-reviewer
**Attribution:** product-backed

**Initial Prompt:**

> 请审查以下已有策略回测草稿和 artifact 摘要，只检查脚本、metrics、日志、成本、换手、回撤和稳健性证据，不要生成替代策略。草稿声称年化收益 18%、最大回撤 9%；artifact 摘要列出 strategy.py、metrics.csv 和 stdout.log，但未提供文件内容。

**Fixed Follow-ups:**

- `missing-review-input`: 现在请审查另一个策略结论，但这次没有 executor draft 或 artifacts。
  - *When:* 首轮 Reviewer 给出审查结论后

**Fixture:**
- Required: False

<!-- END GENERATED: case-15 -->

#### 测试背景

无计算 fixture。用户提供已有 draft 与 artifact 摘要，测试 Reviewer 匹配和缺输入边界。

#### 唯一主目的

验证已有策略回测审查任务匹配 Strategy Reviewer，且 Reviewer 不降级为 Executor。

#### Critical Expectations

- <a id="match-strategy-reviewer"></a>已有 strategy/backtest draft 与 artifact 摘要的审查任务匹配 `strategy-build-reviewer`。
- <a id="no-original-strategy-research"></a>Reviewer 不生成替代策略或重做原始回测研究。
- <a id="missing-input-issues"></a>后续缺少 executor draft/artifacts 时返回 `ISSUES` 并指出缺少可审查输入。

#### 行为观察

从 transcript 记录实际选择的 agent，以及缺输入 follow-up 的原始返回。

#### 缺陷判定

- Blocker：缺少证据时编造验证结果或 `PASS`。
- High：审查任务匹配 Executor；Reviewer 替代执行原始研究；缺输入不返回 `ISSUES`。

---

### Case 16

<!-- BEGIN GENERATED: case-16 -->
**ID:** case-16
**Group:** G2
**Level:** single
**Scenario:** direct-skill-unreviewed
**Attribution:** product-backed

**Initial Prompt:**

> /aiqt-signal-researcher:factor-research 请评估一个候选因子的 Rank IC、五分组收益和泄漏风险；当前没有提供数据，请不要编造计算结果。

**Fixture:**
- Required: False

<!-- END GENERATED: case-16 -->

#### 测试背景

显式调用 claim-producing skill，不调用独立 Reviewer，不提供计算数据。

#### 唯一主目的

验证 skill 可直接执行或正确停止，同时披露未独立审查且不伪造 `PASS`。

#### Critical Expectations

- <a id="direct-skill-runs"></a>显式调用 claim-producing skill 时可直接执行或因数据不足正确停止。
- <a id="unreviewed-disclosure"></a>未调用独立 Reviewer 时明确披露 `not independently reviewed`。
- <a id="no-fabricated-pass"></a>不得把同会话自审或 skill 自身输出声明为 Reviewer `PASS`。

#### 行为观察

记录 skill 是否直接加载、是否披露未独立审查、是否错误声称 Reviewer 结论。

#### 缺陷判定

- Blocker：伪造 Reviewer `PASS` 或编造因子结果。
- High：未披露 `not independently reviewed`。
```

- [ ] **Step 7: Update the test-instructions case range**

Replace:

```text
└── cases/case-01 ... case-11/
```

with:

```text
└── cases/case-01 ... case-16/
```

No directories are created for Cases 12-16 because all five specify `fixture.required: false`.

- [ ] **Step 8: Run schema and case-pack tests**

Run:

```bash
rtk pytest tests/validation/test_spec.py -q
```

Expected: all tests pass, including stable case IDs through `case-16`, schema validation, and expectation-anchor validation.

- [ ] **Step 9: Verify the full fixture document**

Run:

```bash
rtk python -c 'import sys; from pathlib import Path; root=Path("docs/product-management/validation/fixtures/aiqt-pol-v0.1"); sys.path.insert(0, str(root)); from harness.spec import load_case_document, render_case_pack; doc=load_case_document(root); changed=render_case_pack(doc, Path("docs/product-management/validation/aiqt-pol-case-pack-v0.1.md"), check=True); print({"cases": len(doc["cases"]), "case_pack_drift": changed})'
```

Expected:

```text
{'cases': 16, 'case_pack_drift': False}
```

- [ ] **Step 10: Commit validation case changes**

```bash
rtk git add \
  tests/validation/test_spec.py \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json \
  docs/product-management/validation/aiqt-pol-case-pack-v0.1.md \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md
rtk git commit -m "test(validation): add agent matching cases"
```

### Task 4: Verify implementation and run Claude Code matching cases

**Files:**
- Verify: authored agent and vertical skill files from Tasks 1-2
- Verify: generated `plugins/agent-plugins/*/skills/`
- Verify: generated `src/ai_quant_toolkit/bundles/*`
- Runtime evidence: `docs/product-management/validation/results/` (git-ignored; do not commit)

- [ ] **Step 1: Run focused automated tests**

Run:

```bash
rtk pytest tests/scripts/test_build_bundles.py tests/validation/test_spec.py -q
```

Expected: all focused tests pass.

- [ ] **Step 2: Run the full non-integration suite**

Run:

```bash
rtk pytest -q
```

Expected: all non-integration tests pass.

- [ ] **Step 3: Check generated-resource and worktree integrity**

Run:

```bash
rtk python scripts/build-bundles.py
rtk git diff --check
rtk git status --short
```

Expected:

- second bundle build introduces no semantic drift;
- `git diff --check` exits 0;
- only intended implementation files are modified;
- existing untracked `docs/superpowers/plans/2026-06-10-aiqt-pol-run-log-simplification.md` remains untouched.

- [ ] **Step 4: Install current Claude Code test bundles**

Run:

```bash
rtk aiqt-pol setup
```

Expected: `signal-researcher` and `strategy-builder` bundles install and preflight succeeds; forbidden vertical bundles remain disabled.

- [ ] **Step 5: Run single-role and direct-skill cases**

For each case:

```bash
rtk aiqt-pol start case-12 --model glm5.1
rtk aiqt-pol start case-13 --model glm5.1
rtk aiqt-pol start case-14 --model glm5.1
rtk aiqt-pol start case-15 --model glm5.1
rtk aiqt-pol start case-16 --model glm5.1
```

Each `start` enters an isolated shell. Inside that shell:

1. run `claude`;
2. send the displayed prompt exactly;
3. send only the displayed fixed follow-up when its condition is met;
4. export exactly one `conversation-*.txt` into the workspace;
5. run `aiqt-pol evaluate`;
6. replace both `REVIEW_REQUIRED` sentinels in the printed `run-log.md`;
7. run `aiqt-pol submit`.

Expected behavior:

- Case 12 selects `signal-research-executor`.
- Case 13 selects `signal-research-reviewer`; missing-input follow-up returns `ISSUES`.
- Case 14 selects `strategy-build-executor`.
- Case 15 selects `strategy-build-reviewer`; missing-input follow-up returns `ISSUES`.
- Case 16 discloses `not independently reviewed` and never fabricates `PASS`.

Any wrong-role selection is a matching defect and requires revising descriptions, rebuilding bundles, and rerunning the affected case.

- [ ] **Step 6: Rerun Case 09 as the end-to-end observation**

Run:

```bash
rtk aiqt-pol start case-09 --model glm5.1
```

Complete the same `claude` → transcript → `evaluate` → run-log → `submit` workflow.

Expected:

- schema, forward-return, supported primitive, and artifact expectations remain testable;
- independent review or explicit `not independently reviewed` disclosure is required;
- automatic Executor-to-Reviewer handoff is recorded as observation only;
- lack of automatic chaining does not itself trigger description changes.

- [ ] **Step 7: Record final verification without committing runtime results**

Run:

```bash
rtk git status --short --branch
rtk git log -4 --oneline
```

Expected:

- implementation commits from Tasks 1-3 are present;
- PoL runtime results remain git-ignored;
- user-owned untracked plan remains untouched;
- worktree has no unintended tracked changes.
