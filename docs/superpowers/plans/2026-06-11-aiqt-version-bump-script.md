# AIQT Version Bump Script Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a safe `scripts/bump-version.py patch|minor|major` release-preparation command that updates AIQT release-version sources, rebuilds bundles, and runs focused validation.

**Architecture:** Keep all release-preparation behavior in one standalone Python script with a callable `bump(root, part, run_command)` API and a thin CLI. Preflight validation completes before writes, version-source writes are atomic with reverse-order recovery, and post-update build/test failures preserve diagnostic state.

**Tech Stack:** Python 3.11+, standard library (`argparse`, `dataclasses`, `json`, `pathlib`, `re`, `subprocess`), pytest.

---

## File Structure

- Create `scripts/bump-version.py`: version parsing, source and bundle preflight, atomic updates, command orchestration, result/error models, and CLI.
- Create `tests/scripts/test_bump_version.py`: temporary-repository unit tests, injected command-runner tests, write-recovery tests, and CLI subprocess tests.
- Do not modify current release-version files during implementation. They already contain unrelated uncommitted `0.1.1 -> 0.1.2` work.
- Do not modify `scripts/build-bundles.py`; invoke it as the existing deterministic builder.

### Task 1: Implement Version and Bundle Preflight

**Files:**
- Create: `scripts/bump-version.py`
- Create: `tests/scripts/test_bump_version.py`

- [ ] **Step 1: Add the script-module loader and temporary repository fixture**

Create `tests/scripts/test_bump_version.py` with:

```python
from __future__ import annotations

import importlib.util
import json
import shlex
import sys
from dataclasses import FrozenInstanceError
from pathlib import Path
from types import ModuleType

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "bump-version.py"


def load_script(path: Path = SCRIPT) -> ModuleType:
    module_name = f"aiqt_bump_version_{id(path)}"
    spec = importlib.util.spec_from_file_location(module_name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def seed_repo(root: Path, version: str = "0.1.2") -> None:
    write(
        root / "pyproject.toml",
        f'[project]\nname = "ai-quant-toolkit"\nversion = "{version}"\n',
    )
    write(
        root / "src/ai_quant_toolkit/__init__.py",
        f'__version__ = "{version}"\n',
    )
    write(
        root / "tests/test_version.py",
        f'RELEASE_VERSION = "{version}"\n',
    )
    write(
        root / "tests/validation/test_setup_env.py",
        "\n".join(
            [
                "PLUGINS = {",
                f'    "signal": {{"version": "{version}"}},',
                f'    "strategy": {{"version": "{version}"}},',
                f'    "forbidden": {{"version": "{version}"}},',
                "}",
                "",
                "def cache_path(tmp_path):",
                "    return (",
                '        tmp_path / "aiqt-signal-researcher"',
                f' / "{version}"',
                "    )",
                "",
            ]
        ),
    )
    for bundle in ("signal-researcher", "strategy-builder"):
        write(
            root / f"src/ai_quant_toolkit/bundles/{bundle}/bundle.json",
            json.dumps({"bundle": bundle, "version": version}) + "\n",
        )
```

- [ ] **Step 2: Add failing tests for increments and strict formats**

Append:

```python
@pytest.mark.parametrize(
    ("part", "expected"),
    [
        ("patch", "0.1.3"),
        ("minor", "0.2.0"),
        ("major", "1.0.0"),
    ],
)
def test_next_version_increments_requested_part(part: str, expected: str) -> None:
    module = load_script()

    assert module.next_version("0.1.2", part) == expected


@pytest.mark.parametrize(
    "version",
    ["v0.1.2", "0.1", "0.1.2-rc1", "0.1.2+local"],
)
def test_next_version_rejects_non_release_versions(version: str) -> None:
    module = load_script()

    with pytest.raises(module.VersionFormatError):
        module.next_version(version, "patch")


def test_next_version_rejects_unknown_part() -> None:
    module = load_script()

    with pytest.raises(module.VersionFormatError):
        module.next_version("0.1.2", "revision")
```

- [ ] **Step 3: Run increment tests and verify failure**

Run:

```bash
rtk pytest tests/scripts/test_bump_version.py -k "next_version" -q
```

Expected: FAIL because `scripts/bump-version.py` does not exist.

- [ ] **Step 4: Add the script shell, models, and version calculation**

Create `scripts/bump-version.py`:

```python
#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import shlex
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence


ROOT = Path(__file__).resolve().parents[1]
VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


class BumpError(Exception):
    """Base class for expected release-preparation failures."""


class VersionMismatchError(BumpError):
    pass


class VersionFormatError(BumpError):
    pass


class VersionWriteError(BumpError):
    pass


class PostBumpCommandError(BumpError):
    pass


@dataclass(frozen=True)
class BumpResult:
    old_version: str
    new_version: str
    changed_files: tuple[Path, ...]


@dataclass(frozen=True)
class VersionSource:
    relative_path: Path
    patterns: tuple[re.Pattern[str], ...]
    expected_occurrences: int


CommandRunner = Callable[
    [Sequence[str], Path],
    subprocess.CompletedProcess[str],
]


VERSION_SOURCES = (
    VersionSource(
        Path("pyproject.toml"),
        (re.compile(r'^version = "([^"]+)"$', re.MULTILINE),),
        1,
    ),
    VersionSource(
        Path("src/ai_quant_toolkit/__init__.py"),
        (re.compile(r'^__version__ = "([^"]+)"$', re.MULTILINE),),
        1,
    ),
    VersionSource(
        Path("tests/test_version.py"),
        (re.compile(r'^RELEASE_VERSION = "([^"]+)"$', re.MULTILINE),),
        1,
    ),
    VersionSource(
        Path("tests/validation/test_setup_env.py"),
        (
            re.compile(r'"version": "([^"]+)"'),
            re.compile(
                r'tmp_path / "aiqt-signal-researcher"\s*/ "([^"]+)"'
            ),
        ),
        4,
    ),
)


def next_version(version: str, part: str) -> str:
    match = VERSION_RE.fullmatch(version)
    if match is None:
        raise VersionFormatError(
            f"invalid release version {version!r}; expected MAJOR.MINOR.PATCH"
        )
    major, minor, patch = (int(value) for value in match.groups())
    if part == "patch":
        patch += 1
    elif part == "minor":
        minor += 1
        patch = 0
    elif part == "major":
        major += 1
        minor = 0
        patch = 0
    else:
        raise VersionFormatError(
            f"invalid version part {part!r}; expected patch, minor, or major"
        )
    return f"{major}.{minor}.{patch}"
```

- [ ] **Step 5: Run increment tests and verify pass**

Run:

```bash
rtk pytest tests/scripts/test_bump_version.py -k "next_version" -q
```

Expected: 8 tests PASS.

- [ ] **Step 6: Add failing source-consistency and bundle-preflight tests**

Append to `tests/scripts/test_bump_version.py`:

```python
def test_read_current_version_requires_all_sources_to_agree(tmp_path: Path) -> None:
    module = load_script()
    seed_repo(tmp_path)
    path = tmp_path / "tests/test_version.py"
    path.write_text('RELEASE_VERSION = "0.1.1"\n', encoding="utf-8")

    with pytest.raises(module.VersionMismatchError, match="Version mismatch"):
        module.read_current_version(tmp_path)


def test_read_current_version_rejects_invalid_shared_version(
    tmp_path: Path,
) -> None:
    module = load_script()
    seed_repo(tmp_path, version="0.1.2-rc1")

    with pytest.raises(module.VersionFormatError):
        module.read_current_version(tmp_path)


def test_validate_bundle_versions_rejects_missing_manifests(tmp_path: Path) -> None:
    module = load_script()
    seed_repo(tmp_path)
    bundles = tmp_path / "src/ai_quant_toolkit/bundles"
    for manifest in bundles.glob("*/bundle.json"):
        manifest.unlink()

    with pytest.raises(module.VersionMismatchError) as exc:
        module.validate_bundle_versions(tmp_path, "0.1.2")

    assert "python scripts/build-bundles.py" in str(exc.value)


def test_validate_bundle_versions_rejects_stale_manifest(tmp_path: Path) -> None:
    module = load_script()
    seed_repo(tmp_path)
    manifest = (
        tmp_path
        / "src/ai_quant_toolkit/bundles/signal-researcher/bundle.json"
    )
    manifest.write_text(
        '{"bundle": "signal-researcher", "version": "0.1.1"}\n',
        encoding="utf-8",
    )

    with pytest.raises(module.VersionMismatchError) as exc:
        module.validate_bundle_versions(tmp_path, "0.1.2")

    assert "signal-researcher/bundle.json" in str(exc.value)
    assert "python scripts/build-bundles.py" in str(exc.value)
```

- [ ] **Step 7: Run preflight tests and verify failure**

Run:

```bash
rtk pytest tests/scripts/test_bump_version.py -k "read_current or validate_bundle" -q
```

Expected: FAIL because the preflight functions are undefined.

- [ ] **Step 8: Implement source and bundle preflight**

Append to `scripts/bump-version.py`:

```python
def read_source_versions(root: Path) -> dict[Path, tuple[str, ...]]:
    versions: dict[Path, tuple[str, ...]] = {}
    for source in VERSION_SOURCES:
        path = root / source.relative_path
        text = path.read_text(encoding="utf-8")
        matches = tuple(
            match
            for pattern in source.patterns
            for match in pattern.findall(text)
        )
        if len(matches) != source.expected_occurrences:
            raise VersionMismatchError(
                "Version mismatch: "
                f"{source.relative_path} expected "
                f"{source.expected_occurrences} release-version occurrence(s), "
                f"found {len(matches)}"
            )
        versions[source.relative_path] = matches
    return versions


def read_current_version(root: Path) -> str:
    source_versions = read_source_versions(root)
    invalid = sorted(
        {
            version
            for versions in source_versions.values()
            for version in versions
            if VERSION_RE.fullmatch(version) is None
        }
    )
    if invalid:
        raise VersionFormatError(
            "invalid release version(s) "
            f"{invalid!r}; expected MAJOR.MINOR.PATCH"
        )
    distinct = {
        version
        for versions in source_versions.values()
        for version in versions
    }
    if len(distinct) != 1:
        details = ", ".join(
            f"{path}={list(versions)!r}"
            for path, versions in source_versions.items()
        )
        raise VersionMismatchError(f"Version mismatch: {details}")
    version = distinct.pop()
    return version


def validate_bundle_versions(root: Path, current_version: str) -> None:
    manifests = sorted(
        (root / "src/ai_quant_toolkit/bundles").glob("*/bundle.json")
    )
    recovery = "Run:\npython scripts/build-bundles.py"
    if not manifests:
        raise VersionMismatchError(
            f"Version mismatch: no generated bundle manifests found.\n{recovery}"
        )
    stale: list[str] = []
    for manifest in manifests:
        data = json.loads(manifest.read_text(encoding="utf-8"))
        observed = data.get("version")
        if observed != current_version:
            stale.append(
                f"{manifest.relative_to(root)}={observed!r}"
            )
    if stale:
        raise VersionMismatchError(
            "Version mismatch: generated bundle version differs from "
            f"{current_version}: {', '.join(stale)}\n{recovery}"
        )
```

- [ ] **Step 9: Run all Task 1 tests**

Run:

```bash
rtk pytest tests/scripts/test_bump_version.py -q
```

Expected: 12 tests PASS.

- [ ] **Step 10: Commit preflight**

```bash
rtk git add scripts/bump-version.py tests/scripts/test_bump_version.py
rtk git commit -m "feat(release): validate version bump inputs"
```

### Task 2: Implement Atomic Updates and Focused Validation

**Files:**
- Modify: `scripts/bump-version.py`
- Modify: `tests/scripts/test_bump_version.py`

- [ ] **Step 1: Add command-result and recording-runner test helpers**

Append to `tests/scripts/test_bump_version.py`:

```python
import subprocess
from collections.abc import Sequence


def completed(
    command: Sequence[str],
    returncode: int = 0,
    *,
    stdout: str = "",
    stderr: str = "",
) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(
        list(command),
        returncode,
        stdout=stdout,
        stderr=stderr,
    )


class RecordingRunner:
    def __init__(self, returncodes: tuple[int, ...] = (0, 0)) -> None:
        self.returncodes = iter(returncodes)
        self.calls: list[tuple[tuple[str, ...], Path]] = []

    def __call__(
        self,
        command: Sequence[str],
        cwd: Path,
    ) -> subprocess.CompletedProcess[str]:
        frozen = tuple(command)
        self.calls.append((frozen, cwd))
        return completed(frozen, next(self.returncodes))
```

Move these imports to the top of the file when editing:

```python
import subprocess
from collections.abc import Sequence
```

- [ ] **Step 2: Add failing successful-bump and exact-replacement tests**

Append:

```python
def test_bump_updates_only_version_sources_and_runs_expected_commands(
    tmp_path: Path,
) -> None:
    module = load_script()
    seed_repo(tmp_path)
    unrelated = tmp_path / "notes.txt"
    unrelated.write_text("historical 0.1.2\n", encoding="utf-8")
    runner = RecordingRunner()

    result = module.bump(tmp_path, "patch", runner)

    assert result == module.BumpResult(
        old_version="0.1.2",
        new_version="0.1.3",
        changed_files=tuple(
            tmp_path / source.relative_path
            for source in module.VERSION_SOURCES
        ),
    )
    for source in module.VERSION_SOURCES:
        text = (tmp_path / source.relative_path).read_text(encoding="utf-8")
        assert "0.1.2" not in text
        assert text.count("0.1.3") == source.expected_occurrences
    assert unrelated.read_text(encoding="utf-8") == "historical 0.1.2\n"
    with pytest.raises(FrozenInstanceError):
        setattr(result, "new_version", "9.9.9")
    assert runner.calls == [
        (
            (sys.executable, "scripts/build-bundles.py"),
            tmp_path,
        ),
        (
            (
                sys.executable,
                "-m",
                "pytest",
                "tests/test_version.py",
                "tests/scripts/test_build_bundles.py",
                "tests/validation/test_setup_env.py",
                "-q",
            ),
            tmp_path,
        ),
    ]
```

- [ ] **Step 3: Add failing zero-write preflight tests**

Append:

```python
def test_bump_rejects_extra_exact_version_occurrence_before_writes(
    tmp_path: Path,
) -> None:
    module = load_script()
    seed_repo(tmp_path)
    pyproject = tmp_path / "pyproject.toml"
    original = pyproject.read_text(encoding="utf-8") + "# prior 0.1.2\n"
    pyproject.write_text(original, encoding="utf-8")
    runner = RecordingRunner()

    with pytest.raises(module.VersionMismatchError):
        module.bump(tmp_path, "patch", runner)

    assert pyproject.read_text(encoding="utf-8") == original
    assert runner.calls == []


def test_bump_rejects_stale_bundle_before_writes_or_commands(
    tmp_path: Path,
) -> None:
    module = load_script()
    seed_repo(tmp_path)
    pyproject = tmp_path / "pyproject.toml"
    original = pyproject.read_text(encoding="utf-8")
    manifest = (
        tmp_path
        / "src/ai_quant_toolkit/bundles/signal-researcher/bundle.json"
    )
    manifest.write_text(
        '{"bundle": "signal-researcher", "version": "0.1.1"}\n',
        encoding="utf-8",
    )
    runner = RecordingRunner()

    with pytest.raises(module.VersionMismatchError) as exc:
        module.bump(tmp_path, "patch", runner)

    assert "python scripts/build-bundles.py" in str(exc.value)
    assert pyproject.read_text(encoding="utf-8") == original
    assert runner.calls == []
```

- [ ] **Step 4: Run the orchestration tests and verify failure**

Run:

```bash
rtk pytest tests/scripts/test_bump_version.py -k "bump_updates or bump_rejects" -q
```

Expected: FAIL because `bump()` is undefined.

- [ ] **Step 5: Implement atomic writing, subprocess execution, and bump orchestration**

Append to `scripts/bump-version.py`:

```python
BUILD_COMMAND = ("scripts/build-bundles.py",)
VALIDATION_ARGS = (
    "-m",
    "pytest",
    "tests/test_version.py",
    "tests/scripts/test_build_bundles.py",
    "tests/validation/test_setup_env.py",
    "-q",
)


def atomic_write(path: Path, text: str) -> None:
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


def run_subprocess(
    command: Sequence[str],
    cwd: Path,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(command),
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
    )


def replace_version_sources(
    root: Path,
    old_version: str,
    new_version: str,
) -> tuple[Path, ...]:
    originals: dict[Path, str] = {}
    for source in VERSION_SOURCES:
        path = root / source.relative_path
        text = path.read_text(encoding="utf-8")
        if text.count(old_version) != source.expected_occurrences:
            raise VersionMismatchError(
                "Version mismatch: "
                f"{source.relative_path} expected "
                f"{source.expected_occurrences} exact {old_version!r} "
                f"occurrence(s), found {text.count(old_version)}"
            )
        originals[path] = text

    attempted: list[Path] = []
    try:
        for path, original in originals.items():
            attempted.append(path)
            atomic_write(path, original.replace(old_version, new_version))
    except OSError as error:
        recovery_failures: list[str] = []
        for path in reversed(attempted):
            try:
                atomic_write(path, originals[path])
            except OSError as recovery_error:
                recovery_failures.append(f"{path}: {recovery_error}")
        details = (
            "\nRecovery failures:\n" + "\n".join(recovery_failures)
            if recovery_failures
            else ""
        )
        raise VersionWriteError(
            f"failed to update {attempted[-1]}: {error}{details}"
        ) from error
    return tuple(originals)


def run_checked(
    *,
    stage: str,
    command: Sequence[str],
    root: Path,
    new_version: str,
    run_command: CommandRunner,
) -> None:
    result = run_command(command, root)
    if result.returncode != 0:
        raise PostBumpCommandError(
            stage=stage,
            new_version=new_version,
            command=tuple(command),
            returncode=result.returncode,
            stdout=result.stdout,
            stderr=result.stderr,
        )


def bump(
    root: Path,
    part: str,
    run_command: CommandRunner = run_subprocess,
) -> BumpResult:
    root = root.resolve()
    old_version = read_current_version(root)
    validate_bundle_versions(root, old_version)
    new_version = next_version(old_version, part)
    changed_files = replace_version_sources(
        root,
        old_version,
        new_version,
    )

    build_command = (sys.executable, BUILD_COMMAND[0])
    run_checked(
        stage="build",
        command=build_command,
        root=root,
        new_version=new_version,
        run_command=run_command,
    )
    validation_command = (sys.executable, *VALIDATION_ARGS)
    run_checked(
        stage="validation",
        command=validation_command,
        root=root,
        new_version=new_version,
        run_command=run_command,
    )
    return BumpResult(
        old_version=old_version,
        new_version=new_version,
        changed_files=changed_files,
    )
```

Replace the empty `PostBumpCommandError` class with:

```python
class PostBumpCommandError(BumpError):
    def __init__(
        self,
        *,
        stage: str,
        new_version: str,
        command: tuple[str, ...],
        returncode: int,
        stdout: str,
        stderr: str,
    ) -> None:
        super().__init__(f"{stage} failed with exit code {returncode}")
        self.stage = stage
        self.new_version = new_version
        self.command = command
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr
```

- [ ] **Step 6: Run orchestration tests and verify pass**

Run:

```bash
rtk pytest tests/scripts/test_bump_version.py -k "bump_updates or bump_rejects" -q
```

Expected: 3 tests PASS.

- [ ] **Step 7: Add failing build and validation failure tests**

Append to `tests/scripts/test_bump_version.py`:

```python
def test_build_failure_keeps_new_version_and_skips_validation(
    tmp_path: Path,
) -> None:
    module = load_script()
    seed_repo(tmp_path)
    runner = RecordingRunner((7,))

    with pytest.raises(module.PostBumpCommandError) as exc:
        module.bump(tmp_path, "patch", runner)

    assert exc.value.stage == "build"
    assert exc.value.new_version == "0.1.3"
    assert exc.value.returncode == 7
    assert len(runner.calls) == 1
    assert "0.1.3" in (tmp_path / "pyproject.toml").read_text(
        encoding="utf-8"
    )


def test_validation_failure_keeps_new_version_and_generated_state(
    tmp_path: Path,
) -> None:
    module = load_script()
    seed_repo(tmp_path)
    generated = tmp_path / "generated.txt"

    def runner(
        command: Sequence[str],
        cwd: Path,
    ) -> subprocess.CompletedProcess[str]:
        if "build-bundles.py" in command[-1]:
            generated.write_text("built\n", encoding="utf-8")
            return completed(command)
        return completed(command, 9, stderr="validation failed")

    with pytest.raises(module.PostBumpCommandError) as exc:
        module.bump(tmp_path, "minor", runner)

    assert exc.value.stage == "validation"
    assert exc.value.new_version == "0.2.0"
    assert exc.value.returncode == 9
    assert exc.value.stderr == "validation failed"
    assert generated.read_text(encoding="utf-8") == "built\n"
    assert "0.2.0" in (tmp_path / "pyproject.toml").read_text(
        encoding="utf-8"
    )
```

- [ ] **Step 8: Run failure-stage tests**

Run:

```bash
rtk pytest tests/scripts/test_bump_version.py -k "failure_keeps" -q
```

Expected: 2 tests PASS.

- [ ] **Step 9: Add failing write-recovery tests**

Append:

```python
def test_write_failure_restores_attempted_files_in_reverse_order(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = load_script()
    seed_repo(tmp_path)
    real_atomic_write = module.atomic_write
    calls: list[tuple[str, str]] = []
    write_number = 0

    def failing_atomic_write(path: Path, text: str) -> None:
        nonlocal write_number
        calls.append((path.relative_to(tmp_path).as_posix(), text))
        write_number += 1
        if write_number == 3:
            raise OSError("disk write failed")
        real_atomic_write(path, text)

    monkeypatch.setattr(module, "atomic_write", failing_atomic_write)

    with pytest.raises(module.VersionWriteError, match="disk write failed"):
        module.replace_version_sources(tmp_path, "0.1.2", "0.1.3")

    assert [path for path, _ in calls[-3:]] == [
        "tests/test_version.py",
        "src/ai_quant_toolkit/__init__.py",
        "pyproject.toml",
    ]
    for source in module.VERSION_SOURCES:
        text = (tmp_path / source.relative_path).read_text(encoding="utf-8")
        assert "0.1.3" not in text


def test_recovery_failure_does_not_mask_original_write_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = load_script()
    seed_repo(tmp_path)
    real_atomic_write = module.atomic_write
    call_number = 0

    def failing_atomic_write(path: Path, text: str) -> None:
        nonlocal call_number
        call_number += 1
        if call_number == 2:
            raise OSError("primary write failure")
        if call_number == 3:
            raise OSError("recovery write failure")
        real_atomic_write(path, text)

    monkeypatch.setattr(module, "atomic_write", failing_atomic_write)

    with pytest.raises(module.VersionWriteError) as exc:
        module.replace_version_sources(tmp_path, "0.1.2", "0.1.3")

    assert isinstance(exc.value.__cause__, OSError)
    assert "primary write failure" in str(exc.value)
    assert "Recovery failures" in str(exc.value)
    assert "recovery write failure" in str(exc.value)
```

- [ ] **Step 10: Run write-recovery tests**

Run:

```bash
rtk pytest tests/scripts/test_bump_version.py -k "write_failure or recovery_failure" -q
```

Expected: 2 tests PASS. If the reverse-order assertion fails, fix only the attempted-path tracking or restoration order.

- [ ] **Step 11: Run the complete script unit suite**

Run:

```bash
rtk pytest tests/scripts/test_bump_version.py -q
```

Expected: all tests PASS.

- [ ] **Step 12: Commit orchestration**

```bash
rtk git add scripts/bump-version.py tests/scripts/test_bump_version.py
rtk git commit -m "feat(release): prepare versioned AIQT bundles"
```

### Task 3: Add CLI Output and Cross-Directory Execution

**Files:**
- Modify: `scripts/bump-version.py`
- Modify: `tests/scripts/test_bump_version.py`

- [ ] **Step 1: Add failing direct `main()` success-output test**

Append to `tests/scripts/test_bump_version.py`:

```python
def test_main_prints_success_summary(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    module = load_script()
    result = module.BumpResult(
        old_version="0.1.2",
        new_version="0.1.3",
        changed_files=(tmp_path / "pyproject.toml",),
    )
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "bump", lambda root, part: result)

    returncode = module.main(["patch"])

    captured = capsys.readouterr()
    assert returncode == 0
    assert captured.err == ""
    assert captured.out == (
        "AIQT version: 0.1.2 -> 0.1.3\n"
        "Build: passed\n"
        "Validation: passed\n"
        "Release preparation complete.\n"
        "Next: aiqt-pol setup\n"
    )
```

- [ ] **Step 2: Add failing known-error output tests**

Append:

```python
def test_main_formats_bundle_version_mismatch(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    module = load_script()

    def fail(root: Path, part: str) -> object:
        raise module.VersionMismatchError(
            "Version mismatch: generated bundles are stale.\n"
            "Run:\npython scripts/build-bundles.py"
        )

    monkeypatch.setattr(module, "bump", fail)

    returncode = module.main(["patch"])

    captured = capsys.readouterr()
    assert returncode == 1
    assert captured.out == ""
    assert captured.err == (
        "ERROR: Version mismatch: generated bundles are stale.\n"
        "Run:\npython scripts/build-bundles.py\n"
    )


@pytest.mark.parametrize(
    ("stage", "expected"),
    [
        (
            "build",
            "ERROR: Build failed after version update\n"
            "Version files remain at 0.1.3.\n"
            "Fix the build issue, then run:\n"
            "python scripts/build-bundles.py\n"
            "Do not rerun bump-version.py.\n",
        ),
        (
            "validation",
            "ERROR: Validation failed after version update\n"
            "Version and generated bundle files remain at 0.1.3.\n"
            "Fix the failure and rerun:\n"
            + shlex.join(
                (
                    sys.executable,
                    "-m",
                    "pytest",
                    "tests/test_version.py",
                    "tests/scripts/test_build_bundles.py",
                    "tests/validation/test_setup_env.py",
                    "-q",
                )
            )
            + "\n"
            + "Do not rerun bump-version.py.\n",
        ),
    ],
)
def test_main_formats_post_update_failure(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    stage: str,
    expected: str,
) -> None:
    module = load_script()
    command = (
        (sys.executable, "scripts/build-bundles.py")
        if stage == "build"
        else (sys.executable, *module.VALIDATION_ARGS)
    )

    def fail(root: Path, part: str) -> object:
        raise module.PostBumpCommandError(
            stage=stage,
            new_version="0.1.3",
            command=command,
            returncode=7,
            stdout="",
            stderr="command failed",
        )

    monkeypatch.setattr(module, "bump", fail)

    returncode = module.main(["patch"])

    captured = capsys.readouterr()
    assert returncode == 1
    assert captured.out == ""
    assert captured.err == expected
```

- [ ] **Step 3: Run CLI unit tests and verify failure**

Run:

```bash
rtk pytest tests/scripts/test_bump_version.py -k "main_" -q
```

Expected: FAIL because `main()` is undefined.

- [ ] **Step 4: Implement argument parsing and exact output formatting**

Append to `scripts/bump-version.py`:

```python
def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Bump the AIQT release version and validate generated bundles."
    )
    parser.add_argument("part", choices=("patch", "minor", "major"))
    return parser.parse_args(argv)


def format_command(command: Sequence[str]) -> str:
    return shlex.join(command)


def print_post_bump_error(error: PostBumpCommandError) -> None:
    if error.stage == "build":
        print("ERROR: Build failed after version update", file=sys.stderr)
        print(
            f"Version files remain at {error.new_version}.",
            file=sys.stderr,
        )
        print("Fix the build issue, then run:", file=sys.stderr)
        print("python scripts/build-bundles.py", file=sys.stderr)
    else:
        print("ERROR: Validation failed after version update", file=sys.stderr)
        print(
            "Version and generated bundle files remain at "
            f"{error.new_version}.",
            file=sys.stderr,
        )
        print("Fix the failure and rerun:", file=sys.stderr)
        print(format_command(error.command), file=sys.stderr)
    print("Do not rerun bump-version.py.", file=sys.stderr)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        result = bump(ROOT, args.part)
    except PostBumpCommandError as error:
        print_post_bump_error(error)
        return 1
    except BumpError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    print(f"AIQT version: {result.old_version} -> {result.new_version}")
    print("Build: passed")
    print("Validation: passed")
    print("Release preparation complete.")
    print("Next: aiqt-pol setup")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 5: Run CLI unit tests**

Run:

```bash
rtk pytest tests/scripts/test_bump_version.py -k "main_" -q
```

Expected: 4 tests PASS.

- [ ] **Step 6: Add a failing executable-mode test**

Append:

```python
import stat


def test_script_is_executable() -> None:
    assert SCRIPT.stat().st_mode & stat.S_IXUSR


def test_executable_script_help_works_outside_repository(
    tmp_path: Path,
) -> None:
    result = subprocess.run(
        [str(SCRIPT), "--help"],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "{patch,minor,major}" in result.stdout
```

Move `import stat` to the top of the test file.

- [ ] **Step 7: Set executable mode and verify**

Run:

```bash
rtk chmod +x scripts/bump-version.py
rtk pytest tests/scripts/test_bump_version.py -k "script_is_executable or executable_script_help" -q
```

Expected: 2 tests PASS.

- [ ] **Step 8: Add a cross-directory subprocess test**

Append:

```python
import shutil


def test_script_runs_from_outside_repository_directory(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    outside = tmp_path / "outside"
    outside.mkdir()
    seed_repo(repo)
    copied_script = repo / "scripts/bump-version.py"
    copied_script.parent.mkdir(parents=True)
    shutil.copy2(SCRIPT, copied_script)
    copied_script.chmod(copied_script.stat().st_mode | stat.S_IXUSR)
    write(
        repo / "scripts/build-bundles.py",
        "#!/usr/bin/env python3\nraise SystemExit(0)\n",
    )
    write(repo / "tests/scripts/test_build_bundles.py", "def test_ok(): pass\n")
    write(
        repo / "tests/validation/test_setup_env.py",
        "\n".join(
            [
                "PLUGINS = {",
                '    "signal": {"version": "0.1.2"},',
                '    "strategy": {"version": "0.1.2"},',
                '    "forbidden": {"version": "0.1.2"},',
                "}",
                "",
                "def cache_path(tmp_path):",
                "    return (",
                '        tmp_path / "aiqt-signal-researcher" / "0.1.2"',
                "    )",
                "",
                "def test_ok():",
                "    pass",
                "",
            ]
        ),
    )
    write(
        repo / "tests/test_version.py",
        'RELEASE_VERSION = "0.1.2"\n\ndef test_ok(): pass\n',
    )

    result = subprocess.run(
        [sys.executable, str(copied_script), "patch"],
        cwd=outside,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "AIQT version: 0.1.2 -> 0.1.3" in result.stdout
    assert 'version = "0.1.3"' in (repo / "pyproject.toml").read_text(
        encoding="utf-8"
    )
```

Move `import shutil` to the top of the test file.

- [ ] **Step 9: Run cross-directory test**

Run:

```bash
rtk pytest tests/scripts/test_bump_version.py::test_script_runs_from_outside_repository_directory -q
```

Expected: PASS. The test modifies only its copied temporary repository.

- [ ] **Step 10: Run complete bump-script tests**

Run:

```bash
rtk pytest tests/scripts/test_bump_version.py -q
```

Expected: all tests PASS.

- [ ] **Step 11: Commit CLI**

```bash
rtk git add scripts/bump-version.py tests/scripts/test_bump_version.py
rtk git commit -m "feat(release): expose AIQT version bump command"
```

### Task 4: Verify Against the Existing Repository

**Files:**
- Verify: `scripts/bump-version.py`
- Verify: `tests/scripts/test_bump_version.py`
- Preserve without staging: `pyproject.toml`
- Preserve without staging: `src/ai_quant_toolkit/__init__.py`
- Preserve without staging: `tests/test_version.py`
- Preserve without staging: `tests/validation/test_setup_env.py`

- [ ] **Step 1: Run the new unit suite**

Run:

```bash
rtk pytest tests/scripts/test_bump_version.py -q
```

Expected: PASS.

- [ ] **Step 2: Run the approved focused repository validation**

Run:

```bash
rtk python scripts/build-bundles.py
rtk python -m pytest \
  tests/test_version.py \
  tests/scripts/test_build_bundles.py \
  tests/validation/test_setup_env.py \
  tests/scripts/test_bump_version.py \
  -q
```

Expected: bundle build succeeds and all selected tests PASS. This build may refresh deterministic generated resources; inspect them rather than reverting them.

- [ ] **Step 3: Check formatting and executable mode**

Run:

```bash
rtk git diff --check
rtk test -x scripts/bump-version.py
```

Expected: no whitespace errors; executable check exits 0.

- [ ] **Step 4: Inspect scope without disturbing existing version changes**

Run:

```bash
rtk git status --short
rtk git diff -- scripts/bump-version.py tests/scripts/test_bump_version.py
rtk git diff -- pyproject.toml src/ai_quant_toolkit/__init__.py tests/test_version.py tests/validation/test_setup_env.py
```

Expected:

- script and test changes match this plan
- existing `0.1.1 -> 0.1.2` version changes remain intact
- no command in this plan has run the real `bump-version.py` against the repository
- unrelated worktree changes remain untouched

- [ ] **Step 5: Commit deterministic builder drift only if produced**

If Step 2 changes generated bundle or primitive resources, inspect those changes and commit only deterministic builder output:

```bash
rtk git add plugins/agent-plugins/*/skills src/ai_quant_toolkit/bundles
rtk git commit -m "build(aiqt): refresh generated bundles"
```

If Step 2 produces no generated-resource diff, do not create an empty commit. Do not stage the four pre-existing release-version files.
