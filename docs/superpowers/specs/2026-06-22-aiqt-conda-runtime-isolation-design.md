# AIQT Conda Runtime Isolation and Base Repair Design

## Problem

AIQT currently runs through `/opt/anaconda3/bin/python`, while the Conda base
environment contains a mixed binary stack:

- pip owns NumPy `2.4.6`, pandas `3.0.3`, SciPy `1.18.0`,
  `opencv-python-headless 4.13.0.92`, and XGBoost `3.2.0`;
- Conda defaults owns older NumPy-linked extensions including numexpr,
  Bottleneck, scikit-learn, scikit-image, PyTables, h5py, matplotlib, seaborn,
  and xarray.

Several Conda extensions were built against the NumPy 1.x ABI and fail under
the pip-installed NumPy 2.x runtime. The shell also prepends
`/opt/anaconda3/bin` even though base auto-activation is disabled, creating an
implicit state where no Conda environment is active but `python` and `pip`
still operate on base.

The goal is to give AIQT an isolated modern runtime, restore base to a
conservative internally compatible scientific stack, and remove implicit
Python selection from the shell.

## Goals

- Create a dedicated `aiqt` Conda environment using Python 3.12 and the latest
  mutually compatible NumPy 2.x, pandas 3.x, and data/test dependencies from
  conda-forge.
- Make `/opt/anaconda3/envs/aiqt/bin/python` the only registered AIQT runtime.
- Install pip-only data providers under constraints that prevent replacement
  of the Conda-owned scientific stack.
- Restore base to Conda-owned NumPy `1.26.4`, pandas `2.3.3`, and compatible
  builds of all currently affected scientific packages.
- Remove AIQT from base after the new runtime is verified.
- Keep `auto_activate_base: false`, retain `conda init`, and stop manually
  prepending Anaconda directories to `PATH`.
- Provide deterministic checkpoints and explicit rollback for every stage,
  especially the base repair window.
- Keep all environment design and implementation commits separate from the
  pre-existing dirty working tree.

## Non-Goals

- Do not clean all pip packages out of base.
- Do not reinstall Anaconda or reconstruct the complete base environment.
- Do not auto-upgrade unrelated packages.
- Do not add a `python=python3` alias.
- Do not make one lock file falsely claim cross-platform reproducibility.
- Do not treat AIQT `doctor` as a NumPy ABI checker.
- Do not silently downgrade the AIQT environment if NumPy 2 or pandas 3 exposes
  a real incompatibility.
- Do not modify `.condarc`; every environment operation specifies its channel
  explicitly.

## Current Facts

- `auto_activate_base` is already `false`.
- A fresh login shell has no `CONDA_PREFIX`, but `.zshrc` manually places
  `/opt/anaconda3/bin` and `/opt/anaconda3/condabin` before Homebrew and system
  paths.
- `~/.aiqt/python_path` currently contains `/opt/anaconda3/bin/python`.
- AIQT source and project metadata in the working tree both report version
  `0.1.7`; no version repair belongs in this work.
- The repository has unrelated uncommitted changes. New design and environment
  files must be committed by explicit path only.
- AIQT source uses stable NumPy/pandas APIs in the current scan.
- Current AkShare and Tushare releases accept pandas 3.
- AIQT `doctor` uses `find_spec()` for dependency status. It diagnoses runtime
  registry and bundle state but does not prove imports or ABI compatibility.
- `primitives list` imports registered primitive modules and is therefore a
  stronger runtime smoke test.
- `simple_returns(pd.Series(...))` is the minimum pandas-backed primitive smoke
  test.
- Conda revision history exists for base.
- `~/.aiqt` and its temporary replacement file can be placed on the same
  filesystem, so rename can provide an atomic registry switch.
- Compatible local recovery wheels are available for the five pip-owned base
  packages.

## Target State

### Shell

- Homebrew `python3` is the default Python command outside Conda.
- Bare `python` may be absent.
- `conda` remains available through the managed `conda init` block.
- No Conda environment activates automatically.
- Conda Python is selected only through `conda activate aiqt`,
  `conda activate base`, or an explicit interpreter path.

### AIQT Environment

- Prefix: `/opt/anaconda3/envs/aiqt`.
- Python is pinned to the 3.12 line.
- conda-forge owns Python, NumPy, pandas, pyarrow, pytest, and other binary or
  core dependencies.
- The successful solve selects a modern NumPy 2.x and pandas 3.x stack; exact
  versions and builds are locked after review.
- pip installs only the reviewed pip dependency closure for AkShare and
  Tushare, plus the editable AIQT repository.
- `~/.aiqt/python_path` points only to the AIQT interpreter.

### Base Environment

- Python remains `3.12.4`; a dry-run that replaces Python is rejected.
- Conda owns NumPy `1.26.4`, pandas `2.3.3`, SciPy, XGBoost, and the affected
  scientific extensions.
- The pip installations and metadata for NumPy, pandas, SciPy,
  `opencv-python-headless`, and XGBoost are removed before the Conda repair.
- OpenCV is not reinstalled in base because no retained base workload requires
  it.
- AIQT is not installed in base after runtime cutover.
- Unrelated pip packages remain untouched.

## Selected Approach

Use a staged in-place migration:

```text
backup and baseline
  -> create and verify aiqt
  -> repair and verify base
  -> switch AIQT runtime
  -> remove AIQT from base
  -> clean shell PATH
  -> verify both environments in a new shell
```

This ordering makes a verified AIQT runtime available before any base repair.
If base repair fails, AIQT work can continue while base recovery is handled.

Rejected alternatives:

- Repair base first: leaves no independent AIQT runtime during the highest-risk
  operation.
- Reinstall Anaconda: touches hundreds of unrelated packages and violates the
  surgical scope.
- Keep NumPy 2 in base and replace every old Conda extension with pip wheels:
  expands pip ownership and makes base harder to reason about.

## Repository Artifacts

### `environment.yml`

Human-maintained, cross-platform environment declaration:

- channel: `conda-forge`;
- Python: `3.12`;
- NumPy: `>=2,<3`;
- pandas: `>=3,<4`;
- core, test, and data dependencies available through Conda;
- `pip`;
- no AkShare, Tushare, or editable AIQT entry.

Every command still uses explicit `-c conda-forge`. The channel entry documents
the intended source but does not require changing `.condarc`.

### `environment.lock-osx-arm64.yml`

Machine-oriented exact lock generated from the approved successful environment:

- exact versions;
- exact builds;
- exact channels;
- platform-specific to `osx-arm64`;
- used for local reconstruction and possible future CI.

Future Linux or Windows support receives separate platform lock files. The
portable declaration remains `environment.yml`.

### `requirements-aiqt-pinned.txt`

Defines the pip top-level packages and exact approved versions:

The generated file contains one exact `akshare==X.Y.Z` entry and one exact
`tushare==X.Y.Z` entry, using the versions approved during the Stage 4 resolver
review.

It answers what pip should install, not how the dependency closure is allowed
to modify the scientific stack.

### `constraints-aiqt.txt`

Contains exact versions of the Conda-owned scientific packages that pip must
not replace:

The generated file contains exact `numpy==X.Y.Z`, `pandas==X.Y.Z`, and
`pyarrow==X.Y.Z` entries extracted from the platform lock.

The file is generated from `environment.lock-osx-arm64.yml`; it is not manually
maintained.

### `pip-allowlist.txt`

Version-free, PEP 503-normalized package names for the reviewed PyPI ownership
set:

- AkShare and Tushare;
- their complete approved transitive dependency closure;
- `ai-quant-toolkit`.

A provider upgrade that introduces a new PyPI dependency fails the ownership
audit until a human reviews and updates the allowlist.

### `scripts/sync-aiqt-constraints.py`

A Python script matching the existing repository script convention:

- reads `environment.lock-osx-arm64.yml`;
- extracts NumPy, pandas, and pyarrow versions;
- deterministically rewrites `constraints-aiqt.txt`;
- fails if a required package is absent, duplicated, ambiguous, or not sourced
  from conda-forge.

The dependency flow is one-way:

```text
environment.yml -> solver -> platform lock -> constraints
```

### `scripts/bootstrap-aiqt-env.py`

A bounded Python bootstrapper:

- requires `CONDA_PREFIX=/opt/anaconda3/envs/aiqt`;
- installs `requirements-aiqt-pinned.txt` with `constraints-aiqt.txt`;
- audits actual pip ownership against `pip-allowlist.txt`;
- installs AIQT with `pip install --no-deps -e .`;
- runs Stage 5 hard gates 1 through 4;
- writes verification evidence.

It does not create or delete environments, modify base, change the runtime
registry, edit shell configuration, change tests, or commit files. Stage 5 gate
5 is executed by the operator after bootstrap. If bootstrap partially installs
pip packages and then fails an audit, the disposable `aiqt` environment is
removed and recreated rather than repaired in place.

## Version Upgrade Workflow

1. Update the loose requirements in `environment.yml`.
2. Solve in a disposable or newly recreated `aiqt` environment.
3. Review exact version, build, and channel changes.
4. Generate `environment.lock-osx-arm64.yml`.
5. Regenerate `constraints-aiqt.txt`.
6. Dry-run the pip provider install and review the dependency closure.
7. Update `pip-allowlist.txt` only after review.
8. Run all Stage 5 gates.
9. Commit the declaration, lock, constraints, requirements, and allowlist
   changes together.

Direct `conda update` or unconstrained pip upgrades are not part of the model.

## Stage 5: AIQT Environment Gates

Base repair cannot begin until all hard gates pass.

### Hard Gate 1: Imports

The following must import successfully:

- NumPy;
- pandas;
- pyarrow;
- AkShare;
- Tushare;
- AIQT.

### Hard Gate 2: Ownership

- Every Conda dependency declared in `environment.yml`, including NumPy,
  pandas, and pyarrow, must be installed from conda-forge. This declared set is
  the ownership policy; there is no separate designated-package list.
- Every pip-owned package must appear in `pip-allowlist.txt`.
- AIQT must resolve as an editable install from the current repository.

The PyPI set is not mechanically limited to two packages because AkShare and
Tushare have legitimate pip-only transitive dependencies. Conda-owned packaging
infrastructure such as pip, setuptools, and wheel is not subject to the PyPI
allowlist.

### Hard Gate 3: Consistency

- Actual NumPy, pandas, and pyarrow versions exactly match
  `constraints-aiqt.txt`.
- `pip check` must exit successfully with no reported dependency errors.
- A fresh environment with non-empty `pip check` output fails the gate; there
  is no warning baseline or metadata-noise allowlist.

### Hard Gate 4: AIQT Runtime Smoke

- `doctor` succeeds for runtime registry, platform, bundle, and dependency
  presence diagnostics. It is explicitly ABI-neutral.
- `primitives list` succeeds, proving registered primitive modules can be
  imported.
- `simple_returns(pd.Series([1, 2, 3, 4, 5]))` returns a non-empty Series.

ABI confidence comes from real imports and primitive execution, not from
`doctor`.

### Hard Gate 5: Tests

Run the non-integration test suite.

Failure classification:

- Runtime code incompatibility: NumPy/pandas API or ABI failure in AIQT product
  code. Stop and repair product code, then restart Stage 5.
- Test contract drift: dtype, Copy-on-Write, or other changed semantics make a
  stale assertion fail while product behavior is correct. Repair the test, not
  product code. Stage 5 remains blocked until resolved.
- Pre-existing logic failure: demonstrably reproducible in the prior
  environment and causally unrelated to the dependency change. Record evidence
  as a soft failure; it does not block base repair.
- Unknown attribution: treat as a hard failure and investigate. Do not guess.

## Base Repair Design

### Dry-Run Review

Before any base package is removed, save the complete dry-run output and review:

- Python remains exactly `3.12.4`;
- NumPy resolves to `1.26.4`;
- pandas resolves to `2.3.3`;
- SciPy and XGBoost move from pip to compatible Conda builds;
- pip `opencv-python-headless 4.13.0.92` is removed and no OpenCV package is
  reinstalled in base;
- XGBoost resolves to a Conda `3.2.0` build compatible with NumPy 1.26.4;
- affected Conda extensions receive compatible builds;
- no unexpected Python rebuild or unrelated cascade occurs.

The base solve explicitly pins `python=3.12.4` and uses both
`-c conda-forge -c defaults`, avoiding implicit channel selection while
allowing compatible builds from either reviewed channel. OpenCV is intentionally
absent from the requested package set. The solve does not use
`--override-channels`. Any result that installs OpenCV, replaces Python, or
cannot satisfy the exact Python pin is rejected before base is modified.

### Transaction Window

Stage 6 runs continuously in one terminal session. During the interval after
pip uninstall and before Conda install:

- do not run AIQT through base;
- do not run Python import probes;
- do not let an IDE execute with the base interpreter;
- do not interrupt for unrelated work.

The five pip packages are removed together:

- NumPy;
- pandas;
- SciPy;
- `opencv-python-headless`;
- XGBoost.

XGBoost does not declare a NumPy 2 minimum, but it moves to Conda ownership to
keep the binary stack coherent.

After uninstall, inspect `site-packages` for orphan package metadata or shared
objects associated with those packages:

```bash
find /opt/anaconda3/lib/python3.12/site-packages -maxdepth 1 -type d \
  \( -iname 'numpy-*.dist-info' -o -iname 'pandas-*.dist-info' \
     -o -iname 'scipy-*.dist-info' -o -iname 'xgboost-*.dist-info' \
     -o -iname 'opencv_python_headless-*.dist-info' \) \
  -print
```

The expected output is empty before Conda installation. Package directories and
shared objects may still be present because Conda continues to register the old
builds. They are recorded and compared with `conda-meta` ownership, but are not
manually deleted unless proven unowned. The approved Conda reinstall is
responsible for replacing Conda-managed files.

## Checkpoint Model

Each stage writes:

```text
~/base-env-backup/checkpoints/stage-N/
├── base-conda-explicit.txt
├── base-environment.yml
├── base-pip-freeze.txt
├── base-conda-revision.txt
├── aiqt-environment.yml
├── aiqt-pip-freeze.txt
├── python_path.bak
├── zshrc.bak
├── conda-config.txt
└── verification/
    ├── imports.txt
    ├── pip-check.txt
    └── conda-ownership.txt
```

Files that do not yet exist are omitted. Stage 6 additionally contains
`recovery-wheels/` and the complete Conda dry-run JSON and human summary.

The current base revision is captured programmatically as an integer:

```bash
conda list -n base --revisions 2>/dev/null |
  awk '/^[0-9]+ \(.*\)/{n=$1} END{print n}'
```

An empty or non-numeric result is a hard stop.

## Rollback

### AIQT Environment Creation or Validation Failure

Remove the managed environment:

```bash
/opt/anaconda3/bin/conda env remove -n aiqt -y
/opt/anaconda3/bin/conda env list
```

If `aiqt` remains registered, stop for manual inspection. Only if Conda no
longer registers the environment and cannot manage the residual prefix may the
exact `/opt/anaconda3/envs/aiqt` directory be removed manually.

Repository rollback removes only files introduced by this work. It never uses
`git reset` and never touches the pre-existing dirty files.

### Base Recovery Wheels

Before pip uninstall:

1. Download exact wheels for the five current pip packages using
   `--only-binary=:all:` and `--no-deps`.
2. Require all five downloads to succeed.
3. Verify filenames, versions, architecture, Python compatibility, and hashes.

Any download failure aborts Stage 6 before base is modified.

### Conda Install Failure or Partial Commit

Restore the five wheels without network access:

```bash
/opt/anaconda3/bin/python -m pip install \
  --no-index \
  --no-deps \
  --force-reinstall \
  ~/base-env-backup/checkpoints/stage-6/recovery-wheels/*.whl
```

Then inspect Conda ownership for NumPy, pandas, and SciPy. If any package shows
Conda or conda-forge ownership, the transaction changed metadata and the
revision rollback path must also run.

### Conda Commit Succeeds but Verification Fails

Restore the captured revision, then restore the pip wheels:

```bash
revision="$(cat ~/base-env-backup/checkpoints/stage-6/base-conda-revision.txt)"
/opt/anaconda3/bin/conda install --revision "$revision" -y
/opt/anaconda3/bin/python -m pip install \
  --no-index \
  --no-deps \
  --force-reinstall \
  ~/base-env-backup/checkpoints/stage-6/recovery-wheels/*.whl
```

The recovery target is the original broken-but-known state, not a healthy state.
This prevents leaving base in the worse intermediate condition where NumPy is
missing.

If revision restoration fails, stop all automated writes to base. Continue AIQT
work through the already verified dedicated environment and reconstruct base
manually from the explicit export. Do not layer additional repair attempts.

### Runtime Registry Cutover

Internal order:

1. Require Stage 5 success.
2. Save the previous `~/.aiqt/python_path`.
3. Write the new path to a temporary file in `~/.aiqt`.
4. flush and atomically replace `python_path` with `os.replace()`.
5. execute a real AIQT import through the newly registered interpreter.
6. only then uninstall AIQT from base.

Failure handling:

- Before rename: delete the temporary file; the registry is unchanged.
- After rename but before validation: atomically restore the backup.
- Base uninstall failure: keep the new runtime registry and retry uninstall.
- Full rollback after base AIQT removal: reinstall base AIQT with
  `--no-deps -e .` first, then atomically restore the old registry path.

Existing IDE and agent sessions may cache the old runtime and must be restarted
after cutover.

### Shell Configuration

Before editing `.zshrc`, scan:

- repository `scripts/`, `src/`, and `docs/` for bare `python` calls; required
  corrections are in scope;
- user `~/bin`, shell aliases, IDE settings, and scheduled tasks; findings are
  reported but not automatically changed.

Remove only the manual `/opt/anaconda3/bin` and `/opt/anaconda3/condabin` path
entries. Keep the managed `conda init` block and
`auto_activate_base: false`.

Rollback restores the saved `.zshrc` and starts a new login shell. Repeatedly
sourcing `.zshrc` in the same process is not used as verification.

## Execution Stages

1. Capture baseline, backups, Conda configuration, runtime registry, shell
   configuration, import failures, and package ownership.
2. Commit this design document alone.
3. Add the static environment artifacts in an independent commit:
   `environment.yml`, `requirements-aiqt-pinned.txt`, `pip-allowlist.txt`,
   `scripts/bootstrap-aiqt-env.py`, and
   `scripts/sync-aiqt-constraints.py`.
4. Create the `aiqt` environment with explicit conda-forge and Python 3.12.
5. Generate `environment.lock-osx-arm64.yml`, derive
   `constraints-aiqt.txt`, bootstrap the environment, and pass all AIQT hard
   gates. After approval, commit the generated lock and constraints as a
   separate commit. Base remains untouched on failure.
6. Prepare local recovery wheels, approve the base dry-run, uninstall the five
   pip packages, and execute the Conda repair in one session.
7. Verify base imports, ownership, orphan metadata, and package consistency.
8. Atomically switch the AIQT runtime and uninstall AIQT from base.
9. Scan bare Python consumers and clean the shell PATH.
10. Verify the complete target state from a new login shell.

Each successful stage records a checkpoint. Any uncovered boundary returns to
design review rather than being decided ad hoc during execution.

## Final Verification

### AIQT

- imports for NumPy, pandas, pyarrow, AkShare, Tushare, and AIQT succeed;
- NumPy, pandas, and pyarrow match the lock and constraints;
- scientific packages are Conda-owned from conda-forge;
- all pip packages are allowlisted;
- AIQT is editable from this repository;
- `pip check` exits successfully with no dependency errors;
- `doctor`, `primitives list`, and `simple_returns` smoke tests succeed;
- non-integration tests meet the classified Stage 5 gate.

### Base

- imports succeed for NumPy, pandas, SciPy, numexpr, Bottleneck, scikit-learn,
  scikit-image, PyTables, h5py, matplotlib, seaborn, xarray, and XGBoost;
- NumPy is `1.26.4` and pandas is `2.3.3`;
- affected scientific packages show Conda ownership, not pip;
- no stale NumPy 2, pandas 3, SciPy 1.18, pip OpenCV 4.13, or pip XGBoost
  metadata remains;
- neither `opencv-python-headless`, Conda `opencv`, nor an importable `cv2`
  remains in base;
- `pip check` is reviewed and contains no new repair-induced errors;
- AIQT is absent.

### Shell and Runtime

- a new login shell has no active Conda environment;
- default `python3` resolves to Homebrew;
- bare `python` is not aliased;
- `conda activate aiqt` selects the dedicated AIQT interpreter;
- `conda activate base` selects base;
- `~/.aiqt/python_path` exactly equals
  `/opt/anaconda3/envs/aiqt/bin/python`.

### Git

- the design commit contains only this design document;
- subsequent environment implementation commits include only approved files;
- no pre-existing dirty working-tree changes are included.

## Follow-Up

After migration, update `docs/architecture-map/runtime-distribution.md` to
document the dedicated AIQT runtime and stronger import-based verification.
This is a separate, non-blocking documentation task.
