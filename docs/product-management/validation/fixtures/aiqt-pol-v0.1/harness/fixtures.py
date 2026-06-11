"""Fixture integrity verification and oracle loading."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from harness.errors import FixtureError, SafetyError
from harness.io import resolve_within, sha256_file


def resolve_oracle_path(case_root: Path, relative_path: str) -> Path:
    """Resolve an existing oracle file within one case root."""
    try:
        oracle_path = resolve_within(case_root, relative_path)
    except SafetyError as exc:
        raise FixtureError(
            f"oracle path rejected: {relative_path}",
            details={"path": relative_path, "reason": str(exc)},
        ) from exc
    if not oracle_path.is_file():
        raise FixtureError(
            f"oracle file not found: {relative_path}",
            details={"path": relative_path},
        )
    return oracle_path


def load_oracle(case_root: Path, relative_path: str) -> dict[str, object]:
    """Load and validate an oracle JSON file."""
    oracle_path = resolve_oracle_path(case_root, relative_path)
    try:
        return json.loads(oracle_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise FixtureError(
            f"invalid oracle JSON: {relative_path}",
            details={"path": relative_path},
        ) from exc


def verify_fixtures(
    root: Path,
    document: dict[str, object],
) -> dict[str, object]:
    """Validate manifest hashes, schemas, row counts against manifest.json.

    Returns ``{"valid": bool, "errors": list[str], "details": dict}``.
    """
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        raise FixtureError("manifest.json not found", details={"root": str(root)})

    manifest: dict[str, Any] = json.loads(manifest_path.read_text(encoding="utf-8"))
    errors: list[str] = []
    details: dict[str, Any] = {}

    manifest_paths: set[str] = set()
    for entry in manifest["files"]:
        rel_path: str = entry["path"]
        manifest_paths.add(rel_path)
        target = root / rel_path

        # File must exist
        if not target.is_file():
            errors.append(f"missing file: {rel_path}")
            continue

        # Hash check
        actual_hash = sha256_file(target)
        expected_hash = entry["sha256"]
        if actual_hash != expected_hash:
            errors.append(f"hash mismatch for {rel_path}: expected {expected_hash}, got {actual_hash}")

        # CSV schema check (columns)
        if entry.get("kind") == "csv" and "columns" in entry:
            expected_columns = entry["columns"]
            with target.open("r", encoding="utf-8") as f:
                reader = csv.reader(f)
                header = next(reader, [])
            if header != expected_columns:
                errors.append(
                    f"column mismatch for {rel_path}: expected {expected_columns}, got {header}"
                )

        # CSV row count check
        if entry.get("kind") == "csv" and "rows" in entry:
            expected_rows = entry["rows"]
            with target.open("r", encoding="utf-8") as f:
                row_count = sum(1 for _ in f) - 1  # subtract header
            if row_count != expected_rows:
                errors.append(
                    f"row count mismatch for {rel_path}: expected {expected_rows}, got {row_count}"
                )

    # Check for extra files not in manifest
    for p in sorted((root / "cases").rglob("*")):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            if rel not in manifest_paths:
                errors.append(f"extra file not in manifest: {rel}")

    details["checked_files"] = len(manifest["files"])
    details["error_count"] = len(errors)

    return {"valid": len(errors) == 0, "errors": errors, "details": details}
