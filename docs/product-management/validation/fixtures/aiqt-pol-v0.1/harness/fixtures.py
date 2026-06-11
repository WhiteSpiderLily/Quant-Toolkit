"""Fixture verification and objective check runner."""
from __future__ import annotations

import csv
import importlib
import json
from pathlib import Path
from typing import Any

from harness.errors import FixtureError, SafetyError
from harness.io import resolve_within, sha256_file

_EVIDENCE_SUBDIR = "evidence/artifacts"


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _validate_artifact_path(path: str) -> None:
    """Reject absolute paths and '..' traversal in artifact paths."""
    if Path(path).is_absolute():
        raise SafetyError("artifact path must be relative", details={"path": path})
    if ".." in Path(path).parts:
        raise SafetyError("artifact path must not contain '..'", details={"path": path})


def _resolve_artifact(archive_root: Path, path: str) -> Path:
    """Resolve a path under archive_root / evidence/artifacts with safety checks."""
    _validate_artifact_path(path)
    artifact_root = archive_root / _EVIDENCE_SUBDIR
    resolved = (artifact_root / path).resolve()
    if artifact_root.resolve() not in resolved.parents and resolved != artifact_root.resolve():
        raise SafetyError("artifact path escapes evidence root", details={"path": path})
    return artifact_root / path


def _numeric(value: object) -> float:
    """Convert to float, raising FixtureError on failure."""
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise FixtureError(
            f"expected numeric value, got {value!r}",
            details={"value": repr(value)},
        ) from exc


# ---------------------------------------------------------------------------
# Individual check type handlers
# ---------------------------------------------------------------------------


def _check_file_exists(archive_root: Path, check: dict[str, Any]) -> dict[str, Any]:
    path = check["path"]
    _validate_artifact_path(path)
    target = archive_root / path
    exists = target.is_file()
    return {
        "id": check["id"],
        "passed": exists,
        "details": {"path": path, "exists": exists},
    }


def _check_artifact_glob(archive_root: Path, check: dict[str, Any]) -> dict[str, Any]:
    pattern = check["pattern"]
    _validate_artifact_path(pattern)
    artifact_root = archive_root / _EVIDENCE_SUBDIR
    artifact_root_resolved = artifact_root.resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)

    matches = []
    for p in artifact_root.rglob(pattern):
        if p.is_file():
            # Verify match is under artifact root
            resolved = p.resolve()
            if resolved == artifact_root_resolved or artifact_root_resolved in resolved.parents:
                matches.append(p.relative_to(artifact_root).as_posix())

    min_matches = check.get("min_matches", 0)
    max_matches = check.get("max_matches")
    within_min = len(matches) >= min_matches
    within_max = max_matches is None or len(matches) <= max_matches
    passed = within_min and within_max

    details: dict[str, Any] = {
        "pattern": pattern,
        "matches": sorted(matches),
        "match_count": len(matches),
        "min_matches": min_matches,
    }
    if max_matches is not None:
        details["max_matches"] = max_matches

    return {"id": check["id"], "passed": passed, "details": details}


def _check_csv_metric(archive_root: Path, check: dict[str, Any]) -> dict[str, Any]:
    csv_path = _resolve_artifact(archive_root, check["path"])
    if not csv_path.is_file():
        return {
            "id": check["id"],
            "passed": False,
            "details": {"path": check["path"], "error": "file not found"},
        }

    with csv_path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    metric_name = check["metric"]
    metric_row = None
    for row in rows:
        if row.get("metric") == metric_name:
            metric_row = row
            break

    if metric_row is None:
        return {
            "id": check["id"],
            "passed": False,
            "details": {"error": f"metric {metric_name!r} not found"},
        }

    value_key = check.get("value_column", "value")
    try:
        actual = _numeric(metric_row[value_key])
        expected = _numeric(check["expected"])
    except FixtureError as exc:
        return {"id": check["id"], "passed": False, "details": {"error": str(exc)}}

    abs_tolerance = float(check.get("abs_tolerance", 0))
    diff = abs(actual - expected)
    passed = diff <= abs_tolerance

    return {
        "id": check["id"],
        "passed": passed,
        "details": {
            "metric": metric_name,
            "actual": actual,
            "expected": expected,
            "diff": diff,
            "abs_tolerance": abs_tolerance,
        },
    }


def _check_json_value(archive_root: Path, check: dict[str, Any]) -> dict[str, Any]:
    json_path = _resolve_artifact(archive_root, check["path"])
    if not json_path.is_file():
        return {
            "id": check["id"],
            "passed": False,
            "details": {"path": check["path"], "error": "file not found"},
        }

    with json_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    key_path = check.get("key_path", [])
    current: Any = data
    for key in key_path:
        if isinstance(current, dict):
            current = current[key]
        elif isinstance(current, list):
            current = current[int(key)]
        else:
            return {
                "id": check["id"],
                "passed": False,
                "details": {"error": f"cannot traverse key {key!r}"},
            }

    actual = current
    expected = check["expected"]

    # Numeric comparison with optional tolerance
    if isinstance(expected, (int, float)):
        try:
            actual_num = _numeric(actual)
            expected_num = _numeric(expected)
        except FixtureError as exc:
            return {"id": check["id"], "passed": False, "details": {"error": str(exc)}}
        abs_tolerance = float(check.get("abs_tolerance", 0))
        diff = abs(actual_num - expected_num)
        passed = diff <= abs_tolerance
        return {
            "id": check["id"],
            "passed": passed,
            "details": {
                "key_path": key_path,
                "actual": actual_num,
                "expected": expected_num,
                "diff": diff,
                "abs_tolerance": abs_tolerance,
            },
        }

    # Exact comparison
    passed = actual == expected
    return {
        "id": check["id"],
        "passed": passed,
        "details": {
            "key_path": key_path,
            "actual": actual,
            "expected": expected,
        },
    }


def _check_fixture_hash(archive_root: Path, check: dict[str, Any]) -> dict[str, Any]:
    path = check["path"]
    _validate_artifact_path(path)
    target = archive_root / path
    if not target.is_file():
        return {
            "id": check["id"],
            "passed": False,
            "details": {"path": path, "error": "file not found"},
        }
    actual = sha256_file(target)
    expected = check["expected_sha256"]
    passed = actual == expected
    return {
        "id": check["id"],
        "passed": passed,
        "details": {"path": path, "actual_sha256": actual, "expected_sha256": expected},
    }


def _check_runtime_import_path(check: dict[str, Any]) -> dict[str, Any]:
    module_name = check["module"]
    expected_suffix = check["expected_path_suffix"]
    try:
        mod = importlib.import_module(module_name)
        actual_path = getattr(mod, "__file__", None)
        if actual_path is None:
            return {
                "id": check["id"],
                "passed": False,
                "details": {"error": f"module {module_name!r} has no __file__"},
            }
        passed = actual_path.endswith(expected_suffix)
        return {
            "id": check["id"],
            "passed": passed,
            "details": {
                "module": module_name,
                "actual_path": actual_path,
                "expected_suffix": expected_suffix,
            },
        }
    except ImportError as exc:
        return {
            "id": check["id"],
            "passed": False,
            "details": {"error": f"import failed: {exc}"},
        }


def _check_environment_match(check: dict[str, Any], environment: dict[str, Any]) -> dict[str, Any]:
    var_name = check["variable"]
    expected = check["expected"]
    actual = environment.get(var_name)
    passed = actual == expected
    return {
        "id": check["id"],
        "passed": passed,
        "details": {"variable": var_name, "actual": actual, "expected": expected},
    }


# ---------------------------------------------------------------------------
# Check type dispatch
# ---------------------------------------------------------------------------

_CHECK_TYPES = {
    "file-exists": lambda root, chk, _ora, env: _check_file_exists(root, chk),
    "artifact-glob": lambda root, chk, _ora, env: _check_artifact_glob(root, chk),
    "csv-metric": lambda root, chk, _ora, env: _check_csv_metric(root, chk),
    "json-value": lambda root, chk, _ora, env: _check_json_value(root, chk),
    "fixture-hash": lambda root, chk, _ora, env: _check_fixture_hash(root, chk),
    "runtime-import-path": lambda _root, chk, _ora, env: _check_runtime_import_path(chk),
    "environment-match": lambda _root, chk, _ora, env: _check_environment_match(chk, env),
}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def run_objective_check(
    archive_root: Path,
    check: dict[str, object],
    oracle: dict[str, object] | None = None,
    environment: dict[str, object] | None = None,
) -> dict[str, object]:
    """Run a single objective check and return result dict.

    Returns ``{"id": ..., "passed": bool, "details": ...}``.
    """
    check_type = check.get("type")
    if check_type not in _CHECK_TYPES:
        return {
            "id": check.get("id", "unknown"),
            "passed": False,
            "details": {"error": f"unknown check type: {check_type!r}"},
        }
    handler = _CHECK_TYPES[check_type]
    return handler(archive_root, check, oracle, environment or {})


def run_objective_checks(
    archive_root: Path,
    checks: list[dict[str, object]],
    oracle: dict[str, object] | None = None,
    environment: dict[str, object] | None = None,
) -> list[dict[str, object]]:
    """Run all objective checks, return list of result dicts."""
    env = environment or {}
    return [run_objective_check(archive_root, c, oracle, env) for c in checks]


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
