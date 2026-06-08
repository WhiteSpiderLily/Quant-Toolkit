# AI Quant Toolkit MVP Roadmap v0.1

Source:

- `docs/product-management/ai-quant-toolkit-prd-v0.3.md`
- `docs/product-management/ai-quant-toolkit-user-stories-v0.1.md`

This roadmap uses Now / Next / Later planning. It is a strategic sequence, not a date commitment.

## 1. Strategy Context

### Product Bet

AIQT should first prove that a plugin + computation-library product can make AI-assisted quant research more disciplined than standalone trading-agent workflows, especially in high-risk cases where a tool should stop, explain limits, or reject invalid research instead of producing confident but unsafe outputs.

### Target Outcomes

- A quant developer can complete a first single-stage output in an existing repo within 30 minutes.
- Failed or insufficient research produces a useful stopped result instead of a fabricated strategy.
- Core quant checks are repeatable through tested computation capabilities.
- Agent boundary violations are rare and measurable during development.
- Competitive PoL shows AIQT has a real wedge before scope expands.

### Customer Problems

- AI coding assistants can generate fast but untrustworthy quant analysis.
- Users need help separating hypothesis, signal validation, strategy diagnosis, portfolio checks, and risk decisions.
- Users want research artifacts inside their existing repo without moving their code, data, notebooks, or external tool outputs.
- Users need explicit stop reasons when evidence is insufficient, signals leak future data, or backtests fail realistic constraints.

### Constraints

- MVP is China A-share / ETF only.
- MVP is not a standalone trading workstation, full quant platform, autonomous agent runtime, broker connector, or investment adviser.
- Product shape must stay viable for individual or very small-team maintenance.
- Computation quality and research discipline matter more than broad feature coverage.

## 2. Roadmap

| Stage | Initiative | Outcome | Metric | Notes |
|---|---|---|---|---|
| Now | Product Contract Baseline | PRD, user stories, and roadmap describe the same product shape without implementation leakage | PRD stories map cleanly to roadmap initiatives | Keep product language separate from technical spec |
| Now | Competitive PoL Probe Pack | Validate whether AIQT has a discipline wedge against Vibe-Trading, TradingAgents, and generic AI assistant baseline | 3-5 fixed high-risk case packs, scoring rubric, recorded outputs | Required before expanding platform scope |
| Now | Boundary And Stop-Reason Evaluation Set | Make unsafe or invalid progression measurable | At least 20 scenarios covering forbidden outputs and failure paths | Covers advice request, leakage, high-turnover backtest, concentration risk |
| Now | Stage Output Behavior MVP | Users can tell what happened, why, what evidence exists, and what next step is available | 5 stage examples reviewed against PRD output requirements | Product behavior only; field names remain implementation detail |
| Next | Independent Single-Stage Workflow | Quinn can run Analyst, Signal Researcher, Strategy Builder, Portfolio Manager, or Risk Manager independently | First usable single-stage output within 30 minutes | Direct stage invocation is as important as full path |
| Next | Core Computation Primitives v0 | Quant checks become testable and reusable rather than prompt-only reasoning | At least 5 tested fixtures across signal, backtest, portfolio, and risk checks | Prioritize leakage, IC/IR, turnover/cost, concentration/correlation |
| Next | Repo-Local Research Artifact Handling | AIQT outputs are auditable without disrupting existing user assets | Generated outputs and existing asset references are clearly distinguishable | No workspace migration or asset reorganization |
| Next | Recommended Path MVP | A user can move from idea to risk review when each stage has enough evidence | One end-to-end A-share/ETF case completes or stops with clear reasons | Path: Analyst -> Signal -> Strategy -> Portfolio -> Risk |
| Later | Expanded Market And Data Coverage | Broaden use cases after MVP discipline is proven | Repeatable demand from MVP users | Overseas markets remain out of MVP |
| Later | Advanced Research Capabilities | Add depth where users repeatedly hit limits | Validated backlog demand | Financial statements, valuation, options, capacity, attribution |
| Later | External Tool Integration Surface | Treat other quant tools as references without becoming a platform | Users can cite external outputs in AIQT review flow | Qlib, gs-quant, Vibe-Trading, TradingAgents, notebooks |
| Later | Standalone Or MCP Surface Evaluation | Revisit distribution only after plugin + computation-library value is proven | Explicit product decision after MVP validation | Not part of MVP commitment |

## 3. Sequencing

### Now: Prove The Wedge

- Finalize product-level contracts across PRD, user stories, and roadmap.
- Create the Competitive PoL case pack and scoring rubric.
- Build the boundary and stop-reason evaluation set.
- Define stage output examples for completed, stopped, and in-progress work using product language.

Exit criteria:

- The team can run the same high-risk cases across AIQT, Vibe-Trading, TradingAgents, and a generic AI assistant baseline.
- AIQT's expected behavior is clear when it should stop, reject, hold, or recommend upstream work.
- Product docs do not force implementation paths, field names, directory layouts, or runtime architecture.

### Next: Build The Usable MVP

- Implement independent stage workflows before optimizing the full recommended path.
- Add core computation primitives with repeatable fixtures.
- Preserve existing repo assets while making generated research outputs auditable.
- Run one full A-share/ETF case through the recommended path.

Exit criteria:

- New user can generate a first useful single-stage output in an existing repo within 30 minutes.
- At least 5 core computation or checking capabilities have repeatable tests.
- Failed strategies, invalid signals, and insufficient inputs produce useful stopped outputs.

### Later: Expand Only After Evidence

- Expand market/data coverage only after MVP users show repeat use.
- Add deeper quant capabilities where stopped outputs reveal real demand.
- Evaluate external integration and standalone surfaces only if plugin distribution becomes the bottleneck.

Exit criteria:

- Scope expansion is backed by observed user behavior or repeated PoL findings.
- New capabilities do not weaken the core plugin + computation-library positioning.

## 4. Dependency Map

| Dependency | Blocks | Reason |
|---|---|---|
| Product contract baseline | Stage output behavior, user stories, technical specs | Prevents product and implementation language from diverging |
| Competitive PoL probe | Platform-scope expansion | Avoids building a full trading-agent workstation without proof |
| Boundary evaluation set | Agent/stage implementation quality | Makes forbidden outputs and bad progression measurable |
| Computation primitives | Trustworthy signal, backtest, portfolio, and risk outputs | Reduces prompt-only reasoning |
| Repo-local artifact behavior | User trust and repeat use | Users must keep ownership of existing code, data, and notebooks |

## 5. Open Risks

- Competitive products may handle stopping and boundary discipline well enough that AIQT's wedge is narrower than expected.
- Single-maintainer capacity may force sharper cuts than the current MVP capability list suggests.
- Users may value standalone execution more than embedded AI coding workflow.
- Data availability and quality for China A-share / ETF workflows may dominate perceived product quality.
- Stage outputs can still become verbose reports unless the product keeps summaries and next steps easy to scan.

## 6. Not On This Roadmap For MVP

- Standalone Web UI or financial terminal
- Autonomous agent runtime or self-managed agent loop
- Broker connector, live trading, or order execution
- Investment advice, buy/sell recommendations, target prices, or live trading instructions
- Full quant investment platform with data, ML, backtest, risk, portfolio optimization, and execution chain
- Institutional API ecosystem, derivatives structuring, or advanced capacity modeling
