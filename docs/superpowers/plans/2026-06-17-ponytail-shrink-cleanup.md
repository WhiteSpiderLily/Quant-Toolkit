# Ponytail Shrink Cleanup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove small dead or duplicate code surfaces identified by the ponytail audit while preserving visible behavior.

**Architecture:** Keep existing module boundaries. `atomic_write_text()` remains the canonical atomic text writer, `atomic_write_json()` becomes a serialization wrapper, single-use helpers are inlined at their only call sites, and the unused provider constant is removed from the package marker file.

**Tech Stack:** Python 3.11, pathlib, json, pytest, existing AIQT CLI subprocess test helpers.

---

## File Structure

- Modify `tests/validation/test_io.py`: add direct coverage for `atomic_write_text()` alongside existing JSON atomic write coverage.
- Modify `tests/test_doctor.py`: add a text-mode doctor CLI smoke test for the human-readable output branch.
- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/io.py`: delegate JSON atomic writes to text atomic writes.
- Modify `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/run.py`: inline run ID creation in `create_run_context()` and remove `_new_run_id()`.
- Modify `src/ai_quant_toolkit/_doctor.py`: inline `print_human()` into `run()` and remove the helper.
- Modify `src/ai_quant_toolkit/data/providers/__init__.py`: remove `PROVIDER_NAMES` and the now-unused future import, leaving an empty package marker.

### Task 1: Add Behavior Locks

**Files:**
- Modify: `tests/validation/test_io.py`
- Modify: `tests/test_doctor.py`

- [ ] **Step 1: Extend atomic write tests**

In `tests/validation/test_io.py`, change the import:

```python
from harness.io import atomic_write_json, atomic_write_text, resolve_within, sha256_file
```

Replace `test_atomic_write_json_and_hash()` with:

```python
def test_atomic_write_json_text_and_hash(tmp_path: Path) -> None:
    json_path = tmp_path / "state.json"
    atomic_write_json(json_path, {"status": "prepared"})
    assert json.loads(json_path.read_text(encoding="utf-8")) == {"status": "prepared"}
    assert len(sha256_file(json_path)) == 64

    text_path = tmp_path / "raw.txt"
    atomic_write_text(text_path, "raw text")
    assert text_path.read_text(encoding="utf-8") == "raw text"

    assert not list(tmp_path.glob("*.tmp"))
```

- [ ] **Step 2: Run IO test**

Run:

```bash
pytest tests/validation/test_io.py -q
```

Expected: all tests pass. This is behavior-lock coverage for an upcoming refactor, not a failing test.

- [ ] **Step 3: Add doctor text-mode smoke test**

In `tests/test_doctor.py`, add this test after `run_cli()`:

```python
def test_doctor_text_output_smoke(tmp_path) -> None:
    env = os.environ.copy()
    env["HOME"] = str(tmp_path / "home")
    env["AIQT_HOME"] = str(tmp_path / "aiqt")

    result = run_cli(env, "doctor")

    assert result.returncode == 0, result.stderr
    assert "AIQT:" in result.stdout
    assert "Python:" in result.stdout
    assert "Runtime registry:" in result.stdout
    assert any(
        line.endswith(": ok") or line.endswith(": missing")
        for line in result.stdout.splitlines()
    )
```

- [ ] **Step 4: Run doctor tests**

Run:

```bash
pytest tests/test_doctor.py -q
```

Expected: all tests pass. This locks the current human-readable doctor output before inlining `print_human()`.

- [ ] **Step 5: Commit behavior locks**

Run:

```bash
git add tests/validation/test_io.py tests/test_doctor.py
git commit -m "test: lock ponytail cleanup behavior"
```

Expected: commit succeeds with only test files staged.

### Task 2: Apply Cleanup

**Files:**
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/io.py`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/run.py`
- Modify: `src/ai_quant_toolkit/_doctor.py`
- Modify: `src/ai_quant_toolkit/data/providers/__init__.py`

- [ ] **Step 1: Refactor `atomic_write_json()`**

In `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/io.py`, replace `atomic_write_json()` with:

```python
def atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    atomic_write_text(
        path,
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
    )
```

Keep `atomic_write_text()` unchanged. Keep the `os` import because `atomic_write_text()` still uses `os.getpid()`.

- [ ] **Step 2: Run IO test**

Run:

```bash
pytest tests/validation/test_io.py -q
```

Expected: all tests pass.

- [ ] **Step 3: Inline run ID creation**

In `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/run.py`, delete:

```python
def _new_run_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    return f"run_{stamp}_{secrets.token_hex(3)}"
```

Then replace:

```python
    run_id = _new_run_id()
```

with:

```python
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    run_id = f"run_{stamp}_{secrets.token_hex(3)}"
```

Keep `secrets`, `datetime`, and `timezone` imports because the inline code uses them.

- [ ] **Step 4: Run run-context tests**

Run:

```bash
pytest tests/validation/test_run.py -q
```

Expected: all tests pass.

- [ ] **Step 5: Inline doctor human output**

In `src/ai_quant_toolkit/_doctor.py`, delete:

```python
def print_human(data: dict[str, object]) -> None:
    print(f"AIQT: {data['python']['version']}")
    print(f"Python: {data['python']['executable']}")
    runtime = data["runtime_registry"]
    print(f"Runtime registry: {runtime['python'] or 'missing'}")
    deps = data["dependencies"]
    for name, ok in deps.items():
        print(f"{name}: {'ok' if ok else 'missing'}")
```

Then replace `run()` with:

```python
def run(json_output: bool = False) -> int:
    data = doctor_data()
    if json_output:
        print(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True))
    else:
        print(f"AIQT: {data['python']['version']}")
        print(f"Python: {data['python']['executable']}")
        runtime = data["runtime_registry"]
        print(f"Runtime registry: {runtime['python'] or 'missing'}")
        deps = data["dependencies"]
        for name, ok in deps.items():
            print(f"{name}: {'ok' if ok else 'missing'}")
    return 0
```

- [ ] **Step 6: Run doctor tests**

Run:

```bash
pytest tests/test_doctor.py -q
```

Expected: all tests pass.

- [ ] **Step 7: Remove unused provider constant**

Replace the entire contents of `src/ai_quant_toolkit/data/providers/__init__.py` with an empty file.

This removes:

```python
from __future__ import annotations

PROVIDER_NAMES = ("local-file", "akshare", "tushare", "mootdx")
```

- [ ] **Step 8: Check removed symbols**

Run:

```bash
rg -n "_new_run_id|print_human\\(|PROVIDER_NAMES" docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness src tests
```

Expected: no output.

- [ ] **Step 9: Run focused verification**

Run:

```bash
pytest tests/validation/test_io.py tests/validation/test_run.py tests/test_doctor.py -q
```

Expected: all tests pass.

- [ ] **Step 10: Commit cleanup**

Run:

```bash
git add docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/io.py \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/run.py \
  src/ai_quant_toolkit/_doctor.py \
  src/ai_quant_toolkit/data/providers/__init__.py
git commit -m "refactor: remove ponytail cleanup targets"
```

Expected: commit succeeds with only cleanup files staged.

### Task 3: Final Verification

**Files:**
- Verify: repository state and focused tests

- [ ] **Step 1: Run final focused tests**

Run:

```bash
pytest tests/validation/test_io.py tests/validation/test_run.py tests/test_doctor.py -q
```

Expected: all tests pass.

- [ ] **Step 2: Confirm deleted symbols stay gone**

Run:

```bash
rg -n "_new_run_id|print_human\\(|PROVIDER_NAMES" docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness src tests
```

Expected: no output.

- [ ] **Step 3: Confirm no unstaged changes remain**

Run:

```bash
git status --short
```

Expected: no output.

