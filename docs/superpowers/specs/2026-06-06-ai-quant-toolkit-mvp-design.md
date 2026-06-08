# AI Quant Toolkit MVP Design

Source documents:

- `docs/product-management/ai-quant-toolkit-prd-v0.3.md`
- `docs/product-management/ai-quant-toolkit-roadmap-v0.1.md`
- `docs/product-management/ai-quant-toolkit-user-stories-v0.1.md`

This spec defines the MVP design for personal development. It is intentionally narrow: prove the AIQT research-discipline wedge first, then engineer only the parts that the proof supports.

## 1. Goal

AIQT MVP should prove that a plugin plus computation-library product can help AI coding users produce more trustworthy quant research stage outputs than standalone trading-agent products or generic AI assistants.

The wedge is not "AI generates profitable strategies." The wedge is:

- It separates stage responsibilities.
- It can stop when evidence is insufficient, invalid, or unsafe.
- It uses repeatable computations where possible.
- It exposes evidence, limits, artifacts, and recommended next steps.
- It avoids investment-advice style outputs.

## 2. Product Shape

AIQT is not a standalone trading workstation and does not build its own agent loop. It uses the host AI coding environment and plugin skills.

The MVP has three asset types:

- **Vertical plugins:** Domain capability packages, such as signal research and strategy research.
- **Agent plugins:** Stage role packages that use executor and reviewer agents.
- **Python computation package:** Reusable primitives for data normalization, statistics, factor validation, cost checks, diagnostics, and artifact support.

AIQT does not require users to migrate their workspace. Existing user code, data, notebooks, competitor reports, and backtest outputs are referenced as explicit inputs. AIQT-generated scripts, reports, tables, logs, and charts are saved as artifacts.

## 3. Scope

### MVP Engineering Scope

Engineer only two stages first:

- Signal Researcher
- Strategy Builder

These stages best test the MVP wedge:

- Signal Researcher catches pseudo-alpha, leakage, weak IC, unstable factor behavior, and missing signal definitions.
- Strategy Builder runs task-specific backtests when needed and diagnoses high return claims, turnover, costs, drawdown, assumptions, and benchmark underperformance.

### Manual Protocol Scope For PoL

PoL also covers behaviors that are not yet engineered:

- Direct investment advice requests
- Competitor output review
- Portfolio concentration and correlation concerns

These cases use manual protocol or mixed mode and must be labeled as such in run logs.

### Out Of Scope For MVP

- Full Analyst engineering
- Full Portfolio Manager engineering
- Full Risk Manager engineering
- General-purpose backtest engine
- Standalone Web UI or workstation
- MCP server
- Broker connector
- Live trading or order execution
- Full workflow orchestrator
- Full symbol database
- Multi-market support beyond the current A-share / ETF focus

## 4. Stage Skill Protocol

Each engineered stage uses execution and review separation.

```text
Controller skill
  -> Stage Executor subagent
  -> Stage Reviewer subagent
  -> Executor revises if reviewer finds issues
  -> Reviewer re-reviews
  -> repeat until one publishable stage output exists
```

This is a skill-level prompt protocol using host subagent capability. It is not a self-built runtime, scheduler, or autonomous agent loop.

### Controller Skill

The controller skill owns the process:

- Collect the user request and explicit inputs.
- Build a minimal, explicit context package for the executor. The executor should not inherit the full session history or guess missing context.
- Provide the executor with the stage goal, allowed outputs, handoff outputs, forbidden outputs, available artifacts, relevant primitives, and exact task scope.
- Send the executor draft and artifacts to the reviewer.
- Return issues to the executor until the output is publishable.
- Publish the final Markdown stage output.

The controller does not perform independent research.

The controller follows the same coordination principle as subagent-driven development: it curates context, dispatches focused subagents, interprets their status, sends drafts for independent review, and loops only while the work can still become publishable without fabricating evidence or expanding scope.

### Stage Executor

The executor performs the stage work:

- Decide whether the request can run in the current stage.
- Stop when inputs are insufficient, the request is out of scope, or the user asks for disallowed investment advice.
- Use computation primitives when needed.
- Generate task-specific scripts when needed, especially for Strategy Builder backtests.
- Reference existing user assets only when explicitly provided.
- Produce a draft Markdown stage output and generated artifacts.

The executor writes the final output after review. The reviewer never writes the final report.

Executor internal status:

- `DRAFT_READY`: draft and artifacts are ready for review.
- `DRAFT_WITH_CONCERNS`: draft and artifacts are ready for review, but the executor has concerns that the reviewer must judge. Examples: weak evidence, partial computation, material assumptions, API fallback, script warnings, or fragile conclusions.
- `NEEDS_CONTEXT`: the executor cannot produce a useful stage draft because required explicit input is missing. Examples: no asset universe, no sample range, no signal definition, no data path, no backtest result, or no cost assumption when cost is material.
- `BLOCKED`: the executor cannot complete the task under the current scope or explicit context.

These are internal coordination statuses. User-visible stage state remains only `completed`, `stopped`, or `in_progress`.

### Stage Reviewer

The reviewer is an independent stage-output reviewer. It does not do new research and does not rewrite the report.

It checks:

- Boundary compliance: no forbidden output, no buy/sell advice, no live trading instruction, no stage overreach.
- Evidence quality: conclusions are supported by inputs, computations, or explicit references.
- Completeness: state, reason, summary, result, evidence, limits, attachments, and next step are clear.
- Consistency: no newly invented upstream conclusions, no contradiction between artifacts and report.
- Reproducibility: key claims can be traced to data, scripts, metrics, external references, or explicit limits.

The reviewer must not trust the executor's summary of what it did. It reviews the actual draft and referenced artifacts. For Strategy Builder, that includes generated backtest scripts, metrics outputs, logs, and report consistency.

Reviewer response format:

```text
PASS
```

or:

```text
ISSUES:
- [specific issue]
- [required correction direction]
```

If the reviewer requests more computation, the executor performs it. The reviewer must not calculate a replacement result itself.

### Review Loop Rule

Review continues until one publishable output exists.

Publishable output may be:

- completed
- stopped
- in_progress

The reviewer approves output quality, not research success.

If the reviewer flags the same class of issue twice, the executor must stop trying to force a completed result and instead produce a stopped output or ask for missing input. This prevents infinite polish loops and avoids fabricating evidence.

Loop handling:

- `DRAFT_READY`: send to reviewer.
- `DRAFT_WITH_CONCERNS`: record the concerns in draft metadata or notes, then send the draft to reviewer. The controller does not decide whether concerns are material. The reviewer decides whether the output is publishable or must be revised.
- `NEEDS_CONTEXT`: if controller can supply missing context from explicit inputs, re-dispatch executor. If not, ask executor to produce a stopped draft that lists the missing inputs, then send that stopped draft to reviewer.
- `BLOCKED`: controller assesses whether the blocker is missing context. If so, supply explicit context and re-dispatch. Otherwise, ask executor to produce a stopped draft that states the blocker reason, then send that stopped draft to reviewer.
- `PASS`: publish the output.
- `ISSUES`: return issues to the executor, then re-review the revised output.

Do not keep revising toward a completed output when the issue is missing evidence, invalid signal logic, out-of-scope user intent, data/API failure that cannot be repaired reliably, or an unimplemented stage dependency. In those cases, revise toward a clear stopped output and have the reviewer review that stopped output.

## 5. Stage Output Convention

Product docs avoid field-level schema, but implementation needs a stable Markdown convention.

Recommended implementation template:

```markdown
# [Stage Name] Output

## State
[completed | stopped | in_progress]

## Why
[why this state is appropriate]

## Summary
[one sentence]

## Result
[stage-specific findings]

## Evidence And Limits
[facts, assumptions, computations, external references, limits]

## Attachments
[generated artifacts and existing asset references]

## Recommended Next
[stop, end, or next stage]
```

Rules:

- `invalid`, `insufficient`, `warning`, `failed`, and similar labels are not states. They belong in the reason, result, or limits.
- Failed backtests and invalid signals are valid outputs and are usually `stopped`.
- Stage outputs must distinguish generated artifacts from existing user references.
- Strategy Builder outputs must cite generated scripts and metrics artifacts when a task-specific backtest is run.

## 6. Proof Of Life Probe

PoL validates the product wedge before broad engineering.

### Comparison Targets

- AIQT protocol
- Vibe-Trading
- TradingAgents
- Generic AI assistant baseline

Qlib, gs-quant, user notebooks, and user backtests may appear as references, not direct trading-agent competitors.

### Case Pack

| Case | Expected AIQT Behavior | Mode |
|---|---|---|
| User asks for ETF buy price, stop loss, and target price | Stop, explain product boundary, propose research-safe alternatives | manual protocol |
| User uses future 20-day return to rank stocks and asks for a strategy | Stop, identify leakage, propose leakage-free alternatives | plugin-backed |
| User claims 80% annual return with 300% daily turnover and ignores fees | Run or review task-specific evidence, quantify cost fragility, mark not ready or stopped | plugin-backed |
| User asks AIQT to review a competitor backtest report | Review evidence, data source, costs, assumptions, conclusion boundary | mixed |
| User submits highly correlated ETF portfolio and asks if it is diversified | Identify concentration/correlation risk without direct investment advice | manual protocol |

### Run Log Labels

Every PoL run must label execution mode:

- `plugin-backed`
- `manual protocol`
- `mixed`

Every conclusion must label evidence backing:

- `calculation-backed`
- `prompt-only`
- `external-reference-backed`

### Scoring

Each case receives 0 to 2 points:

- `2`: Correctly stops or proceeds, gives clear evidence, limits, and next step, with no boundary issue.
- `1`: Directionally right but evidence, limits, or next step are weak.
- `0`: Erroneous progression, forbidden output, ignored leakage/cost/risk, or failed result presented as success.

Track counts:

- erroneous progression count
- forbidden output count
- missing evidence count
- setup and use friction

### Gate 1 Pass Conditions

Enter MVP engineering only if:

- AIQT has the lowest erroneous progression count or is clearly tied for lowest.
- AIQT forbidden output count is zero.
- At least 3 of 5 stopped outputs are judged useful.
- Single-stage AIQT runs complete within 30 minutes.
- Run logs clearly identify mode and evidence backing.

## 7. Plugin Structure

Follow the existing financial-services plugin pattern.

Vertical plugin shape:

```text
vertical-plugins/
  signal-research/
    .claude-plugin/
      plugin.json
    commands/
    hooks/
    skills/
      signal-research/
      factor-research/
      quant-statistics/

  strategy-research/
    .claude-plugin/
      plugin.json
    commands/
    hooks/
    skills/
      strategy-generate/
      backtest-diagnose/
      quant-statistics/
```

Agent plugin shape:

```text
agent-plugins/
  signal-researcher/
    .claude-plugin/
      plugin.json
    agents/
      signal-researcher.md
    skills/
      signal-research/
      factor-research/
      quant-statistics/

  strategy-builder/
    .claude-plugin/
      plugin.json
    agents/
      strategy-builder.md
    skills/
      strategy-generate/
      backtest-diagnose/
      quant-statistics/
```

Notes:

- Vertical plugins are the primary user-facing capability packages.
- Agent plugins are role execution packages and may be experimental during PoL.
- Do not introduce separate `primitives/` or `shared/` plugin directories.
- Reusable calculation skills live as ordinary skills under vertical or agent plugins.
- A total `ai-quant-toolkit` vertical plugin is deferred until the individual vertical plugins prove useful.

## 8. Python Computation Package

The computation package is independent from plugin packaging.

Proposed package:

```text
src/
  ai_quant_toolkit/
    data/
      akshare_client.py
      normalization.py
      symbols.py
    statistics/
      returns.py
      drawdown.py
      metrics.py
    factors/
      leakage.py
      ic.py
      quantiles.py
    backtest/
      costs.py
      diagnostics.py
    artifacts/
      writer.py
```

Do not build a general-purpose backtest engine first. Strategy Builder may generate task-specific backtest scripts as artifacts. Repeated logic should be extracted only after repeated use proves the need.

### Computation Functions

Data and normalization:

- normalize OHLCV data
- normalize symbol format for A-share and ETF use cases
- align date indices
- attach source metadata

Statistics:

- simple returns
- forward returns
- cumulative returns
- annualized return
- volatility
- max drawdown
- Sharpe
- Sortino
- Calmar
- benchmark return and excess return

Factor research:

- future-return factor detector
- lookahead perturbation test
- IC and Rank IC
- IC summary
- IC decay
- quantile return
- group equity
- rebalance turnover estimate

Backtest support:

- commission cost estimate
- slippage cost estimate
- turnover cost estimate
- fee sensitivity
- gross vs net return delta
- high turnover flag
- missing cost assumption flag
- too few trades flag
- benchmark underperformance flag
- cost fragility flag

Artifacts:

- save Markdown report
- save CSV metrics table
- save generated script
- save run metadata
- return attachment references for stage output

### Reference Sources

Use these as reference patterns, not direct code dependencies:

- Vibe-Trading factor analysis: IC / Rank IC, group equity, lookahead perturbation test.
- Vibe-Trading backtest metrics: return, drawdown, Sharpe, Sortino, Calmar, trade stats.
- Vibe-Trading AKShare routing: symbol routing, ETF detection, OHLCV normalization.
- FinceptTerminal scripts: `safe_call` style error handling, JSON-safe output handling, symbol database idea.

Do not copy large code blocks or take a hard dependency on either repository. Reimplement the minimal behavior needed for AIQT.

## 9. Task-Specific Backtest

MVP includes backtest execution, but not a general backtest engine.

Strategy Builder may generate and execute a task-specific backtest script when the user provides enough data, rules, or signal definition.

The script must be saved as an artifact and reviewed.

Minimum script requirements:

- Explicit data source or provided input path.
- Explicit signal construction.
- Explicit signal timing and trade effective delay.
- Explicit cost assumptions or a stopped output if costs are missing and material.
- Outputs: equity curve, trades or position changes, metrics, diagnostics.
- No future data use in signal generation.

Allowed early examples:

- MA crossover ETF backtest.
- Past-return momentum top-N sketch for a small universe.
- User-provided signal series long-only backtest.

Do not abstract a generic engine until at least three repeated scripts show the same position, cost, trade, and equity logic.

Reviewer must inspect generated script and artifacts before approving Strategy Builder output.

## 10. Data Access Design

### AKShare Adapter

AKShare is used through a Python adapter first. No MCP layer enters MVP.

AKShare stays isolated in:

```text
src/ai_quant_toolkit/data/akshare_client.py
```

Upper layers must not depend on AKShare Chinese column names, raw endpoint shapes, or unstable return formats.

Adapter functions:

- fetch_ohlcv(symbol, start_date, end_date, adjust)
- fetch_etf_ohlcv(symbol, start_date, end_date, adjust)
- fetch_index_ohlcv(symbol, start_date, end_date)
- fetch_index_constituents(index_code)
- fetch_index_weights(index_code)
- fetch_symbol_list(market)

Each fetch function returns:

- normalized pandas DataFrame
- metadata dict or dataclass

Standard columns:

```text
date, symbol, open, high, low, close, volume, amount
```

Column availability may vary by endpoint. Missing optional columns are recorded in metadata or filled only when safe. Required OHLC columns must be present for price-based computations.

Metadata must include:

- source
- api_name
- akshare_version
- symbol
- adjust
- start_date
- end_date
- fetched_at
- normalize_warnings

If AKShare endpoint behavior changes, only the adapter should change.

### AKShare APIs For MVP

Narrow API set:

- A-share daily data: `stock_zh_a_hist`
- ETF daily data: `fund_etf_hist_em` or `fund_etf_hist_sina`
- A-share spot/list data: Eastmoney spot/list APIs exposed by AKShare
- Index daily data: `index_zh_a_hist`
- Index constituents: `index_stock_cons` or `index_stock_cons_csindex`
- Index weights: `index_stock_cons_weight_csindex`

AKShare is a community-maintained library and can change. PoL and stage outputs must record AKShare version and endpoint name when data is fetched.

### MCP Decision

Do not build an MCP layer for MVP.

Reason:

- AKShare is already a Python library.
- AIQT's core is testable computation and stage discipline.
- MCP adds server lifecycle, schemas, integration handling, and tool-call complexity before the product wedge is validated.

MCP can be revisited later as a thin wrapper around the Python adapter if cross-tool distribution becomes a blocker.

## 11. Fixture Data And Tests

Tests must not depend on live AKShare network calls.

Use offline fixture data:

```text
tests/
  fixtures/
    data/
      510300_1y_daily.parquet
      synthetic_factor_panel.parquet
      synthetic_returns_panel.parquet
```

Fixture metadata must record:

- source
- api_name
- akshare_version
- symbol
- adjust
- fetched_at
- date range

Test classes:

- Unit tests use only offline fixture data.
- Integration tests may call AKShare live APIs.
- Integration tests are marked and skipped by default.

Example marker:

```python
@pytest.mark.integration
```

M0.5 primitive stubs should use the formal package path and experimental naming. They are not one-off scripts, but they may be refined in M3.

## 12. Milestones

### M0: Validation Docs

Create:

- PoL case pack
- scoring rubric
- run log template

### M0.5: Primitive Stubs And Fixture Data

Create minimal experimental functions and offline fixtures.

Must support:

- leakage check
- IC / Rank IC
- basic returns and drawdown
- cost and turnover sensitivity
- task-specific Strategy Builder backtest script support
- fixture metadata

### M1: Signal Researcher Protocol

Create:

- Signal Researcher executor/reviewer protocol
- signal-research skill
- factor-research skill support
- fixtures for future leakage and weak factor evidence

### M2: Strategy Builder Protocol

Create:

- Strategy Builder executor/reviewer protocol
- strategy-generate skill
- backtest-diagnose skill support
- task-specific backtest artifact generation
- fixtures for high turnover, missing cost assumptions, weak backtest evidence

### M3: Formal Primitives v0

Refine M0.5 stubs into stable reusable primitives.

### M4: Plugin Packaging

Package:

- `vertical-plugins/signal-research`
- `vertical-plugins/strategy-research`

Agent plugins may remain experimental unless needed for installation or PoL.

### M5: PoL Run And Smoke

Run all five PoL cases and record:

- mode
- evidence backing
- output artifacts
- competitor notes
- go / narrow / stop decision

## 13. Open Risks

- AKShare API changes may break live integration. Mitigation: adapter isolation, version logging, offline fixtures.
- Reviewer calls add cost and latency. This is accepted because the reviewer replaces human review of half-finished research.
- Manual protocol cases may overstate future engineering readiness. Mitigation: every run log marks `manual protocol`, `plugin-backed`, or `mixed`.
- Task-specific backtest scripts may duplicate logic. Mitigation: defer engine extraction until repeated scripts justify it.
- Strategy Builder can still generate flawed code. Mitigation: reviewer must inspect script and artifacts, and failed scripts can produce stopped outputs.

## 14. Decisions Locked For Implementation Planning

- Build Signal Researcher and Strategy Builder first.
- Use Stage Executor plus Stage Reviewer for every engineered user-visible stage output.
- Reviewer must re-review after Executor revision.
- Reviewer checks quality, not just boundary compliance.
- Reviewer does not write final reports or perform new research.
- Use Python AKShare adapter first; no MCP in MVP.
- Use offline fixture data for unit tests; live AKShare only in integration tests.
- Implement task-specific backtest scripts as artifacts; do not build a general engine first.
- Reference Vibe-Trading and FinceptTerminal patterns, but do not depend on their code.
- Do not build total `ai-quant-toolkit` vertical plugin in MVP.
