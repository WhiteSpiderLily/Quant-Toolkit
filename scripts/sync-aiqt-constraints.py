#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

import yaml


REQUIRED_PACKAGES = ("numpy", "pandas", "pyarrow")


class ConstraintSyncError(ValueError):
    pass


def extract_constraints(lock_path: Path) -> dict[str, str]:
    data = yaml.safe_load(lock_path.read_text(encoding="utf-8"))
    channels = data.get("channels") if isinstance(data, dict) else None
    if channels != ["conda-forge"]:
        raise ConstraintSyncError(
            "lock channels must contain only conda-forge"
        )
    dependencies = data.get("dependencies") if isinstance(data, dict) else None
    if not isinstance(dependencies, list):
        raise ConstraintSyncError("lock dependencies must be a list")

    found: dict[str, str] = {}
    for dependency in dependencies:
        if not isinstance(dependency, str):
            continue
        parts = dependency.split("=")
        if len(parts) < 2:
            continue
        name, version = parts[0], parts[1]
        if name not in REQUIRED_PACKAGES:
            continue
        if name in found:
            raise ConstraintSyncError(f"duplicate locked package: {name}")
        if not version:
            raise ConstraintSyncError(f"missing locked version: {name}")
        found[name] = version

    missing = [name for name in REQUIRED_PACKAGES if name not in found]
    if missing:
        raise ConstraintSyncError(
            "missing locked package(s): " + ", ".join(missing)
        )
    return found


def write_constraints(path: Path, constraints: dict[str, str]) -> None:
    text = "".join(
        f"{name}=={constraints[name]}\n"
        for name in REQUIRED_PACKAGES
    )
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--lock",
        type=Path,
        default=Path("environment.lock-osx-arm64.yml"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("constraints-aiqt.txt"),
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    constraints = extract_constraints(args.lock)
    write_constraints(args.output, constraints)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
