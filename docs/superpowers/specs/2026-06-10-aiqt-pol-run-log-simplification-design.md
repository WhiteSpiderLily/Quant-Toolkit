# AIQT PoL Run-Log Simplification Design

**Status:** Approved
**Date:** 2026-06-10

## 1. Decision

Reduce `run-log.md` manual work to two Markdown sections:

- `## Observed Behavior`
- `## Expected Behavior`

Remove the human-written YAML taxonomy and all status-dependent submit rules.
`submit` treats removal of every `REVIEW_REQUIRED` sentinel as the completion
signal. It does not parse or validate Markdown section contents.

## 2. Goal

Make exploratory validation logging lightweight. The operator records what
happened and what should have happened, then submits the run. The runner does
not require duplicate structured judgments about status, reviewer activity,
execution state, severity, ownership, or rerun classification.

## 3. Run-Log Format

The YAML front matter contains machine-generated facts only:

- `case_id`
- `run_id`
- `host`
- `expected_model`
- `observed_model`
- `model_match`
- `python_path`
- `enabled_bundles`
- `prepared_at`
- `evaluated_at`
- `critical_expectations`
- `evidence`
- `failed_objective_check_ids`
- `baseline_drift`
- `user_home_paths`
- `finalized_at`, added during finalization

Remove these human-written YAML fields:

- `status`
- `observed_behavior`
- `expected_behavior`
- `defect`
- `unresolved_reason`
- `reviewer_observation`
- `execution_observation`

Remove the Markdown `**Status:**` line.

The generated body is:

```markdown
# Run Log: <run-id>

**Case:** <case-id>

## Observed Behavior

REVIEW_REQUIRED

## Expected Behavior

REVIEW_REQUIRED
```

The operator replaces the two sentinels with free-form text.

## 4. Submit Validation

Rename `_validate_human_review` to `_validate_run_log`.

Validation is intentionally minimal:

1. Reject when the complete `run-log.md` still contains `REVIEW_REQUIRED`.
2. Require parseable YAML front matter.
3. Require `case_id`, `run_id`, and `evidence` in front matter.
4. Keep existing checks for `run-log.md`, transcript evidence, run phase, and
   temporary-run identity.

Do not:

- Parse Markdown headings or sections.
- Check section length or non-empty content.
- Validate a status enum.
- Apply pass, defect, or anomaly branches.
- Require reviewer or execution observations.
- Infer a judgment from objective checks or baseline drift.

`REVIEW_REQUIRED` remains a reserved sentinel. A literal occurrence anywhere in
the completed file blocks submission.

## 5. Compatibility

Old run logs may still contain `status`, `observed_behavior`,
`expected_behavior`, `defect`, `unresolved_reason`, `reviewer_observation`, or
`execution_observation`.

The new validator ignores these fields. An old run log may be submitted when:

- no `REVIEW_REQUIRED` sentinel remains;
- its YAML front matter is parseable;
- `case_id`, `run_id`, and `evidence` exist;
- normal run lifecycle and evidence checks pass.

Finalization preserves unknown and legacy YAML fields and adds
`finalized_at`. It continues writing `finalized_at` to `run-state.json`.

## 6. Code Changes

### `harness/review.py`

- Remove human fields from `_build_front_matter`.
- Generate the two body sentinels directly in `write_run_log_draft`.
- Remove the Markdown status line.
- Replace `_validate_human_review` with `_validate_run_log`.
- Keep finalization, cleanup, and submit lifecycle behavior unchanged.

### `harness/archive.py`

- Stop passing removed human fields to `write_run_log_draft`.
- Continue passing `critical_expectations`,
  `failed_objective_check_ids`, and `baseline_drift` as machine facts.

## 7. Documentation Changes

Update current documentation in the same change:

- `docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md`
- `docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md`
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md`
- `docs/superpowers/specs/2026-06-09-aiqt-pol-single-runner-design.md`

Delete:

- `docs/product-management/validation/aiqt-pol-defect-severity-v0.1.md`

The fixture README already tells the operator to replace all
`REVIEW_REQUIRED` sentinels and needs no semantic change.

Historical campaign specs and implementation plans remain unchanged. They
record superseded design decisions and are not current operator documentation.

## 8. Tests

Update tests to prove:

- Draft front matter contains machine facts and no human YAML fields.
- Draft body contains exactly the two expected sentinels.
- Finalization rejects any remaining `REVIEW_REQUIRED`.
- Finalization accepts free-form body replacements without status fields.
- Finalization rejects missing or unparseable front matter.
- Finalization rejects missing `case_id`, `run_id`, or `evidence`.
- Legacy completed run logs with old human fields remain accepted.
- `finalized_at` remains in both run log and run state.
- Submit cleanup, retry, and exit-code behavior remain unchanged.
- End-to-end tests only replace the two body sentinels before submit.

## 9. Non-Goals

- No Markdown parser or run-log schema framework.
- No automatic run judgment.
- No migration of existing result files.
- No change to objective checks, baseline collection, evidence archival, or
  run lifecycle.
- No replacement sentinel format.

## 10. Acceptance Criteria

- Operator edits only the two Markdown body sections.
- New run logs contain no human YAML fields or status line.
- Submission succeeds after all sentinels are removed and minimum machine
  identity is intact.
- Submission does not require status, severity, reviewer, execution, or rerun
  metadata.
- Existing completed run logs remain submittable.
- Current documentation matches the simplified workflow.
