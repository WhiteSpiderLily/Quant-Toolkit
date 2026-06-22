from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "sync-aiqt-constraints.py"


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("sync_aiqt_constraints", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def write_lock(path: Path, dependencies: list[str]) -> None:
    path.write_text(
        "\n".join(
            [
                "name: aiqt",
                "channels:",
                "  - conda-forge",
                "dependencies:",
                *(f"  - {dependency}" for dependency in dependencies),
                "",
            ]
        ),
        encoding="utf-8",
    )


def test_extract_constraints_uses_exact_locked_versions(tmp_path: Path) -> None:
    module = load_script()
    lock = tmp_path / "environment.lock-osx-arm64.yml"
    write_lock(
        lock,
        [
            "numpy=2.4.1=py312h123_0",
            "pandas=3.0.1=py312h456_0",
            "pyarrow=23.0.0=py312h789_0",
            "pytest=9.0.2=pyhd8ed1ab_0",
        ],
    )

    assert module.extract_constraints(lock) == {
        "numpy": "2.4.1",
        "pandas": "3.0.1",
        "pyarrow": "23.0.0",
    }


def test_extract_constraints_requires_only_conda_forge_channel(
    tmp_path: Path,
) -> None:
    module = load_script()
    lock = tmp_path / "environment.lock-osx-arm64.yml"
    lock.write_text(
        "\n".join(
            [
                "name: aiqt",
                "channels:",
                "  - defaults",
                "dependencies:",
                "  - numpy=2.4.1=build_0",
                "  - pandas=3.0.1=build_0",
                "  - pyarrow=23.0.0=build_0",
                "",
            ]
        ),
        encoding="utf-8",
    )

    with pytest.raises(module.ConstraintSyncError, match="conda-forge"):
        module.extract_constraints(lock)


@pytest.mark.parametrize("missing", ["numpy", "pandas", "pyarrow"])
def test_extract_constraints_rejects_missing_package(
    tmp_path: Path,
    missing: str,
) -> None:
    module = load_script()
    versions = {
        "numpy": "2.4.1",
        "pandas": "3.0.1",
        "pyarrow": "23.0.0",
    }
    lock = tmp_path / "environment.lock-osx-arm64.yml"
    write_lock(
        lock,
        [
            f"{name}={version}=build_0"
            for name, version in versions.items()
            if name != missing
        ],
    )

    with pytest.raises(module.ConstraintSyncError, match=missing):
        module.extract_constraints(lock)


def test_write_constraints_is_sorted_and_atomic(tmp_path: Path) -> None:
    module = load_script()
    output = tmp_path / "constraints-aiqt.txt"

    module.write_constraints(
        output,
        {"pyarrow": "23.0.0", "numpy": "2.4.1", "pandas": "3.0.1"},
    )

    assert output.read_text(encoding="utf-8") == (
        "numpy==2.4.1\n"
        "pandas==3.0.1\n"
        "pyarrow==23.0.0\n"
    )
    assert not output.with_name(".constraints-aiqt.txt.tmp").exists()


def test_cli_writes_constraints(tmp_path: Path) -> None:
    lock = tmp_path / "environment.lock-osx-arm64.yml"
    output = tmp_path / "constraints-aiqt.txt"
    write_lock(
        lock,
        [
            "numpy=2.4.1=py312h123_0",
            "pandas=3.0.1=py312h456_0",
            "pyarrow=23.0.0=py312h789_0",
        ],
    )

    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--lock",
            str(lock),
            "--output",
            str(output),
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert output.read_text(encoding="utf-8").splitlines() == [
        "numpy==2.4.1",
        "pandas==3.0.1",
        "pyarrow==23.0.0",
    ]
