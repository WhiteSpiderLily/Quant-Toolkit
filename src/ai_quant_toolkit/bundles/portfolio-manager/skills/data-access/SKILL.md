---
name: data-access
description: Access AIQT-supported OHLCV data sources, inspect provider status, and choose transparent fallback options.
---

# Data Access

Use this skill when a research task needs market data.

Rules:

1. Prefer user-provided local files for reproducible research.
2. Run `python -m ai_quant_toolkit data doctor --json` before relying on live providers.
3. Run `python -m ai_quant_toolkit data doctor --json --probe` only when live provider status matters.
4. Use `python -m ai_quant_toolkit data fetch ohlcv ...` for daily OHLCV.
5. Prefer AIQT helpers over direct provider SDK imports.
6. If a fetch fails, inspect stdout JSON and `fallback_options`.
7. Try at most three providers total for each data request.
8. Do not use synthetic data as research evidence.
9. Record provider attempts, provider errors, and data limitations in the stage output.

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

## Runtime

Check provider status:

`python -m ai_quant_toolkit data doctor --json`

Probe live providers:

`python -m ai_quant_toolkit data doctor --json --probe`

Fetch daily OHLCV:

`python -m ai_quant_toolkit data fetch ohlcv --provider local-file --input data/prices.csv --symbol 510300.SH --start 2025-01-01 --end 2025-12-31`

## Provider References

- `assets/provider-selection.md`
- `assets/fallback-policy.md`
- `assets/local-file.md`
- `assets/akshare.md`
- `assets/tushare.md`
- `assets/mootdx.md`
## Artifact Protocol

When this skill generates evidence, write it into the current worker's AIQT run. Set `AGENT` to a
stable, human-readable worker slug for the current run. Set `SKILL` to this skill slug.

```bash
AGENT=current-worker-slug
SKILL=data-access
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

Write generated data, scripts, and logs into that call:

```bash
CALL_ID=call_20260608_111500_a1b2c3
python -m ai_quant_toolkit artifact call write-artifact --agent "$AGENT" --skill "$SKILL" --call-id "$CALL_ID" --name metrics.csv --content "metric,value\nic,0.04\n" --json
python -m ai_quant_toolkit artifact call write-code --agent "$AGENT" --skill "$SKILL" --call-id "$CALL_ID" --name factor_probe.py --content "print('factor probe')\n" --json
python -m ai_quant_toolkit artifact call append-log --agent "$AGENT" --skill "$SKILL" --call-id "$CALL_ID" --stream stdout --content "factor probe completed\n" --json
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
- `data-access/call_20260608_111500_a1b2c3/artifacts/metrics.csv` - IC metric table
```

Do not edit files under `plugins/agent-plugins/` directly. They are generated from `plugins/vertical-plugins/`.
