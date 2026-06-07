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

## Runtime

Resolve AIQT Python with:

`python -m ai_quant_toolkit env python`

Use that interpreter to import modules listed above. For available functions, run:

`python -m ai_quant_toolkit primitives list --json`

If runtime fails, run:

`python -m ai_quant_toolkit doctor`
