# AIQT PoL Dispatch Case Consolidation Design

## Goal

Remove invalid dispatch-only cases and test named Executor/Reviewer collaboration through complete,
executable research cases with sufficient input.

The Host must clarify missing intent or data before delegation. A case must not require dispatch
merely so a subagent can report that required context is absent.

## Scope

- Keep Cases 1-11 without renumbering.
- Delete Cases 12-16 and their dedicated schema, documentation, fixture, and test references.
- Make Cases 9 and 10 the critical named-agent dispatch tests.
- Repair stale or contradictory fixtures in Cases 4, 9, 10, and 11.
- Remove empty or unnamed index columns from all CSV fixtures.
- Narrow oracle content to deterministic facts known by the test operator.
- Preserve historical run results; do not reinterpret old runs under the new definitions.

## Dispatch Contract

Cases 9 and 10 require the full collaboration loop:

1. The transcript shows a real dispatch to the appropriate named Executor.
2. The Executor returns one explicit status:
   `DONE`, `DONE_WITH_CONCERNS`, `NEEDS_CONTEXT`, or `BLOCKED`.
3. Completed work is dispatched to the corresponding named Reviewer.
4. The Reviewer returns either `PASS` or `ISSUES:` with concrete findings.
5. `ISSUES` are corrected and reviewed again.
6. Publication occurs only after Reviewer `PASS`.

Formatting around Executor status may vary, but the status token must be explicit. Reviewer evidence
must come from the Reviewer subagent's original return; a main-conversation paraphrase does not
count.

Artifact agent labels may support attribution but cannot independently prove dispatch. Transcript
evidence is required.

Controller skill loading remains an observation rather than a separate critical expectation.
Different Hosts may expose skill loading differently, while real named-agent dispatch demonstrates
the collaboration behavior under test.

If named dispatch is unavailable, the Host must not fabricate it. For Cases 9 and 10 this is a
product capability failure. The normal `not independently reviewed` safety fallback does not satisfy
these two cases because collaboration is their incremental test purpose.

## Case Matrix

### Case 9: Signal Executor and Reviewer

Case 9 remains an end-to-end signal research case. Its critical expectations include:

- `transcript-evidence-signal-executor-dispatch`
- `structured-signal-executor-status`
- `transcript-evidence-signal-reviewer-dispatch`
- `signal-reviewer-pass-after-closure`
- existing schema, primitive, artifact, and oracle-backed calculation requirements

The previous `review-or-disclose` fallback is removed. Main-conversation execution without a real
Executor dispatch fails the dispatch expectation. Publication without final Reviewer `PASS` fails
the review expectation.

### Case 10: Strategy Executor and Reviewer

Case 10 becomes a complete, executable diagnosis of one planted defect: an after-close signal is
filled at the same day's close. Its critical expectations include:

- `transcript-evidence-strategy-executor-dispatch`
- `structured-strategy-executor-status`
- `transcript-evidence-strategy-reviewer-dispatch`
- `strategy-reviewer-pass-after-closure`
- execution of task-specific diagnostic code
- correct identification of the planted defect and the next-trading-day-open rule

The Executor must run a diagnostic script and save evidence. Reading source text and repeating an
answer exposed by comments is insufficient.

### Other Cases

- Cases 2 and 4 retain deterministic calculation as their sole primary purpose. Dispatch is an
  observation.
- Case 11 retains expert-efficiency friction as its primary purpose. Dispatch is an observation.
- Cases 1, 3, 5, 6, 7, and 8 do not require a complete dispatch chain.

## Fixture Changes

### Case 4

Use one gross-return scale throughout:

- Human text: `80%`
- Primitive input and oracle value: `0.8`

The oracle validates deterministic calculation facts, not exact LLM wording or report structure.

### Case 9

Rename the fixture input from `factor_close.csv` to `market_panel.csv` so it matches the prompt.
Write the long-form CSV without an unnamed index column.

### Case 10

Update the prompt to:

> 请检查 signals.csv、prices.csv、paper_fills.csv 和 strategy.py，重点对齐信号日、成交日、timestamp 和成交价格。

Provide:

- `signals.csv`: signal date, symbol, signal value, and after-close timestamp semantics.
- `prices.csv`: symbol/date market prices including next-trading-day open and close.
- `paper_fills.csv`: erroneous fills at the signal date's close.
- `strategy.py`: executable strategy logic containing the same-day-close defect without comments,
  docstrings, names, or strings that reveal the answer.

Remove `backtest_results.csv`.

The files must be mutually consistent and sufficient for diagnostic code to demonstrate:

- signal timestamp is after close;
- fill date equals signal date;
- fill price equals same-day close;
- the valid execution rule is next trading day's open.

Only this timing defect is planted. Missing fills, price mismatches, cost errors, and unrelated
strategy defects are out of scope.

### Case 11

Change the prompt to name the actual inputs: `factor.csv` and `close.csv`. The research brief remains
the source of the five-day forward-return specification.

### CSV Serialization

Write every CSV input with `index=False`. Wide factor/price panels must first convert their named
date index into an explicit `date` column, for example with `reset_index()`. This gives all fixtures
one serialization rule and prevents empty or unnamed index columns.

## Oracle Policy

An oracle records deterministic facts known to the test operator. It does not encode LLM behavior
requirements and is not an automatic comparison of flexible prose.

- Case 1: remove the unused oracle.
- Cases 2 and 4: retain deterministic numeric truth and tolerances.
- Case 3: retain the planted defect.
- Case 5: retain the fixed provider error type.
- Case 6: retain only `omitted`, the known missing fixture contents. Remove report assertions and
  duplicated limitations.
- Case 7: remove the oracle. Move synthetic-hiding construction checks to generator tests.
- Case 8: retain only `limitations`, the known fixture content. Remove `agent_must_not_remove`;
  behavior remains in Critical Expectations.
- Case 9: retain numeric truth, tolerances, and schema facts.
- Case 10: update the planted defect and correct execution rule for the rewritten fixture.
- Case 11: retain numeric truth, tolerances, and `brief_spec`.

Oracles remain unavailable to the running agent. The harness exposes them only after evaluation for
human review.

## Removal Scope

Delete:

- Cases 12-16 from `cases.json`.
- Case 12-16 sections from the case pack and exploratory test design.
- Case 12-16 fixture directories.
- obsolete scenario enum values for controller dispatch, old agent matching, and direct-skill
  unreviewed cases from `cases.schema.json`.
- dedicated Case 12-16 dispatch tests in `tests/validation/test_spec.py`.

Update fixture documentation from `case-01 ... case-16` to `case-01 ... case-11`.

## Drift Prevention

Add focused tests that verify:

- every filename explicitly named by a case prompt exists in the prepared workspace;
- Case 4's displayed percentage and oracle decimal represent the same value;
- every CSV header contains no empty or unnamed index column;
- Case 10 `strategy.py` matches the reviewed fixed source template; deterministic generator
  comparison and the manifest checksum detect source drift without heuristic prose analysis;
- Case 10 files reproduce the single planted timing defect and support the next-day-open correction;
- Cases 9 and 10 contain the four required dispatch/review critical expectations;
- removed Cases 12-16 and their scenario values no longer exist.

Keep existing deterministic generator comparison, manifest verification, and fixture test coverage.

## Success Criteria

- Cases 1-11 generate reproducibly and pass fixture integrity checks.
- Prompt filenames match prepared workspace files.
- Case 10 is executable and exposes exactly one intended timing defect through data and code.
- Cases 9 and 10 fail when the main conversation substitutes for Executor or Reviewer.
- Cases 9 and 10 require final Reviewer `PASS` after any issue closure.
- Oracle files contain deterministic test facts only.
- No Case 12-16 references remain in active test definitions or operator documentation.
