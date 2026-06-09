# AIQT PoL Runtime Path Isolation Fix Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Keep canonical fixtures versioned while routing campaign results and temporary run workspaces outside the fixture pack, with subprocess tests fully isolated under pytest temporary directories.

**Architecture:** Keep the harness in its current fixture-pack location. Add two small runtime-root resolvers to `harness/cli.py`, using environment overrides before approved defaults. Use an autouse pytest fixture to inject isolated roots into every validation test subprocess, then add regression checks proving the repository fixture root remains clean.

**Tech Stack:** Python 3.11+, pathlib, tempfile, pytest, subprocess, Git

---

## File Structure

**Modify:**

- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/cli.py`
  - Resolve result and temporary roots from environment variables or approved defaults.
- `tests/validation/conftest.py`
  - Inject per-test result and temporary roots for all subprocess tests.
- `tests/validation/test_campaign_cli.py`
  - Test path resolution, lifecycle isolation, and repository cleanliness.
- `tests/validation/test_state.py`
  - Make CLI state tests assert against isolated result roots.
- `tests/validation/test_prepare.py`
  - Remove misleading local temp setup and assert prepared runs use isolated temp roots.
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/README.md`
  - Document runtime paths and overrides.
- `.gitignore`
  - Defensively ignore fixture-local runtime directories.

**Delete locally, not from Git history:**

- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/results/`
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/temp/`

These directories are untracked automated-test pollution.

### Task 1: Implement Runtime Root Resolution

**Files:**

- Modify: `tests/validation/test_campaign_cli.py`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/cli.py`

- [ ] **Step 1: Add failing path-resolution tests**

Add this import to `tests/validation/test_campaign_cli.py`:

```python
from harness import cli as campaign_cli
from harness.errors import HarnessError
```

Add this test class after `_parse_json`:

```python
class TestRuntimeRoots:
    def test_results_root_defaults_to_validation_results(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("AIQT_POL_RESULTS_ROOT", raising=False)
        assert campaign_cli._results_root() == (
            FIXTURE_ROOT.parent.parent / "results"
        ).resolve()

    def test_empty_results_override_uses_default(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("AIQT_POL_RESULTS_ROOT", "")
        assert campaign_cli._results_root() == (
            FIXTURE_ROOT.parent.parent / "results"
        ).resolve()

    def test_temp_root_defaults_to_system_temp(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("AIQT_POL_TEMP_ROOT", raising=False)
        monkeypatch.setattr(
            campaign_cli.tempfile,
            "gettempdir",
            lambda: str(tmp_path),
        )
        assert campaign_cli._temp_root() == (tmp_path / "aiqt-pol").resolve()

    @pytest.mark.parametrize(
        ("env_name", "resolver"),
        [
            ("AIQT_POL_RESULTS_ROOT", campaign_cli._results_root),
            ("AIQT_POL_TEMP_ROOT", campaign_cli._temp_root),
        ],
    )
    def test_relative_override_resolves_from_current_directory(
        self,
        env_name: str,
        resolver,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv(env_name, "runtime-root")
        assert resolver() == (tmp_path / "runtime-root").resolve()

    @pytest.mark.parametrize(
        ("env_name", "resolver"),
        [
            ("AIQT_POL_RESULTS_ROOT", campaign_cli._results_root),
            ("AIQT_POL_TEMP_ROOT", campaign_cli._temp_root),
        ],
    )
    def test_override_rejects_existing_file(
        self,
        env_name: str,
        resolver,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        configured_root = tmp_path / "not-a-directory"
        configured_root.write_text("occupied", encoding="utf-8")
        monkeypatch.setenv(env_name, str(configured_root))

        with pytest.raises(HarnessError, match="not a directory"):
            resolver()
```

- [ ] **Step 2: Run tests and verify current implementation fails**

Run:

```bash
rtk pytest tests/validation/test_campaign_cli.py::TestRuntimeRoots -q
```

Expected: failures because `harness.cli` has no `tempfile` import or `_temp_root`,
the results default still points inside the fixture pack, and overrides are ignored.

- [ ] **Step 3: Implement minimal root resolvers**

Add imports near the top of
`docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/cli.py`:

```python
import os
import tempfile
```

Replace the existing `_results_root` and `_fixture_root` definitions with:

```python
def _fixture_root() -> Path:
    """Canonical fixture root directory."""
    return Path(__file__).resolve().parent.parent


def _resolve_runtime_root(env_name: str, default: Path) -> Path:
    raw_value = os.environ.get(env_name, "").strip()
    root = Path(raw_value).expanduser() if raw_value else default
    if not root.is_absolute():
        root = Path.cwd() / root
    root = root.resolve()
    if root.exists() and not root.is_dir():
        raise HarnessError(
            f"configured runtime root is not a directory: {root}",
            details={"environment_variable": env_name, "path": str(root)},
        )
    return root


def _results_root() -> Path:
    """Campaign evidence root."""
    default = _fixture_root().parent.parent / "results"
    return _resolve_runtime_root("AIQT_POL_RESULTS_ROOT", default)


def _temp_root() -> Path:
    """Prepared-run staging root."""
    default = Path(tempfile.gettempdir()) / "aiqt-pol"
    return _resolve_runtime_root("AIQT_POL_TEMP_ROOT", default)
```

In `_cmd_prepare`, replace:

```python
# Resolve temp root next to results root
temp_root = _results_root().parent / "temp"
temp_root.mkdir(parents=True, exist_ok=True)
```

with:

```python
temp_root = _temp_root()
temp_root.mkdir(parents=True, exist_ok=True)
```

- [ ] **Step 4: Run focused tests**

Run:

```bash
rtk pytest tests/validation/test_campaign_cli.py::TestRuntimeRoots -q
```

Expected: all `TestRuntimeRoots` tests pass.

- [ ] **Step 5: Commit**

```bash
rtk git add \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/harness/cli.py \
  tests/validation/test_campaign_cli.py
rtk git commit -m "fix(validation): isolate runtime roots"
```

### Task 2: Isolate Every CLI Subprocess Test

**Files:**

- Modify: `tests/validation/conftest.py`
- Modify: `tests/validation/test_campaign_cli.py`
- Modify: `tests/validation/test_state.py`
- Modify: `tests/validation/test_prepare.py`
- Delete locally: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/results/`
- Delete locally: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/temp/`

- [ ] **Step 1: Add the shared autouse runtime fixture**

Append to `tests/validation/conftest.py`:

```python
@pytest.fixture(autouse=True)
def cli_runtime_roots(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> dict[str, Path]:
    roots = {
        "results": tmp_path / "campaign-results",
        "temp": tmp_path / "campaign-temp",
    }
    monkeypatch.setenv("AIQT_POL_RESULTS_ROOT", str(roots["results"]))
    monkeypatch.setenv("AIQT_POL_TEMP_ROOT", str(roots["temp"]))
    return roots
```

All CLI subprocesses inherit these variables from pytest.

- [ ] **Step 2: Add a failing repository-cleanliness integration test**

Remove these constants from `tests/validation/test_campaign_cli.py`:

```python
RESULTS_ROOT = FIXTURE_ROOT / "results"
TEMP_ROOT = FIXTURE_ROOT / "temp"
```

Delete the unused `_init_campaign` helper.

Add this test to `TestFullLifecycle`:

```python
    def test_runtime_artifacts_stay_outside_fixture_root(
        self, cli_runtime_roots: dict[str, Path]
    ) -> None:
        proc = _run_cli(
            "init",
            "--python",
            sys.executable,
            "--model",
            "sonnet",
            "--json",
        )
        assert proc.returncode == 0, proc.stderr
        campaign_id = _parse_json(proc.stdout)["campaign_id"]

        proc = _run_cli(
            "prepare",
            "--campaign",
            campaign_id,
            "case-02",
            "--variant",
            "natural",
            "--json",
        )
        assert proc.returncode == 0, proc.stderr
        run = _parse_json(proc.stdout)

        assert (cli_runtime_roots["results"] / campaign_id).is_dir()
        assert Path(run["run_root"]).is_relative_to(cli_runtime_roots["temp"])
        assert not (FIXTURE_ROOT / "results").exists()
        assert not (FIXTURE_ROOT / "temp").exists()
```

- [ ] **Step 3: Run the regression test and verify pollution is detected**

Run:

```bash
rtk pytest \
  tests/validation/test_campaign_cli.py::TestFullLifecycle::test_runtime_artifacts_stay_outside_fixture_root \
  -q
```

Expected: FAIL because old fixture-local `results/` and `temp/` directories still
exist.

- [ ] **Step 4: Replace fixture-local path references in CLI tests**

In `tests/validation/test_campaign_cli.py`, update tests that inspect result or
temporary paths. Replace all four current fixture-local constant references:

- Line 137, `campaign_root = RESULTS_ROOT / cid`, inside
  `test_lifecycle_finish_finalize_verify_clean_close`.
- Line 274, `campaign_dir = RESULTS_ROOT / cid`, inside
  `test_check_creates_no_new_files`.
- Line 337, `orphan_dir = TEMP_ROOT / "orphan_test"`, inside
  `test_clean_orphan_via_cli`.
- Line 430, `campaign_root = RESULTS_ROOT / cid`, inside
  `test_reopen_finalized_run`.

Use these method signatures and replacements:

```python
def test_lifecycle_finish_finalize_verify_clean_close(
    self, cli_runtime_roots: dict[str, Path]
) -> None:
    ...
    campaign_root = cli_runtime_roots["results"] / cid
```

```python
def test_check_creates_no_new_files(
    self, cli_runtime_roots: dict[str, Path]
) -> None:
    ...
    campaign_dir = cli_runtime_roots["results"] / cid
```

```python
def test_clean_orphan_via_cli(
    self, cli_runtime_roots: dict[str, Path]
) -> None:
    ...
    orphan_dir = cli_runtime_roots["temp"] / "orphan_test"
```

```python
def test_reopen_finalized_run(
    self, cli_runtime_roots: dict[str, Path]
) -> None:
    ...
    campaign_root = cli_runtime_roots["results"] / cid
```

Keep `_run_cli` unchanged; subprocesses inherit the autouse fixture environment.
The remaining `_run_cli` calls in `test_state.py` and `test_prepare.py` require no
path-specific edits because they do not inspect runtime locations.

- [ ] **Step 5: Make state CLI tests prove isolation**

Change `test_cli_init_creates_campaign` in `tests/validation/test_state.py` to:

```python
def test_cli_init_creates_campaign(
    cli_runtime_roots: dict[str, Path],
) -> None:
    proc = _run_cli(
        "init",
        "--python",
        sys.executable,
        "--model",
        "test-model",
        "--json",
    )
    assert proc.returncode == 0, proc.stderr
    campaign_id = json.loads(proc.stdout)["campaign_id"]
    assert (cli_runtime_roots["results"] / campaign_id).is_dir()
```

This removes the existing unused `results = tmp_path / "results"` assignment.

- [ ] **Step 6: Remove misleading setup from prepare CLI tests**

Change `test_cli_prepare_basic` in `tests/validation/test_prepare.py` to:

```python
def test_cli_prepare_basic(
    cli_runtime_roots: dict[str, Path],
) -> None:
    """CLI prepare creates a run under the isolated temp root."""
    proc_init = _run_cli(
        "init",
        "--python",
        sys.executable,
        "--model",
        "test-model",
        "--json",
    )
    assert proc_init.returncode == 0, proc_init.stderr
    cid = json.loads(proc_init.stdout)["campaign_id"]

    proc = _run_cli(
        "prepare",
        "--campaign",
        cid,
        "case-02",
        "--variant",
        "natural",
        "--json",
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    output = json.loads(proc.stdout)
    assert output["ok"] is True
    assert output["case_id"] == "case-02"
    assert Path(output["run_root"]).is_relative_to(cli_runtime_roots["temp"])
```

Remove the unused `monkeypatch` argument, `temp_dir`, and comments claiming the CLI
was monkeypatched.

- [ ] **Step 7: Delete current untracked pollution**

Run:

```bash
rtk rm -rf \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/results \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/temp
```

These are the untracked automated-test artifacts the user approved deleting.

- [ ] **Step 8: Run all subprocess-facing validation tests**

Run:

```bash
rtk pytest \
  tests/validation/test_campaign_cli.py \
  tests/validation/test_state.py \
  tests/validation/test_prepare.py \
  -q
```

Expected: all tests pass.

Then verify the fixture pack is still clean:

```bash
rtk sh -c 'test ! -e docs/product-management/validation/fixtures/aiqt-pol-v0.1/results'
rtk sh -c 'test ! -e docs/product-management/validation/fixtures/aiqt-pol-v0.1/temp'
```

Expected: both commands exit 0.

Verify no deleted fixture-local constants or references remain:

```bash
rtk rg -n 'RESULTS_ROOT|TEMP_ROOT' tests/validation/test_campaign_cli.py
```

Expected: no matches; `rg` exits 1.

- [ ] **Step 9: Commit**

```bash
rtk git add \
  tests/validation/conftest.py \
  tests/validation/test_campaign_cli.py \
  tests/validation/test_state.py \
  tests/validation/test_prepare.py
rtk git commit -m "test(validation): isolate CLI subprocesses"
```

### Task 3: Document and Defend the Runtime Boundary

**Files:**

- Modify: `.gitignore`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/README.md`

- [ ] **Step 1: Add defensive ignore rules**

After the existing validation results rule in `.gitignore`:

```gitignore
docs/product-management/validation/results/
```

add:

```gitignore
# Defensive: runtime state never belongs in canonical fixture packs
docs/product-management/validation/fixtures/*/results/
docs/product-management/validation/fixtures/*/temp/
```

- [ ] **Step 2: Document runtime path behavior**

Add this section after `## Prerequisites` in the fixture README:

````markdown
## Runtime Paths

Canonical fixtures and harness source stay in this directory. Runtime state is
stored elsewhere:

- Campaign evidence: `docs/product-management/validation/results/`
- Prepared-run staging: `${TMPDIR}/aiqt-pol/`

Override either root before invoking `campaign.py`:

```bash
export AIQT_POL_RESULTS_ROOT=/path/to/results
export AIQT_POL_TEMP_ROOT=/path/to/temp
```

Empty variables use the defaults. Relative override paths resolve from the current
working directory. A configured path that already exists as a file is rejected.

Validation tests override both roots with pytest temporary directories. Running
the suite must not create `results/` or `temp/` inside this fixture pack.
````

- [ ] **Step 3: Verify ignore behavior and README formatting**

Run:

```bash
rtk git check-ignore -v \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/results/example \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/temp/example
rtk git diff --check -- .gitignore \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/README.md
```

Expected: both sample paths match the new defensive rules; diff check exits 0.

- [ ] **Step 4: Commit**

```bash
rtk git add \
  .gitignore \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/README.md
rtk git commit -m "docs(validation): define runtime storage"
```

### Task 4: Verify the Complete Fix

**Files:**

- No source changes expected.

- [ ] **Step 1: Run the full validation suite**

```bash
rtk pytest tests/validation/ -q
```

Expected: all validation tests pass.

- [ ] **Step 2: Verify canonical fixtures**

```bash
rtk python \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/campaign.py \
  fixtures verify
```

Expected:

```text
Fixture verification: PASS
```

- [ ] **Step 3: Prove tests did not recreate runtime directories**

```bash
rtk sh -c 'test ! -e docs/product-management/validation/fixtures/aiqt-pol-v0.1/results'
rtk sh -c 'test ! -e docs/product-management/validation/fixtures/aiqt-pol-v0.1/temp'
rtk git status --short
```

Expected:

- both absence checks exit 0;
- no fixture-local runtime artifacts appear;
- only pre-existing unrelated worktree changes remain.

- [ ] **Step 4: Inspect committed scope**

```bash
rtk git log -3 --oneline
rtk git show --stat --oneline HEAD~2..HEAD
```

Expected: three focused commits covering root resolution, subprocess isolation,
and documentation. No unrelated files are included.
