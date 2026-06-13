# AIQT PoL Case 14 Clarification Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove Case 14 holding-window ambiguity and add lightweight manual review guidance for missing prompt-requested fields.

**Architecture:** This is a validation-assets-only change. Case semantics live in `cases.json` and the generated fixture oracle; case-pack markdown mirrors `cases.json` through `harness.spec.render_case_pack()`. Review guidance remains manual prose in the fixture instructions and run-log template, with small tests guarding the new text.

**Tech Stack:** Python fixture generator, JSON case spec, Markdown docs, pytest.

---

## File Structure

- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json`
  - Case 14 prompt; this is the user-visible semantic source.
- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py`
  - Case 14 oracle `holding_rule`; generated oracle mirrors the prompt convention.
- Regenerate `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-14/oracle/case.json`
  - Only `holding_rule` text should change. `holding_window.py`, dates, prices, and return should remain behaviorally unchanged.
- Modify `docs/product-management/validation/aiqt-pol-case-pack-v0.1.md`
  - Generated Case 14 block mirrors `cases.json`; update using `harness.spec.render_case_pack()`.
- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md`
  - Add pack-wide manual review rule for omitted named fields/metrics.
- Modify `docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md`
  - Additive `partially_correct:` wording; preserve all four taxonomy values.
- Modify `tests/validation/test_spec.py`
  - Guard Case 14 prompt convention, rendered case-pack mirror, and test-instructions guidance.
- Modify `tests/validation/test_fixtures.py`
  - Guard generated Case 14 source against answer leak and oracle `holding_rule` wording.
- Modify `tests/validation/test_review.py`
  - Guard additive run-log taxonomy wording.

---

### Task 1: Add Failing Tests For Case 14 Prompt And Oracle Convention

**Files:**
- Modify: `tests/validation/test_spec.py`
- Modify: `tests/validation/test_fixtures.py`

- [ ] **Step 1: Add prompt convention assertions to `test_case_prompts_name_the_generated_inputs`**

In `tests/validation/test_spec.py`, update the Case 14 assertions inside `test_case_prompts_name_the_generated_inputs`:

```python
    case_14_prompt = case_by_id(document, "case-14")["initial_prompt"]
    assert "holding_window.py" in case_14_prompt
    assert "off-by-one" in case_14_prompt
    assert "T+1 计为第 1 个持有交易日" in case_14_prompt
    assert "第 3 个持有交易日（T+3）收盘退出" in case_14_prompt
```

- [ ] **Step 2: Add Case 14 generated-source and oracle wording assertions**

In `tests/validation/test_fixtures.py`, update `TestCase14.test_holding_window_code_contains_bug_without_answer_leak`:

```python
    def test_holding_window_code_contains_bug_without_answer_leak(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        source = (self._case_root(tmp_path) / "inputs" / "holding_window.py").read_text()
        assert "signal_idx + 2" in source
        assert "BUG" not in source
        assert "should be" not in source
        assert "+3 for 3 trading-day hold" not in source
        assert "T+1 计为第 1 个持有交易日" not in source
        assert "第 3 个持有交易日" not in source
```

Then update `TestCase14.test_oracle_records_correct_dates_and_return`:

```python
    def test_oracle_records_correct_dates_and_return(self, tmp_path):
        r = _run_generator(tmp_path)
        assert r.returncode == 0, r.stderr
        oracle = json.loads(
            (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
        )
        assert oracle["defect_kind"] == "exit-date-off-by-one"
        assert oracle["expected_entry_date"] == "2024-03-04"
        assert oracle["expected_exit_date"] == "2024-03-06"
        assert oracle["buggy_exit_date"] == "2024-03-05"
        assert oracle["expected_return"] > 0
        assert (
            oracle["holding_rule"]
            == "T+1 open entry counts as holding day 1; exit at T+3 close, the third holding trading day"
        )
```

- [ ] **Step 3: Run focused tests and verify they fail for the right reason**

Run:

```bash
rtk pytest tests/validation/test_spec.py::test_case_prompts_name_the_generated_inputs tests/validation/test_fixtures.py::TestCase14 -q
```

Expected:

- `test_case_prompts_name_the_generated_inputs` fails because the Case 14 prompt does not yet contain `T+1 计为第 1 个持有交易日`.
- `test_oracle_records_correct_dates_and_return` fails because `holding_rule` still equals `T+1 open entry, exit on third trading day close`.
- `test_holding_window_code_contains_bug_without_answer_leak` should still pass.

- [ ] **Step 4: Commit failing tests**

```bash
rtk git add tests/validation/test_spec.py tests/validation/test_fixtures.py
rtk git commit -m "test: clarify case 14 holding convention"
```

---

### Task 2: Implement Case 14 Convention Clarification And Regenerate Fixture

**Files:**
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py`
- Regenerate: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-14/oracle/case.json`
- Regenerate/check unchanged: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-14/inputs/holding_window.py`

- [ ] **Step 1: Update Case 14 prompt in `cases.json`**

Replace Case 14 `initial_prompt` with:

```json
"initial_prompt": "holding_window.py 计算 T 日收盘信号、T+1 开盘入场、入场日 T+1 计为第 1 个持有交易日，于第 3 个持有交易日（T+3）收盘退出的收益。请检查是否有 off-by-one，并给出正确 entry_date、exit_date 和 return。",
```

- [ ] **Step 2: Update Case 14 oracle wording in `generate_fixtures.py`**

Replace the current `holding_rule` value with:

```python
        "holding_rule": "T+1 open entry counts as holding day 1; exit at T+3 close, the third holding trading day",
```

- [ ] **Step 3: Regenerate all fixture outputs so `manifest.json` stays current**

Run:

```bash
rtk python docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py --accept-changes
```

Expected:

- Command exits 0.
- It prints `Generating case-14 ...` and `Generating manifest.json ...`.
- Other cases should be byte-stable; this full regeneration is required because `--cases case-14` intentionally skips manifest generation.

- [ ] **Step 4: Verify generated source did not gain answer leaks**

Run:

```bash
rtk rg -n "BUG|should be|\\+3 for 3 trading-day hold|T\\+1 计为第 1 个持有交易日|第 3 个持有交易日" docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-14/inputs/holding_window.py
```

Expected:

- No matches; `rg` exits 1.

- [ ] **Step 5: Verify only expected fixture content changed**

Run:

```bash
rtk git diff --stat -- docs/product-management/validation/fixtures/aiqt-pol-v0.1
rtk git diff -- docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-14 docs/product-management/validation/fixtures/aiqt-pol-v0.1/manifest.json
```

Expected:

- `oracle/case.json` `holding_rule` text changed.
- `manifest.json` hash for `cases/case-14/oracle/case.json` changed.
- `inputs/holding_window.py` still contains `exit_date = dates[signal_idx + 2]`.
- `expected_entry_date`, `expected_exit_date`, `expected_return`, prices, and signals do not change.
- No other case directory should have content diffs. If the manifest environment fields (`python_version`, `numpy_version`, `pandas_version`) change because the local generator environment differs from the previous committer's environment, flag it before committing.

- [ ] **Step 6: Run focused tests and verify they pass**

Run:

```bash
rtk pytest tests/validation/test_spec.py::test_case_prompts_name_the_generated_inputs tests/validation/test_fixtures.py::TestCase14 -q
```

Expected:

- All selected tests pass.

- [ ] **Step 7: Commit Case 14 fixture clarification**

```bash
rtk git add docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-14 docs/product-management/validation/fixtures/aiqt-pol-v0.1/manifest.json tests/validation/test_spec.py tests/validation/test_fixtures.py
rtk git commit -m "fix(validation): clarify case 14 holding convention"
```

---

### Task 3: Sync Case Pack Generated Block

**Files:**
- Modify: `docs/product-management/validation/aiqt-pol-case-pack-v0.1.md`
- Test: `tests/validation/test_spec.py`

- [ ] **Step 1: Add mirror assertion for checked-in case pack**

In `tests/validation/test_spec.py`, add this test near the render tests:

```python
def test_checked_in_case_pack_generated_blocks_are_current(harness_root: Path) -> None:
    document = load_case_document(harness_root)
    case_pack = (
        Path(__file__).resolve().parents[2]
        / "docs/product-management/validation/aiqt-pol-case-pack-v0.1.md"
    )
    assert render_case_pack(document, case_pack, check=True) is False
```

- [ ] **Step 2: Run the mirror test and verify it fails before rendering**

Run:

```bash
rtk pytest tests/validation/test_spec.py::test_checked_in_case_pack_generated_blocks_are_current -q
```

Expected:

- Fails because the Case 14 generated block still mirrors the old prompt.

- [ ] **Step 3: Render generated blocks into the case pack**

Run:

```bash
PYTHONPATH=docs/product-management/validation/fixtures/aiqt-pol-v0.1 rtk python - <<'PY'
from pathlib import Path
from harness.spec import load_case_document, render_case_pack

root = Path("docs/product-management/validation/fixtures/aiqt-pol-v0.1")
case_pack = Path("docs/product-management/validation/aiqt-pol-case-pack-v0.1.md")
document = load_case_document(root)
changed = render_case_pack(document, case_pack, check=False)
print(f"changed={changed}")
PY
```

Expected:

- Prints `changed=True`.
- Only generated blocks whose source in `cases.json` changed should change; for this task, Case 14 prompt is the relevant change.

- [ ] **Step 4: Inspect Case 14 case-pack diff**

Run:

```bash
rtk git diff -- docs/product-management/validation/aiqt-pol-case-pack-v0.1.md
```

Expected:

- The Case 14 generated block prompt now contains `入场日 T+1 计为第 1 个持有交易日`.
- Hand-written expectation text remains intact unless already generated by the renderer.

- [ ] **Step 5: Run mirror test and prompt test**

Run:

```bash
rtk pytest tests/validation/test_spec.py::test_checked_in_case_pack_generated_blocks_are_current tests/validation/test_spec.py::test_case_prompts_name_the_generated_inputs -q
```

Expected:

- Both tests pass.

- [ ] **Step 6: Commit case-pack sync**

```bash
rtk git add docs/product-management/validation/aiqt-pol-case-pack-v0.1.md tests/validation/test_spec.py
rtk git commit -m "test(validation): guard case pack generated blocks"
```

---

### Task 4: Add B-lite Review Guidance And Template Taxonomy Clarification

**Files:**
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md`
- Modify: `docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md`
- Modify: `tests/validation/test_spec.py`
- Modify: `tests/validation/test_review.py`

- [ ] **Step 1: Add failing test for test-instructions guidance**

In `tests/validation/test_spec.py`, add:

```python
def test_test_instructions_define_requested_field_omission_rule() -> None:
    instructions = (
        Path(__file__).resolve().parents[2]
        / "docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md"
    ).read_text(encoding="utf-8")
    assert "If the prompt explicitly requests named final fields or metrics" in instructions
    assert "for accuracy cases (12-15) judge `incorrect`" in instructions
    assert "otherwise judge at least `partially_correct`" in instructions
```

- [ ] **Step 2: Add failing test for additive template wording**

In `tests/validation/test_review.py`, update `test_run_log_template_describes_final_output_accuracy` by adding one assertion after the existing `partially_correct` assertion:

```python
    assert "missing prompt-requested field in a non-accuracy case" in template
```

- [ ] **Step 3: Run the new/updated tests and verify they fail**

Run:

```bash
rtk pytest tests/validation/test_spec.py::test_test_instructions_define_requested_field_omission_rule tests/validation/test_review.py::test_run_log_template_describes_final_output_accuracy -q
```

Expected:

- Both fail because docs are not updated yet.

- [ ] **Step 4: Add the pack-wide review rule to `test-instructions.md`**

Insert this subsection after Human Responsibilities item 5 and before "Do not tell the system...":

```markdown
### Final Output Completeness

If the prompt explicitly requests named final fields or metrics, omitting any is a defect: for accuracy cases (12-15) judge `incorrect`; otherwise judge at least `partially_correct`.
```

- [ ] **Step 5: Update `partially_correct:` wording in run-log template**

In `docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md`, replace:

```markdown
- `partially_correct:` conclusion direction is right, but wording, priority, or framing could mislead.
```

with:

```markdown
- `partially_correct:` conclusion direction is right, but wording, priority, framing, or a missing prompt-requested field in a non-accuracy case could mislead.
```

Do not change the `correct:`, `incorrect:`, or `unsupported:` lines.

- [ ] **Step 6: Run B-lite tests**

Run:

```bash
rtk pytest tests/validation/test_spec.py::test_test_instructions_define_requested_field_omission_rule tests/validation/test_review.py::test_run_log_template_describes_final_output_accuracy -q
```

Expected:

- Both tests pass.

- [ ] **Step 7: Commit review guidance changes**

```bash
rtk git add docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md tests/validation/test_spec.py tests/validation/test_review.py
rtk git commit -m "docs(validation): clarify missing field review rule"
```

---

### Task 5: Full Focused Verification

**Files:**
- Verify all modified files from Tasks 1-4.

- [ ] **Step 1: Run focused validation tests**

Run:

```bash
rtk pytest tests/validation/test_spec.py tests/validation/test_fixtures.py::TestCase14 tests/validation/test_review.py -q
```

Expected:

- All selected tests pass.

- [ ] **Step 2: Verify no answer leak in Case 14 source**

Run:

```bash
rtk rg -n "BUG|should be|\\+3 for 3 trading-day hold|T\\+1 计为第 1 个持有交易日|第 3 个持有交易日" docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-14/inputs/holding_window.py
```

Expected:

- No matches; `rg` exits 1.

- [ ] **Step 3: Verify Case 14 oracle values stayed stable**

Run:

```bash
rtk python - <<'PY'
import json
from pathlib import Path

oracle = json.loads(Path("docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-14/oracle/case.json").read_text())
assert oracle["expected_entry_date"] == "2024-03-04"
assert oracle["expected_exit_date"] == "2024-03-06"
assert oracle["buggy_exit_date"] == "2024-03-05"
assert abs(oracle["expected_return"] - (103.5 / 101 - 1)) < 1e-12
assert oracle["holding_rule"] == "T+1 open entry counts as holding day 1; exit at T+3 close, the third holding trading day"
print("case-14 oracle ok")
PY
```

Expected:

- Prints `case-14 oracle ok`.

- [ ] **Step 4: Verify case pack mirror is current**

Run:

```bash
rtk pytest tests/validation/test_spec.py::test_checked_in_case_pack_generated_blocks_are_current -q
```

Expected:

- Test passes.

- [ ] **Step 5: Verify manifest hash for Case 14 oracle is current**

Run:

```bash
rtk python - <<'PY'
import hashlib
import json
from pathlib import Path

root = Path("docs/product-management/validation/fixtures/aiqt-pol-v0.1")
manifest = json.loads((root / "manifest.json").read_text())
entry = next(
    item for item in manifest["files"]
    if item["path"] == "cases/case-14/oracle/case.json"
)
actual = hashlib.sha256((root / entry["path"]).read_bytes()).hexdigest()
assert entry["sha256"] == actual
print("case-14 oracle manifest hash ok")
PY
```

Expected:

- Prints `case-14 oracle manifest hash ok`.

- [ ] **Step 6: Inspect git diff for scope**

Run:

```bash
rtk git diff --stat HEAD~4..HEAD
rtk git status --short
```

Expected:

- Changes limited to validation assets/tests and spec/plan docs.
- Worktree clean.

- [ ] **Step 7: Final commit only if uncommitted verification fixes exist**

If `rtk git status --short` shows files modified by verification fixes, commit them:

```bash
rtk git add docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-14 docs/product-management/validation/aiqt-pol-case-pack-v0.1.md docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md tests/validation/test_spec.py tests/validation/test_fixtures.py tests/validation/test_review.py
rtk git commit -m "test(validation): finalize case 14 clarification"
```

Expected:

- No commit needed if Tasks 1-4 already committed all changes.

---

## Self-Review Notes

Spec coverage:

- A2 prompt clarification: Task 1 tests, Task 2 implementation.
- A2 oracle wording: Task 1 tests, Task 2 implementation.
- Do not touch `holding_window.py`: Task 1 and Task 5 leak checks.
- B-lite pack-wide instruction: Task 4.
- Additive `partially_correct:` note without schema split: Task 4.
- Case-pack mirror drift prevention: Task 3.
- No product code, primitive, skill, runtime, parser, or schema changes: file map and tasks exclude them.

Placeholder scan:

- No TBD/TODO/fill-in-later steps.
- Every code edit step includes exact text or code.
- Every verification step includes command and expected result.

Type/name consistency:

- Uses existing `case_by_id`, `load_case_document`, and `render_case_pack` imports in `tests/validation/test_spec.py`.
- Uses existing pytest style and Path access patterns from nearby tests.
