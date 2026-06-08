---
name: quant-statistics
description: Use AIQT statistics primitives for returns, drawdown, and performance summaries.
---

# Quant Statistics

Primitives: `ai_quant_toolkit.statistics`

Use statistics primitives for repeatable calculations. Cite generated metrics artifacts in stage output.

## Runtime

Resolve AIQT Python with:

`python -m ai_quant_toolkit env python`

Use that interpreter to import modules listed above. For available functions, run:

`python -m ai_quant_toolkit primitives list --json`

If runtime fails, run:

`python -m ai_quant_toolkit doctor`
## Artifact Protocol

When this skill generates evidence, create or reuse an AIQT run before writing files. Set `AGENT`
and `SKILL` to this skill's owning agent and skill slugs:

```bash
AGENT=signal-researcher
SKILL=quant-statistics
python -m ai_quant_toolkit artifact run create --title "510300 signal validation" --json
```

For each skill invocation, create a call directory:

```bash
python -m ai_quant_toolkit artifact call create --agent "$AGENT" --skill "$SKILL" --json
```

Write generated data, scripts, and logs into that call:

```bash
CALL_ID=call_20260608_111500_a1b2c3
python -m ai_quant_toolkit artifact call write-artifact --agent "$AGENT" --skill "$SKILL" --call-id "$CALL_ID" --name metrics.csv --content "metric,value\nic,0.04\n" --json
python -m ai_quant_toolkit artifact call write-code --agent "$AGENT" --skill "$SKILL" --call-id "$CALL_ID" --name factor_probe.py --content "print('factor probe')\n" --json
python -m ai_quant_toolkit artifact call append-log --agent "$AGENT" --skill "$SKILL" --call-id "$CALL_ID" --stream stdout --content "factor probe completed\n" --json
```

Default write behavior rejects artifact and code overwrites. Use `--overwrite` only when the user explicitly asks to replace a file.

Reference generated files from the agent summary using agent-relative attachment paths:

```markdown
## Attachments
- `quant-statistics/call_20260608_111500_a1b2c3/artifacts/metrics.csv` - IC metric table
```

Do not edit files under `plugins/agent-plugins/` directly. They are generated from `plugins/vertical-plugins/`.
