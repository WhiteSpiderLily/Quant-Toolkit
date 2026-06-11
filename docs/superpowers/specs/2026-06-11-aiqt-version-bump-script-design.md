# AIQT Version Bump Script Design

**Date:** 2026-06-11

## Problem

AIQT install bundles are versioned resources. `aiqt-pol setup` verifies both the
installed plugin version and the installed resource bytes. If bundle content
changes without a version bump, Claude Code may keep an older cache under the
same version directory. Setup then correctly fails with an error such as:

```text
ERROR: installed resource is stale: .../0.1.2/agents/signal-research-executor.md
```

The repository currently requires maintainers to update several release-version
fixtures and rebuild generated bundles manually. Missing one step creates a
same-version, different-content release identity.

Add a small repository script that performs release preparation consistently.
It bumps the release version, rebuilds generated bundles, and runs focused
validation. It does not install plugins, clear caches, create commits, tags, or
perform a release.

## User Interface

Add an executable Python script:

```bash
scripts/bump-version.py patch
scripts/bump-version.py minor
scripts/bump-version.py major
```

It must also work through an explicit interpreter:

```bash
python scripts/bump-version.py patch
```

The arguments follow three-part numeric semantic versioning:

- `patch`: `0.1.2` to `0.1.3`
- `minor`: `0.1.2` to `0.2.0`
- `major`: `0.1.2` to `1.0.0`

The script accepts no explicit target version, `--root`, `--dry-run`, or
`--commit` option. It may run in a dirty worktree. Its direct writes are limited
to the approved version files; `build-bundles.py` may update any of its existing
deterministic outputs. Concurrent invocations are unsupported.

## Component Boundaries

The script has three layers.

### CLI

`main()` parses `patch|minor|major`, invokes `bump(ROOT, part)`, formats the
result, maps known failures to concise stderr messages, and returns a process
exit code. It contains no release logic.

`ROOT` is derived from `Path(__file__).resolve().parents[1]`, so the command can
be launched from any working directory.

### Orchestration

The callable API is:

```python
@dataclass(frozen=True)
class BumpResult:
    old_version: str
    new_version: str
    changed_files: tuple[Path, ...]


def bump(
    root: Path,
    part: str,
    run_command: CommandRunner = run_subprocess,
) -> BumpResult:
    ...
```

`bump()` performs the complete version validation, write, build, and focused
test sequence. It does not print. It returns only after build and validation
both pass. `changed_files` lists the four version-source paths written directly
by `bump()`; it does not attempt to infer which deterministic builder outputs
changed.

The command runner is injectable. Production uses `subprocess.run`; tests use a
recording runner with controlled results.

### Helpers

Small helpers own:

- strict version parsing and increment calculation
- version-source extraction and consistency checks
- generated bundle manifest checks
- exact replacement-count checks
- atomic file writes and write-failure recovery
- subprocess invocation

These helpers avoid a general release framework. They serve only the approved
AIQT release-preparation sequence.

## Version Inputs

The current release version must agree across these four white-listed files:

| File | Expected old-version occurrences |
| --- | ---: |
| `pyproject.toml` | 1 |
| `src/ai_quant_toolkit/__init__.py` | 1 |
| `tests/test_version.py` | 1 |
| `tests/validation/test_setup_env.py` | 4 |

Each file uses the same exact string replacement:

```python
text.replace(old_version, new_version)
```

The expected occurrence counts are checked before any write. A changed count is
treated as a repository-contract change and stops the operation. This prevents
a future historical fixture with the same version string from being silently
rewritten.

The current version must match:

```text
MAJOR.MINOR.PATCH
```

where every component is decimal digits. The script rejects `v0.1.2`, `0.1`,
`0.1.2-rc1`, and local version segments. AIQT has no pre-release requirement in
this feature.

## Generated Bundle Preflight

Before changing version files, inspect every:

```text
src/ai_quant_toolkit/bundles/*/bundle.json
```

At least one manifest must exist. Every manifest version must equal the current
version from the four version inputs.

If manifests are missing or stale, no version file is changed. The error must
include this copyable recovery command:

```bash
python scripts/build-bundles.py
```

This prevents a partially completed previous bump from being incremented again.

## Execution Flow

1. Resolve the repository root from the script path.
2. Read all four white-listed version files.
3. Extract their current versions and require exact agreement.
4. Validate strict three-part numeric version syntax.
5. Validate all generated bundle manifest versions.
6. Validate old-version occurrence counts `1, 1, 1, 4`.
7. Compute the requested next version.
8. Cache the original text of all four files.
9. Replace the old version with the new version in each file.
10. Write each file through a same-directory temporary file followed by
    `Path.replace()`.
11. Run the bundle builder with the same interpreter:

    ```bash
    <sys.executable> scripts/build-bundles.py
    ```

12. Run focused validation with the same interpreter:

    ```bash
    <sys.executable> -m pytest \
      tests/test_version.py \
      tests/scripts/test_build_bundles.py \
      tests/validation/test_setup_env.py \
      -q
    ```

13. Return `BumpResult`.

Both subprocesses run with `cwd=root`. The script does not depend on the
caller's current directory.

## Atomic Writes and Recovery

All preflight checks finish before the first write.

Each version file is written through a temporary sibling and atomically
replaced, matching the existing repository pattern used for primitive JSON
generation.

If any version-file write fails:

1. Preserve the original write exception as the primary failure.
2. Restore already attempted files in reverse order from the cached original
   text.
3. Use the same temporary-write and replace mechanism for restoration.
4. Append any restoration failures to the error report.
5. Never replace or suppress the original write failure with a restoration
   failure.

Build or test failures happen after the version update and are intentionally
not rolled back. Generated resources may also have changed. Automatic rollback
would risk overwriting pre-existing dirty-worktree content and would hide useful
diagnostic state.

## Failure Semantics

Use dedicated failures with enough structured context for `main()` to format
actionable messages.

### Version mismatch

Four source versions disagree, or generated bundle versions differ from the
current source version.

```text
ERROR: Version mismatch
```

No file is modified. Bundle drift includes:

```text
Run:
python scripts/build-bundles.py
```

### Invalid version

The current version does not satisfy strict `MAJOR.MINOR.PATCH`, or the requested
part is invalid. No file is modified.

### Version write failure

An atomic version-file update failed. The error identifies the failed path,
keeps the original exception primary, and reports any unsuccessful restoration.

### Build failure after update

The version files remain at the new version:

```text
ERROR: Build failed after version update
Version files remain at 0.1.3.
Fix the build issue, then run:
python scripts/build-bundles.py
Do not rerun bump-version.py.
```

The pytest command is not run after a build failure.

### Validation failure after update

The version files and generated bundle resources remain at the new version:

```text
ERROR: Validation failed after version update
Version and generated bundle files remain at 0.1.3.
Fix the failure and rerun:
<the exact pytest command>
Do not rerun bump-version.py.
```

The error records the failed stage, command, and subprocess return code.

## Successful Output

The CLI reports only facts established by the completed operation:

```text
AIQT version: 0.1.2 -> 0.1.3
Build: passed
Validation: passed
Release preparation complete.
Next: aiqt-pol setup
```

It does not claim that the worktree contains only release-related changes.
`build-bundles.py` may legitimately synchronize other deterministic bundle or
primitive resources, and unrelated dirty-worktree changes are allowed.

## Testing

Add `tests/scripts/test_bump_version.py`.

Tests import the script module and call `bump(root, part, run_command)` against
temporary fixture repositories. They do not modify the real repository release
version.

Coverage includes:

- patch, minor, and major increment calculation
- rejection of unknown increment parts
- rejection of prefixes, missing components, pre-release, and local versions
- source-version mismatch with zero writes
- missing or stale generated manifests with zero writes and a copyable recovery
  command
- exact old-version occurrence-count enforcement
- exact replacement in only the four white-listed files
- successful immutable `BumpResult`
- atomic write failure and reverse-order restoration
- restoration failure reporting without masking the original error
- build command uses `sys.executable` and repository `cwd`
- build failure skips pytest and preserves the new version
- pytest failure preserves the new version and generated resources
- the focused pytest command contains all three approved test files
- CLI success and failure output and exit codes
- invocation from outside the repository working directory

The implementation verification runs:

```bash
python scripts/build-bundles.py
python -m pytest \
  tests/test_version.py \
  tests/scripts/test_build_bundles.py \
  tests/validation/test_setup_env.py \
  tests/scripts/test_bump_version.py \
  -q
git diff --check
```

## Non-Goals

This feature does not:

- install or update the editable Python package
- run `aiqt-pol setup`
- clear Claude Code caches
- publish packages or marketplaces
- create Git commits, tags, or releases
- require a clean worktree
- run the complete test suite
- support explicit target versions or pre-release versions
- provide concurrent-execution locking

After successful release preparation, the operator runs `aiqt-pol setup` to
install the newly versioned resources and populate a new Claude cache directory.
