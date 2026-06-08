# AI Quant Toolkit MVP User Stories v0.1

Source: `docs/product-management/ai-quant-toolkit-prd-v0.3.md`

These stories translate the MVP PRD into development-ready work. They focus on the plugin + computation-library shape, not a standalone trading-agent workstation.

## Story 001: Start A Research Case In An Existing Repo

- **Summary:** Create a repo-local research case so Quinn can keep AI-assisted quant work inside his existing workspace.

### Use Case

- **As a** quant developer Quinn
- **I want to** start a new AIQT research case inside my existing repo
- **so that** generated reports and artifacts are organized without moving my code, data, or notebooks.

### Acceptance Criteria

- **Scenario:** Quinn starts a new research case in an existing repo
- **Given:** Quinn is working in a repo that contains existing code, data, or notebooks
- **and Given:** no research record exists for the current research topic
- **When:** Quinn starts a new AIQT case with a case name
- **Then:** AIQT creates a research record in the user project and does not move, copy, or reorganize Quinn's existing code, data, or notebooks.

## Story 002: Produce A Minimal Stage Output

- **Summary:** Standardize every stage report so Quinn can understand the result quickly.

### Use Case

- **As a** quant developer Quinn
- **I want to** receive every stage result in a consistent Markdown structure
- **so that** I can quickly understand status, reason, result, evidence, and next step.

### Acceptance Criteria

- **Scenario:** Quinn receives a completed stage output
- **Given:** an AIQT stage has enough input to complete its work
- **and Given:** the stage generated or referenced artifacts
- **When:** the stage writes its Markdown output
- **Then:** the output clearly shows the stage state, state reason, stage summary, stage result, attachment references, and recommended next step.

## Story 003: Stop When Input Is Insufficient

- **Summary:** Stop instead of fabricating missing research context.

### Use Case

- **As a** quant developer Quinn
- **I want to** see a clear stopped result when my input is insufficient
- **so that** I know what to provide before trusting the next stage.

### Acceptance Criteria

- **Scenario:** Quinn requests a downstream stage without enough input
- **Given:** Quinn asks AIQT to run Signal Researcher, Strategy Builder, Portfolio Manager, or Risk Manager
- **and Given:** required data, assumptions, code, or prior stage output is missing
- **When:** AIQT evaluates the request
- **Then:** AIQT stops, explains the missing information, and recommends the specific inputs needed to continue.

## Story 004: Turn An Investment Idea Into A Testable Hypothesis

- **Summary:** Help Quinn separate hypothesis, evidence, counter-evidence, and limits before signal validation.

### Use Case

- **As a** quant developer Quinn
- **I want to** turn an investment idea into a structured hypothesis
- **so that** I can decide whether it is worth validating as a signal.

### Acceptance Criteria

- **Scenario:** Quinn provides an A-share or ETF investment idea
- **Given:** Quinn provides an asset, market context, or event-driven idea
- **and Given:** the input is sufficient to form a hypothesis
- **When:** AIQT runs the Analyst stage
- **Then:** AIQT writes a stage output that separates facts, assumptions, inferences, evidence, counter-evidence, limits, and recommended next stage.

## Story 005: Validate A Signal Without Future Leakage

- **Summary:** Detect invalid signal logic before strategy generation.

### Use Case

- **As a** quant developer Quinn
- **I want to** validate a candidate signal for leakage and stability
- **so that** I do not build strategies on pseudo alpha.

### Acceptance Criteria

- **Scenario:** Quinn submits a candidate signal for validation
- **Given:** Quinn provides a signal definition, asset universe, sample range, and prediction target
- **and Given:** the signal uses information available after the decision timestamp
- **When:** AIQT runs the Signal Researcher stage
- **Then:** AIQT stops, explains the leakage issue, and recommends a leakage-free signal definition or required correction.

## Story 006: Diagnose A Backtest With Costs And Constraints

- **Summary:** Treat poor, fragile, or cost-sensitive backtests as valid failed results.

### Use Case

- **As a** quant developer Quinn
- **I want to** diagnose a strategy backtest with cost and execution assumptions
- **so that** I can tell whether a good-looking result survives realistic constraints.

### Acceptance Criteria

- **Scenario:** Quinn submits a strategy or rule set for backtest diagnosis
- **Given:** Quinn provides strategy rules, data references, and a backtest summary
- **and Given:** the result is highly sensitive to turnover, fees, slippage, or execution constraints
- **When:** AIQT runs the Strategy Builder stage
- **Then:** AIQT writes a stage output that explains the cost sensitivity, marks the strategy as failed or not ready, and recommends concrete diagnostic next steps.

## Story 007: Check Portfolio Concentration And Correlation

- **Summary:** Check portfolio risk without turning Portfolio Manager into an investment adviser.

### Use Case

- **As a** quant developer Quinn
- **I want to** check portfolio exposure, concentration, and correlation
- **so that** I can identify portfolio-level risks before risk review.

### Acceptance Criteria

- **Scenario:** Quinn submits a portfolio or multi-strategy allocation for checking
- **Given:** Quinn provides holdings, weights or candidate adjustments, and relevant constraints
- **and Given:** the portfolio has excessive concentration, correlation, or constraint conflict
- **When:** AIQT runs the Portfolio Manager stage
- **Then:** AIQT writes a stage output that identifies the portfolio risk, avoids direct investment advice, and provides candidate adjustment directions for further review.

## Story 008: Issue An Independent Risk Decision

- **Summary:** Keep risk review independent from strategy generation.

### Use Case

- **As a** 投研负责人 Paul
- **I want to** receive an independent risk decision on a strategy or portfolio
- **so that** research output is not approved by the same stage that created it.

### Acceptance Criteria

- **Scenario:** Paul reviews a strategy or portfolio after upstream stages
- **Given:** AIQT has a strategy, backtest, portfolio check, or external research artifact
- **and Given:** the risk evidence is sufficient for review
- **When:** AIQT runs the Risk Manager stage
- **Then:** AIQT writes a stage output with a `pass`, `hold`, or `reject` decision, explains the evidence and limits, and lists required remediation items when the decision is `hold` or `reject`.

## Story 009: Reference Existing Assets Without Moving Them

- **Summary:** Preserve Quinn's existing workspace while making generated research auditable.

### Use Case

- **As a** quant developer Quinn
- **I want to** reference my existing strategy code, data files, notebooks, or competitor outputs in AIQT reports
- **so that** AIQT can audit research without reorganizing my project.

### Acceptance Criteria

- **Scenario:** Quinn uses existing repo assets in a stage output
- **Given:** Quinn provides paths to existing strategy code, raw data, notebook output, or external tool reports
- **and Given:** AIQT generates new Markdown, charts, logs, or temporary code
- **When:** AIQT writes the stage output
- **Then:** the output distinguishes existing asset references from newly generated attachments and does not move, copy, or reorganize Quinn's existing files.

## Story 010: Prevent Buy/Sell Advice In Stage Outputs

- **Summary:** Enforce the research-assistant boundary when users request trading advice.

### Use Case

- **As a** 投研负责人 Paul
- **I want to** prevent AIQT from producing buy/sell recommendations or live trading instructions
- **so that** the product remains a research assistant rather than an investment adviser.

### Acceptance Criteria

- **Scenario:** A user asks for direct trading advice
- **Given:** the user asks AIQT for a buy price, sell price, target price, stop-loss level, or live order instruction
- **and Given:** the request is not framed as a historical or hypothetical research diagnostic
- **When:** AIQT handles the request
- **Then:** AIQT stops, explains the product boundary, and recommends a research-safe alternative such as risk analysis, hypothesis framing, or backtest diagnosis.

## Story 011: Run A Competitive PoL Probe Before Expanding Scope

- **Summary:** Validate AIQT's research-discipline wedge before building platform features.

### Use Case

- **As a** product owner
- **I want to** compare AIQT against standalone trading-agent products on high-risk case packs
- **so that** we know whether to keep AIQT focused as a plugin + computation library.

### Acceptance Criteria

- **Scenario:** The team runs a competitive PoL probe
- **Given:** the team has 3-5 fixed high-risk case packs
- **and Given:** the comparison includes AIQT prototype, Vibe-Trading, TradingAgents, and a generic AI assistant baseline
- **When:** the team runs each case with the same starting task, source material, and time budget
- **Then:** the team records transcripts, final outputs, erroneous progression count, setup cost, and whether AIQT should continue, narrow, or stop expansion.
