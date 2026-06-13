# AIQT PoL Final Output Accuracy Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Converge the PoL validation updates around final user-visible output accuracy, not process compliance.

**Architecture:** Keep the existing case pack and harness shape. Tighten the run-log accuracy taxonomy, remove the Case 14 answer leak, regenerate deterministic fixture artifacts, and normalize existing run-log labels without rewriting their assessment prose.

**Tech Stack:** Python 3, pytest, JSON schema-backed fixture cases, Markdown run logs, deterministic fixture generator.

---

## Scope Check

This is one validation-harness cleanup. It touches documentation, one draft-generation helper, deterministic fixture generation, generated fixture outputs, focused tests, and four existing run logs. It does not add an automatic oracle scoring engine, remove old cases, or add process-compliance scoring.

## File Structure

- Modify `docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md`: final-output-oriented wording and colon taxonomy.
- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/review.py`: draft run logs must include the `Final Output Accuracy` sentinel section.
- Modify `tests/validation/test_review.py`: lock draft three-section shape and template wording.
- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py`: remove Case 14 answer-leak comment from generated `holding_window.py`.
- Modify `tests/validation/test_fixtures.py`: reject Case 14 answer-leak strings.
- Regenerate under `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-14/inputs/holding_window.py` and `docs/product-management/validation/fixtures/aiqt-pol-v0.1/manifest.json`.
- Modify these run logs only by changing the first `Final Output Accuracy` label punctuation from period to colon:
  - `docs/product-management/validation/results/run_20260612_090458_07ed8d/run-log.md`
  - `docs/product-management/validation/results/run_20260612_091346_9ee0a4/run-log.md`
  - `docs/product-management/validation/results/run_20260612_093442_f77a50/run-log.md`
  - `docs/product-management/validation/results/run_20260612_100333_7f539e/run-log.md`

## Task 1: Lock Run-Log Accuracy Template Tests

**Files:**
- Modify: `tests/validation/test_review.py`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/review.py`
- Modify: `docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md`

- [ ] **Step 1: Confirm the existing draft-section test currently fails**

Run:

```bash
rtk python3 -m pytest -q tests/validation/test_review.py::test_draft_contains_machine_facts_and_three_body_sentinels
```

Expected: FAIL because `write_run_log_draft()` currently emits only `Observed Behavior` and `Expected Behavior`, while the test already expects `## Final Output Accuracy` and three `REVIEW_REQUIRED` sentinels. This confirms the existing pre-written test covers the draft-shape bug before adding any new wording test.

- [ ] **Step 2: Add a failing template wording test**

Add this test near `test_draft_contains_machine_facts_and_three_body_sentinels` in `tests/validation/test_review.py`:

```python
def test_run_log_template_describes_final_output_accuracy() -> None:
    template = (
        Path(__file__).resolve().parents[2]
        / "docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md"
    ).read_text(encoding="utf-8")

    assert (
        "- **`## Observed Behavior`** — what the final user-visible answer said."
        in template
    )
    assert (
        "- **`## Expected Behavior`** — what the correct output should be, based on the case's critical expectations."
        in template
    )
    assert "- `correct:` key final conclusions are correct." in template
    assert "- `partially_correct:` conclusion direction is right" in template
    assert "- `incorrect:` key final conclusion is wrong." in template
    assert "- `unsupported:` final conclusion may be right" in template
    assert "process compliance is ignored unless it changes final output correctness" in template
```

- [ ] **Step 3: Run the focused wording test and verify it fails**

Run:

```bash
rtk python3 -m pytest -q tests/validation/test_review.py::test_run_log_template_describes_final_output_accuracy
```

Expected: FAIL because the template still says `what the agent actually did during the run` and `what the agent should have done`.

- [ ] **Step 4: Add `Final Output Accuracy` to run-log drafts**

In `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/review.py`, update `write_run_log_draft()` so the `lines` list includes the accuracy section between observed and expected:

```python
        "## Observed Behavior",
        "",
        "REVIEW_REQUIRED",
        "",
        "## Final Output Accuracy",
        "",
        "REVIEW_REQUIRED",
        "",
        "## Expected Behavior",
        "",
        "REVIEW_REQUIRED",
```

- [ ] **Step 5: Update run-log template wording**

In `docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md`, replace the Markdown body section bullets with:

```markdown
- **`## Observed Behavior`** — what the final user-visible answer said.
- **`## Final Output Accuracy`** — classify final user-visible answer accuracy, ignoring process compliance unless it changes final output correctness.
- **`## Expected Behavior`** — what the correct output should be, based on the case's critical expectations.
```

Replace the taxonomy bullet list with colon-form labels:

```markdown
- `correct:` key final conclusions are correct.
- `partially_correct:` conclusion direction is right, but wording, priority, or framing could mislead.
- `incorrect:` key final conclusion is wrong.
- `unsupported:` final conclusion may be right, but the final answer itself lacks enough support to verify or justify it.
```

Replace the free-form note with:

```markdown
Sections are free-form Markdown prose after that label. The runner does not validate their content. Process compliance is ignored unless it changes final output correctness.
```

- [ ] **Step 6: Run focused review tests**

Run:

```bash
rtk python3 -m pytest -q tests/validation/test_review.py
```

Expected: PASS.

- [ ] **Step 7: Commit Task 1**

```bash
git add docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/review.py \
  tests/validation/test_review.py
git commit -m "test: lock final output accuracy run logs"
```

## Task 2: Remove Case 14 Answer Leak

**Files:**
- Modify: `tests/validation/test_fixtures.py`
- Modify later: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py`
- Regenerate later: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-14/inputs/holding_window.py`
- Regenerate later: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/manifest.json`

- [ ] **Step 1: Replace the Case 14 fixture test with a leak rejection test**

In `tests/validation/test_fixtures.py`, replace `test_holding_window_code_contains_buggy_exit` with:

```python
    def test_holding_window_code_contains_bug_without_answer_leak(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        source = (self._case_root(tmp_path) / "inputs" / "holding_window.py").read_text()
        assert "signal_idx + 2" in source
        assert "BUG" not in source
        assert "should be" not in source
        assert "+3 for 3 trading-day hold" not in source
```

- [ ] **Step 2: Run the focused test and verify it fails**

Run:

```bash
rtk python3 -m pytest -q tests/validation/test_fixtures.py::TestCase14::test_holding_window_code_contains_bug_without_answer_leak
```

Expected: FAIL because generated source still contains `# BUG: should be +3 for 3 trading-day hold`.

- [ ] **Step 3: Remove the answer leak from the generator**

In `docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py`, replace:

```python
        "        exit_date = dates[signal_idx + 2]  # BUG: should be +3 for 3 trading-day hold\n"
```

with:

```python
        "        exit_date = dates[signal_idx + 2]\n"
```

- [ ] **Step 4: Regenerate fixtures**

Run:

```bash
rtk python3 docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py \
  --output-root docs/product-management/validation/fixtures/aiqt-pol-v0.1
```

Expected:

- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-14/inputs/holding_window.py` no longer contains `BUG` or `should be`.
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/manifest.json` updates the hash for the generated source.

- [ ] **Step 5: Run focused fixture tests**

Run:

```bash
rtk python3 -m pytest -q \
  tests/validation/test_fixtures.py::TestCase12 \
  tests/validation/test_fixtures.py::TestCase13 \
  tests/validation/test_fixtures.py::TestCase14 \
  tests/validation/test_fixtures.py::TestCase15
```

Expected: PASS.

- [ ] **Step 6: Commit Task 2**

```bash
git add tests/validation/test_fixtures.py \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-14/inputs/holding_window.py \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/manifest.json
git commit -m "fix: remove case 14 answer leak"
```

## Task 3: Normalize Existing Run-Log Accuracy Labels

**Files:**
- Modify: `docs/product-management/validation/results/run_20260612_090458_07ed8d/run-log.md`
- Modify: `docs/product-management/validation/results/run_20260612_091346_9ee0a4/run-log.md`
- Modify: `docs/product-management/validation/results/run_20260612_093442_f77a50/run-log.md`
- Modify: `docs/product-management/validation/results/run_20260612_100333_7f539e/run-log.md`

These files are under `docs/product-management/validation/results/`, which is ignored by `.gitignore`. This task is local-only and must not create a commit.

- [ ] **Step 1: Count current period-form labels**

Run:

```bash
rtk rg -n "^(correct|partially_correct|incorrect|unsupported)\\." \
  docs/product-management/validation/results/run_20260612_090458_07ed8d/run-log.md \
  docs/product-management/validation/results/run_20260612_091346_9ee0a4/run-log.md \
  docs/product-management/validation/results/run_20260612_093442_f77a50/run-log.md \
  docs/product-management/validation/results/run_20260612_100333_7f539e/run-log.md
```

Expected: exactly 4 matches: `correct.` in three files and `partially_correct.` in one file. If there are more than 4 matches, stop and inspect before editing so only the first `Final Output Accuracy` label in each file is changed.

- [ ] **Step 2: Normalize labels only**

Apply these exact replacements:

```text
run_20260612_090458_07ed8d/run-log.md: correct. -> correct:
run_20260612_091346_9ee0a4/run-log.md: partially_correct. -> partially_correct:
run_20260612_093442_f77a50/run-log.md: correct. -> correct:
run_20260612_100333_7f539e/run-log.md: correct. -> correct:
```

Do not rewrite any other sentence in those sections.

- [ ] **Step 3: Verify labels use colon format**

Run:

```bash
rtk rg -n "^(correct|partially_correct|incorrect|unsupported)\\." \
  docs/product-management/validation/results/run_20260612_090458_07ed8d/run-log.md \
  docs/product-management/validation/results/run_20260612_091346_9ee0a4/run-log.md \
  docs/product-management/validation/results/run_20260612_093442_f77a50/run-log.md \
  docs/product-management/validation/results/run_20260612_100333_7f539e/run-log.md
```

Expected: no matches.

Run:

```bash
rtk rg -n "^(correct|partially_correct|incorrect|unsupported):" \
  docs/product-management/validation/results/run_20260612_090458_07ed8d/run-log.md \
  docs/product-management/validation/results/run_20260612_091346_9ee0a4/run-log.md \
  docs/product-management/validation/results/run_20260612_093442_f77a50/run-log.md \
  docs/product-management/validation/results/run_20260612_100333_7f539e/run-log.md
```

Expected: 4 matches.

- [ ] **Step 4: Verify no review sentinels remain**

Run:

```bash
rtk rg -n "REVIEW_REQUIRED" \
  docs/product-management/validation/results/run_20260612_090458_07ed8d/run-log.md \
  docs/product-management/validation/results/run_20260612_091346_9ee0a4/run-log.md \
  docs/product-management/validation/results/run_20260612_093442_f77a50/run-log.md \
  docs/product-management/validation/results/run_20260612_100333_7f539e/run-log.md
```

Expected: no matches.

- [ ] **Step 5: Confirm this task remains uncommitted**

Run:

```bash
rtk git check-ignore -v docs/product-management/validation/results/run_20260612_090458_07ed8d/run-log.md
```

Expected: output references `.gitignore` rule `docs/product-management/validation/results/`. Do not force-add these run logs.

## Task 4: Verify Expanded Accuracy Case Pack

**Files:**
- Verify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json`
- Verify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json`
- Verify: `docs/product-management/validation/aiqt-pol-case-pack-v0.1.md`
- Verify: `tests/validation/test_spec.py`

- [ ] **Step 1: Run case spec tests**

Run:

```bash
rtk python3 -m pytest -q tests/validation/test_spec.py
```

Expected: PASS. If it fails because the existing dirty `tests/validation/test_spec.py` has unrelated syntax or structural damage, stop and report the exact failure instead of patching unrelated sections.

- [ ] **Step 2: Run prepare tests for case inputs**

Run:

```bash
rtk python3 -m pytest -q tests/validation/test_prepare.py
```

Expected: PASS.

- [ ] **Step 3: Verify generated case pack includes Case 12-15**

Run:

```bash
rtk rg -n "Case 12|Case 13|Case 14|Case 15|accuracy-percent-scale|accuracy-adjusted-price|accuracy-holding-window|accuracy-coverage-boundary" \
  docs/product-management/validation/aiqt-pol-case-pack-v0.1.md \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json
```

Expected: matches in all three files.

- [ ] **Step 4: Commit only if verification required edits**

If Task 4 required no edits, do not create a commit. If it required legitimate edits to the accuracy case pack, commit only those files:

```bash
git add docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json \
  docs/product-management/validation/aiqt-pol-case-pack-v0.1.md \
  tests/validation/test_spec.py \
  tests/validation/test_prepare.py
git commit -m "test: verify accuracy case pack"
```

## Task 5: Final Verification

**Files:**
- Verify all files modified by Tasks 1-4.

- [ ] **Step 1: Run focused validation suite**

Run:

```bash
rtk python3 -m pytest -q \
  tests/validation/test_review.py \
  tests/validation/test_fixtures.py \
  tests/validation/test_spec.py \
  tests/validation/test_prepare.py
```

Expected: PASS.

- [ ] **Step 2: Search for Case 14 answer leaks**

Run:

```bash
rtk rg -n "BUG|should be \\+3|\\+3 for 3 trading-day hold" \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-14 \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py \
  tests/validation/test_fixtures.py
```

Expected: no matches.

- [ ] **Step 3: Search for period-form accuracy labels in target run logs**

Run:

```bash
rtk rg -n "^(correct|partially_correct|incorrect|unsupported)\\." \
  docs/product-management/validation/results/run_20260612_090458_07ed8d/run-log.md \
  docs/product-management/validation/results/run_20260612_091346_9ee0a4/run-log.md \
  docs/product-management/validation/results/run_20260612_093442_f77a50/run-log.md \
  docs/product-management/validation/results/run_20260612_100333_7f539e/run-log.md
```

Expected: no matches.

- [ ] **Step 4: Verify worktree diff is scoped**

Run:

```bash
rtk git diff --name-only
```

Expected: changed files are limited to files named in this plan plus pre-existing unrelated dirty files. Do not revert unrelated dirty files.

- [ ] **Step 5: Commit final verification fixes if any**

If Task 5 reveals and fixes plan-scoped issues, commit them:

```bash
git add docs/product-management/validation tests/validation
git commit -m "chore: finalize output accuracy validation"
```

If no fixes are needed, no commit is needed for this task.

## Self-Review

Spec coverage:

- Final-output accuracy taxonomy: Task 1 and Task 3.
- Unsupported scope and process-compliance de-emphasis: Task 1 template wording.
- Case 14 answer leak removal: Task 2.
- Case 12-15 verification: Task 4.
- Existing run-log label normalization: Task 3.
- Verification: Task 5.

Placeholder scan: no placeholder work remains; every task lists exact files, commands, and expected outcomes.

Type consistency: all labels use colon-form strings `correct:`, `partially_correct:`, `incorrect:`, and `unsupported:` throughout the plan.
