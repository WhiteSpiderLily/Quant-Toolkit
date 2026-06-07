---
name: signal-research
description: Validate a candidate quant signal for leakage, IC evidence, stability, and whether it is ready for Strategy Builder.
---

# Signal Research

Agent protocol: `plugins/agent-plugins/signal-researcher/`

Primitives:

- `ai_quant_toolkit.factors`
- `ai_quant_toolkit.statistics`

For engineered stage outputs, the agent plugin manages the Executor + Reviewer loop. This vertical skill is a capability entry point, not the full stage protocol.
