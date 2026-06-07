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
