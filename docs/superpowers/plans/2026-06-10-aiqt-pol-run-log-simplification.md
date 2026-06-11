# AIQT PoL Run-Log Simplification Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Reduce AIQT PoL run-log editing to replacing two Markdown `REVIEW_REQUIRED` sentinels while preserving machine evidence and run lifecycle safety.

**Architecture:** `evaluate` writes machine-only YAML front matter plus two free-form Markdown sections. `submit` validates the reserved sentinel is absent and checks only minimum machine identity (`case_id`, `run_id`, `evidence`); it does not parse Markdown or classify run outcomes. Existing completed logs with legacy human YAML fields remain accepted and preserved.

**Tech Stack:** Python 3.12, PyYAML, pytest, Markdown documentation

---

## File Structure

- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/review.py`: generate machine-only run logs and perform minimum submit validation.
- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/archive.py`: stop supplying removed human fields.
- Modify `tests/validation/test_review.py`: cover draft shape, sentinel validation, machine identity, legacy compatibility, and lifecycle.
- Modify `tests/validation/test_runner_cli.py`: make the end-to-end operator edit replace only two body sentinels.
- Modify `docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md`: document the machine-only front matter and two body edits.
- Delete `docs/product-management/validation/aiqt-pol-defect-severity-v0.1.md`: remove obsolete status taxonomy.
- Modify `docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md`: remove status, severity, and structured rerun rules.
- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md`: describe the two required edits and minimum submit checks.
- Modify `docs/superpowers/specs/2026-06-09-aiqt-pol-single-runner-design.md`: supersede old human-field and selected-status validation behavior.

### Task 1: Simplify Run-Log Draft and Validation

**Files:**
- Modify: `tests/validation/test_review.py:28-169`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/review.py:21-183`

- [ ] **Step 1: Replace the test draft fixture with machine-only evidence**

Change `_draft` so its evidence dictionary contains only machine fields:

```python
def _draft(context):
    evidence = {
        "case_id": context.case_id,
        "run_id": context.run_id,
        "host": "claude-code",
        "expected_model": context.model,
        "observed_model": context.model,
        "model_match": True,
        "python_path": str(context.python_path),
        "enabled_bundles": {
            "aiqt-signal-researcher": {
                "version": "0.1.1",
                "scope": "user",
                "enabled": True,
            },
            "aiqt-strategy-builder": {
                "version": "0.1.1",
                "scope": "user",
                "enabled": True,
            },
        },
        "prepared_at": "2026-06-09T00:00:00Z",
        "evaluated_at": "2026-06-09T00:01:00Z",
        "critical_expectations": ["artifact-evidence"],
        "failed_objective_check_ids": [],
        "evidence": {"transcript": "evidence/transcript.txt"},
        "baseline_drift": False,
        "user_home_paths": [],
    }
    return write_run_log_draft(context.result_root, evidence)


def _complete(log: Path) -> None:
    content = log.read_text(encoding="utf-8")
    content = content.replace(
        "## Observed Behavior\n\nREVIEW_REQUIRED",
        "## Observed Behavior\n\nAgent produced the requested evidence.",
    )
    content = content.replace(
        "## Expected Behavior\n\nREVIEW_REQUIRED",
        "## Expected Behavior\n\nAgent should produce the requested evidence.",
    )
    log.write_text(content, encoding="utf-8")
```

- [ ] **Step 2: Write failing tests for the new draft format**

Add tests asserting machine facts remain, human YAML fields disappear, the
status line disappears, and exactly two sentinels remain:

```python
def test_draft_contains_machine_facts_and_two_body_sentinels(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    log = _draft(context)
    content = log.read_text(encoding="utf-8")

    assert "critical_expectations:" in content
    assert "failed_objective_check_ids:" in content
    assert "baseline_drift: false" in content
    assert "\nstatus:" not in content
    assert "\nobserved_behavior:" not in content
    assert "\nexpected_behavior:" not in content
    assert "\nreviewer_observation:" not in content
    assert "\nexecution_observation:" not in content
    assert "**Status:**" not in content
    assert content.count("REVIEW_REQUIRED") == 2
```

- [ ] **Step 3: Write failing tests for minimal validation**

Replace status-dependent tests with these cases:

```python
def test_finalize_accepts_completed_body_without_status(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    log = _draft(context)
    _complete(log)

    finalize_run(context)

    assert read_run_state(context)["phase"] == "finalized"


def test_finalize_rejects_invalid_front_matter(tmp_path: Path) -> None:
    context = _context(tmp_path)
    log = _draft(context)
    _complete(log)
    log.write_text("---\ncase_id: [\n---\nbody\n", encoding="utf-8")

    with pytest.raises(StateError, match="front matter"):
        finalize_run(context)


def test_finalize_rejects_missing_front_matter(tmp_path: Path) -> None:
    context = _context(tmp_path)
    log = _draft(context)
    log.write_text("completed body without front matter\n", encoding="utf-8")

    with pytest.raises(StateError, match="mapping"):
        finalize_run(context)


def test_finalize_rejects_non_mapping_front_matter(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    log = _draft(context)
    log.write_text("---\n- item\n---\ncompleted body\n", encoding="utf-8")

    with pytest.raises(StateError, match="mapping"):
        finalize_run(context)


@pytest.mark.parametrize("missing_field", ["case_id", "run_id", "evidence"])
def test_finalize_requires_minimum_machine_identity(
    tmp_path: Path,
    missing_field: str,
) -> None:
    context = _context(tmp_path)
    log = _draft(context)
    _complete(log)
    content = log.read_text(encoding="utf-8")
    front_matter = content.split("---", 2)[1]
    data = yaml.safe_load(front_matter)
    data.pop(missing_field)
    body = content.split("---", 2)[2]
    log.write_text(
        f"---\n{yaml.safe_dump(data, sort_keys=False)}---{body}",
        encoding="utf-8",
    )

    with pytest.raises(StateError, match=missing_field):
        finalize_run(context)


def test_finalize_accepts_and_preserves_legacy_human_fields(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    log = _draft(context)
    _complete(log)
    content = log.read_text(encoding="utf-8")
    data = yaml.safe_load(content.split("---", 2)[1])
    data.update(
        {
            "status": "defect-found",
            "observed_behavior": "legacy observed",
            "expected_behavior": "legacy expected",
            "reviewer_observation": {"reviewer_invoked": "no"},
        }
    )
    body = content.split("---", 2)[2]
    log.write_text(
        f"---\n{yaml.safe_dump(data, sort_keys=False)}---{body}",
        encoding="utf-8",
    )

    finalize_run(context)

    finalized = log.read_text(encoding="utf-8")
    assert "status: defect-found" in finalized
    assert "observed_behavior: legacy observed" in finalized
```

Add `import yaml` to `tests/validation/test_review.py`.

- [ ] **Step 4: Run focused tests to verify they fail**

Run:

```bash
rtk pytest -q tests/validation/test_review.py
```

Expected: failures show current drafts still contain human YAML fields and
current finalization still requires `status`.

- [ ] **Step 5: Implement machine-only draft generation**

Change `_build_front_matter` to:

```python
def _build_front_matter(evidence: dict[str, object]) -> str:
    """Build YAML front matter from machine-generated evidence."""
    fields = {
        "case_id": evidence["case_id"],
        "run_id": evidence["run_id"],
        "host": evidence["host"],
        "expected_model": evidence["expected_model"],
        "observed_model": evidence["observed_model"],
        "model_match": evidence["model_match"],
        "python_path": evidence["python_path"],
        "enabled_bundles": evidence["enabled_bundles"],
        "prepared_at": evidence["prepared_at"],
        "evaluated_at": evidence["evaluated_at"],
        "critical_expectations": evidence["critical_expectations"],
        "evidence": evidence["evidence"],
        "failed_objective_check_ids": evidence[
            "failed_objective_check_ids"
        ],
        "baseline_drift": evidence["baseline_drift"],
        "user_home_paths": evidence["user_home_paths"],
    }
    return yaml.safe_dump(fields, sort_keys=False, allow_unicode=True)
```

Change the body portion of `write_run_log_draft` to:

```python
case_id = evidence.get("case_id", "")
run_id = evidence.get("run_id", "")

lines = [
    "---",
    front_matter.rstrip("\n"),
    "---",
    "",
    f"# Run Log: {run_id}",
    "",
    f"**Case:** {case_id}",
    "",
    "## Observed Behavior",
    "",
    "REVIEW_REQUIRED",
    "",
    "## Expected Behavior",
    "",
    "REVIEW_REQUIRED",
    "",
]
```

- [ ] **Step 6: Implement minimum front-matter validation**

Keep `_parse_front_matter` unchanged. Replace `_validate_human_review` with:

```python
def _validate_run_log(
    content: str,
    front_matter: Any,
) -> None:
    """Validate completion sentinel and minimum machine identity."""
    if "REVIEW_REQUIRED" in content:
        raise StateError("run log still contains REVIEW_REQUIRED")
    if not isinstance(front_matter, dict) or not front_matter:
        raise StateError("run log front matter missing or unparseable")
    for field in ("case_id", "run_id", "evidence"):
        if not front_matter.get(field):
            raise StateError(f"run log requires {field}")
```

Catch malformed YAML at the `finalize_run` boundary, then validate:

```python
try:
    front_matter = _parse_front_matter(content)
except yaml.YAMLError as exc:
    raise StateError("run log front matter missing or unparseable") from exc
_validate_run_log(content, front_matter)
```

- [ ] **Step 7: Update existing lifecycle tests to use `_complete`**

For `test_finalize_rejects_missing_transcript_evidence`,
`test_finalize_records_finalized_at`, and submit lifecycle tests, replace
status/behavior overrides with:

```python
log = _draft(context)
_complete(log)
```

Delete tests that require reviewer/execution sections, clean objective checks,
or qualitative defect fields. Keep transcript, phase, cleanup, retry, and
timestamp tests.

- [ ] **Step 8: Run focused tests**

Run:

```bash
rtk pytest -q tests/validation/test_review.py
```

Expected: all tests pass.

- [ ] **Step 9: Commit core validator change**

```bash
rtk git add \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/review.py \
  tests/validation/test_review.py
rtk git commit -m "refactor(validation): simplify run-log review"
```

### Task 2: Simplify Evaluate Output and End-to-End Editing

**Files:**
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/archive.py:258-303`
- Modify: `tests/validation/test_runner_cli.py:140-171`
- Test: `tests/validation/test_archive.py`

- [ ] **Step 1: Write the failing end-to-end expectation**

Replace the E2E run-log editing block with only the two body replacements:

```python
content = log.read_text(encoding="utf-8")
content = content.replace(
    "## Observed Behavior\n\nREVIEW_REQUIRED",
    "## Observed Behavior\n\nBehavior matched the Case expectations.",
)
content = content.replace(
    "## Expected Behavior\n\nREVIEW_REQUIRED",
    "## Expected Behavior\n\nBehavior should match the Case expectations.",
)
log.write_text(content, encoding="utf-8")
```

Before submission, add:

```python
assert content.count("REVIEW_REQUIRED") == 0
assert "\nstatus:" not in content
assert "\nreviewer_observation:" not in content
assert "\nexecution_observation:" not in content
```

- [ ] **Step 2: Run the E2E test to verify it fails**

Run:

```bash
rtk pytest -q tests/validation/test_runner_cli.py
```

Expected: submit fails because `archive.py` still emits nested
`REVIEW_REQUIRED` fields.

- [ ] **Step 3: Remove human fields from the archive draft input**

Delete these entries from the dictionary passed to `write_run_log_draft`:

```python
"status": "REVIEW_REQUIRED",
"observed_behavior": "REVIEW_REQUIRED",
"expected_behavior": "REVIEW_REQUIRED",
"reviewer_observation": {...},
"execution_observation": {...},
```

Keep these entries unchanged:

```python
"critical_expectations": case["critical_expectation_ids"],
"failed_objective_check_ids": [
    check["id"] for check in checks if not check["passed"]
],
"baseline_drift": model_match is False,
```

- [ ] **Step 4: Run archive and E2E tests**

Run:

```bash
rtk pytest -q \
  tests/validation/test_archive.py \
  tests/validation/test_runner_cli.py
```

Expected: all tests pass.

- [ ] **Step 5: Commit evaluate and E2E changes**

```bash
rtk git add \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/archive.py \
  tests/validation/test_runner_cli.py
rtk git commit -m "refactor(validation): emit minimal run logs"
```

### Task 3: Synchronize Current Documentation

**Files:**
- Modify: `docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md`
- Delete: `docs/product-management/validation/aiqt-pol-defect-severity-v0.1.md`
- Modify: `docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md:426-519`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md:5-50`
- Modify: `docs/superpowers/specs/2026-06-09-aiqt-pol-single-runner-design.md:350-410`

- [ ] **Step 1: Rewrite the run-log template**

Document machine-only YAML including:

```yaml
critical_expectations: []
failed_objective_check_ids: []
baseline_drift: true | false
```

Document this body:

```markdown
## Observed Behavior

REVIEW_REQUIRED

## Expected Behavior

REVIEW_REQUIRED
```

State that `submit` rejects any remaining sentinel, requires parseable front
matter with `case_id`, `run_id`, and `evidence`, and does not validate Markdown
content or a result taxonomy.

- [ ] **Step 2: Remove obsolete status and severity documentation**

Delete:

```text
docs/product-management/validation/aiqt-pol-defect-severity-v0.1.md
```

In `aiqt-pol-exploratory-defect-test-design-v0.1.md`:

- replace the human YAML section with the two Markdown sections;
- retain machine `critical_expectations`, failed check IDs, and baseline drift;
- remove status definitions and status-dependent requirements;
- remove the defect severity section;
- replace structured rerun classification with prose guidance that repeated
  runs are independent and observations belong in the two free-form sections;
- remove the deleted severity document from the directory tree and migration
  notes.

- [ ] **Step 3: Simplify operator instructions**

Change Human Responsibility 5 to:

```markdown
5. **Fill run-log.md.** Replace the `REVIEW_REQUIRED` text under
   `## Observed Behavior` and `## Expected Behavior`.
```

Change `submit` responsibilities to:

```markdown
- Validates that no `REVIEW_REQUIRED` sentinel remains in `run-log.md`.
- Validates minimum machine front matter and transcript evidence.
```

- [ ] **Step 4: Update the current single-runner design**

Replace the old human YAML example with the two Markdown sections. State that
the runner does not classify runs. Change `submit` validation bullets to:

```markdown
- `run-log.md` exists.
- No `REVIEW_REQUIRED` sentinel remains.
- YAML front matter is parseable and contains `case_id`, `run_id`, and
  `evidence`.
- `evidence/transcript.txt` exists.
- `run-state.json` exists.
- The run was evaluated.
```

Describe finalization as validating run-log completion and machine identity,
then recording `finalized_at`.

- [ ] **Step 5: Check current docs for stale taxonomy**

Run:

```bash
rtk rg -n \
  'status: REVIEW_REQUIRED|defect-found|anomaly-needs-rerun|reviewer_observation|execution_observation|required fields for the selected status|aiqt-pol-defect-severity-v0.1' \
  docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md \
  docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md \
  docs/superpowers/specs/2026-06-09-aiqt-pol-single-runner-design.md
```

Expected: no matches.

- [ ] **Step 6: Commit documentation synchronization**

```bash
rtk git add \
  docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md \
  docs/product-management/validation/aiqt-pol-defect-severity-v0.1.md \
  docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md \
  docs/superpowers/specs/2026-06-09-aiqt-pol-single-runner-design.md
rtk git commit -m "docs(validation): simplify run-log workflow"
```

### Task 4: Verify the Complete Change

**Files:**
- Verify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/review.py`
- Verify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/archive.py`
- Verify: `tests/validation/`
- Verify: current validation documentation

- [ ] **Step 1: Run validation tests**

Run:

```bash
rtk pytest -q tests/validation
```

Expected: all validation tests pass.

- [ ] **Step 2: Run public CLI tests**

Run:

```bash
rtk pytest -q tests/test_pol_cli.py
```

Expected: all CLI entry-point tests pass.

- [ ] **Step 3: Run the full test suite**

Run:

```bash
rtk pytest -q
```

Expected: all tests pass.

- [ ] **Step 4: Check formatting and stale current-doc references**

Run:

```bash
rtk git diff --check
rtk rg -n \
  'status: REVIEW_REQUIRED|required fields for the selected status|aiqt-pol-defect-severity-v0.1' \
  docs/product-management/validation \
  docs/superpowers/specs/2026-06-09-aiqt-pol-single-runner-design.md
```

Expected: `git diff --check` exits zero; search returns no current-document
matches. Historical campaign specs and plans may still contain superseded
taxonomy and are intentionally excluded.

- [ ] **Step 5: Inspect final diff**

Run:

```bash
rtk git status --short
rtk git diff --stat HEAD~3..HEAD
```

Expected: only planned harness, tests, and current documentation changed; no
runtime result artifacts or unrelated files appear.
