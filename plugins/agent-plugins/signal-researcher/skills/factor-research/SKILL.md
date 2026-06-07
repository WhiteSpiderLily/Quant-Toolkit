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
