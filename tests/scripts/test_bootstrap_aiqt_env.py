from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "bootstrap-aiqt-env.py"
EXPECTED_PREFIX = Path("/opt/anaconda3/envs/aiqt")


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("bootstrap_aiqt_env", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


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


def test_normalize_name_uses_pep_503_rules() -> None:
    module = load_script()

    assert module.normalize_name("AI_Quant.Toolkit") == "ai-quant-toolkit"
    assert module.normalize_name("typing_extensions") == "typing-extensions"


def test_require_prefix_rejects_wrong_environment() -> None:
    module = load_script()

    with pytest.raises(module.BootstrapError, match="CONDA_PREFIX"):
        module.require_prefix("/opt/anaconda3")


def test_read_allowlist_ignores_blank_lines(tmp_path: Path) -> None:
    module = load_script()
    path = tmp_path / "pip-allowlist.txt"
    path.write_text("akshare\n\nAI_Quant.Toolkit\n", encoding="utf-8")

    assert module.read_allowlist(path) == {
        "akshare",
        "ai-quant-toolkit",
    }


def test_read_declared_conda_packages_handles_version_specs(
    tmp_path: Path,
) -> None:
    module = load_script()
    path = tmp_path / "environment.yml"
    path.write_text(
        "\n".join(
            [
                "name: aiqt",
                "channels:",
                "  - conda-forge",
                "dependencies:",
                "  - python=3.12",
                "  - numpy>=2,<3",
                "  - pandas>=3,<4",
                "",
            ]
        ),
        encoding="utf-8",
    )

    assert module.read_declared_conda_packages(path) == {
        "python",
        "numpy",
        "pandas",
    }


def test_audit_pip_ownership_rejects_unapproved_package() -> None:
    module = load_script()
    conda_rows = [
        {"name": "numpy", "channel": "conda-forge"},
        {"name": "akshare", "channel": "pypi"},
        {"name": "surprise-package", "channel": "pypi"},
    ]

    with pytest.raises(module.BootstrapError, match="surprise-package"):
        module.audit_pip_ownership(conda_rows, {"akshare"})


def test_audit_conda_ownership_requires_conda_forge() -> None:
    module = load_script()
    conda_rows = [
        {"name": "numpy", "channel": "pypi"},
        {"name": "pandas", "channel": "conda-forge"},
    ]

    with pytest.raises(module.BootstrapError, match="numpy"):
        module.audit_conda_ownership(conda_rows, {"numpy", "pandas"})


def test_audit_constraints_requires_exact_versions() -> None:
    module = load_script()
    conda_rows = [
        {"name": "numpy", "version": "2.4.1", "channel": "conda-forge"},
        {"name": "pandas", "version": "3.0.1", "channel": "conda-forge"},
        {"name": "pyarrow", "version": "23.0.0", "channel": "conda-forge"},
    ]

    module.audit_constraints(
        conda_rows,
        {
            "numpy": "2.4.1",
            "pandas": "3.0.1",
            "pyarrow": "23.0.0",
        },
    )

    with pytest.raises(module.BootstrapError, match="numpy"):
        module.audit_constraints(
            conda_rows,
            {
                "numpy": "2.4.2",
                "pandas": "3.0.1",
                "pyarrow": "23.0.0",
            },
        )


def test_bootstrap_runs_expected_commands(tmp_path: Path) -> None:
    module = load_script()
    evidence = tmp_path / "evidence"
    root = tmp_path / "repo"
    root.mkdir()
    (root / "environment.yml").write_text(
        "\n".join(
            [
                "name: aiqt",
                "channels:",
                "  - conda-forge",
                "dependencies:",
                "  - python=3.12",
                "  - numpy>=2,<3",
                "  - pandas>=3,<4",
                "  - pyarrow>=15",
                "  - pytest>=8",
                "  - pyyaml>=6",
                "  - pip",
                "  - setuptools",
                "  - wheel",
                "",
            ]
        ),
        encoding="utf-8",
    )
    (root / "requirements-aiqt-pinned.txt").write_text(
        "akshare==1.18.64\ntushare==1.4.29\n",
        encoding="utf-8",
    )
    (root / "constraints-aiqt.txt").write_text(
        "numpy==2.4.1\npandas==3.0.1\npyarrow==23.0.0\n",
        encoding="utf-8",
    )
    (root / "pip-allowlist.txt").write_text(
        "ai-quant-toolkit\nakshare\ntushare\n",
        encoding="utf-8",
    )
    calls: list[tuple[str, ...]] = []

    def runner(
        command: Sequence[str],
        cwd: Path,
    ) -> subprocess.CompletedProcess[str]:
        frozen = tuple(command)
        calls.append(frozen)
        if frozen[1:] == ("list", "-n", "aiqt", "--json"):
            return completed(
                frozen,
                stdout=json.dumps(
                    [
                        {"name": "python", "channel": "conda-forge"},
                        {
                            "name": "numpy",
                            "version": "2.4.1",
                            "channel": "conda-forge",
                        },
                        {
                            "name": "pandas",
                            "version": "3.0.1",
                            "channel": "conda-forge",
                        },
                        {
                            "name": "pyarrow",
                            "version": "23.0.0",
                            "channel": "conda-forge",
                        },
                        {"name": "pytest", "channel": "conda-forge"},
                        {"name": "pyyaml", "channel": "conda-forge"},
                        {"name": "pip", "channel": "conda-forge"},
                        {"name": "setuptools", "channel": "conda-forge"},
                        {"name": "wheel", "channel": "conda-forge"},
                        {"name": "akshare", "channel": "pypi"},
                        {"name": "tushare", "channel": "pypi"},
                        {"name": "ai-quant-toolkit", "channel": "pypi"},
                    ]
                ),
            )
        return completed(frozen, stdout="ok\n")

    module.bootstrap(
        root=root,
        prefix=EXPECTED_PREFIX,
        evidence_dir=evidence,
        runner=runner,
        python=EXPECTED_PREFIX / "bin/python",
    )

    assert calls[0] == (
        str(EXPECTED_PREFIX / "bin/python"),
        "-m",
        "pip",
        "install",
        "-r",
        str(root / "requirements-aiqt-pinned.txt"),
        "-c",
        str(root / "constraints-aiqt.txt"),
    )
    assert (
        str(EXPECTED_PREFIX / "bin/python"),
        "-m",
        "pip",
        "install",
        "--no-deps",
        "-e",
        str(root),
    ) in calls
    assert (
        str(EXPECTED_PREFIX / "bin/python"),
        "-m",
        "ai_quant_toolkit",
        "primitives",
        "list",
        "--json",
    ) in calls
    assert (evidence / "commands.json").exists()
