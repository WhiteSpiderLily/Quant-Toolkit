---
name: factor-research
description: Compute or review factor evidence including IC, Rank IC, quantile returns, turnover, and leakage checks.
---

# Factor Research

Agent protocol: `plugins/agent-plugins/signal-researcher/`

Primitives:

- `ai_quant_toolkit.factors.ic`
- `ai_quant_toolkit.factors.quantiles`
- `ai_quant_toolkit.factors.leakage`

For engineered stage outputs, the agent plugin manages review. This vertical skill references reusable factor primitives only.

## Runtime

Resolve AIQT Python with:

`python -m ai_quant_toolkit env python`

Use that interpreter to import modules listed above. For available functions, run:

`python -m ai_quant_toolkit primitives list --json`

If runtime fails, run:

`python -m ai_quant_toolkit doctor`
