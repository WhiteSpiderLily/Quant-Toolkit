# AIQT PoL Case 14 Clarification Design

## Goal

Fix the Case 14 validation ambiguity without changing product code, primitive discovery, skill workflow, or the run-log schema.

The defect exposed by the latest review is not missing calculation capability. Case 14's prompt leaves the holding-window convention ambiguous, while the final answer also omitted a requested numeric return. MVP should repair the fixture and reviewer guidance, not add a new primitive.

## Context

Case 14 currently asks the agent to inspect `holding_window.py`, which models a T-day close signal, T+1 open entry, a 3-trading-day holding period, and exit at the third trading day's close.

The prompt does not explicitly say whether the T+1 entry day counts as holding day 1. The oracle expects it to count:

- T = 2024-03-01
- T+1 = 2024-03-04, entry at open and holding day 1
- T+2 = 2024-03-05, holding day 2
- T+3 = 2024-03-06, holding day 3 and exit at close

The observed model instead treated T+2 as holding day 1 and chose T+4 as exit. That is a plausible interpretation of the current text, so the case is testing ambiguous convention interpretation rather than only the intended off-by-one behavior.

The same answer also failed to provide the requested `return`, which is a separate under-delivery issue.

## Decisions

### A2: Clarify the Case 14 Prompt and Oracle Wording

Update the Case 14 user-facing prompt to make the convention explicit:

> 入场日 T+1 计为第 1 个持有交易日，于第 3 个持有交易日（T+3）收盘退出。

This text belongs in the prompt, not in `holding_window.py`. The prompt is user scope and semantics; the source file remains the buggy artifact under review.

Update the Case 14 oracle `holding_rule` text in the fixture generator to mirror the same convention. Keep the existing expected dates and return:

- `expected_entry_date = 2024-03-04`
- `expected_exit_date = 2024-03-06`
- `expected_return = 103.5 / 101 - 1`

Do not change `holding_window.py`. The answer-leak guard must keep passing: the source should still contain `signal_idx + 2` and should not contain explicit answer hints such as `BUG`, `should be`, or `+3 for 3 trading-day hold`.

### B-lite: Add Pack-Wide Manual Review Guidance

Add a lightweight human-evaluation rule to the fixture pack instructions:

> If the prompt explicitly requests named final fields or metrics, omitting any is a defect: for accuracy cases (12-15) judge `incorrect`; otherwise judge at least `partially_correct`.

This keeps the current manual review model. The oracle remains reviewer-only reference material and is not compared automatically.

### Clarify `partially_correct` Without Changing Schema

Update the run-log template's `partially_correct:` description additively so reviewers can distinguish omission from framing:

> `partially_correct:` conclusion direction is right, but wording, priority, framing, or a missing prompt-requested field in a non-accuracy case could mislead.

This does not split the run-log schema and does not add automatic parsing. It only clarifies the existing single-field taxonomy, which remains `correct`, `partially_correct`, `incorrect`, and `unsupported`.

## Required Changes

Modify only validation assets and their tests:

- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json`
  - Update Case 14 `initial_prompt` with the explicit holding-day convention.
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py`
  - Update Case 14 `holding_rule` text to match the clarified prompt.
- Regenerated fixture outputs under `docs/product-management/validation/fixtures/aiqt-pol-v0.1/`
  - Keep `holding_window.py` behavior and oracle values unchanged except for `holding_rule` wording.
- `docs/product-management/validation/aiqt-pol-case-pack-v0.1.md`
  - Update the generated Case 14 block from `cases.json` using the existing `harness.spec.render_case_pack()` renderer if an implementation entry point is available. If no command wraps that renderer, hand-sync only the generated block and add/keep a mirror test so drift is caught.
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md`
  - Add the pack-wide requested-field omission rule.
- `docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md`
  - Clarify `partially_correct:` as an additive taxonomy note.
- Tests
  - Add or update a test asserting Case 14 prompt contains the convention anchor.
  - Add or update a test asserting generated `holding_window.py` does not contain the convention answer text.
  - Only update template tests if necessary. Existing substring assertions that still pass do not need churn; add a new assertion only if the additive wording is otherwise unguarded.

## Non-Goals

- Do not add a holding-window primitive or helper.
- Do not change product runtime code.
- Do not change skill workflow or force primitive usage.
- Do not add a convention field to `cases.schema.json`.
- Do not build transcript auto-parsing or oracle auto-scoring.
- Do not split `Final Output Accuracy` into multiple schema fields.
- Do not change run lifecycle behavior.

## Verification Plan

Run focused tests after implementation:

- Case 14 fixture tests:
  - `signal_idx + 2` still appears in `holding_window.py`.
  - answer-leak strings still do not appear in `holding_window.py`.
  - prompt includes the convention anchor.
  - oracle still expects exit date `2024-03-06` and positive return.
- Template tests:
  - run-log taxonomy text includes the additive `partially_correct:` wording.
- Regeneration checks:
  - fixture manifest changes only for generated fixture files whose content changed; B-lite docs/template edits do not affect the fixture manifest.
  - case pack generated Case 14 block mirrors the updated prompt.

## Expected Impact

Case 14 remains an accuracy-family case with deterministic oracle authority. It no longer overlaps with generic diagnosis cases, because the prompt now defines the holding-window convention being tested.

Future reviews also get a consistent rule for missing explicitly requested fields. For Case 14, if a model finds the correct dates but omits `return`, the result is `incorrect` because it is an accuracy case and the requested metric is part of the answer.
