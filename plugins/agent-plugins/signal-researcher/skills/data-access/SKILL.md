---
name: data-access
description: Access AIQT-supported OHLCV data sources, inspect provider status, and choose transparent fallback options.
---

# Data Access

Use this skill when a Signal Researcher or Strategy Builder task needs market data.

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

When this skill generates evidence, create or reuse an AIQT run before writing files. Set `AGENT`
and `SKILL` to this skill's owning agent and skill slugs:

```bash
AGENT=data-source
SKILL=data-access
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
- `data-access/call_20260608_111500_a1b2c3/artifacts/metrics.csv` - IC metric table
```

Do not edit files under `plugins/agent-plugins/` directly. They are generated from `plugins/vertical-plugins/`.
