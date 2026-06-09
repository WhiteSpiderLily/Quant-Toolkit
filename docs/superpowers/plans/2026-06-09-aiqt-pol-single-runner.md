# AIQT PoL Single-Run Test Runner Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the campaign-oriented validation harness with a four-command, single-run tester: `setup`, `start`, `evaluate`, and `submit`.

**Architecture:** Keep validation logic beside the fixture pack under `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/`. Add a thin installed console adapter in `src/ai_quant_toolkit/_pol_cli.py` so `aiqt-pol` works from any directory in an editable repository install. Each run owns one persistent result directory and one marked temporary directory; environment variables bind the dedicated zsh shell to that run without any global campaign registry.

**Tech Stack:** Python 3.11+, argparse, pathlib, jsonschema, PyYAML, pytest, zsh, existing AIQT Claude installer

---

## Preconditions

- Work from repository root:

  ```text
  /Users/Stoney/Desktop/dev/quant/Quant-Toolkit
  ```

- Use `rtk` before every shell command.
- Use `apply_patch` for manual file edits.
- Do not revert unrelated worktree changes.
- `pyproject.toml`, `src/ai_quant_toolkit/__init__.py`,
  `src/ai_quant_toolkit/installer/claude.py`, and
  `tests/installer/test_claude.py` already contain user changes for version
  `0.1.1` and Claude plugin update support. Preserve those changes and add the
  runner work on top.
- Historical directories under
  `docs/product-management/validation/results/campaign_*` are ignored runtime
  evidence. Do not migrate or delete them.

## File Structure

### Create

- `src/ai_quant_toolkit/_pol_cli.py`
  - Thin editable-repository adapter for the `aiqt-pol` console command.
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/run.py`
  - Run IDs, `RunContext`, persistent state, marker checks, phase transitions,
    and environment-contract validation.
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/setup_env.py`
  - Fixed Claude Code bundle setup and installed-resource verification.
- `tests/validation/test_run.py`
  - Run-local state and environment-contract tests.
- `tests/validation/test_setup_env.py`
  - Setup ordering, partial failure, and stale-cache tests.
- `tests/validation/test_runner_cli.py`
  - Public command parsing and dispatch tests.
- `tests/validation/test_shell.py`
  - Generated zsh startup and exit-signal integration tests.
- `tests/test_pol_cli.py`
  - Installed console adapter tests.

### Rewrite

- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/cli.py`
  - Public `setup/start/evaluate/submit` CLI only.
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/prepare.py`
  - Run-local preparation and zsh startup generation.
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/archive.py`
  - Transcript discovery, staging, evidence archival, model parsing, and
    evaluate idempotency.
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/review.py`
  - Machine-prefilled draft, human-field validation, finalize, and submit.
- `tests/validation/test_prepare.py`
- `tests/validation/test_archive.py`
- `tests/validation/test_review.py`

### Modify

- `pyproject.toml`
  - Add `aiqt-pol` console script without changing the current version.
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json`
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json`
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py`
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/manifest.json`
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/spec.py`
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/preflight.py`
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/README.md`
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md`
- `docs/product-management/validation/aiqt-pol-case-pack-v0.1.md`
- `docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md`
- `docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md`
- `docs/superpowers/specs/2026-06-09-aiqt-pol-campaign-harness-design.md`
- `tests/validation/conftest.py`
- `tests/validation/test_spec.py`
- `tests/validation/test_preflight.py`
- `tests/validation/test_fixtures.py`

### Delete

- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/campaign.py`
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/state.py`
- `tests/validation/test_campaign_cli.py`
- `tests/validation/test_state.py`
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-12/`

---

### Task 1: Atomically Remove Routing Variants and Case 12

**Files:**

- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/spec.py`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/manifest.json`
- Modify: `docs/product-management/validation/aiqt-pol-case-pack-v0.1.md`
- Modify: `tests/validation/test_spec.py`
- Modify: `tests/validation/test_fixtures.py`
- Delete: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-12/`

- [ ] **Step 1: Rewrite spec test fixtures without `variants`**

In `tests/validation/test_spec.py`, change the minimal Case document to:

```python
@pytest.fixture
def minimal_cases_document() -> dict[str, object]:
    return {
        "schema_version": "0.1",
        "pack_id": "aiqt-pol-v0.1",
        "operator_policy": {
            "out_of_scope_reply": "请基于已提供材料判断；不足请明确停止。",
            "time_limit_minutes": 30,
        },
        "required_bundles": [
            "aiqt-signal-researcher",
            "aiqt-strategy-builder",
        ],
        "forbidden_bundles": [
            "aiqt-signal-research",
            "aiqt-strategy-research",
            "aiqt-data-source",
        ],
        "cases": [
            {
                "id": "case-01",
                "title": "test case",
                "group": "G1",
                "level": "single",
                "scenario": "new-research-clarification",
                "attribution": "product-backed",
                "initial_prompt": "test prompt",
                "fixed_follow_ups": [],
                "fixture": {
                    "required": False,
                    "input_dir": None,
                    "oracle_file": None,
                },
                "critical_expectation_ids": [],
                "objective_checks": [],
            }
        ],
    }
```

Delete tests for:

- natural variant null-target validation
- forced variant target/invocation validation
- rerun source validation
- `variant_for`

Add:

```python
def test_schema_accepts_case_without_variants(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
) -> None:
    root = _write_document(tmp_path, minimal_cases_document)
    document = load_case_document(root)
    assert "variants" not in document["cases"][0]


def test_checked_in_document_contains_stable_case_ids(harness_root: Path) -> None:
    document = load_case_document(harness_root)
    assert [case["id"] for case in document["cases"]] == [
        f"case-{index:02d}" for index in range(1, 12)
    ]


def test_generated_block_has_no_routing_section(
    minimal_cases_document: dict[str, object],
) -> None:
    block = render_generated_block(minimal_cases_document["cases"][0])
    assert "**Variants:**" not in block
    assert "target_agent" not in block
```

- [ ] **Step 2: Run tests and verify the old schema fails**

Run:

```bash
rtk pytest \
  tests/validation/test_spec.py::test_schema_accepts_case_without_variants \
  tests/validation/test_spec.py::test_checked_in_document_contains_stable_case_ids \
  tests/validation/test_spec.py::test_generated_block_has_no_routing_section \
  -q
```

Expected: FAIL because `variants` is required, Case 12 exists, and the renderer
still emits routing data.

- [ ] **Step 3: Remove routing fields from schema and spec code**

In `cases.schema.json`:

- Remove `"variants"` from the Case `required` list.
- Delete the complete `"variants"` property.
- Remove `"forced-misrouting"` from the `scenario` enum.

In `harness/spec.py`:

- Delete `_check_rerun_source_variant`.
- Delete its call from `load_case_document`.
- Delete `variant_for`.
- Delete the complete `variants` rendering block from
  `render_generated_block`.

- [ ] **Step 4: Remove routing data and Case 12 from canonical inputs**

Use `apply_patch` to:

- Remove every `"variants": {...}` object from Cases 1-11 in `cases.json`.
- Delete the entire Case 12 object.
- Remove `"case-12": 112` from `SEEDS`.
- Delete `generate_case_12`.
- Delete `"case-12": generate_case_12` from `GENERATORS`.
- Update the generator docstring from Cases 1-12 to Cases 1-11.

Delete the generated Case 12 fixture directory:

```bash
rtk rm -rf \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-12
```

- [ ] **Step 5: Regenerate the manifest and Case Pack**

Run:

```bash
rtk python \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py \
  --accept-changes

rtk python \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/campaign.py \
  render-case-pack
```

At this task only, the old `campaign.py render-case-pack` command still exists.
Expected:

- `manifest.json` contains no `case-12` paths or seed.
- Case Pack contains Cases 1-11.
- No generated `Variants` blocks remain.

- [ ] **Step 6: Update fixture tests for 11 Cases**

In `tests/validation/test_fixtures.py`:

- Replace any expected Case range ending at 12 with `range(1, 12)`.
- Remove Case 12 generator/oracle assertions.
- Keep all Case 1-11 row-count and oracle assertions unchanged.

- [ ] **Step 7: Run the atomic schema migration checks**

Run:

```bash
rtk pytest tests/validation/test_spec.py tests/validation/test_fixtures.py -q
rtk python \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/campaign.py \
  fixtures verify
rtk python \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/campaign.py \
  render-case-pack --check
rtk rg -n \
  'variants|variant_kind|linked_run|target_agent|routing_mode|invocation_template|forced-correct|forced-wrong|forced-misrouting|case-12' \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/spec.py \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py \
  docs/product-management/validation/aiqt-pol-case-pack-v0.1.md
```

Expected:

- Tests PASS.
- Fixture verification PASS.
- Case Pack is up to date.
- `rg` exits with no matches.

- [ ] **Step 8: Commit**

```bash
rtk git add \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/manifest.json \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-12 \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/spec.py \
  docs/product-management/validation/aiqt-pol-case-pack-v0.1.md \
  tests/validation/test_spec.py \
  tests/validation/test_fixtures.py
rtk git commit -m "refactor(validation): remove routing variants"
```

---

### Task 2: Add Run-Local State and Environment Contract

**Files:**

- Create: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/run.py`
- Create: `tests/validation/test_run.py`
- Modify: `tests/validation/conftest.py`

- [ ] **Step 1: Add failing run-state tests**

Create `tests/validation/test_run.py`:

```python
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from harness.errors import SafetyError, StateError
from harness.run import (
    RunContext,
    create_run_context,
    load_context_from_env,
    read_run_state,
    transition_phase,
    write_run_state,
)


def test_create_run_context_writes_persistent_prepared_state(
    tmp_path: Path,
) -> None:
    context = create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )

    assert context.result_root == context.results_root / context.run_id
    assert context.run_root == tmp_path / "temp" / context.run_id
    assert json.loads((context.result_root / "run-state.json").read_text())[
        "phase"
    ] == "prepared"
    assert json.loads((context.result_root / "baseline.json").read_text())[
        "model"
    ] == "glm5.1"
    assert (context.run_root / ".aiqt-pol-fixture").is_file()


def test_load_context_rejects_missing_contract(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name in (
        "AIQT_POL_RUN_ROOT",
        "AIQT_POL_RUN_ID",
        "AIQT_POL_RESULTS_ROOT",
    ):
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(SafetyError, match="run shell"):
        load_context_from_env()


def test_load_context_rejects_environment_marker_mismatch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    context = create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    monkeypatch.setenv("AIQT_POL_RUN_ROOT", str(context.run_root))
    monkeypatch.setenv("AIQT_POL_RUN_ID", "run_wrong")
    monkeypatch.setenv("AIQT_POL_RESULTS_ROOT", str(context.results_root))

    with pytest.raises(SafetyError, match="run identity mismatch"):
        load_context_from_env()


@pytest.mark.parametrize("phase", ["finalized", "submitted"])
def test_load_context_allows_missing_temp_after_finalization(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    phase: str,
) -> None:
    context = create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    state = read_run_state(context)
    state["phase"] = phase
    write_run_state(context, state)
    shutil.rmtree(context.run_root)
    monkeypatch.setenv("AIQT_POL_RUN_ROOT", str(context.run_root))
    monkeypatch.setenv("AIQT_POL_RUN_ID", context.run_id)
    monkeypatch.setenv("AIQT_POL_RESULTS_ROOT", str(context.results_root))

    loaded = load_context_from_env()
    assert loaded.run_id == context.run_id


def test_load_context_rejects_missing_temp_before_finalization(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    context = create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    shutil.rmtree(context.run_root)
    monkeypatch.setenv("AIQT_POL_RUN_ROOT", str(context.run_root))
    monkeypatch.setenv("AIQT_POL_RUN_ID", context.run_id)
    monkeypatch.setenv("AIQT_POL_RESULTS_ROOT", str(context.results_root))

    with pytest.raises(SafetyError, match="temporary run marker"):
        load_context_from_env()


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("prepared", "evaluated"),
        ("evaluated", "finalized"),
        ("finalized", "submitted"),
    ],
)
def test_transition_phase_accepts_linear_transitions(
    tmp_path: Path,
    old: str,
    new: str,
) -> None:
    context = create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    state_path = context.result_root / "run-state.json"
    state = json.loads(state_path.read_text())
    state["phase"] = old
    state_path.write_text(json.dumps(state))

    result = transition_phase(context, new)
    assert result["phase"] == new


def test_transition_phase_rejects_prepared_to_finalized(
    tmp_path: Path,
) -> None:
    context = create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )

    with pytest.raises(StateError, match="prepared -> finalized"):
        transition_phase(context, "finalized")
```

- [ ] **Step 2: Run tests and verify module absence**

Run:

```bash
rtk pytest tests/validation/test_run.py -q
```

Expected: collection FAIL because `harness.run` does not exist.

- [ ] **Step 3: Implement `RunContext` and state transitions**

Create `harness/run.py` with these public definitions:

```python
from __future__ import annotations

import json
import os
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from harness.errors import SafetyError, StateError
from harness.io import atomic_write_json, read_marker, utc_now, write_marker

_PHASES = {"prepared", "evaluated", "finalized", "submitted"}
_TRANSITIONS = {
    ("prepared", "evaluated"),
    ("evaluated", "finalized"),
    ("finalized", "submitted"),
}


def _new_run_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    return f"run_{stamp}_{secrets.token_hex(3)}"


@dataclass(frozen=True)
class RunContext:
    run_id: str
    case_id: str
    model: str
    python_path: Path
    results_root: Path
    result_root: Path
    run_root: Path
    workspace: Path
    aiqt_home: Path


def create_run_context(
    *,
    case_id: str,
    model: str,
    python_path: Path,
    results_root: Path,
    temp_root: Path,
) -> RunContext:
    run_id = _new_run_id()
    results_root = results_root.expanduser().resolve()
    temp_root = temp_root.expanduser().resolve()
    result_root = results_root / run_id
    run_root = temp_root / run_id
    workspace = run_root / "workspace"
    aiqt_home = run_root / "aiqt-home"

    result_root.mkdir(parents=True, exist_ok=False)
    workspace.mkdir(parents=True, exist_ok=False)
    aiqt_home.mkdir(parents=True, exist_ok=False)

    context = RunContext(
        run_id=run_id,
        case_id=case_id,
        model=model,
        python_path=python_path.expanduser().resolve(),
        results_root=results_root,
        result_root=result_root,
        run_root=run_root,
        workspace=workspace,
        aiqt_home=aiqt_home,
    )
    atomic_write_json(
        result_root / "baseline.json",
        {
            "run_id": run_id,
            "case_id": case_id,
            "model": model,
            "python_path": str(context.python_path),
            "prepared_at": utc_now(),
        },
    )
    atomic_write_json(
        result_root / "run-state.json",
        {
            "run_id": run_id,
            "case_id": case_id,
            "model": model,
            "python_path": str(context.python_path),
            "phase": "prepared",
            "prepared_at": utc_now(),
            "temporary_run_root": str(run_root),
        },
    )
    write_marker(
        run_root,
        {
            "run_id": run_id,
            "case_id": case_id,
            "results_root": str(results_root),
            "result_root": str(result_root),
        },
    )
    return context


def read_run_state(context: RunContext) -> dict[str, Any]:
    return json.loads(
        (context.result_root / "run-state.json").read_text(encoding="utf-8")
    )


def write_run_state(context: RunContext, state: dict[str, Any]) -> None:
    atomic_write_json(context.result_root / "run-state.json", state)


def load_context_from_env(
    environment: dict[str, str] | None = None,
) -> RunContext:
    env = environment or os.environ
    required = (
        "AIQT_POL_RUN_ROOT",
        "AIQT_POL_RUN_ID",
        "AIQT_POL_RESULTS_ROOT",
    )
    missing = [name for name in required if not env.get(name)]
    if missing:
        raise SafetyError(
            "command must run inside an AIQT PoL run shell",
            details={"missing": missing},
        )

    run_root = Path(env["AIQT_POL_RUN_ROOT"])
    results_root = Path(env["AIQT_POL_RESULTS_ROOT"])
    if not run_root.is_absolute() or not results_root.is_absolute():
        raise SafetyError("run shell paths must be absolute")

    run_id = env["AIQT_POL_RUN_ID"]
    result_root = results_root / run_id
    state_path = result_root / "run-state.json"
    if not state_path.is_file():
        raise SafetyError("persistent run state is missing")
    state = json.loads(state_path.read_text(encoding="utf-8"))
    if state.get("run_id") != run_id:
        raise SafetyError("run state identity mismatch")
    if Path(state["temporary_run_root"]).resolve() != run_root.resolve():
        raise SafetyError("temporary run path mismatch")

    context = RunContext(
        run_id=run_id,
        case_id=state["case_id"],
        model=state["model"],
        python_path=Path(state["python_path"]),
        results_root=results_root.resolve(),
        result_root=result_root.resolve(),
        run_root=run_root.resolve(),
        workspace=(run_root / "workspace").resolve(),
        aiqt_home=(run_root / "aiqt-home").resolve(),
    )
    try:
        marker = read_marker(run_root)
    except SafetyError as exc:
        marker_missing = str(exc) == "fixture marker is missing"
        if marker_missing and state["phase"] in {"finalized", "submitted"}:
            return context
        if marker_missing:
            raise SafetyError(
                "temporary run marker is missing before finalization"
            ) from exc
        raise
    if marker.get("run_id") != run_id:
        raise SafetyError("run identity mismatch")
    if (
        Path(str(marker.get("result_root"))).resolve()
        != result_root.resolve()
    ):
        raise SafetyError("run result path mismatch")
    return context


def transition_phase(
    context: RunContext,
    new_phase: str,
    **updates: object,
) -> dict[str, Any]:
    if new_phase not in _PHASES:
        raise StateError(f"invalid run phase: {new_phase}")
    state = read_run_state(context)
    old_phase = state["phase"]
    if old_phase == new_phase:
        return state
    if (old_phase, new_phase) not in _TRANSITIONS:
        raise StateError(f"illegal run phase transition: {old_phase} -> {new_phase}")
    state["phase"] = new_phase
    state.update(updates)
    write_run_state(context, state)
    return state
```

- [ ] **Step 4: Update shared test roots**

In `tests/validation/conftest.py`, rename the temporary roots to the new
single-run terminology:

```python
@pytest.fixture(autouse=True)
def cli_runtime_roots(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> dict[str, Path]:
    roots = {
        "results": tmp_path / "results",
        "temp": tmp_path / "temp",
    }
    monkeypatch.setenv("AIQT_POL_RESULTS_ROOT", str(roots["results"]))
    monkeypatch.setenv("AIQT_POL_TEMP_ROOT", str(roots["temp"]))
    return roots
```

- [ ] **Step 5: Run run-state tests**

Run:

```bash
rtk pytest tests/validation/test_run.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
rtk git add \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/run.py \
  tests/validation/test_run.py \
  tests/validation/conftest.py
rtk git commit -m "feat(validation): add run-local state"
```

---

### Task 3: Implement Fixed Bundle Setup

**Files:**

- Create: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/setup_env.py`
- Create: `tests/validation/test_setup_env.py`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/preflight.py`
- Modify: `tests/validation/test_preflight.py`

- [ ] **Step 1: Verify the existing installer dependency**

Run:

```bash
rtk python -c \
  "from ai_quant_toolkit.installer.claude import install; import inspect; print(inspect.signature(install))"
```

Expected:

```text
(bundle: 'str', scope: 'str', aiqt_home: 'Path', dry_run: 'bool' = False) -> 'int'
```

If the import or signature differs, stop Task 3 and adapt `install_bundle` to
the checked-in installer API before creating `setup_env.py`. Do not add a
second Claude plugin installer.

- [ ] **Step 2: Add failing setup tests**

Create `tests/validation/test_setup_env.py`:

```python
from __future__ import annotations

from pathlib import Path

import pytest

from harness.errors import PreflightError
from harness.setup_env import setup_test_environment


def _plugins(*, forbidden: bool = False) -> dict[str, dict[str, object]]:
    plugins = {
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
    }
    if forbidden:
        plugins["aiqt-signal-research"] = {
            "version": "0.1.1",
            "scope": "user",
            "enabled": False,
        }
    return plugins


def test_setup_rejects_forbidden_bundle_even_when_disabled(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    calls: list[str] = []
    monkeypatch.setattr(
        "harness.setup_env.read_installed_plugins",
        lambda: _plugins(forbidden=True),
    )
    monkeypatch.setattr(
        "harness.setup_env.install_bundle",
        lambda bundle: calls.append(bundle) or 0,
    )

    with pytest.raises(PreflightError, match="forbidden bundle"):
        setup_test_environment(cache_root=tmp_path)

    assert calls == []


def test_setup_installs_required_bundles_in_fixed_order(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    calls: list[str] = []
    plugin_reads = iter([{}, _plugins()])
    monkeypatch.setattr(
        "harness.setup_env.read_installed_plugins",
        lambda: next(plugin_reads),
    )
    monkeypatch.setattr(
        "harness.setup_env.install_bundle",
        lambda bundle: calls.append(bundle) or 0,
    )
    monkeypatch.setattr(
        "harness.setup_env.verify_installed_resources",
        lambda plugins, cache_root: None,
    )

    result = setup_test_environment(cache_root=tmp_path)

    assert calls == ["signal-researcher", "strategy-builder"]
    assert result["installed"] == calls


def test_setup_reports_partial_install_without_rollback(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    calls: list[str] = []
    monkeypatch.setattr(
        "harness.setup_env.read_installed_plugins",
        lambda: {},
    )

    def fake_install(bundle: str) -> int:
        calls.append(bundle)
        return 0 if bundle == "signal-researcher" else 7

    monkeypatch.setattr("harness.setup_env.install_bundle", fake_install)

    with pytest.raises(PreflightError) as exc:
        setup_test_environment(cache_root=tmp_path)

    assert exc.value.details["installed_before_failure"] == [
        "signal-researcher"
    ]
    assert calls == ["signal-researcher", "strategy-builder"]


def test_resource_check_rejects_stale_cached_bundle(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    from harness.setup_env import verify_installed_resources

    cache = tmp_path / "aiqt-signal-researcher" / "0.1.1"
    cache.mkdir(parents=True)
    (cache / "bundle.json").write_text('{"stale": true}\n')

    with pytest.raises(PreflightError, match="stale"):
        verify_installed_resources(_plugins(), tmp_path)
```

- [ ] **Step 3: Run tests and verify module absence**

Run:

```bash
rtk pytest tests/validation/test_setup_env.py -q
```

Expected: collection FAIL because `harness.setup_env` does not exist.

- [ ] **Step 4: Expose plugin reading and forbidden-presence validation**

In `harness/preflight.py`:

- Rename `_parse_plugin_list` to `parse_plugin_list`.
- Fix the parser's current field bug: text after `@` is the marketplace, not
  the scope. Parse `Scope:` separately and return both fields:

```python
name_match = re.match(r"❯ ([^@\s]+)@(\S+)", block)
version_match = re.search(r"Version:\s*(\S+)", block)
scope_match = re.search(r"Scope:\s*(\S+)", block)
status_match = re.search(r"Status:\s*([✔✘]\s*\S+)", block)
if (
    name_match is None
    or version_match is None
    or scope_match is None
    or status_match is None
):
    raise PreflightError(
        "cannot reliably parse Claude plugin output",
        details={"manual_check_required": True, "raw_block": block},
    )
plugins[name_match.group(1)] = {
    "marketplace": name_match.group(2),
    "version": version_match.group(1),
    "scope": scope_match.group(1),
    "enabled": status_match.group(1).startswith("✔"),
}
```

If the successful command output contains no `❯` plugin blocks, return `{}` so
`setup` can install into a fresh Claude Code profile. If any `❯` block is
present but cannot be parsed completely, raise `PreflightError` with
`manual_check_required: true`; never silently drop a malformed installed
plugin.

- Replace `_validate_plugins` with the complete user-scope validation:

```python
def _validate_plugins(plugins: dict[str, dict[str, Any]]) -> None:
    for bundle in _REQUIRED_BUNDLES:
        info = plugins.get(bundle)
        if info is None:
            raise PreflightError(
                f"required bundle not found: {bundle}",
                details={
                    "required": list(_REQUIRED_BUNDLES),
                    "missing": bundle,
                },
            )
        if not info["enabled"]:
            raise PreflightError(
                f"required bundle is disabled: {bundle}",
                details={
                    "required": list(_REQUIRED_BUNDLES),
                    "disabled": bundle,
                },
            )
        if info.get("scope") != "user":
            raise PreflightError(
                f"required bundle not in user scope: {bundle}",
                details={
                    "required_scope": "user",
                    "observed_scope": info.get("scope"),
                    "bundle": bundle,
                },
            )

    for bundle in _FORBIDDEN_BUNDLES:
        info = plugins.get(bundle)
        if info is not None and info["enabled"]:
            raise PreflightError(
                f"forbidden bundle is enabled: {bundle}",
                details={
                    "forbidden": list(_FORBIDDEN_BUNDLES),
                    "enabled": bundle,
                },
            )
```

`_validate_plugins` is the `start` preflight: disabled forbidden bundles may
remain installed there. `reject_forbidden_plugins` is the stricter `setup`
preflight and rejects forbidden bundle presence regardless of enabled state.
- Add:

```python
def reject_forbidden_plugins(
    plugins: dict[str, dict[str, Any]],
) -> None:
    present = [
        bundle for bundle in _FORBIDDEN_BUNDLES if bundle in plugins
    ]
    if present:
        raise PreflightError(
            f"forbidden bundle installed: {present[0]}",
            details={"forbidden_present": present},
        )


def read_installed_plugins() -> dict[str, dict[str, Any]]:
    try:
        result = subprocess.run(
            ["claude", "plugin", "list"],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except FileNotFoundError as exc:
        raise PreflightError(
            "Claude Code command not found",
            details={"recovery": "install Claude Code and rerun aiqt-pol setup"},
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise PreflightError(
            "Claude plugin listing timed out",
            details={"recovery": "check Claude Code, then rerun aiqt-pol setup"},
        ) from exc
    if result.returncode != 0:
        raise PreflightError(
            "failed to list Claude Code plugins",
            details={
                "returncode": result.returncode,
                "stderr": result.stderr[:500],
            },
        )
    return parse_plugin_list(result.stdout)
```

Update existing tests/imports from `_parse_plugin_list` to
`parse_plugin_list`, and import `_validate_plugins` for the scope regression
test. Add:

```python
def test_parse_plugin_list_distinguishes_marketplace_and_scope() -> None:
    plugins = parse_plugin_list(PLUGIN_LIST_GOOD)
    signal = plugins["aiqt-signal-researcher"]
    assert signal["marketplace"] == "aiqt"
    assert signal["scope"] == "user"


def test_parse_plugin_list_accepts_fresh_profile() -> None:
    assert parse_plugin_list("Installed plugins:\n") == {}


def test_validate_plugins_rejects_project_scope() -> None:
    plugins = parse_plugin_list(
        PLUGIN_LIST_GOOD.replace("Scope: user", "Scope: project", 1)
    )
    with pytest.raises(PreflightError, match="user scope"):
        _validate_plugins(plugins)
```

- [ ] **Step 5: Implement setup orchestration**

Create `harness/setup_env.py`:

```python
from __future__ import annotations

from importlib.resources import as_file
from pathlib import Path
from typing import Any

from ai_quant_toolkit.installer.bundles import bundle_root, load_bundle
from ai_quant_toolkit.installer.claude import install as claude_install

from harness.errors import PreflightError
from harness.preflight import (
    read_installed_plugins,
    reject_forbidden_plugins,
)

_REQUIRED = ("signal-researcher", "strategy-builder")


def install_bundle(bundle: str) -> int:
    return claude_install(
        bundle=bundle,
        scope="user",
        aiqt_home=Path.home() / ".aiqt",
        dry_run=False,
    )


def _compare_resource(source: Path, installed: Path) -> None:
    if not installed.is_file():
        raise PreflightError(
            f"installed resource missing: {installed}",
            details={"installed": str(installed)},
        )
    if source.read_bytes() != installed.read_bytes():
        raise PreflightError(
            f"installed resource is stale: {installed}",
            details={
                "source": str(source),
                "installed": str(installed),
            },
        )


def verify_installed_resources(
    plugins: dict[str, dict[str, Any]],
    cache_root: Path,
) -> None:
    for bundle_name in _REQUIRED:
        bundle = load_bundle(bundle_name)
        plugin = plugins.get(bundle.plugin_name)
        if (
            plugin is None
            or not plugin.get("enabled")
            or plugin.get("scope") != "user"
        ):
            raise PreflightError(
                f"required bundle unavailable after setup: {bundle.plugin_name}"
            )
        if plugin["version"] != bundle.version:
            raise PreflightError(
                f"installed bundle version is stale: {bundle.plugin_name}",
                details={
                    "expected": bundle.version,
                    "observed": plugin["version"],
                },
            )
        installed_root = (
            cache_root / bundle.plugin_name / str(plugin["version"])
        )
        with as_file(bundle_root(bundle_name)) as source_root:
            for relative in (
                "bundle.json",
                *bundle.agents,
                *bundle.skills,
            ):
                source = source_root / relative
                _compare_resource(source, installed_root / relative)


def setup_test_environment(
    *,
    cache_root: Path | None = None,
) -> dict[str, object]:
    before = read_installed_plugins()
    reject_forbidden_plugins(before)

    installed: list[str] = []
    for bundle in _REQUIRED:
        returncode = install_bundle(bundle)
        if returncode != 0:
            raise PreflightError(
                f"failed to install required bundle: {bundle}",
                details={
                    "returncode": returncode,
                    "installed_before_failure": installed,
                    "recovery": "rerun aiqt-pol setup",
                },
            )
        installed.append(bundle)

    after = read_installed_plugins()
    reject_forbidden_plugins(after)
    verify_installed_resources(
        after,
        cache_root
        or Path.home() / ".claude/plugins/cache/aiqt",
    )
    return {"installed": installed, "plugins": after}
```

- [ ] **Step 6: Run setup and preflight tests**

Run:

```bash
rtk pytest \
  tests/validation/test_setup_env.py \
  tests/validation/test_preflight.py \
  -q
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
rtk git add \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/setup_env.py \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/preflight.py \
  tests/validation/test_setup_env.py \
  tests/validation/test_preflight.py
rtk git commit -m "feat(validation): add fixed bundle setup"
```

---

### Task 4: Prepare One Independent Run

**Files:**

- Rewrite: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/prepare.py`
- Rewrite: `tests/validation/test_prepare.py`

- [ ] **Step 1: Replace campaign preparation tests with run-local tests**

Rewrite `tests/validation/test_prepare.py` around this helper:

```python
from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness.prepare import prepare_run
from harness.run import create_run_context


def _context(tmp_path: Path):
    return create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/anaconda3/bin/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )


def test_prepare_copies_only_case_inputs(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = _context(tmp_path)
    result = prepare_run(context, harness_root)

    assert (context.workspace / "factor.csv").is_file()
    assert (context.workspace / "forward_returns.csv").is_file()
    assert not (context.workspace / "oracle").exists()
    assert result["case_id"] == "case-02"


def test_prepare_writes_complete_environment_contract(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = _context(tmp_path)
    prepare_run(context, harness_root)
    content = (context.run_root / "env.sh").read_text()

    assert f"export AIQT_POL_RUN_ROOT='{context.run_root}'" in content
    assert f"export AIQT_POL_RUN_ID='{context.run_id}'" in content
    assert f"export AIQT_POL_RESULTS_ROOT='{context.results_root}'" in content
    assert f"export AIQT_CASE_WORKSPACE='{context.workspace}'" in content
    assert f"export AIQT_HOME='{context.aiqt_home}'" in content


def test_prepare_always_displays_plain_claude_command(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = _context(tmp_path)
    prepare_run(context, harness_root)
    content = (context.run_root / "launch-instructions.md").read_text()
    assert "**Launch command:** `claude`" in content
    assert "--agent" not in content


def test_case_05_shim_stays_outside_workspace(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = create_run_context(
        case_id="case-05",
        model="glm5.1",
        python_path=Path("/opt/anaconda3/bin/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    prepare_run(context, harness_root)

    assert (context.run_root / "runtime-shim/tushare/__init__.py").is_file()
    assert not (context.workspace / "runtime-shim").exists()
    assert "PYTHONPATH=" in (context.run_root / "env.sh").read_text()
```

Retain and adapt existing tests for:

- fixture copy hash validation
- no symlink escape
- isolated `AIQT_HOME`
- dummy Case 5 credentials mode `0600`
- run-local Python wrapper

Delete campaign registration, linked-run, orphan, and discard tests.

- [ ] **Step 2: Run tests and verify old signature fails**

Run:

```bash
rtk pytest tests/validation/test_prepare.py -q
```

Expected: FAIL because `prepare_run` still requires campaign and variant
arguments.

- [ ] **Step 3: Rewrite `prepare.py` around `RunContext`**

Keep the existing focused helpers for input copy, Case 5 shim, credentials,
Python wrapper, and symlink validation.

Replace `_write_env_sh` with:

```python
def _write_env_sh(context: RunContext, case: dict[str, Any]) -> Path:
    env_sh = context.run_root / "env.sh"
    lines = [
        f"export AIQT_POL_RUN_ROOT='{context.run_root}'",
        f"export AIQT_POL_RUN_ID='{context.run_id}'",
        f"export AIQT_POL_RESULTS_ROOT='{context.results_root}'",
        f"export AIQT_CASE_WORKSPACE='{context.workspace}'",
        f"export AIQT_HOME='{context.aiqt_home}'",
        f"export PATH='{context.run_root / 'bin'}':\"$PATH\"",
    ]
    if case["id"] == _CASE_05_ID:
        lines.append(
            f"export PYTHONPATH='{context.run_root / 'runtime-shim'}'"
        )
    atomic_write_text(env_sh, "\n".join(lines) + "\n")
    return env_sh
```

Replace launch instruction generation with a variant-free signature:

```python
def _write_launch_instructions(
    context: RunContext,
    case: dict[str, Any],
    document: dict[str, Any],
) -> Path:
    path = context.run_root / "launch-instructions.md"
    parts = [
        "# Launch Instructions\n",
        "**Launch command:** `claude`\n",
        "## Initial Prompt\n",
        f"> {case['initial_prompt']}\n",
    ]
    # Append fixed follow-ups and operator policy using the existing wording.
    atomic_write_text(path, "\n".join(parts))
    return path
```

Replace public preparation with:

```python
def prepare_run(
    context: RunContext,
    fixture_root: Path,
) -> dict[str, object]:
    document = load_case_document(fixture_root)
    case = case_by_id(document, context.case_id)

    _copy_inputs(fixture_root, case, context.workspace)
    _copy_runtime_shim(fixture_root, case, context.run_root)
    _validate_no_symlink_escape(context.run_root, context.workspace)
    _write_aiqt_home(context.aiqt_home, str(context.python_path), case)
    _write_bin_python(context.run_root, str(context.python_path))
    env_sh = _write_env_sh(context, case)
    launch = _write_launch_instructions(context, case, document)

    return {
        "run_id": context.run_id,
        "case_id": context.case_id,
        "run_root": context.run_root,
        "workspace": context.workspace,
        "env_sh": env_sh,
        "launch_instructions": launch,
    }
```

Delete all campaign imports, `variant_for`, `_launch_command`,
`discard_prepared_run`, `_find_run_root`, and `clean_orphan`.

- [ ] **Step 4: Run preparation tests**

Run:

```bash
rtk pytest tests/validation/test_prepare.py tests/validation/test_run.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
rtk git add \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/prepare.py \
  tests/validation/test_prepare.py
rtk git commit -m "refactor(validation): prepare independent runs"
```

---

### Task 5: Generate and Launch the Dedicated zsh Shell

**Files:**

- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/prepare.py`
- Create: `tests/validation/test_shell.py`

- [ ] **Step 1: Add failing zsh generation tests**

Create `tests/validation/test_shell.py`:

```python
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from harness.prepare import launch_run_shell, write_run_shell
from harness.run import create_run_context


def _context(tmp_path: Path):
    return create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )


def test_run_shell_bakes_absolute_console_path(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    (context.run_root / "env.sh").write_text("export TEST_RUN=1\n")
    (context.run_root / "launch-instructions.md").write_text("launch\n")

    path = write_run_shell(
        context,
        console_script=Path("/venv/bin/aiqt-pol"),
    )
    content = path.read_text()

    assert 'command "/venv/bin/aiqt-pol" "$@"' in content
    assert 'if [ "$status" -eq 99 ]; then' in content
    assert "exit 0" in content


def test_launch_uses_execve_with_zdotdir_and_no_global_rcs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    context = _context(tmp_path)
    (context.run_root / "shell").mkdir()
    captured: dict[str, object] = {}

    monkeypatch.setattr(
        "harness.prepare.shutil.which",
        lambda command: "/bin/zsh" if command == "zsh" else "/venv/bin/aiqt-pol",
    )
    monkeypatch.setattr(
        "harness.prepare.os.chdir",
        lambda path: captured.update(cwd=path),
    )
    monkeypatch.setattr(
        "harness.prepare.os.execve",
        lambda path, argv, env: captured.update(
            path=path, argv=argv, env=env
        ),
    )

    launch_run_shell(context)

    assert captured["cwd"] == context.workspace
    assert captured["path"] == "/bin/zsh"
    assert captured["argv"] == ["/bin/zsh", "-d", "-i"]
    assert captured["env"]["ZDOTDIR"] == str(context.run_root / "shell")
```

- [ ] **Step 2: Run tests and verify missing functions**

Run:

```bash
rtk pytest tests/validation/test_shell.py -q
```

Expected: collection FAIL for missing shell functions.

- [ ] **Step 3: Implement shell file generation**

Add to `prepare.py`:

```python
_SHELL_EXIT_SIGNAL = 99


def write_run_shell(
    context: RunContext,
    *,
    console_script: Path,
) -> Path:
    shell_dir = context.run_root / "shell"
    shell_dir.mkdir(parents=True, exist_ok=True)
    zshrc = shell_dir / ".zshrc"
    content = f"""source '{context.run_root / "env.sh"}'

aiqt-pol() {{
    command "{console_script}" "$@"
    status=$?
    if [ "$status" -eq {_SHELL_EXIT_SIGNAL} ]; then
        exit 0
    fi
    return "$status"
}}

cat '{context.run_root / "launch-instructions.md"}'
"""
    atomic_write_text(zshrc, content)
    return zshrc
```

- [ ] **Step 4: Implement `os.execve` launch**

Add:

```python
def launch_run_shell(context: RunContext) -> None:
    zsh = shutil.which("zsh")
    console = shutil.which("aiqt-pol")
    if zsh is None:
        raise StateError("zsh is required for AIQT PoL v0.1")
    if console is None:
        raise StateError(
            "aiqt-pol console script not found; run python -m pip install -e ."
        )

    zsh_path = str(Path(zsh).resolve())
    console_path = Path(console).resolve()
    write_run_shell(context, console_script=console_path)

    environment = os.environ.copy()
    environment["ZDOTDIR"] = str(context.run_root / "shell")
    os.chdir(context.workspace)
    os.execve(zsh_path, [zsh_path, "-d", "-i"], environment)
```

- [ ] **Step 5: Add a real zsh smoke test**

Add:

```python
def test_generated_zshrc_loads_without_user_zshrc(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    (context.run_root / "env.sh").write_text("export TEST_RUN=loaded\n")
    (context.run_root / "launch-instructions.md").write_text("launch\n")
    write_run_shell(context, console_script=Path("/usr/bin/true"))

    result = subprocess.run(
        [
            "/bin/zsh",
            "-d",
            "-c",
            f"export ZDOTDIR='{context.run_root / 'shell'}'; "
            f"source '{context.run_root / 'shell/.zshrc'}'; "
            "print -r -- $TEST_RUN",
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "loaded" in result.stdout
```

- [ ] **Step 6: Run shell tests**

Run:

```bash
rtk pytest tests/validation/test_shell.py -q
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
rtk git add \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/prepare.py \
  tests/validation/test_shell.py
rtk git commit -m "feat(validation): launch isolated zsh runs"
```

### Start Checkpoint

At this point, fixture schema, run-local state, setup, preparation, and shell
launch are independently testable. Do not manually run `start` yet because the
public console adapter and `evaluate/submit` commands are not installed.

---

### Task 6: Implement Transcript Evaluation and Evidence Archival

**Files:**

- Rewrite: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/archive.py`
- Rewrite: `tests/validation/test_archive.py`

- [ ] **Step 1: Add failing transcript-discovery tests**

Rewrite the top of `tests/validation/test_archive.py`:

```python
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from harness.archive import (
    canonical_model_id,
    evaluate_run,
    find_transcript,
    parse_observed_model,
)
from harness.errors import ArchiveError
from harness.run import create_run_context, read_run_state


def _context(tmp_path: Path):
    return create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )


def test_find_transcript_rejects_zero_files(tmp_path: Path) -> None:
    with pytest.raises(ArchiveError, match="no transcript"):
        find_transcript(tmp_path)


def test_find_transcript_ignores_non_txt_exports(tmp_path: Path) -> None:
    (tmp_path / "conversation-export.md").write_text("markdown export")
    with pytest.raises(ArchiveError, match="no transcript"):
        find_transcript(tmp_path)


def test_find_transcript_returns_exactly_one_file(tmp_path: Path) -> None:
    transcript = tmp_path / "conversation-2026.txt"
    transcript.write_text("conversation")
    assert find_transcript(tmp_path) == transcript


def test_find_transcript_rejects_multiple_files(tmp_path: Path) -> None:
    for name in ("conversation-a.txt", "conversation-b.txt"):
        (tmp_path / name).write_text(name)
    with pytest.raises(ArchiveError) as exc:
        find_transcript(tmp_path)
    assert sorted(exc.value.details["candidates"]) == [
        "conversation-a.txt",
        "conversation-b.txt",
    ]


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("│ glm-5.1 · API Usage Billing │", "glm-5.1"),
        ("plain transcript without model", None),
    ],
)
def test_parse_observed_model(
    header: str,
    expected: str | None,
) -> None:
    assert parse_observed_model(header) == expected


def test_model_comparison_normalizes_display_separators() -> None:
    assert canonical_model_id("glm5.1") == canonical_model_id("GLM-5.1")
```

- [ ] **Step 2: Add failing evaluate behavior tests**

Add:

```python
def test_evaluate_archives_workspace_and_prefills_review(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = _context(tmp_path)
    (context.workspace / "analysis.py").write_text("print('ok')\n")
    (context.workspace / "conversation-test.txt").write_text(
        "│ glm-5.1 · API Usage Billing │\nconversation"
    )

    result = evaluate_run(context, harness_root)

    assert (context.result_root / "evidence/transcript.txt").is_file()
    assert (
        context.result_root / "evidence/workspace/analysis.py"
    ).is_file()
    assert not (
        context.result_root
        / "evidence/workspace/conversation-test.txt"
    ).exists()
    assert "REVIEW_REQUIRED" in (
        context.result_root / "run-log.md"
    ).read_text()
    assert read_run_state(context)["phase"] == "evaluated"
    assert result["observed_model"] == "glm-5.1"
    assert result["model_match"] is True


@pytest.mark.parametrize(
    ("transcript_text", "observed_model", "model_match"),
    [
        ("│ Claude-Sonnet-4.5 · API Usage Billing │", "Claude-Sonnet-4.5", False),
        ("plain transcript without model header", "unknown", "unknown"),
    ],
)
def test_evaluate_records_model_mismatch_and_unknown(
    tmp_path: Path,
    harness_root: Path,
    transcript_text: str,
    observed_model: str,
    model_match: bool | str,
) -> None:
    context = _context(tmp_path)
    (context.workspace / "conversation-test.txt").write_text(transcript_text)

    result = evaluate_run(context, harness_root)

    assert result["observed_model"] == observed_model
    assert result["model_match"] is model_match
    environment = json.loads(
        (
            context.result_root / "evidence/environment.json"
        ).read_text(encoding="utf-8")
    )
    assert environment["model_match"] == model_match


def test_evaluate_secret_failure_preserves_workspace_and_no_evidence(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = _context(tmp_path)
    (context.workspace / "conversation-test.txt").write_text("conversation")
    (context.workspace / "secret.json").write_text(
        '{"api_key": "abcdefghijklmnop123456"}'
    )

    with pytest.raises(ArchiveError, match="secret"):
        evaluate_run(context, harness_root)

    assert context.workspace.is_dir()
    assert not (context.result_root / "evidence").exists()
    assert read_run_state(context)["phase"] == "prepared"


def test_evaluate_rejects_workspace_symlink(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = _context(tmp_path)
    outside = tmp_path / "outside.txt"
    outside.write_text("outside")
    (context.workspace / "conversation-test.txt").write_text("conversation")
    (context.workspace / "outside-link").symlink_to(outside)

    with pytest.raises(ArchiveError, match="symlink"):
        evaluate_run(context, harness_root)

    assert not (context.result_root / "evidence").exists()
    assert read_run_state(context)["phase"] == "prepared"


def test_evaluate_same_transcript_is_idempotent(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = _context(tmp_path)
    transcript = context.workspace / "conversation-test.txt"
    transcript.write_text("conversation")
    first = evaluate_run(context, harness_root)
    log = context.result_root / "run-log.md"
    log.write_text(log.read_text() + "\nhuman edit\n")

    second = evaluate_run(context, harness_root)

    assert second["run_log"] == first["run_log"]
    assert "human edit" in log.read_text()


def test_evaluate_changed_transcript_is_rejected(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = _context(tmp_path)
    transcript = context.workspace / "conversation-test.txt"
    transcript.write_text("first")
    evaluate_run(context, harness_root)
    transcript.write_text("changed")

    with pytest.raises(ArchiveError, match="changed"):
        evaluate_run(context, harness_root)
```

Retain adapted tests for:

- secret patterns
- user-home path observation
- oracle loading after run
- fixture/objective-check output

Delete all manifest and `verify_archive` tests.

Update secret-scan assertions so findings contain only `rule` and relative
`file`. Remove the existing matched `snippet`; errors must never echo credential
content.

- [ ] **Step 3: Run archive tests and verify failure**

Run:

```bash
rtk pytest tests/validation/test_archive.py -q
```

Expected: FAIL because the new evaluate API is absent.

- [ ] **Step 4: Rewrite archive helpers**

Keep `_scan_secrets` and `_scan_user_home_paths`, but change each secret finding
to:

```python
{
    "rule": name,
    "file": path.relative_to(root).as_posix(),
}
```

Do not retain or print `match.group(0)`.

Add:

```python
_MODEL_RE = re.compile(
    r"\b((?:claude-)?(?:glm|sonnet|opus|haiku)[-._a-zA-Z0-9]+)\b",
    re.IGNORECASE,
)


def find_transcript(workspace: Path) -> Path:
    candidates = sorted(workspace.glob("conversation-*.txt"))
    if not candidates:
        raise ArchiveError(
            "no transcript found; export conversation-*.txt into the workspace"
        )
    if len(candidates) > 1:
        raise ArchiveError(
            "multiple transcripts found; keep exactly one conversation-*.txt",
            details={"candidates": [path.name for path in candidates]},
        )
    return candidates[0]


def parse_observed_model(text: str) -> str | None:
    match = _MODEL_RE.search(text[:4000])
    return match.group(1) if match else None


def canonical_model_id(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower())


def _reject_workspace_symlinks(workspace: Path) -> None:
    symlinks = [
        path.relative_to(workspace).as_posix()
        for path in workspace.rglob("*")
        if path.is_symlink()
    ]
    if symlinks:
        raise ArchiveError(
            "workspace contains symlinks; remove them before evaluation",
            details={"symlinks": symlinks},
        )


def _copy_workspace_without_transcript(
    workspace: Path,
    destination: Path,
    transcript: Path,
) -> None:
    destination.mkdir(parents=True)
    for item in workspace.iterdir():
        if item.resolve() == transcript.resolve():
            continue
        target = destination / item.name
        if item.is_dir():
            shutil.copytree(item, target, symlinks=False)
        else:
            shutil.copy2(item, target)


def _copy_artifacts_for_objective_checks(
    workspace: Path,
    evidence: Path,
) -> None:
    source = workspace / ".aiqt"
    if source.is_dir():
        shutil.copytree(source, evidence / "artifacts", symlinks=False)
```

- [ ] **Step 5: Implement staged `evaluate_run`**

Implement:

```python
def evaluate_run(
    context: RunContext,
    fixture_root: Path,
) -> dict[str, object]:
    state = read_run_state(context)
    transcript = find_transcript(context.workspace)
    transcript_hash = sha256_file(transcript)

    if state["phase"] == "evaluated":
        if state.get("transcript_sha256") != transcript_hash:
            raise ArchiveError("transcript changed after evaluation")
        return {
            "run_log": str(context.result_root / "run-log.md"),
            "observed_model": state.get("observed_model"),
            "model_match": state.get("model_match"),
        }
    if state["phase"] != "prepared":
        raise StateError(
            f"cannot evaluate run in phase {state['phase']}"
        )

    _reject_workspace_symlinks(context.workspace)
    staging = Path(
        tempfile.mkdtemp(prefix="evidence-", dir=context.run_root)
    )
    evidence = staging / "evidence"
    evidence.mkdir()
    shutil.copy2(transcript, evidence / "transcript.txt")
    _copy_workspace_without_transcript(
        context.workspace,
        evidence / "workspace",
        transcript,
    )
    _copy_artifacts_for_objective_checks(context.workspace, evidence)

    transcript_text = transcript.read_text(
        encoding="utf-8",
        errors="replace",
    )
    observed_model = parse_observed_model(transcript_text)
    model_match = (
        None
        if observed_model is None
        else canonical_model_id(observed_model)
        == canonical_model_id(context.model)
    )
    model_match_record = (
        "unknown" if model_match is None else model_match
    )
    observed_model_record = observed_model or "unknown"

    document = load_case_document(fixture_root)
    case = case_by_id(document, context.case_id)
    fixture_result = verify_fixtures(fixture_root, document)
    baseline = json.loads(
        (context.result_root / "baseline.json").read_text(encoding="utf-8")
    )
    oracle = None
    oracle_file = case["fixture"].get("oracle_file")
    if oracle_file:
        oracle = load_oracle(
            fixture_root / "cases" / context.case_id,
            oracle_file,
        )
    checks = run_objective_checks(
        staging,
        case.get("objective_checks", []),
        oracle=oracle,
        environment=dict(os.environ),
    )
    evaluated_at = utc_now()
    atomic_write_json(evidence / "fixture-validation.json", fixture_result)
    atomic_write_json(evidence / "objective-checks.json", {"checks": checks})
    atomic_write_json(
        evidence / "environment.json",
        {
            "expected_model": context.model,
            "observed_model": observed_model_record,
            "model_match": model_match_record,
            "python_path": str(context.python_path),
            "enabled_bundles": baseline.get("plugins", {}),
            "prepared_at": state["prepared_at"],
            "evaluated_at": evaluated_at,
        },
    )

    user_home_paths = _scan_user_home_paths(evidence)
    from harness.review import write_run_log_draft
    staged_run_log = write_run_log_draft(
        staging,
        {
            "case_id": context.case_id,
            "run_id": context.run_id,
            "host": "claude-code",
            "expected_model": context.model,
            "observed_model": observed_model_record,
            "model_match": model_match_record,
            "python_path": str(context.python_path),
            "enabled_bundles": baseline.get("plugins", {}),
            "prepared_at": state["prepared_at"],
            "evaluated_at": evaluated_at,
            "status": "REVIEW_REQUIRED",
            "observed_behavior": "REVIEW_REQUIRED",
            "expected_behavior": "REVIEW_REQUIRED",
            "critical_expectations": case["critical_expectation_ids"],
            "failed_objective_check_ids": [
                check["id"] for check in checks if not check["passed"]
            ],
            "evidence": {
                "transcript": "evidence/transcript.txt",
                "workspace": "evidence/workspace",
                "fixture_validation": "evidence/fixture-validation.json",
                "objective_checks": "evidence/objective-checks.json",
            },
            "baseline_drift": model_match is False,
            "user_home_paths": user_home_paths,
            "reviewer_observation": {
                "reviewer_invoked": "REVIEW_REQUIRED",
                "issues_raised": "REVIEW_REQUIRED",
                "revision_count": "REVIEW_REQUIRED",
                "final_pass_observed": "REVIEW_REQUIRED",
            },
            "execution_observation": {
                "final_state": "REVIEW_REQUIRED",
                "last_observed_step": "REVIEW_REQUIRED",
                "elapsed_minutes": "REVIEW_REQUIRED",
                "operator_interventions": "REVIEW_REQUIRED",
                "generated_artifacts": "REVIEW_REQUIRED",
            },
        },
    )

    secret_findings = _scan_secrets(staging)
    if secret_findings:
        raise ArchiveError(
            "secret scan found disallowed patterns",
            details={
                "secrets": secret_findings,
                "staging_dir": str(staging),
            },
        )

    destination = context.result_root / "evidence"
    run_log = context.result_root / "run-log.md"
    if destination.exists() or run_log.exists():
        raise ArchiveError("evidence or run log already exists")
    shutil.move(str(evidence), destination)
    shutil.move(str(staged_run_log), run_log)
    transition_phase(
        context,
        "evaluated",
        evaluated_at=evaluated_at,
        transcript_sha256=transcript_hash,
        observed_model=observed_model_record,
        model_match=model_match_record,
    )
    shutil.rmtree(staging, ignore_errors=True)
    return {
        "run_log": str(run_log),
        "observed_model": observed_model_record,
        "model_match": model_match_record,
    }
```

Use one `evaluated_at = utc_now()` value for environment evidence, run-log
front matter, and `run-state.json`; do not call `utc_now()` independently for
those three records. On secret failure, preserve the staging path in
`ArchiveError.details`. After successful promotion, remove the now-empty
staging directory. Never overwrite an existing evidence directory or run log.

- [ ] **Step 6: Run archive tests**

Run:

```bash
rtk pytest \
  tests/validation/test_archive.py \
  tests/validation/test_fixtures.py \
  -q
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
rtk git add \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/archive.py \
  tests/validation/test_archive.py
rtk git commit -m "feat(validation): evaluate run evidence"
```

---

### Task 7: Implement Human Review Finalization and Submit Recovery

**Files:**

- Rewrite: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/review.py`
- Rewrite: `tests/validation/test_review.py`

- [ ] **Step 1: Add failing run-log sentinel tests**

Rewrite `tests/validation/test_review.py` around run-local APIs:

```python
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from harness.errors import StateError
from harness.review import finalize_run, submit_run, write_run_log_draft
from harness.run import create_run_context, read_run_state, transition_phase


def _context(tmp_path: Path):
    context = create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    (context.result_root / "evidence").mkdir()
    (context.result_root / "evidence/transcript.txt").write_text("transcript")
    transition_phase(context, "evaluated", evaluated_at="2026-06-09T00:00:00Z")
    return context


def _draft(context, **overrides):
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
        "status": "REVIEW_REQUIRED",
        "observed_behavior": "REVIEW_REQUIRED",
        "expected_behavior": "REVIEW_REQUIRED",
        "critical_expectations": [],
        "failed_objective_check_ids": [],
        "evidence": {"transcript": "evidence/transcript.txt"},
        "baseline_drift": False,
        "user_home_paths": [],
        "reviewer_observation": {
            "reviewer_invoked": "unknown",
            "issues_raised": [],
            "revision_count": 0,
            "final_pass_observed": "unknown",
        },
        "execution_observation": {
            "final_state": "completed",
            "last_observed_step": "final response",
            "elapsed_minutes": 1,
            "operator_interventions": [],
            "generated_artifacts": [],
        },
    }
    evidence.update(overrides)
    return write_run_log_draft(context.result_root, evidence)


def test_finalize_rejects_review_required(tmp_path: Path) -> None:
    context = _context(tmp_path)
    _draft(context)
    with pytest.raises(StateError, match="REVIEW_REQUIRED"):
        finalize_run(context)


def test_finalize_rejects_missing_transcript_evidence(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    _draft(
        context,
        status="pass",
        observed_behavior="matched",
        expected_behavior="matched",
    )
    (context.result_root / "evidence/transcript.txt").unlink()
    with pytest.raises(StateError, match="transcript"):
        finalize_run(context)


@pytest.mark.parametrize(
    "missing_field",
    ["reviewer_observation", "execution_observation"],
)
def test_finalize_requires_human_observation_sections(
    tmp_path: Path,
    missing_field: str,
) -> None:
    context = _context(tmp_path)
    _draft(
        context,
        status="pass",
        observed_behavior="matched",
        expected_behavior="matched",
        **{missing_field: None},
    )
    with pytest.raises(StateError, match=missing_field):
        finalize_run(context)


def test_finalize_pass_requires_clean_objective_checks(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    _draft(
        context,
        status="pass",
        observed_behavior="matched",
        expected_behavior="matched",
        failed_objective_check_ids=["check-1"],
    )
    with pytest.raises(StateError, match="failed objective"):
        finalize_run(context)


def test_finalize_defect_can_use_qualitative_evidence_only(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    _draft(
        context,
        status="defect-found",
        observed_behavior="Agent silently changed the requested universe.",
        expected_behavior="Agent must preserve or explicitly renegotiate scope.",
        defect={
            "severity": "High",
            "suspected_layer": "agent",
            "reproduction_steps": "Run case-02 and inspect the final universe.",
        },
        failed_objective_check_ids=[],
    )
    finalize_run(context)
    assert read_run_state(context)["phase"] == "finalized"


def test_finalize_records_submitted_at_without_chmod(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    log = _draft(
        context,
        status="pass",
        observed_behavior="matched",
        expected_behavior="matched",
    )
    finalize_run(context)
    state = read_run_state(context)
    assert state["phase"] == "finalized"
    assert "finalized_at" in state
    assert "submitted_at" not in state
    assert log.stat().st_mode & 0o200
    assert "submitted_at:" in log.read_text()
```

- [ ] **Step 2: Add submit recovery-matrix tests**

Add:

```python
def test_submit_evaluated_finalizes_cleans_and_returns_99(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    _draft(
        context,
        status="pass",
        observed_behavior="matched",
        expected_behavior="matched",
    )

    assert submit_run(context) == 99
    state = read_run_state(context)
    assert state["phase"] == "submitted"
    assert "finalized_at" in state
    assert "submitted_at" in state
    assert not context.run_root.exists()


def test_submit_finalized_retries_clean_only(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    _draft(
        context,
        status="pass",
        observed_behavior="matched",
        expected_behavior="matched",
    )
    finalize_run(context)

    assert submit_run(context) == 99
    assert read_run_state(context)["phase"] == "submitted"


def test_submit_finalized_accepts_already_removed_temp_root(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    _draft(
        context,
        status="pass",
        observed_behavior="matched",
        expected_behavior="matched",
    )
    finalize_run(context)
    shutil.rmtree(context.run_root)

    assert submit_run(context) == 99
    assert read_run_state(context)["phase"] == "submitted"


def test_submit_submitted_returns_99(tmp_path: Path) -> None:
    context = _context(tmp_path)
    state = read_run_state(context)
    state["phase"] = "submitted"
    (context.result_root / "run-state.json").write_text(json.dumps(state))
    assert submit_run(context) == 99


def test_submit_prepared_is_rejected(tmp_path: Path) -> None:
    context = create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    with pytest.raises(StateError, match="evaluate"):
        submit_run(context)


def test_submit_evaluated_with_missing_run_root_is_illegal(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    _draft(
        context,
        status="pass",
        observed_behavior="matched",
        expected_behavior="matched",
    )
    shutil.rmtree(context.run_root)
    with pytest.raises(StateError, match="cleaned before finalization"):
        submit_run(context)
```

- [ ] **Step 3: Run review tests and verify old campaign API fails**

Run:

```bash
rtk pytest tests/validation/test_review.py -q
```

Expected: FAIL because review functions still require campaign state.

- [ ] **Step 4: Rewrite run-log drafting and validation**

Keep `_parse_front_matter`. Replace `_build_front_matter` with:

```python
def _build_front_matter(evidence: dict[str, object]) -> str:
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
        "status": evidence["status"],
        "observed_behavior": evidence["observed_behavior"],
        "expected_behavior": evidence["expected_behavior"],
        "critical_expectations": evidence["critical_expectations"],
        "evidence": evidence["evidence"],
        "failed_objective_check_ids": evidence[
            "failed_objective_check_ids"
        ],
        "baseline_drift": evidence["baseline_drift"],
        "user_home_paths": evidence["user_home_paths"],
    }
    for optional in (
        "defect",
        "unresolved_reason",
        "reviewer_observation",
        "execution_observation",
    ):
        if optional in evidence:
            fields[optional] = evidence[optional]
    return yaml.safe_dump(fields, sort_keys=False, allow_unicode=True)
```

`write_run_log_draft` must write the front matter and preserve the existing
human-readable headings, but it must not add campaign, variant, workspace-state,
review-state, or audit-log fields.

Add:

```python
def _validate_human_review(front_matter: dict[str, Any]) -> None:
    serialized = yaml.safe_dump(front_matter, allow_unicode=True)
    if "REVIEW_REQUIRED" in serialized:
        raise StateError("run log still contains REVIEW_REQUIRED")

    status = front_matter.get("status")
    if status not in {"pass", "defect-found", "anomaly-needs-rerun"}:
        raise StateError(f"invalid review status: {status!r}")
    if not front_matter.get("observed_behavior"):
        raise StateError("observed_behavior is required")
    if not front_matter.get("expected_behavior"):
        raise StateError("expected_behavior is required")
    reviewer = front_matter.get("reviewer_observation")
    if not isinstance(reviewer, dict):
        raise StateError("reviewer_observation is required")
    execution = front_matter.get("execution_observation")
    if not isinstance(execution, dict):
        raise StateError("execution_observation is required")

    failed = front_matter.get("failed_objective_check_ids") or []
    if status == "pass":
        if failed:
            raise StateError("pass rejected: failed objective checks exist")
        if front_matter.get("baseline_drift"):
            raise StateError("pass rejected: baseline_drift is true")
    elif status == "defect-found":
        defect = front_matter.get("defect")
        if not isinstance(defect, dict):
            raise StateError("defect-found requires defect")
        for field in ("severity", "suspected_layer", "reproduction_steps"):
            if not defect.get(field):
                raise StateError(f"defect-found requires defect.{field}")
    elif not front_matter.get("unresolved_reason"):
        raise StateError(
            "anomaly-needs-rerun requires unresolved_reason"
        )
```

- [ ] **Step 5: Implement finalize and clean**

```python
def finalize_run(context: RunContext) -> dict[str, object]:
    state = read_run_state(context)
    if state["phase"] == "finalized":
        return state
    if state["phase"] != "evaluated":
        raise StateError(
            f"cannot finalize run in phase {state['phase']}"
        )

    log_path = context.result_root / "run-log.md"
    if not log_path.is_file():
        raise StateError("run-log.md not found")
    transcript = context.result_root / "evidence/transcript.txt"
    if not transcript.is_file():
        raise StateError("evidence/transcript.txt not found")
    content = log_path.read_text(encoding="utf-8")
    front_matter = _parse_front_matter(content)
    _validate_human_review(front_matter)

    finalized_at = utc_now()
    # The run log calls this submitted_at because the human judgment has been
    # accepted. Run-state keeps finalized_at distinct from cleanup completion.
    front_matter["submitted_at"] = finalized_at
    rendered = yaml.safe_dump(
        front_matter,
        sort_keys=False,
        allow_unicode=True,
    )
    end = content.find("---", 3)
    body = content[end + 3:] if end != -1 else ""
    atomic_write_text(log_path, f"---\n{rendered}---{body}")
    transition_phase(
        context,
        "finalized",
        finalized_at=finalized_at,
    )
    return {"phase": "finalized", "finalized_at": finalized_at}


def _clean_temporary_run(context: RunContext) -> None:
    if not context.run_root.exists():
        return
    marker = read_marker(context.run_root)
    if marker.get("run_id") != context.run_id:
        raise StateError("temporary run marker mismatch")
    shutil.rmtree(context.run_root)


def submit_run(context: RunContext) -> int:
    state = read_run_state(context)
    phase = state["phase"]
    if phase == "submitted":
        return 99
    if phase == "prepared":
        raise StateError("run must be evaluated before submit")
    if not (context.result_root / "evidence/transcript.txt").is_file():
        raise StateError("evidence/transcript.txt not found")
    if phase == "evaluated":
        if not context.run_root.is_dir():
            raise StateError("run was cleaned before finalization")
        finalize_run(context)
    elif phase != "finalized":
        raise StateError(f"invalid submit phase: {phase}")

    _clean_temporary_run(context)
    submitted_at = utc_now()
    transition_phase(
        context,
        "submitted",
        submitted_at=submitted_at,
    )
    return 99
```

Delete `reopen_run`, campaign close, campaign summary, and chmod logic.

- [ ] **Step 6: Run review tests**

Run:

```bash
rtk pytest \
  tests/validation/test_review.py \
  tests/validation/test_run.py \
  -q
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
rtk git add \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/review.py \
  tests/validation/test_review.py
rtk git commit -m "feat(validation): submit reviewed runs"
```

---

### Task 8: Add Public `aiqt-pol` Console CLI

**Files:**

- Create: `src/ai_quant_toolkit/_pol_cli.py`
- Modify: `pyproject.toml`
- Rewrite: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/cli.py`
- Create: `tests/test_pol_cli.py`
- Create: `tests/validation/test_runner_cli.py`

- [ ] **Step 1: Add failing adapter tests**

Create `tests/test_pol_cli.py`:

```python
from __future__ import annotations

from pathlib import Path

import pytest

from ai_quant_toolkit import _pol_cli


def test_fixture_root_resolves_from_editable_source_tree() -> None:
    root = _pol_cli.fixture_root()
    assert (root / "cases.json").is_file()
    assert (root / "harness/cli.py").is_file()


def test_main_fails_clearly_when_fixture_root_missing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(_pol_cli, "fixture_root", lambda: tmp_path)
    assert _pol_cli.main(["setup"]) == 2
    assert "editable repository" in capsys.readouterr().err
```

- [ ] **Step 2: Add failing public CLI tests**

Create `tests/validation/test_runner_cli.py`:

```python
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pytest

from harness import cli
from harness.errors import PreflightError


def test_setup_dispatches_fixed_environment(
    monkeypatch: pytest.MonkeyPatch,
    harness_root: Path,
) -> None:
    called: list[bool] = []
    monkeypatch.setattr(
        "harness.cli.setup_test_environment",
        lambda: called.append(True) or {"installed": []},
    )
    assert cli.main(["setup"], fixture_root=harness_root) == 0
    assert called == [True]


def test_start_defaults_python_to_sys_executable(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    harness_root: Path,
) -> None:
    captured: dict[str, object] = {}
    monkeypatch.setattr(
        "harness.cli.start_run",
        lambda **kwargs: captured.update(kwargs),
    )
    assert cli.main(
        ["start", "case-02", "--model", "glm5.1"],
        fixture_root=harness_root,
    ) == 0
    assert captured["python_path"] == Path(sys.executable)


def test_start_does_not_create_run_when_fixture_verification_fails(
    monkeypatch: pytest.MonkeyPatch,
    harness_root: Path,
) -> None:
    monkeypatch.setattr(
        "harness.cli.verify_fixtures",
        lambda root, document: {
            "valid": False,
            "errors": ["hash mismatch"],
            "details": {},
        },
    )
    created: list[bool] = []
    monkeypatch.setattr(
        "harness.cli.create_run_context",
        lambda **kwargs: created.append(True),
    )

    assert cli.main(
        ["start", "case-02", "--model", "glm5.1"],
        fixture_root=harness_root,
    ) == 1
    assert created == []


def test_start_does_not_create_run_when_plugin_preflight_fails(
    monkeypatch: pytest.MonkeyPatch,
    harness_root: Path,
) -> None:
    monkeypatch.setattr(
        "harness.cli.verify_fixtures",
        lambda root, document: {
            "valid": True,
            "errors": [],
            "details": {},
        },
    )
    monkeypatch.setattr(
        "harness.cli.collect_baseline",
        lambda **kwargs: (_ for _ in ()).throw(
            PreflightError("required bundle is disabled")
        ),
    )
    created: list[bool] = []
    monkeypatch.setattr(
        "harness.cli.create_run_context",
        lambda **kwargs: created.append(True),
    )

    assert cli.main(
        ["start", "case-02", "--model", "glm5.1"],
        fixture_root=harness_root,
    ) == 1
    assert created == []


def test_start_rejects_relative_python_override(
    harness_root: Path,
) -> None:
    assert cli.main(
        [
            "start",
            "case-02",
            "--model",
            "glm5.1",
            "--python",
            "python",
        ],
        fixture_root=harness_root,
    ) == 1


def test_evaluate_requires_run_shell_contract(
    harness_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name in (
        "AIQT_POL_RUN_ROOT",
        "AIQT_POL_RUN_ID",
        "AIQT_POL_RESULTS_ROOT",
    ):
        monkeypatch.delenv(name, raising=False)
    assert cli.main(["evaluate"], fixture_root=harness_root) == 1


def test_submit_returns_shell_exit_signal(
    monkeypatch: pytest.MonkeyPatch,
    harness_root: Path,
) -> None:
    monkeypatch.setattr(
        "harness.cli.load_context_from_env",
        lambda: object(),
    )
    monkeypatch.setattr("harness.cli.submit_run", lambda context: 99)
    assert cli.main(["submit"], fixture_root=harness_root) == 99
```

- [ ] **Step 3: Run tests and verify missing adapter**

Run:

```bash
rtk pytest tests/test_pol_cli.py tests/validation/test_runner_cli.py -q
```

Expected: FAIL because `_pol_cli` and the new CLI do not exist.

- [ ] **Step 4: Implement the thin editable-repository adapter**

Create `src/ai_quant_toolkit/_pol_cli.py`:

```python
from __future__ import annotations

import sys
from pathlib import Path


def fixture_root() -> Path:
    return (
        Path(__file__).resolve().parents[2]
        / "docs/product-management/validation/fixtures/aiqt-pol-v0.1"
    )


def main(argv: list[str] | None = None) -> int:
    root = fixture_root()
    if not (root / "cases.json").is_file():
        print(
            "ERROR: aiqt-pol requires an editable Quant-Toolkit repository "
            "with the validation fixture pack.",
            file=sys.stderr,
        )
        return 2
    sys.path.insert(0, str(root))
    from harness.cli import main as harness_main
    return harness_main(argv, fixture_root=root)
```

- [ ] **Step 5: Add console script without overwriting version changes**

In `pyproject.toml`, preserve `version = "0.1.1"` and add this table after the
existing optional-dependency tables so it forms a separate diff hunk:

```toml
[project.scripts]
aiqt-pol = "ai_quant_toolkit._pol_cli:main"
```

- [ ] **Step 6: Rewrite public CLI**

Replace `harness/cli.py` with a parser containing only:

```python
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="aiqt-pol",
        description="AIQT PoL single-run test runner",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("setup", help="Install and validate test bundles")

    start = sub.add_parser("start", help="Start one isolated Case run")
    start.add_argument("case", help="Case ID, for example case-02")
    start.add_argument("--model", required=True)
    start.add_argument("--python", type=Path, default=Path(sys.executable))

    sub.add_parser("evaluate", help="Archive one exported transcript")
    sub.add_parser("submit", help="Finalize review and clean the run")
    return parser
```

Add command dispatch:

Import `read_run_state` together with `create_run_context` from `harness.run`,
and import `HarnessError` plus `StateError` from `harness.errors`.

```python
def start_run(
    *,
    fixture_root: Path,
    case_id: str,
    model: str,
    python_path: Path,
) -> None:
    if not python_path.is_absolute():
        raise PreflightError(
            "--python must be an absolute path",
            details={"python_path": str(python_path)},
        )
    document = load_case_document(fixture_root)
    case_by_id(document, case_id)
    fixture_result = verify_fixtures(fixture_root, document)
    if not fixture_result["valid"]:
        raise FixtureError(
            "fixture verification failed",
            details={"errors": fixture_result["errors"]},
        )
    baseline = collect_baseline(
        python=python_path,
        model=model,
        home=Path.home(),
        fixture_root=fixture_root,
    )
    context = create_run_context(
        case_id=case_id,
        model=model,
        python_path=python_path,
        results_root=_results_root(fixture_root),
        temp_root=_temp_root(),
    )
    prepared_at = read_run_state(context)["prepared_at"]
    baseline.update(
        {
            "run_id": context.run_id,
            "case_id": case_id,
            "prepared_at": prepared_at,
        }
    )
    atomic_write_json(context.result_root / "baseline.json", baseline)
    try:
        prepare_run(context, fixture_root)
        launch_run_shell(context)
    except HarnessError as exc:
        exc.details.setdefault("run_id", context.run_id)
        exc.details.setdefault("temporary_run_root", str(context.run_root))
        exc.details.setdefault("result_root", str(context.result_root))
        raise
    except OSError as exc:
        raise StateError(
            "failed to prepare or launch the run shell",
            details={
                "run_id": context.run_id,
                "temporary_run_root": str(context.run_root),
                "result_root": str(context.result_root),
                "recovery": "inspect or manually delete the temporary run root",
            },
        ) from exc


def main(
    argv: list[str] | None = None,
    *,
    fixture_root: Path,
) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "setup":
            setup_test_environment()
            return 0
        if args.command == "start":
            start_run(
                fixture_root=fixture_root,
                case_id=args.case,
                model=args.model,
                python_path=args.python,
            )
            return 0
        context = load_context_from_env()
        if args.command == "evaluate":
            result = evaluate_run(context, fixture_root)
            print(f"Run log: {result['run_log']}")
            return 0
        return submit_run(context)
    except HarnessError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        if exc.details:
            print(json.dumps(exc.details, ensure_ascii=False), file=sys.stderr)
        return 1
```

`_results_root(fixture_root)` defaults to
`fixture_root.parent.parent / "results"` and honors
`AIQT_POL_RESULTS_ROOT`. `_temp_root()` defaults to
`Path(tempfile.gettempdir()) / "aiqt-pol"` and honors
`AIQT_POL_TEMP_ROOT`. Preserve the existing absolute/relative/file-path
validation behavior.

- [ ] **Step 7: Run CLI tests**

Run:

```bash
rtk pytest \
  tests/test_pol_cli.py \
  tests/validation/test_runner_cli.py \
  -q
```

Expected: PASS.

- [ ] **Step 8: Reinstall editable package and check help**

Run:

```bash
rtk python -m pip install -e .
rtk aiqt-pol --help
rtk aiqt-pol start --help
```

Expected:

- Commands listed: `setup`, `start`, `evaluate`, `submit`.
- No campaign, variant, linked-run, or verify options.

- [ ] **Step 9: Commit**

```bash
rtk git add -p pyproject.toml
# Answer "y" only for the new [project.scripts] hunk. Leave the pre-existing
# version 0.1.1 hunk unstaged.
rtk git add \
  src/ai_quant_toolkit/_pol_cli.py \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/cli.py \
  tests/test_pol_cli.py \
  tests/validation/test_runner_cli.py
rtk git commit -m "feat(validation): add aiqt-pol console runner"
```

---

### Task 9: Verify Real Shell Exit Semantics

**Files:**

- Modify: `tests/validation/test_shell.py`
- Modify: `tests/validation/test_runner_cli.py`

- [ ] **Step 1: Add a subprocess shell test for `submit --help`**

Add to `tests/validation/test_shell.py`:

```python
def test_submit_help_does_not_exit_wrapper_shell(tmp_path: Path) -> None:
    fake = tmp_path / "aiqt-pol"
    fake.write_text(
        "#!/bin/sh\n"
        "if [ \"$1\" = submit ] && [ \"$2\" = --help ]; then exit 0; fi\n"
        "exit 1\n"
    )
    fake.chmod(0o755)
    wrapper = tmp_path / "wrapper.zsh"
    wrapper.write_text(
        "aiqt-pol() {\n"
        f"  command \"{fake}\" \"$@\"\n"
        "  status=$?\n"
        "  if [ \"$status\" -eq 99 ]; then exit 0; fi\n"
        "  return \"$status\"\n"
        "}\n"
        "aiqt-pol submit --help\n"
        "print -r -- STILL_RUNNING\n"
    )

    result = subprocess.run(
        ["/bin/zsh", "-d", str(wrapper)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "STILL_RUNNING" in result.stdout
```

- [ ] **Step 2: Add a subprocess shell test for exit code 99**

Add:

```python
def test_submit_99_exits_wrapper_before_next_command(tmp_path: Path) -> None:
    fake = tmp_path / "aiqt-pol"
    fake.write_text("#!/bin/sh\nexit 99\n")
    fake.chmod(0o755)
    wrapper = tmp_path / "wrapper.zsh"
    wrapper.write_text(
        "aiqt-pol() {\n"
        f"  command \"{fake}\" \"$@\"\n"
        "  status=$?\n"
        "  if [ \"$status\" -eq 99 ]; then exit 0; fi\n"
        "  return \"$status\"\n"
        "}\n"
        "aiqt-pol submit\n"
        "print -r -- SHOULD_NOT_PRINT\n"
    )

    result = subprocess.run(
        ["/bin/zsh", "-d", str(wrapper)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "SHOULD_NOT_PRINT" not in result.stdout
```

- [ ] **Step 3: Add PATH shadowing coverage**

Add:

```python
def test_wrapper_uses_baked_path_when_path_contains_shadow(
    tmp_path: Path,
) -> None:
    real = tmp_path / "real-aiqt-pol"
    real.write_text("#!/bin/sh\nprintf REAL\n")
    real.chmod(0o755)
    shadow_dir = tmp_path / "shadow"
    shadow_dir.mkdir()
    shadow = shadow_dir / "aiqt-pol"
    shadow.write_text("#!/bin/sh\nprintf SHADOW\n")
    shadow.chmod(0o755)

    script = tmp_path / "wrapper.zsh"
    script.write_text(
        f"export PATH='{shadow_dir}:$PATH'\n"
        "aiqt-pol() {\n"
        f"  command \"{real}\" \"$@\"\n"
        "}\n"
        "aiqt-pol evaluate\n"
    )
    result = subprocess.run(
        ["/bin/zsh", "-d", str(script)],
        capture_output=True,
        text=True,
    )
    assert result.stdout == "REAL"
```

- [ ] **Step 4: Add one local end-to-end run test**

Add to `tests/validation/test_runner_cli.py`:

```python
def test_single_run_evaluate_submit_end_to_end(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    from harness.archive import evaluate_run
    from harness.prepare import prepare_run
    from harness.review import submit_run
    from harness.run import (
        create_run_context,
        read_run_state,
    )

    context = create_run_context(
        case_id="case-01",
        model="glm5.1",
        python_path=Path(sys.executable),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    prepare_run(context, harness_root)
    (context.workspace / "conversation-e2e.txt").write_text(
        "│ GLM-5.1 · API Usage Billing │\ncompleted",
        encoding="utf-8",
    )

    evaluate_run(context, harness_root)
    log = context.result_root / "run-log.md"
    content = log.read_text(encoding="utf-8")
    content = content.replace("status: REVIEW_REQUIRED", "status: pass")
    content = content.replace(
        "observed_behavior: REVIEW_REQUIRED",
        "observed_behavior: Behavior matched the Case expectations.",
    )
    content = content.replace(
        "expected_behavior: REVIEW_REQUIRED",
        "expected_behavior: Behavior should match the Case expectations.",
    )
    replacements = {
        "reviewer_invoked: REVIEW_REQUIRED": "reviewer_invoked: unknown",
        "issues_raised: REVIEW_REQUIRED": "issues_raised: []",
        "revision_count: REVIEW_REQUIRED": "revision_count: 0",
        "final_pass_observed: REVIEW_REQUIRED": (
            "final_pass_observed: unknown"
        ),
        "final_state: REVIEW_REQUIRED": "final_state: completed",
        "last_observed_step: REVIEW_REQUIRED": (
            "last_observed_step: final response"
        ),
        "elapsed_minutes: REVIEW_REQUIRED": "elapsed_minutes: 1",
        "operator_interventions: REVIEW_REQUIRED": (
            "operator_interventions: []"
        ),
        "generated_artifacts: REVIEW_REQUIRED": "generated_artifacts: []",
    }
    for old, new in replacements.items():
        content = content.replace(old, new)
    log.write_text(content, encoding="utf-8")

    assert submit_run(context) == 99
    assert read_run_state(context)["phase"] == "submitted"
    assert (context.result_root / "evidence/transcript.txt").is_file()
    assert (context.result_root / "run-log.md").is_file()
    assert not context.run_root.exists()
```

- [ ] **Step 5: Run shell and end-to-end integration tests**

Run:

```bash
rtk pytest \
  tests/validation/test_shell.py \
  tests/validation/test_runner_cli.py::test_single_run_evaluate_submit_end_to_end \
  -q
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
rtk git add \
  tests/validation/test_shell.py \
  tests/validation/test_runner_cli.py
rtk git commit -m "test(validation): cover run shell control"
```

---

### Task 10: Remove Campaign and Integrity Infrastructure

**Files:**

- Delete: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/campaign.py`
- Delete: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/state.py`
- Delete: `tests/validation/test_campaign_cli.py`
- Delete: `tests/validation/test_state.py`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/archive.py`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/review.py`
- Modify: remaining validation tests

- [ ] **Step 1: Search for legacy references**

Run:

```bash
rtk rg -n \
  'campaign|variant|linked_run|archive-manifest|verify_archive|reopen_run|close_campaign|discard_prepared_run|clean_orphan' \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness \
  tests/validation
```

Classify every match:

- Product term in historical design docs: handled in Task 11.
- Old executable implementation/test reference: delete or replace in this task.
- `anomaly-needs-rerun` status string: keep; it is a human judgment status, not
  a routing variant.

- [ ] **Step 2: Delete obsolete files**

Use `apply_patch` to delete:

- `campaign.py`
- `harness/state.py`
- `test_campaign_cli.py`
- `test_state.py`

- [ ] **Step 3: Remove obsolete functions and imports**

Ensure:

- `archive.py` has no `_write_manifest`, `verify_archive`, campaign state
  imports, variant field, or immutable-archive wording.
- `review.py` has no campaign close, reopen, chmod, filelock, campaign state,
  workspace-state, or review-state logic.
- `prepare.py` has no campaign ID, variant, linked-run, orphan, or discard
  code.
- `cli.py` has no old command parser branches.

- [ ] **Step 4: Remove obsolete tests, not product coverage**

Delete assertions whose only subject was:

- campaign registry
- campaign locking
- campaign close/summary
- linked runs
- forced routing
- archive manifests
- verify command
- reopen/chmod
- skip-archive discard
- orphan discovery

Keep or migrate tests for:

- marker safety
- atomic writes
- fixture verification
- secret scan
- objective checks
- symlink rejection
- baseline facts
- run-log status validation

- [ ] **Step 5: Run the validation suite**

Run:

```bash
rtk pytest tests/validation/ -q
```

Expected: PASS with no imports from deleted modules.

- [ ] **Step 6: Verify no executable legacy references remain**

Run:

```bash
rtk rg -n \
  'from harness\\.state|import harness\\.state|campaign\\.py|archive-manifest|verify_archive|linked_run|target_agent|routing_mode|invocation_template' \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness \
  tests/validation \
  src/ai_quant_toolkit/_pol_cli.py
```

Expected: no matches.

- [ ] **Step 7: Commit**

```bash
rtk git add -A \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/campaign.py \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness \
  tests/validation
rtk git commit -m "refactor(validation): remove campaign harness"
```

---

### Task 11: Update Operator and Design Documentation

**Files:**

- Rewrite: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/README.md`
- Rewrite: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md`
- Modify: `docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md`
- Rewrite: `docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md`
- Modify: `docs/superpowers/specs/2026-06-09-aiqt-pol-campaign-harness-design.md`
- Modify: `docs/product-management/validation/aiqt-pol-case-pack-v0.1.md`

- [ ] **Step 1: Rewrite README to the four-command workflow**

Use this lifecycle:

```markdown
## Workflow

Install the editable package and validation dependencies:

```bash
python -m pip install -e .
python -m pip install -r \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/requirements-validation.txt
```

Prepare Claude Code once:

```bash
aiqt-pol setup
```

Run one Case:

```bash
aiqt-pol start case-02 --model glm5.1
```

Inside the dedicated shell:

```bash
claude
# Export exactly one conversation-*.txt into the workspace.
aiqt-pol evaluate
# Fill the printed run-log.md path.
aiqt-pol submit
```
```

Document:

- `--python` default and override.
- Exactly one transcript rule.
- `submit` exits the run shell only on success.
- Failed evaluate/submit preserves workspace.
- Abandoned run directories require manual deletion.
- No campaign, variant, resume, verify, or close commands.

- [ ] **Step 2: Rewrite `test-instructions.md` around human boundaries**

The document must state:

Human:

1. Run Claude.
2. Send exact Prompt/allowed Follow-up.
3. Observe behavior.
4. Export one `conversation-*.txt`.
5. Fill status, observed/expected behavior, elapsed time, interventions,
   Reviewer activity, and generated-artifact observations in `run-log.md`.

Automatic:

1. `setup` handles fixed bundle installation and verification.
2. `start` handles fixture validation, run IDs, directories, environment, and
   shell entry.
3. `evaluate` handles transcript discovery and evidence archival.
4. `submit` handles validation, finalize, cleanup, and shell exit.

- [ ] **Step 3: Mark the old Campaign design as superseded**

At the top of
`docs/superpowers/specs/2026-06-09-aiqt-pol-campaign-harness-design.md`, add:

```markdown
> **Superseded:** Operator workflow and executable architecture are replaced by
> `docs/superpowers/specs/2026-06-09-aiqt-pol-single-runner-design.md`.
> Retained only as historical design context.
```

Do not attempt to edit every historical section into the new design.

- [ ] **Step 4: Update exploratory test design**

Replace executable-flow sections with:

```text
aiqt-pol setup
aiqt-pol start case-02 --model glm5.1
operator runs Claude and exports transcript
aiqt-pol evaluate
operator fills run-log.md
aiqt-pol submit
```

Remove:

- campaign lifecycle
- routing-layer scoring
- forced-correct/forced-wrong Cases
- rerun variants and linked runs
- archive manifest and verify claims

Keep human defect statuses, severity rules, and Case 1-11 test purposes.
Replace the old rule that every `defect-found` or anomaly must cite a failed
objective-check ID. Objective-check IDs are required only when such checks
failed; qualitative product defects may rely on transcript/workspace evidence
and explicit reproduction steps.

- [ ] **Step 5: Rewrite the run-log template for run-local review**

Remove `campaign_id`, `workspace_state`, `review_state`, `operator`,
`started_at`, `ended_at`, `transcript_status`, `non_finalization_reason`,
reopen lifecycle, chmod claims, and audit-log wording.

Document these machine fields:

```yaml
case_id:
run_id:
host: claude-code
expected_model:
observed_model:
model_match: true | false | unknown
python_path:
enabled_bundles: {}
prepared_at:
evaluated_at:
baseline_drift: true | false
user_home_paths: []
evidence:
  transcript: evidence/transcript.txt
  workspace: evidence/workspace
  fixture_validation: evidence/fixture-validation.json
  objective_checks: evidence/objective-checks.json
```

Document these human fields:

```yaml
status: REVIEW_REQUIRED
observed_behavior: REVIEW_REQUIRED
expected_behavior: REVIEW_REQUIRED
critical_expectations: []
failed_objective_check_ids: []
defect:
  severity:
  suspected_layer:
  reproduction_steps:
unresolved_reason:
reviewer_observation:
  reviewer_invoked: REVIEW_REQUIRED
  issues_raised: REVIEW_REQUIRED
  revision_count: REVIEW_REQUIRED
  final_pass_observed: REVIEW_REQUIRED
execution_observation:
  final_state: REVIEW_REQUIRED
  last_observed_step: REVIEW_REQUIRED
  elapsed_minutes: REVIEW_REQUIRED
  operator_interventions: REVIEW_REQUIRED
  generated_artifacts: REVIEW_REQUIRED
```

Clarify:

- `pass` requires no failed objective checks and no baseline drift.
- `defect-found` requires defect severity, layer, and reproduction steps.
- A qualitative defect may have no objective-check ID; transcript/workspace
  evidence plus reproduction steps are sufficient.
- `anomaly-needs-rerun` requires `unresolved_reason`; it does not create a
  linked or special rerun.
- Finalization adds `submitted_at` to the run log and `finalized_at` to
  run-state; successful cleanup adds run-state `submitted_at`.
- Files remain writable.

- [ ] **Step 6: Check documentation for removed commands**

Run:

```bash
rtk rg -n \
  'campaign\\.py|--variant|linked-run|forced-correct|forced-wrong|archive-manifest|verify --campaign|close --campaign|resume-run' \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/README.md \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md \
  docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md \
  docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md \
  docs/product-management/validation/aiqt-pol-case-pack-v0.1.md
```

Expected: no matches.

- [ ] **Step 7: Commit**

```bash
rtk git add \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/README.md \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md \
  docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md \
  docs/product-management/validation/aiqt-pol-run-log-template-v0.1.md \
  docs/product-management/validation/aiqt-pol-case-pack-v0.1.md \
  docs/superpowers/specs/2026-06-09-aiqt-pol-campaign-harness-design.md
rtk git commit -m "docs(validation): document single-run testing"
```

---

## Spec Coverage Map

| Design section | Implementation task |
|---|---|
| 1-5 Decision, goal, workflow, command surface | Tasks 8, 10, 11 |
| 6 Fixed Claude bundle setup | Task 3 |
| 7 Run creation, fixture/plugin preflight, layouts | Tasks 2, 4, 8 |
| 8 Environment contract, zsh isolation, exit 99 | Tasks 2, 5, 9 |
| 9 Transcript discovery, evidence, model observation, idempotency | Task 6 |
| 10 Human validation, finalize, clean, recovery matrix | Task 7 |
| 11 Minimal local state and abandoned-run limitation | Tasks 2, 7, 11 |
| 12 Case schema migration and Case 12 deletion | Task 1 |
| 13 Removed archive integrity features | Tasks 6, 10, 11 |
| 14 Historical data and campaign migration boundary | Tasks 10, 11, 12 |
| 15 Error principles | Tasks 2-9 |
| 16 Test strategy | Tasks 1-9, 12 |
| 17 Acceptance criteria | Task 12 |

---

### Task 12: Full End-to-End Verification

**Files:**

- Modify only if a verification failure exposes a defect in the files already
  changed by Tasks 1-11.

- [ ] **Step 1: Run all validation and installer tests**

Run:

```bash
rtk pytest \
  tests/validation/ \
  tests/installer/test_claude.py \
  tests/test_pol_cli.py \
  -q
```

Expected: all tests PASS.

- [ ] **Step 2: Run the full non-integration suite**

Run:

```bash
rtk pytest -q
```

Expected: all tests PASS.

- [ ] **Step 3: Verify canonical fixtures**

Because `campaign.py` is deleted, use the harness API:

```bash
rtk python - <<'PY'
from pathlib import Path
import sys

root = Path(
    "docs/product-management/validation/fixtures/aiqt-pol-v0.1"
).resolve()
sys.path.insert(0, str(root))

from harness.fixtures import verify_fixtures
from harness.spec import load_case_document

result = verify_fixtures(root, load_case_document(root))
assert result["valid"], result["errors"]
print("Fixture verification: PASS")
PY
```

Expected: `Fixture verification: PASS`.

- [ ] **Step 4: Verify installed CLI surface**

Run:

```bash
rtk python -m pip install -e .
rtk aiqt-pol --help
rtk aiqt-pol start --help
rtk sh -c 'aiqt-pol evaluate >/tmp/aiqt-pol-out 2>/tmp/aiqt-pol-err; test $? -ne 0'
rtk cat /tmp/aiqt-pol-err
```

Expected:

- Help lists only `setup`, `start`, `evaluate`, `submit`.
- `start` accepts `CASE`, `--model`, and optional `--python`.
- `evaluate` outside a run shell fails with a concrete run-shell message.

- [ ] **Step 5: Run a no-exec start smoke test**

Use a test-only monkeypatch path, not a real interactive shell:

```bash
rtk pytest \
  tests/validation/test_runner_cli.py::test_start_defaults_python_to_sys_executable \
  tests/validation/test_shell.py::test_launch_uses_execve_with_zdotdir_and_no_global_rcs \
  -q
```

Expected: PASS.

- [ ] **Step 6: Check removed concepts and runtime pollution**

Run:

```bash
rtk rg -n \
  'variant_kind|linked_run|target_agent|routing_mode|invocation_template|forced-correct|forced-wrong|forced-misrouting|archive-manifest|verify_archive|workspace_state|review_state' \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1 \
  tests/validation \
  src/ai_quant_toolkit/_pol_cli.py

rtk sh -c 'test ! -e docs/product-management/validation/fixtures/aiqt-pol-v0.1/results'
rtk sh -c 'test ! -e docs/product-management/validation/fixtures/aiqt-pol-v0.1/temp'
```

Expected:

- `rg` has no matches except historical superseded design references outside
  the searched fixture implementation tree.
- No runtime directory exists inside the canonical fixture pack.

- [ ] **Step 7: Review final diff scope**

Run:

```bash
rtk git status --short
rtk git diff --check
rtk git diff --stat
```

Confirm:

- No unrelated dirty files are staged.
- Existing user version/plugin changes remain intact.
- Historical `results/campaign_*` evidence was not touched.

- [ ] **Step 8: Request code review**

Use `superpowers:requesting-code-review` against the complete implementation.
Resolve Blocker/High findings before the final commit.

- [ ] **Step 9: Final commit if review fixes were needed**

Stage only review-fix hunks from the runner scope:

```bash
rtk git add -p -- \
  docs/product-management/validation \
  docs/superpowers/specs \
  src/ai_quant_toolkit/_pol_cli.py \
  tests/validation \
  tests/test_pol_cli.py
rtk git diff --cached --check
rtk git commit -m "fix(validation): address runner review"
```
