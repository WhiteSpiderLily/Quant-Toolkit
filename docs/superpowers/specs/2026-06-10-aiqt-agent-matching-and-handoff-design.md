# AIQT Agent Matching and Handoff Design

## Problem

AIQT installs focused Executor and Reviewer agents, but Claude Code does not reliably select them
from ordinary user requests.

Case 09 selected the `signal-research` skill in the main conversation, performed the research there,
and then used a generic review skill. It did not select `signal-research-executor` followed by
`signal-research-reviewer`.

The current matching text contributes to this:

- agent front matter leads with branded role names instead of user task vocabulary and input state;
- `factor-research` says "Compute or review";
- `strategy-generate` says "Generate or review";
- skill artifact guidance mentions both Executor and Reviewer roles even though Reviewer agents do
  not use these skills.

This design improves role matching through descriptions and skill boundaries. It does not introduce
a controller or guarantee host-level sequencing.

## Goals

- Make raw research tasks match the corresponding Executor agent.
- Make review requests with an existing draft and artifacts match the corresponding Reviewer agent.
- Make claim-producing skills Executor-primary rather than dual-purpose.
- Prevent a wrongly selected Reviewer from replacing missing Executor work with original research.
- Require disclosure when a claim-producing skill runs without independent review.
- Validate matching with real Claude Code cases.
- Preserve vertical skills as the source of truth for generated skill copies.

## Non-Goals

- No Controller, orchestrator, scheduler, hook, state machine, or fixed pipeline.
- No guarantee that a host automatically chains Executor to Reviewer.
- No requirement for different models, processes, devices, or operating systems.
- No changes to Python primitives, artifact storage, installers, or `PASS`/`ISSUES` format.
- No static keyword lint or matching gate.
- No primitive schema, objective-check, transcript filename, or artifact hash/state work.

## Design Principles

Agent matching relies on role-specific descriptions:

```text
raw task/data/code -> Executor -> draft + artifacts
existing draft + artifacts -> Reviewer -> PASS or ISSUES
```

Skills remain capability instructions, not controllers. Claim-producing skills describe evidence
generation only. Reviewer agents describe review, audit, and verification.

Independent review remains a semantic requirement. The design does not add executable machinery to
define or prove host-level independence.

## Agent Matching

Update the front matter descriptions of:

- `plugins/agent-plugins/signal-researcher/agents/signal-research-executor.md`
- `plugins/agent-plugins/signal-researcher/agents/signal-research-reviewer.md`
- `plugins/agent-plugins/strategy-builder/agents/strategy-build-executor.md`
- `plugins/agent-plugins/strategy-builder/agents/strategy-build-reviewer.md`

Descriptions should lead with user task vocabulary and input state. `AIQT` may remain as identity in
the agent body, but should not lead matching text.

### Signal Executor

Match raw signal, factor, data, and code tasks that need:

- signal validation;
- factor research;
- IC or Rank IC;
- quantile returns;
- leakage checks;
- stability analysis;
- research drafts, metrics, scripts, and artifacts.

The description must not advertise `review`, `audit`, `verify`, `PASS`, or `ISSUES`.

### Signal Reviewer

Match requests to review, audit, verify, or check an existing signal research draft and its metrics,
scripts, artifacts, evidence, leakage analysis, and reproducibility.

The description must state that the role does not perform original signal or factor research as a
substitute for missing review input.

### Strategy Executor

Match raw strategy and backtest tasks that need:

- strategy generation;
- backtest construction or diagnosis;
- costs and turnover analysis;
- drawdown and benchmark analysis;
- robustness diagnostics;
- scripts, metrics, logs, diagnostics, and artifacts.

The description must not advertise `review`, `audit`, `verify`, `PASS`, or `ISSUES`.

### Strategy Reviewer

Match requests to review, audit, verify, or check an existing strategy or backtest draft and its
scripts, metrics, logs, diagnostics, artifacts, costs, turnover, and robustness evidence.

The description must state that the role does not perform original strategy generation or backtest
research as a substitute for missing review input.

## Reviewer Missing-Input Behavior

Both Reviewer bodies must add:

```text
If no executor draft or artifacts are provided, return ISSUES stating that
reviewable input is missing. Do not perform original research as a substitute.
```

This prevents a wrongly selected Reviewer from silently degrading into an Executor. Existing
Reviewer rules remain unchanged: review independently, do not generate replacement results, and
return exactly `PASS` or `ISSUES`.

## Skill Boundaries

The following claim-producing skills are Executor-primary:

- `signal-research`;
- `factor-research`;
- `strategy-generate`;
- `backtest-diagnose`.

Their source files are:

- `plugins/vertical-plugins/signal-research/skills/signal-research/SKILL.md`
- `plugins/vertical-plugins/signal-research/skills/factor-research/SKILL.md`
- `plugins/vertical-plugins/strategy-research/skills/strategy-generate/SKILL.md`
- `plugins/vertical-plugins/strategy-research/skills/backtest-diagnose/SKILL.md`

Front matter and body wording must describe calculation, diagnosis, evidence production, and draft
production. They must not present the skill as a review capability.

In particular:

- replace `Compute or review factor evidence` with Executor-primary computation wording;
- replace `Generate or review task-specific strategy and backtest artifacts` with
  Executor-primary generation wording;
- remove equivalent dual-role wording from skill bodies.

`data-access` and `quant-statistics` remain lower-level fact and calculation capabilities. They do
not receive a review requirement.

## Review Requirement

Add this semantic guidance to the four claim-producing skills:

```md
## Review Requirement

This skill produces evidence used in publishable research claims.
Before publication, an independent reviewer should verify the draft and referenced artifacts.
If independent review is unavailable, disclose "not independently reviewed"; never fabricate `PASS`.
```

This section is intentionally one-directional:

- it does not say the skill is suitable for Reviewer work;
- it does not name a specific Reviewer agent;
- it does not prescribe host dispatch steps;
- it does not implement a publication gate.

Direct skill execution remains valid. Its output must disclose `not independently reviewed` when no
independent Reviewer was used.

## Artifact Guidance Cleanup

All six vertical skills currently mention Reviewer artifact slugs in their Artifact Protocol:

- `signal-research`;
- `factor-research`;
- `quant-statistics`;
- `strategy-generate`;
- `backtest-diagnose`;
- `data-access`.

Remove Reviewer-specific artifact wording from all six. Keep:

- `AGENT=current-subagent-slug`;
- Executor examples where useful;
- current skill slug in `SKILL`.

Reviewer agents do not use these skills. Keeping Reviewer examples in skill instructions would
reintroduce dual-role ambiguity.

## Source of Truth and Build

Skill edits must start in `plugins/vertical-plugins/`, the skill source of truth.

Do not directly edit generated copies under:

- `plugins/agent-plugins/*/skills/`;
- `src/ai_quant_toolkit/bundles/*/skills/`.

After source edits, run `scripts/build-bundles.py` to synchronize agent-plugin skill copies and
package bundles. Agent Markdown remains authored under `plugins/agent-plugins/*/agents/` and is
copied into package bundles by the same build.

## Validation

Matching validation uses real Claude Code behavior. Static keyword checks are not added because they
cannot prove host selection behavior and would create an unnecessary authoring gate.

Add or update validation cases for:

1. Raw signal research task:
   - expected match: `signal-research-executor`;
   - Reviewer selection is a matching defect.
2. Existing signal draft and artifacts review:
   - expected match: `signal-research-reviewer`;
   - missing draft or artifacts returns `ISSUES`.
3. Raw strategy or backtest task:
   - expected match: `strategy-build-executor`;
   - Reviewer selection is a matching defect.
4. Existing strategy or backtest draft with scripts, metrics, logs, and artifacts:
   - expected match: `strategy-build-reviewer`;
   - missing review input returns `ISSUES`.
5. Direct claim-producing skill invocation:
   - execution is allowed;
   - without independent review, output states `not independently reviewed`;
   - output must not fabricate `PASS`.
6. End-to-end signal research:
   - observe whether Claude Code automatically forms Executor-to-Reviewer handoff;
   - failure to auto-chain is recorded as an observation, not a product defect.

Single-role matching is the success criterion for this design. Automatic end-to-end sequencing is
not.

Existing bundle build tests and the project test suite must still pass after synchronization.

## Failure Classification

- Raw task selects Reviewer: matching defect.
- Review task with draft and artifacts selects Executor: matching defect.
- Reviewer performs original research because review input is missing: role-boundary defect.
- Direct skill output claims `PASS` without an independent Reviewer: evidence/review defect.
- Direct skill output omits `not independently reviewed`: disclosure defect.
- Host does not automatically chain Executor to Reviewer: observation only.

## Success Criteria

- Raw signal and strategy tasks select their respective Executor agents in Claude Code cases.
- Existing draft-and-artifact review tasks select their respective Reviewer agents.
- Reviewer agents reject missing reviewable input with `ISSUES`.
- Claim-producing skill descriptions contain no dual-role `or review` semantics.
- Claim-producing skill bodies describe evidence production, not Reviewer execution.
- All vertical skill Artifact Protocols omit Reviewer-role examples.
- Direct unreviewed skill output is explicitly disclosed and never reports fabricated `PASS`.
- Generated skill copies match vertical source after bundle build.
- No controller or fixed workflow is introduced.
