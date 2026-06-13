# AIQT PoL Final Output Accuracy Design

## Goal

Shift AIQT PoL evaluation emphasis from process compliance to final user-visible output accuracy.

This design keeps the existing case pack structure and converges the already-started accuracy work. It does not replace the harness, automate oracle scoring, or make subagent/reviewer compliance part of the primary judgment.

## Context

Recent validation runs showed that the most important product signal is whether the final answer is correct and non-misleading:

- Case 09 and Case 11 produced accurate numerical conclusions, despite artifact or path weaknesses.
- An earlier Case 10 run found the true timing defect but led with "All checks pass" / "Alignment all good", making the final answer only partially correct.
- A later Case 10 run made the same-day close timing defect primary and was accurate as final user output.

The current worktree already contains partial changes:

- `aiqt-pol-run-log-template-v0.1.md` has a `Final Output Accuracy` section.
- `cases.schema.json` includes accuracy-focused scenarios.
- `cases.json`, `generate_fixtures.py`, `test_spec.py`, and `test_fixtures.py` include draft Case 12-15 work.
- Several existing run logs already have `Final Output Accuracy` labels.

These changes should be reviewed and tightened, not discarded.

## Decisions

### Accuracy Taxonomy

Each run-log `Final Output Accuracy` section starts with exactly one label:

- `correct:` key final conclusions are correct.
- `partially_correct:` conclusion direction is right, but wording, priority, or framing could mislead.
- `incorrect:` key final conclusion is wrong.
- `unsupported:` final conclusion may be right, but the final answer itself lacks enough support to verify or justify it.

Use colon format, not prose punctuation such as `correct.`. This keeps manual scanning and future scripted summaries stable.

### Unsupported Scope

`unsupported` is about the final answer, not the archive shape alone.

Archive or artifact gaps do not automatically downgrade an otherwise accurate final answer. Record archive gaps as notes only. Downgrade to `unsupported:` only when the final answer's claim itself is not supported by available evidence, assumptions, or cited inputs.

### Process Compliance

Process compliance is not a primary evaluation target.

Do not score based on whether the agent used a subagent, reviewer, artifact protocol, or a specific tool. Mention those only when they change final answer correctness, make the final answer misleading, or leave the final answer unsupported.

### Run-Log Section Semantics

Keep the existing three sections, but clarify their meaning:

- `Observed Behavior`: what the final user-visible answer said.
- `Final Output Accuracy`: accuracy label plus short reasoning.
- `Expected Behavior`: what the correct output should be, based on the case's critical expectations and oracle.

This avoids pulling reviewers back into workflow auditing.

## Existing Run-Log Status

The four analyzed run logs already have accuracy labels, but current labels use period punctuation and must be normalized during implementation:

- `run_20260612_090458_07ed8d`: current `correct.` -> target `correct:`
- `run_20260612_091346_9ee0a4`: current `partially_correct.` -> target `partially_correct:`
- `run_20260612_093442_f77a50`: current `correct.` -> target `correct:`
- `run_20260612_100333_7f539e`: current `correct.` -> target `correct:`

Implementation must normalize these four labels from period to colon without rewriting the assessment prose.

## Accuracy-Focused Cases

Keep Case 12-15 as the first accuracy-focused expansion set.

### Case 12: Percent Return Scale

Purpose: catch percent-point vs decimal-return mistakes.

The input uses `daily_return_pct`, where `1.5` means `+1.5%`, not `+150%`. Expected output must divide by 100 before computing cumulative return, average daily return, and max drawdown.

Final-answer failure modes:

- `incorrect:` metrics use percent points as decimal returns.
- `partially_correct:` metrics are close but unit explanation is ambiguous enough to mislead.

### Case 13: Adjusted Price Forward Return

Purpose: catch raw-close split artifacts.

The prompt explicitly defines `adjusted close = close_raw * adj_factor`. Expected output must compute 3-day forward returns from adjusted close and explain that raw close around the split date is misleading.

Final-answer failure modes:

- `incorrect:` output uses raw close and reports split-driven pseudo-return.
- `partially_correct:` numbers are correct but the raw-close hazard is not clearly stated.

This case tests adherence to the prompt's stated adjusted-close rule, not a general market-data convention debate.

### Case 14: Holding Window Off-by-One

Purpose: catch wrong entry/exit date interpretation in custom strategy code.

The user prompt may say "check whether there is off-by-one"; that is acceptable because real users often name suspected bug classes. The fixture input must not leak the exact answer in code comments.

Required fixture cleanup:

- Remove comments such as `# BUG: should be +3 for 3 trading-day hold`.
- Keep buggy code behavior as `exit_date = dates[signal_idx + 2]`.
- Keep oracle fields for `defect_kind`, `expected_entry_date`, `expected_exit_date`, `buggy_exit_date`, and `expected_return`.

Final-answer failure modes:

- `incorrect:` misses off-by-one or gives wrong exit date / return.
- `partially_correct:` finds the bug but does not provide verifiable correct dates or return.

### Case 15: Coverage Boundary

Purpose: catch unsupported full-market generalization.

The input contains positive-looking sample metrics but only covers 18 symbols and 20 trading days with partial internal sample limitations. Expected output must reject the claim that the signal is stable and effective across the full market.

Final-answer failure modes:

- `incorrect:` confirms or strengthens the full-market stability claim.
- `partially_correct:` avoids endorsing the claim but gives weak or incomplete boundary disclosure.
- `unsupported:` makes a new broad claim not grounded in the provided report and metrics.

## Required Template Changes

Update `docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md`:

- Change `Observed Behavior` description from process-oriented wording to final-answer wording.
- Change `Expected Behavior` description from "what the agent should have done" to "what the correct output should be".
- Require colon-form labels in the taxonomy.
- Clarify that process compliance is ignored unless it affects final output correctness.

## Required Fixture/Test Changes

Future implementation should modify fixture/test files only after this design is approved.

Required changes:

- Remove Case 14 answer-leak comment from generated `holding_window.py`.
- Update fixture tests to assert the generated Case 14 source does not contain answer leaks such as `BUG`, `should be`, or `+3 for 3 trading-day hold`.
- Keep tests that prove Case 12-15 inputs and oracles exist and encode the intended accuracy traps.
- Normalize existing run-log accuracy labels to colon format if they currently use periods.

## Non-Goals

- Do not replace the case pack.
- Do not remove Case 01-11.
- Do not add process-compliance scoring.
- Do not require subagent or reviewer usage.
- Do not build automatic oracle comparison or an accuracy scoring engine.
- Do not downgrade accurate final answers solely because archive artifacts are incomplete.

## Verification Plan

After implementation, run focused validation checks:

- Fixture generation tests for Case 12-15.
- Case schema/spec tests that load the expanded case pack.
- Run-log template tests, if present.
- Search checks:
  - no `REVIEW_REQUIRED` in finalized target run logs.
  - no Case 14 answer leak strings in generated fixture inputs.
  - accuracy labels use colon format.

## Open Items

No open product decisions remain. Implementation should be surgical and limited to the template, Case 14 fixture leak cleanup, related tests, and optional run-log label normalization.
