# Portfolio Check Vertical And Agent Design

Date: 2026-06-15

## Purpose

Add the Phase 2 production surface for the portfolio primitives delivered in Phase 1. This phase creates a `portfolio-check` vertical skill and a `portfolio-manager` agent plugin that can produce evidence-backed portfolio check reports inside the existing AIQT plugin and artifact model.

The feature covers portfolio concentration, exposure, correlation, and atomic limit conflicts. It does not turn AIQT into an optimizer, allocator, risk decision engine, or trading system.

## Scope

Add:

- `plugins/vertical-plugins/portfolio-management/`
  - `.claude-plugin/plugin.json`
  - `skills.txt`
  - `skills/portfolio-check/SKILL.md`
  - `skills/portfolio-check/executor-prompt.md`
  - `skills/portfolio-check/reviewer-prompt.md`
- `plugins/agent-plugins/portfolio-manager/`
  - `.claude-plugin/plugin.json`
  - `vertical-skills.json`
  - `agents/portfolio-manager-executor.md`
  - `agents/portfolio-manager-reviewer.md`
- Bundle registration support in CLI and Claude marketplace generation.
- Build-bundle and installer tests for the new vertical and agent bundle.
- Minimal architecture-map updates where current bundle counts or directory examples become stale.
- Generated bundle and agent skill copies produced by `scripts/build-bundles.py`.

Do not add:

- Target weights.
- Portfolio optimization.
- Allocation engines.
- Buy/sell advice.
- Live order or broker instructions.
- Risk Manager `pass`, `hold`, or `reject` decisions.
- Performance, drawdown, or strategy diagnostics.
- Holdings inference from strategy or backtest code.
- Validation campaign fixtures.

## Architecture

`portfolio-check` is the skill source of truth. Its production text lives only under:

```text
plugins/vertical-plugins/portfolio-management/skills/portfolio-check/
```

`scripts/build-bundles.py` copies that skill into:

```text
plugins/agent-plugins/portfolio-manager/skills/portfolio-check/
src/ai_quant_toolkit/bundles/portfolio-management/skills/portfolio-check/
src/ai_quant_toolkit/bundles/portfolio-manager/skills/portfolio-check/
```

Those copied locations are generated outputs, not sources of truth.

`portfolio-management/skills.txt` contains exactly:

```text
portfolio-check
```

`portfolio-manager/vertical-skills.json` contains exactly:

```json
[
  "portfolio-check",
  "data-access"
]
```

`data-access` is included in the agent bundle for main-conversation orchestration only. `portfolio-check` must not call or name `data-access`, link to its files, or define it as a skill dependency.

## Agent Plugin

The agent plugin adds two role prompts:

- `portfolio-manager-executor.md`
- `portfolio-manager-reviewer.md`

Names use the explicit `portfolio-manager` prefix and the same `*-executor.md` / `*-reviewer.md`
suffix pattern as existing agent files.

The executor performs portfolio checks from explicit user inputs and writes evidence into AIQT artifacts. It must include the structured statuses already enforced by repository tests:

- `DONE`
- `DONE_WITH_CONCERNS`
- `NEEDS_CONTEXT`
- `BLOCKED`

The reviewer verifies executor output and evidence. It may rerun portfolio primitives against executor-provided inputs and artifacts. It must not perform replacement research when evidence is missing. Missing artifacts, code, inputs, or logs produce `ISSUES`.

The reviewer prompt must include repository-enforced review phrases:

- `Do not trust the Executor report`
- `actual evidence`
- `PASS`
- `ISSUES:`

## Skill Behavior

`portfolio-check` consumes explicit portfolio inputs:

- normalized weights, or raw market values explicitly provided by the user
- group maps for exposure checks
- returns for correlation checks
- atomic constraint rows for limit checks

The skill does not silently fetch, infer, or substitute:

- universe
- holdings
- prices
- returns
- group classifications
- constraints
- dates
- adjusted/unadjusted price semantics
- provider choices

If the user explicitly provides prices and asks for returns conversion, the executor may prepare returns as input to `correlation_summary`. It must save the conversion script and disclose assumptions such as frequency, missing-data handling, and return formula. This conversion is input preparation only, not performance or drawdown analysis.

If the user provides raw market values and asks for a portfolio check, the executor may normalize them into weights. It must save raw holdings, normalized weights, the formula, and the total value. It must not perform price lookup.

If holdings only exist inside strategy or backtest code, the executor must not infer them. It should ask for extracted portfolio holdings or route that work to strategy context through the main conversation.

## Partial Scope

The requested scope controls what is required.

Examples:

- "Check concentration" plus normalized weights is enough.
- "Check correlation" without returns is missing required input.
- "Check this portfolio" is ambiguous unless supplied context clearly defines which checks are wanted.

Partial reports are allowed only when the output explicitly states:

- `Scope covered`
- `Scope not covered`
- `Missing inputs`

The skill must not present a partial check as complete.

## Primitive Use

`portfolio-check` uses the Phase 1 portfolio primitives:

- `ai_quant_toolkit.portfolio.composition`
  - `concentration_ratio`
  - `exposure_breakdown`
- `ai_quant_toolkit.portfolio.correlation`
  - `correlation_summary`
- `ai_quant_toolkit.portfolio.constraints`
  - `evaluate_limit`

Weights passed into portfolio primitives must already be normalized. The primitives enforce finite, non-negative weights whose sum is within `1e-9` of `1.0`.

Exposure group maps are flat asset-to-group mappings. Hierarchical exposure is out of scope. Multiple exposure dimensions, such as sector and industry, may be checked through separate explicit group maps and separate primitive calls.

Correlation input is returns, not prices. Price-to-return conversion is allowed only when explicitly requested.

Constraint checks use atomic rows:

- `metric`
- `current`
- `limit`
- `higher_is_worse`
- optional `source`
- optional `note`

This phase does not add policy objects, a mandate engine, or an optimizer.

The final `## Primitive modules` section in `SKILL.md` must be the last level-2 section and must be formatted exactly with a blank line between heading and module line:

```markdown
## Primitive modules

`ai_quant_toolkit.portfolio.composition` · `ai_quant_toolkit.portfolio.correlation` · `ai_quant_toolkit.portfolio.constraints`
```

## Thresholds And Language

The skill must not invent thresholds.

If the user does not provide mandate thresholds:

- compute descriptive facts
- do not claim violations
- do not say values are too high or too low

When explicit thresholds exist, `evaluate_limit` may support claims such as:

- `constraint violated`
- `constraint within limit`

The skill may provide candidate adjustment direction only if it is:

- numberless
- instrument-agnostic
- framed as observation, limitation, or routing

Allowed examples:

- "Reduce single-name concentration."
- "Provide industry mapping before exposure can be checked."
- "High correlation concern should be routed for separate severity review."

Forbidden examples:

- "Reduce A to 5%."
- "Sell A."
- "Rebalance to 60/40."

Preferred vocabulary:

- concentration
- exposure
- correlation
- constraint
- conflict
- concern
- issue

Forbidden portfolio-check output vocabulary:

- risk decision
- risk rating
- verdict
- pass
- hold
- reject

The word `risk` should be avoided except for routing language that names a separate Risk Manager review, such as "severity should be judged by Risk Manager."

## Evidence And Artifact Contract

The executor must save evidence needed for independent review. Agent summary is the Markdown report surface. There is no separate Markdown report artifact in this phase.

Executor writes:

- normalized input artifacts
  - raw holdings if normalization was performed
  - normalized weights
  - group maps used
  - constraints used
  - returns used or explicit returns file reference
- primitive output artifacts
  - concentration JSON or CSV
  - exposure JSON or CSV
  - correlation JSON or CSV
  - constraint evaluation JSON or CSV
- script and log artifacts
  - code that transforms inputs and calls primitives
  - stdout or stderr logs
- agent summary
  - Markdown report
  - attachment references
  - facts, assumptions, inferences, limitations, and concerns

The reviewer may rerun primitives only against executor-provided inputs or referenced files. If it cannot access the needed evidence, it returns `ISSUES`.

## Build And Runtime Distribution

`scripts/build-bundles.py` must generate two new package bundles:

- `src/ai_quant_toolkit/bundles/portfolio-management/bundle.json`
  - `kind == "vertical"`
  - `skills == ["skills/portfolio-check/SKILL.md"]`
- `src/ai_quant_toolkit/bundles/portfolio-manager/bundle.json`
  - `kind == "agent"`
  - `agents == ["agents/portfolio-manager-executor.md", "agents/portfolio-manager-reviewer.md"]`
  - `skills == ["skills/portfolio-check/SKILL.md", "skills/data-access/SKILL.md"]`

The agent skill list must remain exact. `quant-statistics` must not be added.

Update `src/ai_quant_toolkit/_cli.py` so `BUNDLES` includes:

```python
(
    "signal-researcher",
    "strategy-builder",
    "portfolio-manager",
    "signal-research",
    "strategy-research",
    "portfolio-management",
    "data-source",
)
```

Update the independent hardcoded tuple in `src/ai_quant_toolkit/installer/claude.py` with the same bundle names and order. This duplicates an existing bundle-list source, but Phase 2 should keep the change surgical and not refactor bundle discovery.

`portfolio-management` must be independently installable as a vertical bundle. It installs only `portfolio-check` and no agents.

## Build-Time Constraints

`portfolio-check/SKILL.md` must satisfy existing build-time authoring checks:

- no agent plugin slug such as `portfolio-manager`
- no agent display name such as `Portfolio Manager`
- no explicit call or dependency on another skill
- no link to another skill file
- no `## Depends on skills`
- final `## Primitive modules` section only, with no content after it

Prompt templates must stay host-neutral and include:

- `Load agent (portfolio-check):`
- no `Agent tool`
- no `Task tool`

## Tests

Update `tests/scripts/test_build_bundles.py`:

- Extend `test_real_repo_build_bundles_smoke`; it runs against the real repo with `cwd=ROOT`.
- Assert `portfolio-management/bundle.json` exists and has exact vertical manifest fields.
- Assert `portfolio-manager/bundle.json` exists and has exact agent manifest fields.
- Assert `portfolio-manager` bundle skills are exactly `portfolio-check` and `data-access`.
- Assert `quant-statistics` is not included.
- Assert `plugins/vertical-plugins/portfolio-management/skills/portfolio-check/assets/primitives.json` exists after the real repo build and contains only portfolio primitive modules.
- Add `portfolio-check` to `calculation_skills` in `test_repository_vertical_skills_use_only_new_primitive_declarations`.
- Add `portfolio-check` to `test_vertical_skills_include_subagent_prompt_templates`.
- Add `(portfolio-check path, "portfolio-check")` to `test_vertical_prompt_templates_are_host_neutral`.

Update CLI and installer tests:

- Add codex dry-run acceptance for `portfolio-manager`.
- Add codex dry-run acceptance for `portfolio-management`.
- Assert `doctor --json` includes both bundles under Claude and Codex statuses.
- Add a targeted Codex installer test for `portfolio-manager` that verifies two TOMLs and a skills directory containing `portfolio-check` and `data-access`.
- Add a Claude marketplace test that verifies `generate_marketplace` writes plugin entries for
  `portfolio-manager` and `portfolio-management`. This directly covers the hardcoded bundle tuple
  in `src/ai_quant_toolkit/installer/claude.py`.

Run at minimum:

```bash
pytest tests/scripts/test_build_bundles.py -v
pytest tests/test_cli.py tests/test_doctor.py tests/installer/test_codex.py tests/installer/test_claude.py -v
pytest
```

## Documentation

Update architecture docs only where stale:

- `docs/architecture-map/plugins.md`
  - add `portfolio-management` vertical to the directory tree
  - add `portfolio-manager` agent to the directory tree
  - update agent-controller wording to include the new agent or generalize the wording
- `docs/architecture-map/runtime-distribution.md`
  - update explicit `5` bundle counts to `7`
  - add `portfolio-management` and `portfolio-manager` wherever exact bundle lists are shown

Do not update PRD or roadmap unless an explicit statement says portfolio-check is not implemented.

## Non-Goals

- No validation fixture campaign expansion.
- No bundle-list refactor.
- No new primitive functions.
- No generated target weights.
- No optimizer.
- No strategy performance, drawdown, or backtest diagnosis.
- No live trading instruction.
- No buy/sell recommendation.
- No Risk Manager decision.
- No holdings extraction from strategy code.
- No silent data provider fallback.

## Success Criteria

- `portfolio-check` exists as vertical skill source.
- `portfolio-manager` exists as agent plugin with executor and reviewer prompts.
- `scripts/build-bundles.py` succeeds in the real repo.
- Generated `portfolio-management` and `portfolio-manager` package bundles are committed.
- Generated agent skill copies are committed.
- CLI install choices accept both new bundles.
- Claude marketplace generation includes both new bundles.
- Doctor output includes both new bundles.
- Repository tests enforce prompt templates, primitive module declaration, bundle manifests, and skill collection boundaries.
- Full test suite passes.
