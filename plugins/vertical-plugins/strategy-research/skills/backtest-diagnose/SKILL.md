---
name: backtest-diagnose
description: Diagnose backtest fragility from turnover, costs, drawdown, benchmark comparison, trade count, and missing assumptions.
---

# Backtest Diagnose

Agent protocol: `plugins/agent-plugins/strategy-builder/`

Primitives:

- `ai_quant_toolkit.backtest.costs`
- `ai_quant_toolkit.backtest.diagnostics`
- `ai_quant_toolkit.statistics.metrics`

Failed or fragile backtests are valid stopped outputs.

## Runtime

Resolve AIQT Python with:

`python -m ai_quant_toolkit env python`

Use that interpreter to import modules listed above. For available functions, run:

`python -m ai_quant_toolkit primitives list --json`

If runtime fails, run:

`python -m ai_quant_toolkit doctor`
