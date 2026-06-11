# Validation Harness Simplification and Transcript Matching Design

## Status

Approved for implementation planning on 2026-06-11.

## Goal

Simplify the AIQT PoL validation harness so it archives reproducible evidence
for independent human or LLM review without applying deterministic product
pass/fail gates. Extend transcript discovery to accept the two workspace export
filename families used by operators.

This design is limited to the validation harness, its case schema and data,
tests, and validation documentation. It does not change plugin agent
definitions, primitive schema disclosure, artifact-store semantics, or runtime
orchestration.

## Product Boundary

AIQT PoL is exploratory product-defect testing, not release certification.

The product-test flow remains:

```text
realistic user task
-> transcript + actual workspace/artifacts
-> independent LLM or human review
-> run-log with observed behavior, expected behavior, evidence, and defects
```

The harness prepares deterministic fixtures and archives facts. It does not
decide whether flexible LLM behavior is correct. Harness implementation tests
remain deterministic because they verify fixture preparation, path safety,
evidence archival, and lifecycle behavior rather than product quality.

## Chosen Approach

Remove the objective-check gate while retaining a small evidence collector.
The collector archives the transcript, workspace, artifacts, environment,
fixture validation, and reviewer-only oracle where available.

Rejected alternatives:

- Retaining disconnected objective-check code would leave dead product-gate
  machinery that could be mistaken for supported behavior.
- Removing fixture validation and oracle evidence would make runs less
  reproducible and force reviewers to depend on mutable external files.
- Adding a generic reviewer-reference registry would introduce an abstraction
  for a single current reference type.

## Objective-Check Removal

Remove the complete objective-check mechanism and its product pass/fail
semantics:

- Remove `objective_checks` from every case in `cases.json`.
- Remove `objective_checks` from the required fields and properties in
  `cases.schema.json`.
- Keep `additionalProperties: false`; an old case document containing
  `objective_checks` must be rejected rather than silently ignored.
- Remove the `objective_checks` ID mapping, uniqueness validation, and generated
  Markdown rendering from `harness/spec.py`.
- Remove all objective-check handlers, dispatch, runners, path helpers, numeric
  helpers, and constants from `harness/fixtures.py`.
- Remove objective-check execution and oracle-as-check-input behavior from
  `evaluate_run`.
- Remove the resulting unused `os` import from `harness/archive.py`.
- Stop creating `evidence/objective-checks.json`.
- Remove `failed_objective_check_ids` and
  `evidence.objective_checks` from new run logs.
- Remove objective-check-specific tests and documentation.

Do not replace this mechanism with mechanical checks, artifact gates, hash
gates, state gates, or another renamed product result.

Fixture integrity validation remains. It verifies the checked-in fixture pack,
not the quality of an agent run.

## Transcript Discovery

### Accepted Names

Search only regular `.txt` files directly under the workspace root. Do not
search recursively.

Accept either filename family:

```text
conversation-*.txt
20YY-M-D*.txt
```

The date-style filename uses this exact shape:

```regex
^20[0-9]{2}-[0-9]{1,2}-[0-9]{1,2}.*\.txt$
```

This validates filename shape only. It does not parse a calendar date.
Therefore:

- `2026-6-8.txt` is accepted.
- `2026-06-08-export.txt` is accepted.
- `2026-99-99.txt` is accepted.
- `26-6-8.txt` is rejected.
- `2026-6.txt` is rejected.
- `conversation-.txt` is accepted because it matches the published glob.

### Candidate Rules

1. Collect regular files matching `conversation-*.txt`.
2. Collect regular `*.txt` files whose names match the date-style regex.
3. De-duplicate by path and sort by filename for deterministic errors.
4. Require exactly one candidate.
5. On zero candidates, fail with both accepted filename families in the error.
6. On multiple candidates, fail and list every candidate filename.
7. Never choose the newest file or infer operator intent.

A symlink to a file can appear during discovery, but the existing workspace
symlink rejection still rejects the entire evaluation before archival.

The selected file is archived as `evidence/transcript.txt` and excluded from
`evidence/workspace`. Other non-matching `.txt` files remain ordinary workspace
evidence.

## Oracle Evidence

Oracle files are reviewer reference material, not product gates.

`start` must not copy an oracle into the prepared workspace because that would
expose expected answers to the tested agent. During `evaluate`, a case with
`fixture.oracle_file` archives the oracle at the fixed path:

```text
evidence/oracle.json
```

The source path is resolved through:

```python
resolve_oracle_path(case_root, relative_path) -> Path
```

This helper uses the existing containment check, requires an existing file, and
raises `FixtureError` for missing or rejected paths. `load_oracle` delegates
path resolution to this helper and remains responsible for JSON loading.

Before copying, `evaluate` validates that the oracle is valid JSON. Invalid JSON
is wrapped as `FixtureError` with the source path and original exception as its
cause. This preserves the previous parse validation instead of weakening it.

After validation, `shutil.copy2` copies the original bytes to
`evidence/oracle.json`. The harness must not reserialize the JSON because that
could change number rendering, encoding, or key order.

Cases without `oracle_file` do not create the file or an `evidence.oracle` key.
Oracle evidence participates in the existing secret scan and user-home-path
scan like every other archived file.

## Artifact Evidence

Rename `_copy_artifacts_for_objective_checks` to `_copy_artifacts`. Its behavior
remains a complete conditional copy of workspace `.aiqt` to:

```text
evidence/artifacts
```

If `.aiqt` exists, include `evidence.artifacts` even when the directory is
empty. If `.aiqt` does not exist, omit the directory and run-log key.

This archive is evidence for reviewers. It has no automatic result semantics.

## Evidence Contract

`evaluate_run` is the single producer of the run-log `evidence` mapping.
`review.py` passes that mapping through unchanged rather than rebuilding paths.

New runs use:

```yaml
evidence:
  transcript: evidence/transcript.txt
  workspace: evidence/workspace
  environment: evidence/environment.json
  fixture_validation: evidence/fixture-validation.json
  artifacts: evidence/artifacts
  oracle: evidence/oracle.json
```

The first four keys are always produced by a successful evaluation.
`artifacts` and `oracle` are conditional as described above.

The current implementation writes `evidence/environment.json` but omits its
path from the run-log evidence mapping. Adding the required `environment` key
is an explicit bug fix in this change, not only a documentation update.

New run logs do not contain:

```yaml
failed_objective_check_ids: []
evidence:
  objective_checks: evidence/objective-checks.json
```

`finalize_run` remains intentionally minimal. It verifies that no
`REVIEW_REQUIRED` sentinel remains and that front matter contains `case_id`,
`run_id`, and a non-empty `evidence` mapping. It does not validate individual
evidence keys or turn submission into an evidence completeness gate.

## Evaluation Data Flow

```text
prepared workspace
-> find exactly one accepted transcript
-> reject workspace symlinks
-> create staging/evidence
-> copy transcript to canonical path
-> copy remaining workspace
-> copy .aiqt when present
-> validate fixture pack
-> resolve and validate oracle when configured
-> copy oracle bytes to canonical path
-> write environment and fixture-validation evidence
-> build one evidence mapping
-> create run-log draft
-> scan all staging evidence for secrets and home paths
-> atomically promote evidence and run-log
-> transition run to evaluated
```

The existing model parsing, baseline comparison, secret scan, symlink
rejection, transcript hash, and lifecycle transitions remain unchanged.

## Errors and Atomicity

Transcript discovery, symlink checks, fixture or oracle validation, evidence
creation, and secret scanning all occur before final promotion.

If any step fails:

- The run remains in `prepared`.
- The operator workspace remains available for diagnosis and retry.
- No final `evidence` directory or `run-log.md` is promoted.
- Staging data remains governed by the existing failure behavior.

An invalid fixture-validation result remains evidence rather than an automatic
product failure. `start` normally catches fixture problems before a run, while
`evaluate` records the observed result for reviewer judgment.

Oracle path rejection, absence, or invalid JSON is a `FixtureError`; a
configured oracle does not silently degrade to no oracle.

Evaluation idempotence remains unchanged. Re-running `evaluate` for an already
evaluated run verifies the transcript hash and returns the existing result
without rebuilding evidence.

## Compatibility

Case documents containing the removed `objective_checks` field are not
backward-compatible and must fail schema validation. The checked-in case SSOT
is migrated in the same change.

Existing run logs remain compatible with finalization. Extra legacy fields such
as `failed_objective_check_ids` or `evidence.objective_checks` are preserved and
ignored by the minimal validator. Only newly generated logs omit them.

## Tests

### Archive Tests

Cover:

- One accepted `conversation-*.txt` transcript.
- One accepted date-style transcript with padded month/day.
- One accepted date-style transcript with one-digit month/day.
- Shape-only acceptance such as `2026-99-99.txt`.
- Rejection of near misses and nested matches.
- Zero-candidate error listing both accepted families.
- Multiple candidates across both families with deterministic names.
- De-duplication where a path could satisfy both collection mechanisms.
- Selected transcript exclusion from `evidence/workspace`.
- Preservation of unrelated non-matching `.txt` files in workspace evidence.
- Conditional artifact and oracle files and evidence keys.
- Required `environment` evidence key for the already-written
  `evidence/environment.json` file.
- Oracle invalid-JSON failure without final promotion.
- Existing secret, symlink, transcript-change, and idempotence behavior.

### Fixture Tests

Delete objective-check handler and batch-runner tests. Retain fixture
generation and integrity tests. Cover:

- Safe oracle path resolution.
- Missing oracle rejection.
- Escaping oracle path rejection.
- Valid oracle loading.
- Invalid oracle JSON wrapped as `FixtureError`.

### Specification Tests

Cover:

- Cases without `objective_checks` pass schema validation.
- Legacy `objective_checks` is rejected as an additional property.
- Objective-check uniqueness logic is absent.
- Generated case Markdown contains no Objective Checks section.
- Existing fixture path validation remains intact.

### Review Tests

Cover:

- New run-log front matter omits `failed_objective_check_ids`.
- The evidence mapping is passed through with required and conditional keys.
- Minimum finalization validation remains unchanged.
- Legacy extra run-log fields remain accepted and preserved.

### CLI End-to-End Tests

Update `tests/validation/test_runner_cli.py` so the full
`start -> evaluate -> submit` path:

- No longer expects `objective-checks.json` or
  `failed_objective_check_ids`.
- Verifies `evidence/oracle.json` and its run-log key for an oracle-backed case.
- Continues to verify the two Markdown review edits, finalization, cleanup, and
  submitted lifecycle.

## Documentation

Update the validation design, run-log template, fixture README, test
instructions, and case-pack operator instructions to:

- Describe exploratory evidence review rather than automated certification.
- List both accepted transcript filename families and exact-one behavior.
- Document `evidence/oracle.json` as reviewer-only reference material.
- Document conditional artifact and oracle evidence keys.
- Remove objective-check files, fields, workflow, and pass/fail language.

## Relationship to Existing Run-Log Simplification

The committed design
`docs/superpowers/specs/2026-06-10-aiqt-pol-run-log-simplification-design.md`
and its implementation remain authoritative for:

- Two free-form Markdown review sections.
- Machine-only front matter.
- Minimal finalization validation.
- Legacy human-field compatibility.

This design incrementally supersedes only its statements that retain:

- Objective checks.
- `failed_objective_check_ids`.
- `evidence.objective_checks`.
- An unchanged evidence-archival boundary.

The untracked
`docs/superpowers/plans/2026-06-10-aiqt-pol-run-log-simplification.md` is an
older implementation plan for already-completed work. It must remain untouched
and must not be included in this design commit. A separate implementation plan
will be created for this design.

## Non-Goals

- No plugin, agent, skill, or primitive schema changes.
- No generic reviewer-reference framework.
- No artifact selection or interpretation.
- No deterministic product result or release gate.
- No migration of historical run artifacts.
- No recursive transcript discovery.
- No calendar-date validation.
- No unrelated artifact-store or orchestrator changes.

## Success Criteria

- The case schema and all checked-in cases contain no objective-check field.
- No objective-check code, generated result, run-log field, test, or
  documentation remains in the active validation workflow.
- Fixture integrity validation and reviewer oracle evidence remain available.
- Every successful evaluation produces a self-contained evidence mapping.
- Exactly one accepted transcript archives successfully; zero or multiple
  candidates fail explicitly.
- One- and two-digit date components are accepted without calendar validation.
- Existing model parsing, secret scanning, symlink rejection, idempotence,
  evidence copying, and lifecycle behavior remain intact.
- Existing run logs can still be finalized.
