#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
EXPECTED_PREFIX = Path("/opt/anaconda3/envs/aiqt")
CONDA_CHANNEL = "conda-forge"
PACKAGE_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+")
CommandRunner = Callable[
    [Sequence[str], Path],
    subprocess.CompletedProcess[str],
]


class BootstrapError(RuntimeError):
    pass


def normalize_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def require_prefix(raw_prefix: str | None) -> Path:
    if not raw_prefix:
        raise BootstrapError("CONDA_PREFIX is not set")
    prefix = Path(raw_prefix).resolve()
    if prefix != EXPECTED_PREFIX:
        raise BootstrapError(
            f"CONDA_PREFIX must be {EXPECTED_PREFIX}, got {prefix}"
        )
    return prefix


def read_allowlist(path: Path) -> set[str]:
    return {
        normalize_name(line.strip())
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }


def read_declared_conda_packages(path: Path) -> set[str]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    dependencies = data["dependencies"]
    names: set[str] = set()
    for dependency in dependencies:
        if not isinstance(dependency, str):
            continue
        match = PACKAGE_NAME_RE.match(dependency)
        if match is not None:
            names.add(normalize_name(match.group(0)))
    return names


def audit_pip_ownership(
    rows: list[dict[str, object]],
    allowlist: set[str],
) -> None:
    pip_owned = {
        normalize_name(str(row["name"]))
        for row in rows
        if str(row.get("channel", "")).lower() in {"pypi", "pypi_0"}
    }
    unexpected = sorted(pip_owned - allowlist)
    if unexpected:
        raise BootstrapError(
            "unapproved pip-owned package(s): " + ", ".join(unexpected)
        )


def audit_conda_ownership(
    rows: list[dict[str, object]],
    declared: set[str],
) -> None:
    channels = {
        normalize_name(str(row["name"])): str(row.get("channel", ""))
        for row in rows
    }
    invalid = sorted(
        name
        for name in declared
        if channels.get(name) != CONDA_CHANNEL
    )
    if invalid:
        raise BootstrapError(
            "declared package(s) not owned by conda-forge: "
            + ", ".join(invalid)
        )


def read_constraints(path: Path) -> dict[str, str]:
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        name, version = line.split("==", 1)
        rows[normalize_name(name)] = version
    return rows


def audit_constraints(
    rows: list[dict[str, object]],
    constraints: dict[str, str],
) -> None:
    versions = {
        normalize_name(str(row["name"])): str(row.get("version", ""))
        for row in rows
    }
    mismatches = sorted(
        name
        for name, expected in constraints.items()
        if versions.get(name) != expected
    )
    if mismatches:
        raise BootstrapError(
            "constraint mismatch for: " + ", ".join(mismatches)
        )


def run_command(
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


def write_records(
    evidence_dir: Path,
    records: list[dict[str, object]],
) -> None:
    temporary = evidence_dir / ".commands.json.tmp"
    temporary.write_text(
        json.dumps(records, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    temporary.replace(evidence_dir / "commands.json")


def run_recorded(
    command: Sequence[str],
    *,
    cwd: Path,
    evidence_dir: Path,
    records: list[dict[str, object]],
    runner: CommandRunner,
) -> subprocess.CompletedProcess[str]:
    result = runner(command, cwd)
    records.append(
        {
            "command": list(command),
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }
    )
    write_records(evidence_dir, records)
    if result.returncode != 0:
        raise BootstrapError(
            f"command failed ({result.returncode}): {' '.join(command)}"
        )
    return result


def bootstrap(
    *,
    root: Path,
    prefix: Path,
    evidence_dir: Path,
    runner: CommandRunner = run_command,
    python: Path | None = None,
) -> None:
    root = root.resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    interpreter = python or prefix / "bin/python"
    conda = Path("/opt/anaconda3/bin/conda")
    records: list[dict[str, object]] = []

    requirements = root / "requirements-aiqt-pinned.txt"
    constraints_path = root / "constraints-aiqt.txt"
    allowlist_path = root / "pip-allowlist.txt"
    environment_path = root / "environment.yml"

    run_recorded(
        [
            str(interpreter),
            "-m",
            "pip",
            "install",
            "-r",
            str(requirements),
            "-c",
            str(constraints_path),
        ],
        cwd=root,
        evidence_dir=evidence_dir,
        records=records,
        runner=runner,
    )
    run_recorded(
        [
            str(interpreter),
            "-m",
            "pip",
            "install",
            "--no-deps",
            "-e",
            str(root),
        ],
        cwd=root,
        evidence_dir=evidence_dir,
        records=records,
        runner=runner,
    )

    conda_result = run_recorded(
        [str(conda), "list", "-n", "aiqt", "--json"],
        cwd=root,
        evidence_dir=evidence_dir,
        records=records,
        runner=runner,
    )
    conda_rows = json.loads(conda_result.stdout)
    audit_conda_ownership(
        conda_rows,
        read_declared_conda_packages(environment_path),
    )
    audit_constraints(
        conda_rows,
        read_constraints(constraints_path),
    )
    audit_pip_ownership(conda_rows, read_allowlist(allowlist_path))

    commands = [
        [
            str(interpreter),
            "-c",
            (
                "import ai_quant_toolkit,akshare,numpy,pandas,pyarrow,tushare;"
                "print('imports ok')"
            ),
        ],
        [str(interpreter), "-m", "pip", "check"],
        [
            str(interpreter),
            "-m",
            "ai_quant_toolkit",
            "doctor",
            "--json",
        ],
        [
            str(interpreter),
            "-m",
            "ai_quant_toolkit",
            "primitives",
            "list",
            "--json",
        ],
        [
            str(interpreter),
            "-c",
            (
                "import numpy as np;"
                "import pandas as pd;"
                "from ai_quant_toolkit.statistics.returns "
                "import simple_returns;"
                "r=simple_returns(pd.Series([1,2,3,4,5]));"
                "assert not r.empty;"
                "assert np.allclose("
                "r.to_numpy(),[0.0,1.0,0.5,1/3,0.25]"
                ");print(r.to_list())"
            ),
        ],
    ]
    for command in commands:
        run_recorded(
            command,
            cwd=root,
            evidence_dir=evidence_dir,
            records=records,
            runner=runner,
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        prefix = require_prefix(os.environ.get("CONDA_PREFIX"))
        bootstrap(
            root=args.root,
            prefix=prefix,
            evidence_dir=args.evidence_dir,
        )
    except BootstrapError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
