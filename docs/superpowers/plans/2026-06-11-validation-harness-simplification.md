# Validation Harness Simplification Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove objective-check product gates, archive reviewer-only oracle evidence, and accept both conversation-style and date-style transcript exports.

**Architecture:** Keep the harness as a small evidence collector. `spec.py` owns the case contract, `fixtures.py` owns fixture integrity and safe oracle loading, `archive.py` owns transcript discovery and staged evidence creation, and `review.py` renders the evidence mapping without interpreting it. Product judgment remains outside deterministic harness code.

**Tech Stack:** Python 3.12, pathlib, json, shutil, jsonschema, PyYAML, pytest, Markdown

---

## File Structure

- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json`: remove all 16 empty `objective_checks` fields.
- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json`: remove the objective-check case property and required field.
- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/spec.py`: remove objective-check ID validation and generated rendering.
- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/fixtures.py`: retain fixture validation, add safe oracle path resolution, wrap invalid JSON, and remove objective-check machinery.
- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/archive.py`: extend transcript matching, archive oracle and artifacts, remove objective-check execution, and build the complete evidence mapping.
- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/review.py`: stop requiring `failed_objective_check_ids` when rendering new logs.
- Modify `tests/validation/test_spec.py`: cover the reduced case contract and renderer.
- Modify `tests/validation/test_fixtures.py`: delete objective-check tests and cover oracle path/loading behavior.
- Modify `tests/validation/test_archive.py`: cover transcript grammar, evidence archival, conditional keys, and atomic failures.
- Modify `tests/validation/test_review.py`: cover the reduced machine front matter.
- Modify `tests/validation/test_runner_cli.py`: cover the full oracle-backed evaluate/submit lifecycle.
- Modify `docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md`: replace automated-check language with reviewer evidence semantics.
- Modify `docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md`: document the new evidence mapping.
- Modify `docs/product-management/validation/aiqt-pol-case-pack-v0.1.md`: document both accepted transcript filename families.
- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/README.md`: update operator workflow and evidence behavior.
- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md`: update operator responsibilities and evidence tree.

Do not modify or stage the pre-existing untracked file
`docs/superpowers/plans/2026-06-10-aiqt-pol-run-log-simplification.md`.

### Task 1: Remove Objective Checks from the Case Contract

**Files:**
- Modify: `tests/validation/test_spec.py:19-31`
- Modify: `tests/validation/test_spec.py:204-256`
- Modify: `tests/validation/test_spec.py:262-292`
- Modify: `tests/validation/test_spec.py:435-454`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json:33-103`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/spec.py:35-38`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/spec.py:89-105`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/spec.py:130-171`

- [ ] **Step 1: Write tests for the reduced schema**

Remove `"objective_checks": []` from `MINIMAL_CASE` and `_document_for_case`.
Replace `test_duplicate_objective_check_ids_rejected` with:

```python
def test_legacy_objective_checks_field_is_rejected(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    minimal_cases_document["cases"][0]["objective_checks"] = []
    write_case_files(tmp_path, minimal_cases_document)

    with pytest.raises(SpecError, match="Additional properties"):
        load_case_document(tmp_path)
```

Update `test_generated_block_has_no_routing_section`:

```python
def test_generated_block_has_no_routing_or_objective_check_section(
    minimal_cases_document: dict[str, object],
) -> None:
    block = render_generated_block(minimal_cases_document["cases"][0])
    assert "**Variants:**" not in block
    assert "target_agent" not in block
    assert "**Objective Checks:**" not in block
```

Remove `"objective_checks": []` from
`test_render_generated_block_output`.

- [ ] **Step 2: Run the focused schema tests and verify failure**

Run:

```bash
rtk pytest -q tests/validation/test_spec.py
```

Expected: FAIL because `cases.schema.json` still requires
`objective_checks`, and the old property is still accepted.

- [ ] **Step 3: Remove objective checks from the schema and checked-in cases**

In `cases.schema.json`, change the case required list to:

```json
"required": [
  "id", "title", "group", "level", "scenario", "attribution",
  "initial_prompt", "fixed_follow_ups",
  "fixture", "critical_expectation_ids"
]
```

Delete the complete `properties.objective_checks` block.

Delete every exact case fragment from `cases.json`:

```json
,
"objective_checks": []
```

Preserve all other case data and ordering. Do not run the fixture generator or
rewrite `manifest.json`; neither `cases.json` nor `cases.schema.json` is a
manifest fixture entry.

- [ ] **Step 4: Remove objective-check logic from `spec.py`**

Change `_ID_KEY_MAP` to:

```python
_ID_KEY_MAP: dict[str, str] = {
    "fixed_follow_ups": "follow_up_id",
}
```

Delete:

```python
_check_unique_ids(cases, "objective_checks", "objective check id")
```

Delete the renderer block:

```python
checks = case.get("objective_checks", [])
if checks:
    parts.append("**Objective Checks:**")
    for ch in checks:
        parts.append(f"- `{ch['check_id']}`: {ch['description']}")
    parts.append("")
```

- [ ] **Step 5: Run the focused schema tests**

Run:

```bash
rtk pytest -q tests/validation/test_spec.py
```

Expected: PASS.

- [ ] **Step 6: Verify no case contract residue remains**

Run:

```bash
rtk rg -n "objective_checks|Objective Checks" \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/spec.py \
  tests/validation/test_spec.py
```

Expected: only the intentional legacy-field rejection test references
`objective_checks`; no production or checked-in case references remain.

- [ ] **Step 7: Commit the case contract change**

```bash
rtk git add \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/spec.py \
  tests/validation/test_spec.py
rtk git commit -m "refactor(validation): remove objective check schema"
```

### Task 2: Add Safe Oracle Resolution and Loading

**Files:**
- Modify: `tests/validation/test_fixtures.py:483-567`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/fixtures.py:329-337`

- [ ] **Step 1: Add oracle helper tests beside existing fixture tests**

Extend the existing harness import to include `resolve_oracle_path`. Tests use
only the public `FixtureError` contract:

```python
from harness.errors import FixtureError
from harness.fixtures import (
    load_oracle,
    resolve_oracle_path,
    run_objective_check,
    run_objective_checks,
    verify_fixtures,
)
```

Replace `TestMissingOracle` with:

```python
class TestOracleHelpers:
    def test_resolve_oracle_path_returns_safe_existing_file(
        self,
        tmp_path: Path,
    ) -> None:
        oracle = tmp_path / "oracle" / "case.json"
        oracle.parent.mkdir()
        oracle.write_text('{"expected": 1}', encoding="utf-8")

        assert resolve_oracle_path(tmp_path, "oracle/case.json") == oracle

    def test_missing_oracle_file_fails(self, tmp_path: Path) -> None:
        with pytest.raises(FixtureError, match="oracle file not found"):
            resolve_oracle_path(tmp_path, "oracle/case.json")

    def test_escaping_oracle_path_fails(self, tmp_path: Path) -> None:
        with pytest.raises(FixtureError, match="oracle path rejected") as exc:
            resolve_oracle_path(tmp_path, "../oracle.json")

        assert exc.value.details["path"] == "../oracle.json"

    def test_load_oracle_returns_mapping(self, tmp_path: Path) -> None:
        oracle = tmp_path / "oracle.json"
        oracle.write_text('{"expected": 1}', encoding="utf-8")

        assert load_oracle(tmp_path, "oracle.json") == {"expected": 1}

    def test_invalid_oracle_json_is_fixture_error(
        self,
        tmp_path: Path,
    ) -> None:
        oracle = tmp_path / "oracle.json"
        oracle.write_text("{invalid", encoding="utf-8")

        with pytest.raises(FixtureError, match="invalid oracle JSON") as exc:
            load_oracle(tmp_path, "oracle.json")

        assert exc.value.details["path"] == "oracle.json"
```

- [ ] **Step 2: Run the oracle tests and verify failure**

Run:

```bash
rtk pytest -q tests/validation/test_fixtures.py::TestOracleHelpers
```

Expected: collection or test FAIL because `resolve_oracle_path` does not exist
and invalid JSON is not wrapped as `FixtureError`.

- [ ] **Step 3: Implement `resolve_oracle_path` and wrapped loading**

Replace the existing `load_oracle` implementation with:

```python
def resolve_oracle_path(case_root: Path, relative_path: str) -> Path:
    """Resolve an existing oracle file within one case root."""
    try:
        oracle_path = resolve_within(case_root, relative_path)
    except SafetyError as exc:
        raise FixtureError(
            f"oracle path rejected: {relative_path}",
            details={"path": relative_path, "reason": str(exc)},
        ) from exc
    if not oracle_path.is_file():
        raise FixtureError(
            f"oracle file not found: {relative_path}",
            details={"path": relative_path},
        )
    return oracle_path


def load_oracle(case_root: Path, relative_path: str) -> dict[str, object]:
    """Load and validate an oracle JSON file."""
    oracle_path = resolve_oracle_path(case_root, relative_path)
    try:
        return json.loads(oracle_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise FixtureError(
            f"invalid oracle JSON: {relative_path}",
            details={"path": relative_path},
        ) from exc
```

Keep `SafetyError` imported in `fixtures.py` because the resolver catches and
wraps it. Later objective-check cleanup must not remove this import.

- [ ] **Step 4: Run fixture tests**

Run:

```bash
rtk pytest -q tests/validation/test_fixtures.py
```

Expected: PASS.

- [ ] **Step 5: Commit the oracle helper API**

```bash
rtk git add \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/fixtures.py \
  tests/validation/test_fixtures.py
rtk git commit -m "feat(validation): resolve oracle paths safely"
```

### Task 3: Extend Transcript Filename Matching

**Files:**
- Modify: `tests/validation/test_archive.py:35-60`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/archive.py:70-92`

- [ ] **Step 1: Replace transcript discovery tests with the full grammar**

Use:

```python
def test_find_transcript_rejects_zero_files_with_accepted_patterns(
    tmp_path: Path,
) -> None:
    with pytest.raises(ArchiveError) as exc:
        find_transcript(tmp_path)

    message = str(exc.value)
    assert "conversation-*.txt" in message
    assert "20YY-M-D*.txt" in message


@pytest.mark.parametrize(
    "name",
    [
        "conversation-export.txt",
        "conversation-.txt",
        "2026-06-08.txt",
        "2026-6-8-session.txt",
        "2026-99-99.txt",
    ],
)
def test_find_transcript_accepts_supported_names(
    tmp_path: Path,
    name: str,
) -> None:
    transcript = tmp_path / name
    transcript.write_text("conversation", encoding="utf-8")

    assert find_transcript(tmp_path) == transcript


@pytest.mark.parametrize(
    "name",
    [
        "conversation-export.md",
        "26-6-8.txt",
        "2026-6.txt",
        "notes.txt",
    ],
)
def test_find_transcript_ignores_unsupported_names(
    tmp_path: Path,
    name: str,
) -> None:
    (tmp_path / name).write_text("not a transcript", encoding="utf-8")

    with pytest.raises(ArchiveError, match="no transcript"):
        find_transcript(tmp_path)


def test_find_transcript_does_not_search_recursively(
    tmp_path: Path,
) -> None:
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "2026-6-8.txt").write_text("nested", encoding="utf-8")

    with pytest.raises(ArchiveError, match="no transcript"):
        find_transcript(tmp_path)


def test_find_transcript_rejects_multiple_families(
    tmp_path: Path,
) -> None:
    for name in ("conversation-a.txt", "2026-6-8.txt"):
        (tmp_path / name).write_text(name, encoding="utf-8")

    with pytest.raises(ArchiveError) as exc:
        find_transcript(tmp_path)

    assert exc.value.details["candidates"] == [
        "2026-6-8.txt",
        "conversation-a.txt",
    ]
```

The implementation scans each root `*.txt` file once, so no separate
same-path de-duplication test is needed; one-pass filtering makes duplicate
insertion impossible by construction.

- [ ] **Step 2: Run transcript tests and verify failure**

Run:

```bash
rtk pytest -q tests/validation/test_archive.py -k find_transcript
```

Expected: date-style acceptance and dual-pattern error tests FAIL.

- [ ] **Step 3: Implement one-pass root-level matching**

Add beside `_MODEL_RE`:

```python
_DATE_TRANSCRIPT_RE = re.compile(
    r"^20[0-9]{2}-[0-9]{1,2}-[0-9]{1,2}.*\.txt$"
)
_TRANSCRIPT_PATTERNS = ("conversation-*.txt", "20YY-M-D*.txt")
```

Replace `find_transcript` with:

```python
def find_transcript(workspace: Path) -> Path:
    """Find exactly one accepted transcript in the workspace root."""
    candidates = sorted(
        (
            path
            for path in workspace.glob("*.txt")
            if path.is_file()
            and (
                path.match("conversation-*.txt")
                or _DATE_TRANSCRIPT_RE.fullmatch(path.name)
            )
        ),
        key=lambda path: path.name,
    )
    accepted = ", ".join(_TRANSCRIPT_PATTERNS)
    if not candidates:
        raise ArchiveError(
            f"no transcript found; accepted patterns: {accepted}"
        )
    if len(candidates) > 1:
        raise ArchiveError(
            f"multiple transcripts found; keep exactly one matching: {accepted}",
            details={"candidates": [path.name for path in candidates]},
        )
    return candidates[0]
```

- [ ] **Step 4: Run transcript tests**

Run:

```bash
rtk pytest -q tests/validation/test_archive.py -k find_transcript
```

Expected: PASS.

- [ ] **Step 5: Commit transcript matching**

```bash
rtk git add \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/archive.py \
  tests/validation/test_archive.py
rtk git commit -m "feat(validation): accept dated transcripts"
```

### Task 4: Archive Reviewer Evidence Without Product Gates

**Files:**
- Modify: `tests/validation/test_archive.py:81-201`
- Modify: `tests/validation/test_review.py:29-90`
- Modify: `tests/validation/test_runner_cli.py:109-162`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/archive.py:4-319`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/review.py:32-53`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/fixtures.py:1-404`

- [ ] **Step 1: Add archive assertions for the complete evidence mapping**

Add `import yaml` to `test_archive.py`. Extend
`test_evaluate_archives_workspace_and_prefills_review`:

```python
    run_log = (
        context.result_root / "run-log.md"
    ).read_text(encoding="utf-8")
    front_matter = yaml.safe_load(run_log.split("---", 2)[1])
    assert front_matter["evidence"] == {
        "transcript": "evidence/transcript.txt",
        "workspace": "evidence/workspace",
        "environment": "evidence/environment.json",
        "fixture_validation": "evidence/fixture-validation.json",
        "oracle": "evidence/oracle.json",
    }
    assert "failed_objective_check_ids" not in front_matter
    assert not (
        context.result_root / "evidence/objective-checks.json"
    ).exists()
```

Because `_context` uses `case-02`, assert oracle bytes match the fixture:

```python
    archived_oracle = context.result_root / "evidence/oracle.json"
    source_oracle = harness_root / "cases/case-02/oracle/case.json"
    assert archived_oracle.read_bytes() == source_oracle.read_bytes()
```

- [ ] **Step 2: Add conditional artifact and no-oracle tests**

Add:

```python
def test_evaluate_adds_artifact_key_when_aiqt_exists(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = _context(tmp_path)
    (context.workspace / "conversation-test.txt").write_text("conversation")
    (context.workspace / ".aiqt").mkdir()

    evaluate_run(context, harness_root)

    log = (context.result_root / "run-log.md").read_text(encoding="utf-8")
    front_matter = yaml.safe_load(log.split("---", 2)[1])
    assert front_matter["evidence"]["artifacts"] == "evidence/artifacts"
    assert (context.result_root / "evidence/artifacts").is_dir()


def test_evaluate_omits_oracle_and_artifacts_when_absent(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = create_run_context(
        case_id="case-01",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    (context.result_root / "baseline.json").write_text(
        json.dumps({"model": "glm5.1", "plugins": {}}),
        encoding="utf-8",
    )
    (context.workspace / "conversation-test.txt").write_text("conversation")

    evaluate_run(context, harness_root)

    log = (context.result_root / "run-log.md").read_text(encoding="utf-8")
    evidence = yaml.safe_load(log.split("---", 2)[1])["evidence"]
    assert "oracle" not in evidence
    assert "artifacts" not in evidence
```

- [ ] **Step 3: Add atomic invalid-oracle coverage**

Copy the fixture pack to a temporary root so the checked-in fixture is not
modified:

```python
def test_evaluate_invalid_oracle_json_preserves_prepared_state(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    fixture_root = tmp_path / "fixtures"
    shutil.copytree(harness_root, fixture_root)
    oracle = fixture_root / "cases/case-02/oracle/case.json"
    oracle.write_text("{invalid", encoding="utf-8")
    context = _context(tmp_path)
    (context.workspace / "conversation-test.txt").write_text("conversation")

    with pytest.raises(FixtureError, match="invalid oracle JSON"):
        evaluate_run(context, fixture_root)

    assert read_run_state(context)["phase"] == "prepared"
    assert not (context.result_root / "evidence").exists()
    assert not (context.result_root / "run-log.md").exists()
```

Import `FixtureError` from `harness.errors`.

- [ ] **Step 4: Update review tests for the reduced front matter**

Delete from `_draft`:

```python
"failed_objective_check_ids": [],
```

Change the draft assertions to:

```python
    assert "critical_expectations:" in content
    assert "failed_objective_check_ids:" not in content
    assert "baseline_drift: false" in content
```

Keep all finalization and legacy-extra-field compatibility tests unchanged.

- [ ] **Step 5: Update the CLI end-to-end case to use an oracle**

In `test_single_run_evaluate_submit_end_to_end`, change:

```python
case_id="case-01",
```

to:

```python
case_id="case-02",
```

After `evaluate_run`, parse front matter and assert:

```python
    front_matter = yaml.safe_load(content.split("---", 2)[1])
    assert front_matter["evidence"]["oracle"] == "evidence/oracle.json"
    assert front_matter["evidence"]["environment"] == (
        "evidence/environment.json"
    )
    assert "objective_checks" not in front_matter["evidence"]
    assert "failed_objective_check_ids" not in front_matter
```

After submit, assert:

```python
    assert (context.result_root / "evidence/oracle.json").is_file()
    assert not (
        context.result_root / "evidence/objective-checks.json"
    ).exists()
```

Add `import yaml` at the test module top if absent.

- [ ] **Step 6: Run the new archive/review/E2E tests and verify failure**

Run:

```bash
rtk pytest -q \
  tests/validation/test_archive.py \
  tests/validation/test_review.py \
  tests/validation/test_runner_cli.py
```

Expected: FAIL because objective checks still run, oracle is not archived,
`environment` is absent from the mapping, and review still requires
`failed_objective_check_ids`.

- [ ] **Step 7: Rename the artifact copy helper and return whether it copied**

Replace the helper with:

```python
def _copy_artifacts(workspace: Path, evidence: Path) -> bool:
    """Copy the complete .aiqt directory when present."""
    source = workspace / ".aiqt"
    if not source.is_dir():
        return False
    shutil.copytree(source, evidence / "artifacts", symlinks=False)
    return True
```

Use:

```python
artifacts_copied = _copy_artifacts(context.workspace, evidence)
```

The boolean controls only whether `evidence.artifacts` is listed; it does not
judge artifact content.

- [ ] **Step 8: Replace objective-check execution with oracle validation and copy**

Remove:

- `import os`
- the `oracle = None` block
- `run_objective_checks` import and call
- `checks`
- `objective-checks.json` creation

Use the safe source path, validate JSON without reserializing it, then copy the
original bytes:

```python
    oracle_archived = False
    oracle_file = case["fixture"].get("oracle_file")
    if oracle_file:
        from harness.fixtures import resolve_oracle_path

        case_root = fixture_root / "cases" / context.case_id
        oracle_path = resolve_oracle_path(case_root, oracle_file)
        try:
            json.loads(oracle_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise FixtureError(
                f"invalid oracle JSON: {oracle_file}",
                details={"path": oracle_file},
            ) from exc
        shutil.copy2(oracle_path, evidence / "oracle.json")
        oracle_archived = True
```

Import `FixtureError` at module scope beside `ArchiveError` and `StateError`.
This resolves containment once and preserves source bytes.

- [ ] **Step 9: Build one explicit evidence mapping**

Before `write_run_log_draft`, construct:

```python
    evidence_paths: dict[str, str] = {
        "transcript": "evidence/transcript.txt",
        "workspace": "evidence/workspace",
        "environment": "evidence/environment.json",
        "fixture_validation": "evidence/fixture-validation.json",
    }
    if artifacts_copied:
        evidence_paths["artifacts"] = "evidence/artifacts"
    if oracle_archived:
        evidence_paths["oracle"] = "evidence/oracle.json"
```

Pass:

```python
"evidence": evidence_paths,
```

Delete `failed_objective_check_ids` from the draft payload.

- [ ] **Step 10: Remove the run-log field**

Delete from `_build_front_matter` in `review.py`:

```python
"failed_objective_check_ids": evidence[
    "failed_objective_check_ids"
],
```

Do not change `_validate_run_log`; it must continue checking only
`case_id`, `run_id`, non-empty `evidence`, and the sentinel.

- [ ] **Step 11: Delete objective-check code and tests with the final caller**

In `fixtures.py`, delete:

- `import importlib`
- `_EVIDENCE_SUBDIR`
- `_validate_artifact_path`
- `_resolve_artifact`
- `_numeric`
- all seven `_check_*` handlers
- `_CHECK_TYPES`
- `run_objective_check`
- `run_objective_checks`

Keep `csv`, `json`, `Path`, `Any`, `FixtureError`, `SafetyError`,
`resolve_within`, `sha256_file`, `resolve_oracle_path`, `load_oracle`, and
`verify_fixtures`.
Update the module docstring to:

```python
"""Fixture integrity verification and oracle loading."""
```

In `test_fixtures.py`, delete:

- `run_objective_check` and `run_objective_checks` imports
- `_make_evidence_csv`
- `_make_evidence_json`
- every objective-check test class from `TestHashDrift` through
  `TestRunObjectiveChecks`

Keep fixture regeneration, row-count, extra-file, oracle helper, and
`TestVerifyFixtures` tests.

Ensure `fixtures.py` contains only fixture integrity and oracle helpers, then
run:

```bash
rtk rg -n \
  "run_objective_check|run_objective_checks|_CHECK_TYPES|failed_objective_check_ids|objective-checks.json|import os" \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness \
  tests/validation
```

Expected: no active-code matches. A legacy compatibility test may include a
literal legacy field; inspect and retain only if it explicitly verifies old
run-log acceptance.

- [ ] **Step 12: Run focused validation tests**

Run:

```bash
rtk pytest -q \
  tests/validation/test_fixtures.py \
  tests/validation/test_archive.py \
  tests/validation/test_review.py \
  tests/validation/test_runner_cli.py
```

Expected: PASS.

- [ ] **Step 13: Commit the evidence collector change**

```bash
rtk git add \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/archive.py \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/fixtures.py \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/review.py \
  tests/validation/test_fixtures.py \
  tests/validation/test_archive.py \
  tests/validation/test_review.py \
  tests/validation/test_runner_cli.py
rtk git commit -m "refactor(validation): archive reviewer evidence"
```

### Task 5: Align Validation Documentation

**Files:**
- Modify: `docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md`
- Modify: `docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md`
- Modify: `docs/product-management/validation/aiqt-pol-case-pack-v0.1.md`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/README.md`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md`

- [ ] **Step 1: Update the run-log template evidence contract**

Replace the machine evidence example with:

```yaml
evidence:
  transcript: evidence/transcript.txt
  workspace: evidence/workspace
  environment: evidence/environment.json
  fixture_validation: evidence/fixture-validation.json
  artifacts: evidence/artifacts  # present only when .aiqt exists
  oracle: evidence/oracle.json   # present only for oracle-backed cases
```

Delete `failed_objective_check_ids` and all objective-check field reference
rows. State that oracle is reviewer-only reference material and is not compared
automatically.

- [ ] **Step 2: Update operator transcript instructions**

In the case pack, README, and test instructions, replace
`conversation-*.txt`-only language with:

```text
Export exactly one root-level transcript matching either
`conversation-*.txt` or `20YY-M-D*.txt`. Month and day may use one or two
digits. The runner validates filename shape only, does not search
subdirectories, and never chooses the newest file.
```

- [ ] **Step 3: Update evidence workflow documentation**

In the exploratory design, README, and test instructions:

- Replace “runs objective checks” with “archives evidence for independent
  review.”
- Remove `failed_objective_check_ids`, objective-check result files, numeric
  tolerance gates, and automated pass/fail implications.
- Explain that deterministic oracle files are copied only during `evaluate` to
  `evidence/oracle.json`, never into the prepared agent workspace.
- Keep fixture integrity validation as a harness implementation concern.
- Show `environment.json` in the run-log evidence mapping.
- Mark `artifacts` and `oracle` as conditional evidence.

- [ ] **Step 4: Run documentation residue scans**

Run:

```bash
rtk rg -n \
  "objective[_ -]checks|objective-checks|failed_objective_check_ids|客观检查|数值 Oracle" \
  docs/product-management/validation
```

Expected: no active workflow references. Historical design references outside
the active validation docs may remain only when explicitly marked superseded.

Run:

```bash
rtk rg -n "conversation-\\*\\.txt|20YY-M-D\\*\\.txt|environment\\.json|oracle\\.json" \
  docs/product-management/validation
```

Expected: all operator docs mention both transcript families; run-log/evidence
docs mention environment and conditional oracle evidence.

- [ ] **Step 5: Commit documentation**

```bash
rtk git add \
  docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md \
  docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md \
  docs/product-management/validation/aiqt-pol-case-pack-v0.1.md \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/README.md \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md
rtk git commit -m "docs(validation): document evidence-only review"
```

### Task 6: Full Verification and Drift Audit

**Files:**
- Verify: all files changed in Tasks 1-5

- [ ] **Step 1: Run the complete validation test suite**

Run:

```bash
rtk pytest -q tests/validation
```

Expected: PASS.

- [ ] **Step 2: Run fixture integrity and checked-in case loading explicitly**

Run:

```bash
rtk pytest -q \
  tests/validation/test_fixtures.py::TestVerifyFixtures \
  tests/validation/test_spec.py::test_checked_in_document_contains_stable_case_ids
```

Expected: PASS with all 16 case IDs and valid fixture manifest.

- [ ] **Step 3: Run production residue scans**

Run:

```bash
rtk rg -n \
  "run_objective_check|run_objective_checks|_CHECK_TYPES|_copy_artifacts_for_objective_checks|failed_objective_check_ids|objective-checks.json" \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json
```

Expected: no matches.

Run:

```bash
rtk rg -n "^import os$" \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/archive.py
```

Expected: no matches.

- [ ] **Step 4: Verify generated case-pack rendering behavior**

The repository has no standalone checked-in case-pack render command. Run the
renderer and check-mode tests directly:

```bash
rtk pytest -q tests/validation/test_spec.py \
  -k "render or check_mode"
```

Expected: PASS. Generated blocks contain no objective-check section, manual
sections remain intact, and check mode detects no drift after rendering.

- [ ] **Step 5: Verify only intended files changed**

Run:

```bash
rtk git status --short
rtk git diff --check
rtk git diff --stat HEAD~4..HEAD
```

Expected:

- No whitespace errors.
- The pre-existing untracked
  `docs/superpowers/plans/2026-06-10-aiqt-pol-run-log-simplification.md`
  remains untracked and unmodified.
- No primitive schema, plugin agent, artifact-store, generated fixture data, or
  manifest files changed.

- [ ] **Step 6: Commit any verification-only corrections**

Only if verification exposed a defect and required a correction:

```bash
rtk git add \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json \
  tests/validation \
  docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md \
  docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md \
  docs/product-management/validation/aiqt-pol-case-pack-v0.1.md \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/README.md \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md
rtk git commit -m "fix(validation): close harness verification gaps"
```

If no correction was needed, do not create an empty commit.
