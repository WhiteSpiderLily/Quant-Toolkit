# Ponytail Shrink Cleanup Design

## Problem

The ponytail audit found a small set of low-risk code surfaces that add more structure than their current usage needs:

- duplicated atomic write mechanics between JSON and text fixture helpers;
- a single-use `_new_run_id()` helper in the PoL validation harness;
- a single-use `print_human()` helper in the doctor CLI;
- an unused `PROVIDER_NAMES` constant in `data.providers`.

The goal is surgical line reduction without changing runtime behavior, generated resources, validation semantics, or provider dispatch.

## Goals

- Remove duplicate atomic write implementation in the PoL fixture harness.
- Remove single-use helpers where inlining is clearer.
- Delete the unused provider name constant.
- Preserve existing public behavior for CLI output, fixture state, run IDs, and package imports.
- Add only tests that lock behavior touched by the cleanup.

## Non-Goals

- Do not edit generated bundle resources.
- Do not refactor provider selection or introduce a provider registry.
- Do not change PoL fixture phases, run-state shape, marker behavior, or file layout.
- Do not change doctor JSON output or platform/dependency detection.
- Do not broaden cleanup into unrelated dead code or formatting changes.

## Current Facts

- `atomic_write_json()` and `atomic_write_text()` both create a parent directory, write through a process-scoped temp file, replace the target, and unlink the temp file on failure.
- `atomic_write_text()` has multiple callers in the PoL validation harness and should remain the canonical text write API.
- `_new_run_id()` is called only once, by `create_run_context()`.
- `print_human()` is called only once, by `run(json_output=False)`.
- `PROVIDER_NAMES` has no runtime, test, skill, README, or architecture consumer. The only non-definition reference is a historical planning snapshot.
- Architecture docs describe providers as explicit adapters selected by CLI calls, not a registry driven by `PROVIDER_NAMES`.

## Design

### Fixture Atomic Writes

Keep `atomic_write_text(path, content)` as the canonical implementation.

Change `atomic_write_json(path, payload)` to only serialize the payload, append the trailing newline, and delegate to `atomic_write_text()`.

This removes the duplicated mkdir/temp/replace/cleanup block without adding a new helper or symbol.

### Run ID Creation

Inline run ID creation in `create_run_context()`:

- compute the UTC timestamp with the existing `%Y%m%d_%H%M%S` format;
- append `secrets.token_hex(3)`;
- keep the resulting `run_<stamp>_<token>` format unchanged.

Remove `_new_run_id()`.

### Doctor Human Output

Inline the human-readable output branch inside `run(json_output=False)`.

Keep output text unchanged:

- `AIQT: ...`
- `Python: ...`
- `Runtime registry: ...`
- one line per dependency using `ok` or `missing`.

Remove `print_human()`.

### Provider Names Constant

Delete `PROVIDER_NAMES` from `src/ai_quant_toolkit/data/providers/__init__.py`.

Leave `__init__.py` as a package marker if needed, but do not leave an unused `from __future__ import annotations` in an otherwise empty file.

Rationale:

- package is pre-1.0;
- no `__all__` exposes this constant as a supported API;
- the constant is not a dispatch table or registry;
- no repo runtime/test/skill consumer exists;
- keeping it would preserve a dead public surface.

## Tests

Update `tests/validation/test_io.py`:

- import `atomic_write_text`;
- extend the existing atomic write test to write raw text and assert the exact file content;
- keep the JSON write and `sha256_file()` assertions.

Update `tests/test_doctor.py`:

- add a text-mode `doctor` smoke test;
- assert `AIQT:`, `Python:`, and `Runtime registry:` appear;
- assert at least one dependency line contains `: ok` or `: missing`.

No new tests are needed for `_new_run_id()` because existing run-context tests already assert the state and path behavior that consume the ID.

## Verification

Run:

```bash
pytest tests/validation/test_io.py tests/validation/test_run.py tests/test_doctor.py
rg -n "_new_run_id|print_human\\(|PROVIDER_NAMES" docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness src tests
```

Expected results:

- pytest command passes;
- grep command returns no matches.

## Risks

- Deleting `PROVIDER_NAMES` can break an external import, but current evidence shows no repo consumer and no configured remote dependency surface.
- Inlining `print_human()` can accidentally change human CLI output; the new smoke test guards the visible text shape.
- Delegating JSON writes to text writes changes call layering but not file content, temp file behavior, or failure cleanup.

