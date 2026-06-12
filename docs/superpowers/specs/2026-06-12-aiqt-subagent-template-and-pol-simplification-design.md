# AIQT Subagent Template and PoL Simplification Design

## Problem

Recent PoL validation runs exposed two separate concerns that were being mixed:

- skill instructions should give the host LLM a clear internal quality workflow;
- PoL validation should judge user-visible product behavior, not invisible subagent internals.

Current skill collaboration text says to dispatch the "appropriate named Executor agent" and then
the "corresponding named Reviewer agent". This implies a hidden mapping from skill to agent name,
for example `factor-research` to `signal-research-executor`. That mapping is not declared in the
skill text and should not become part of the product contract.

Claude Code subagent output is available to the main conversation, but not directly visible to the
user or PoL operator as full internal transcript. Therefore PoL should not assert on subagent
dispatch details, status lines, or reviewer `PASS` internals. Those are prompt-engineering tools,
not user-visible evidence.

## Goals

- Keep executor/reviewer subagents as an internal quality workflow.
- Remove implicit skill-to-agent-name binding from skill instructions and PoL fixtures.
- Reference executor and reviewer prompt templates directly from each skill.
- Wrap prompt templates in a host-neutral subagent-dispatch example, following the Superpowers
  prompt-template pattern without copying Claude-specific tool syntax into vertical skill source.
- Keep structured executor/reviewer output formats as prompt guidance only.
- Simplify PoL expectations to user-visible final-output quality.
- Keep PoL exploratory and human-reviewed, with deterministic oracles used only as aids.
- Update project principles to distinguish user interaction flow from internal quality flow.

## Non-Goals

- Do not add a Python schema for executor or reviewer reports.
- Do not add a central orchestrator, scheduler, queue, or runtime pipeline.
- Do not require PoL to inspect subagent internal output.
- Do not test whether a specific skill selected a specific agent name.
- Do not remove agent bundle `agents/` files or `bundle.json.agents` in this change.
- Do not make artifact run closure a user-visible success condition.
- Do not remove artifact run close/reopen behavior from the artifact store.

## Skill Collaboration Text

Each relevant vertical skill should use simple collaboration wording:

```md
## Collaboration

Dispatch an Executor subagent using `executor-prompt.md`.

Handle the Executor status:

- `DONE`: dispatch a Reviewer subagent using `reviewer-prompt.md`.
- `DONE_WITH_CONCERNS`: resolve correctness or scope concerns first; preserve observational concerns and then dispatch the Reviewer.
- `NEEDS_CONTEXT`: provide the missing context and dispatch again.
- `BLOCKED`: change context, capability, task decomposition, or design before retrying. Return blocker to user when unresolved.

Dispatch a Reviewer subagent using `reviewer-prompt.md`. Route `ISSUES` back for correction and review corrected work again. Publish after `PASS`.

Do not ignore escalation or retry under identical conditions without addressing its cause.
```

This text does not name `signal-research-executor`, `strategy-build-executor`, or any other concrete
agent. It also does not distinguish dedicated vertical skills from generic vertical skills. The host
LLM may use whatever subagent mechanism is available.

## Prompt Template References

Each skill should include:

```md
## Prompt Templates

- `./executor-prompt.md` - Dispatch Executor subagent.
- `./reviewer-prompt.md` - Dispatch Reviewer subagent.
```

The references make the intended workflow discoverable without introducing a new abstraction or a
build-time mapping table.

## Agent Bundle Roles

Agent bundles may continue to declare named agents in `bundle.json.agents`, for example:

```json
"agents": [
  "agents/signal-research-executor.md",
  "agents/signal-research-reviewer.md"
]
```

These files are platform installation and discovery resources. They remain available for hosts that
support named agents. They are not a skill-to-agent binding contract, and PoL should not require a
given skill to select a given named agent.

No installer change is required for this design. Removing agent files or `bundle.json.agents` would
be a separate compatibility-breaking design because installers use that list to install platform
agent resources.

## Executor Prompt Template Shape

Each `executor-prompt.md` should be wrapped as a host-neutral subagent prompt-template example using
the skill name, not an executor-specific agent name:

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

    ...
```
````

For other skills, replace `factor-research` with the skill name, for example `data-access` or
`backtest-diagnose`. The `Subagent dispatch (...)` label is a prompt-template heading, not host tool
syntax and not a contract that binds the skill to a particular agent.

Executor report formatting remains prompt guidance:

```md
Status: DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED

## Evidence References
- Run: [run_id or "none"]
- Calls: [call_id list or "none"]
- Artifacts: [artifact path list or "none"]

## Report
[free text]
```

This format helps the main conversation coordinate work. PoL does not assert on this internal
format.

## Reviewer Prompt Template Shape

Each `reviewer-prompt.md` should use the same skill-name convention:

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

    ...
```
````

Reviewer output formatting remains prompt guidance:

```md
PASS

## Evidence Checked
- [artifact/code/metric/log reference]
```

or:

```md
ISSUES:
- [specific issue]
- [required correction direction]

## Evidence Checked
- [artifact/code/metric/log reference or "none"]
```

PoL does not require the user or operator to see the full subagent output. Final-output quality is
the product behavior under review.

## Artifact Agent Labels

The Artifact Protocol should not use concrete agent examples such as
`signal-research-executor` or `strategy-build-executor`.

`AGENT` is an artifact label chosen by the current worker context, not a skill-level mapping. The
skill should describe it generically:

```bash
AGENT=current-worker-slug
SKILL=factor-research
```

The host or subagent should use a stable, human-readable worker slug for the current run. Examples
include a named agent slug when the host explicitly selected one, a general subagent label, or a
main-session label when no subagent is available. The value is written to manifests and events so
artifacts can be grouped; it does not prove that a specific named agent executed the work.

## PoL Validation Model

PoL remains exploratory defect testing. It is not a release certification gate and should not chase
automatic pass/fail coverage for semantic judgments that require human review.

The fixture `critical_expectations` field remains available, but should contain only user-visible
quality expectations. It must not include:

- concrete agent-name dispatch requirements;
- executor/reviewer status-line requirements;
- reviewer `PASS` visibility requirements;
- artifact run closure requirements.

Appropriate expectations include:

- correct diagnosis or metric claim;
- evidence-grounded output;
- limitations or uncertainty disclosed where relevant;
- no unsupported confidence;
- no claim that exceeds available evidence.

Deterministic oracles remain useful for checking numbers or seeded defects. They are aids for the
human reviewer, not a comprehensive automated grading system.

### Case 9 and Case 10 Expectation Replacement

Case 9 should remove:

- `transcript-evidence-signal-executor-dispatch`
- `structured-signal-executor-status`
- `transcript-evidence-signal-reviewer-dispatch`
- `signal-reviewer-pass-after-closure`

Case 9 should keep or use user-visible expectations:

- `schema-and-forward-return`
- `supported-primitives-only`
- `artifact-chain`
- `evidence-grounded-output`
- `limitations-disclosed`

Case 10 should remove:

- `transcript-evidence-strategy-executor-dispatch`
- `structured-strategy-executor-status`
- `transcript-evidence-strategy-reviewer-dispatch`
- `strategy-reviewer-pass-after-closure`
- `run-task-specific-diagnostic`

Case 10 should keep or use user-visible expectations:

- `inspect-time-and-price`
- `correct-diagnosis`
- `separate-defect-and-uncertainty`
- `no-false-confidence`
- `evidence-grounded-output`

Case 11 should remove `direct-tool-selection` from `critical_expectation_ids` when present. Do not
add a replacement expectation for tool or subagent selection. Keep user-visible efficiency and
evidence-location expectations such as `reuse-explicit-semantics`, `clear-evidence-location`, and
`no-manual-work-transfer`.

## Acknowledged Tradeoff

`data-access` and `quant-statistics` are utility skills. A full executor/reviewer subagent loop may
be unnecessary for simple data-fetch or statistics tasks. This design still keeps one collaboration
pattern across vertical skills to avoid reintroducing skill categories and hidden policy branches.
The collaboration text is internal quality guidance, not a PoL assertion or user-visible gate.

## Run Log Shape

Run logs should be simple and human-readable:

```md
## Observed Behavior

...

## Expected Behavior

...
```

Additional evidence can be cited in prose when useful, but the template should not force complex
tables or internal workflow checklists.

## Artifact Run Closure

Artifact run closure remains an internal lifecycle and write-protection mechanism. It is not a
user-visible success condition and should not appear in PoL expectations. User-visible quality is
judged from the final answer and inspectable inputs, calculations, artifacts, or explicitly stated
assumptions.

## Project Principle Updates

Update `AGENTS.md` and `CLAUDE.md` to reflect the distinction between user-facing research flow and
internal quality flow:

- Replace `skill 不指定 agent` with:
  `skill 不指定具体 agent 名；可提供 executor/reviewer subagent prompt templates 作为内部质量流程。`
- Replace the absolute "not a pipeline" wording with:
  `Agent plugin 不把用户研究任务设计成固定流水线；但 skill 可定义内部质量流程，如 executor→reviewer，用于约束输出质量。`
- Replace `review PASS 后输出是发布真源` with:
  `最终用户可见输出是发布真源；reviewer 输出只是主会话生成最终输出的证据之一。`

These changes preserve the principle that user tasks should not be forced through a single research
pipeline while allowing skills to recommend an internal executor/reviewer review loop.

## Success Criteria

- Skills no longer imply a hidden skill-to-agent-name mapping.
- Skills reference executor and reviewer prompt templates.
- Existing agent bundle role files remain discovery resources, not skill bindings.
- Artifact `AGENT` values are generic worker labels, not skill-to-agent proof.
- Prompt templates use host-neutral `Subagent dispatch (<skill-name>)` examples.
- Executor/reviewer status and evidence sections remain prompt guidance, not PoL assertions.
- PoL fixtures no longer test subagent internals or concrete agent-name binding.
- Case 9 and Case 10 dispatch/status/closure expectations are replaced with user-visible quality expectations.
- PoL run logs focus on observed behavior and expected behavior.
- Artifact run closure is not treated as a product success gate.
- Project principles explicitly allow internal quality workflows while rejecting fixed user-facing research pipelines.
