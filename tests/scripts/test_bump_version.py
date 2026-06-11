from __future__ import annotations

import importlib.util
import json
import shlex
import subprocess
import sys
from collections.abc import Sequence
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
