---
name: portfolio-check
description: Check portfolio concentration, exposure, correlation, and atomic constraint conflicts using explicit inputs and AIQT portfolio primitives.
---

# Portfolio Check

Use this skill to check portfolio concentration, exposure, correlation, and atomic constraint
conflicts from explicit user-provided inputs.

Failed, partial, or insufficient portfolio checks are valid stopped outputs.

## Boundaries

Use only explicit portfolio inputs from the user request, provided artifacts, or context package.
Do not silently fetch, infer, or substitute universe, holdings, prices, returns, group
classifications, constraints, dates, adjusted price semantics, or provider choices.

Do not infer holdings from strategy or backtest code. Ask for extracted holdings when holdings are
not explicit.

Do not produce target weights, optimized allocations, trade lists, buy/sell recommendations, live
order instructions, performance analysis, drawdown analysis, or severity decisions.

Directional language must be numberless and instrument-agnostic. "Reduce single-name concentration"
is allowed. "Reduce A to 5%" is not allowed.

Avoid risk wording except to route severity assessment to a separate review. Prefer concentration,
exposure, correlation, constraint, conflict, concern, and issue.

## Inputs

Accepted inputs:

- normalized weights, or raw market values explicitly provided by the user
- flat asset-to-group maps for exposure checks
- returns for correlation checks
- atomic constraint rows containing `metric`, `current`, `limit`, and `higher_is_worse`

If raw market values are normalized into weights, save the raw values, normalized weights, formula,
and total value as evidence. Do not perform price lookup.

If prices are converted to returns for correlation checks, save the conversion script and disclose
frequency, missing-data handling, and return formula. Do not convert prices to returns silently.

## Partial Scope

The requested scope controls required inputs.

If only part of the requested scope can be checked, the output must include:

- `Scope covered`
- `Scope not covered`
- `Missing inputs`

Do not present a partial check as complete.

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

## Prompt Templates

- `./executor-prompt.md` - Dispatch Executor subagent.
- `./reviewer-prompt.md` - Dispatch Reviewer subagent.

## Review Requirement

This skill produces evidence used in publishable research claims.
Before publication, an independent reviewer should verify the draft and referenced artifacts.
If independent review is unavailable, disclose "not independently reviewed"; never fabricate `PASS`.

## Runtime

Resolve AIQT Python with:

`python -m ai_quant_toolkit env python`

Before calling AIQT primitives, read `assets/primitives.json` for exact modules, parameters,
defaults, input shapes, and output contracts. Use keyword arguments in generated Python code.

If runtime fails, run:

`python -m ai_quant_toolkit doctor`

## Artifact Protocol

When this skill generates evidence, write it into the current worker's AIQT run. Set `AGENT` to a
stable, human-readable worker slug for the current run. Set `SKILL` to this skill slug.

```bash
AGENT=current-worker-slug
SKILL=portfolio-check
```

For each skill invocation, first try to create a call directory in the current session run:

```bash
python -m ai_quant_toolkit artifact call create --agent "$AGENT" --skill "$SKILL" --json
```

If that fails with `No session cursor` or `No project-local .aiqt`, create a run and retry `call create`:

```bash
python -m ai_quant_toolkit artifact run create --title "$AGENT $SKILL work" --json
python -m ai_quant_toolkit artifact call create --agent "$AGENT" --skill "$SKILL" --json
```

Write normalized inputs, primitive outputs, scripts, and logs into that call:

```bash
CALL_ID=call_20260608_111500_a1b2c3
python -m ai_quant_toolkit artifact call write-artifact --agent "$AGENT" --skill "$SKILL" --call-id "$CALL_ID" --name normalized_weights.csv --content "asset,weight\nA,0.6\nB,0.4\n" --json
python -m ai_quant_toolkit artifact call write-artifact --agent "$AGENT" --skill "$SKILL" --call-id "$CALL_ID" --name concentration.json --content "{\"hhi\":0.52}\n" --json
python -m ai_quant_toolkit artifact call write-code --agent "$AGENT" --skill "$SKILL" --call-id "$CALL_ID" --name portfolio_check.py --content "print('portfolio check')\n" --json
python -m ai_quant_toolkit artifact call append-log --agent "$AGENT" --skill "$SKILL" --call-id "$CALL_ID" --stream stdout --content "portfolio check completed\n" --json
```

On success, finalize the call:

```bash
python -m ai_quant_toolkit artifact call complete --agent "$AGENT" --skill "$SKILL" --call-id "$CALL_ID" --json
```

On failure, mark the call failed:

```bash
python -m ai_quant_toolkit artifact call fail --agent "$AGENT" --skill "$SKILL" --call-id "$CALL_ID" --json
```

Write the agent summary after completing or stopping:

```bash
python -m ai_quant_toolkit artifact agent write-summary --agent "$AGENT" --status completed --content "$SUMMARY_MD" --json
```

After writing the summary, perform a main-conversation summary self-check before publishing. Verify
that every material claim is traceable to completed artifacts, code, logs, metrics, provider output,
or explicit assumptions; numeric values match raw evidence; attachment paths are locatable; and
review status wording is accurate. If the self-check fails, revise the summary or stop. This
self-check does not replace independent review.

`--content` is passed through the host shell. Keep inline content short and shell-safe. Do not put
multiline Markdown, backticks, or generated source code in a quoted shell argument.

Default write behavior rejects artifact and code overwrites. Use `--overwrite` only when the user explicitly asks to replace a file.

Agent summaries overwrite `<agent>/<agent>-summary.md`. Each write should synthesize the current
run's completed evidence for that agent. Per-call details remain in manifests, artifacts, code, logs,
and events.

Reference generated files from the agent summary using agent-relative attachment paths:

```markdown
## Attachments
- `portfolio-check/call_20260608_111500_a1b2c3/artifacts/normalized_weights.csv` - normalized weights used by primitives
- `portfolio-check/call_20260608_111500_a1b2c3/artifacts/concentration.json` - concentration primitive output
```

Do not edit files under `plugins/agent-plugins/` directly. They are generated from `plugins/vertical-plugins/`.

## Primitive modules

`ai_quant_toolkit.portfolio.composition` · `ai_quant_toolkit.portfolio.correlation` · `ai_quant_toolkit.portfolio.constraints`
