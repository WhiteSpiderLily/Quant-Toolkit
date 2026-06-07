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
