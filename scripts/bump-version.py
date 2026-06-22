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
        5,
    ),
)

BUILD_SCRIPT = "scripts/build-bundles.py"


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
    version = next(iter(distinct))
    return version


def validate_bundle_versions(root: Path, current_version: str) -> None:
    manifests = sorted(
        (root / "src/ai_quant_toolkit/bundles").glob("*/bundle.json")
    )
    recovery = f"Run:\n{shlex.join((sys.executable, BUILD_SCRIPT))}"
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

    build_command = (sys.executable, BUILD_SCRIPT)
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
        print(format_command((sys.executable, BUILD_SCRIPT)), file=sys.stderr)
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
    if error.stderr:
        print(error.stderr, end="", file=sys.stderr)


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
