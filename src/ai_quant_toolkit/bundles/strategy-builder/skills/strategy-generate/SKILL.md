---
name: strategy-generate
description: Generate or review task-specific strategy and backtest artifacts, then diagnose whether the strategy output is publishable.
---

# Strategy Generate

Agent protocol: `plugins/agent-plugins/strategy-builder/`

Primitives:

- `ai_quant_toolkit.backtest`
- `ai_quant_toolkit.statistics`

For engineered stage outputs, the agent plugin manages the Executor + Reviewer loop.

## Runtime

Resolve AIQT Python with:

`python -m ai_quant_toolkit env python`

Use that interpreter to import modules listed above. For available functions, run:

`python -m ai_quant_toolkit primitives list --json`

If runtime fails, run:

`python -m ai_quant_toolkit doctor`
