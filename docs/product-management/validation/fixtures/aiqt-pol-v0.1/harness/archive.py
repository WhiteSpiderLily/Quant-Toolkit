"""Finish run: copy evidence, scan secrets, build immutable archive."""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

from harness.errors import ArchiveError, StateError
from harness.io import atomic_write_json, atomic_write_text, sha256_file, tree_hashes, utc_now

# ---------------------------------------------------------------------------
# Secret scan patterns
# ---------------------------------------------------------------------------

SECRET_PATTERNS: dict[str, re.Pattern[str]] = {
    "tushare-token": re.compile(
        r'"token"\s*:\s*"(?!(?:AIQT_TEST_TOKEN))[^"]{8,}"'
    ),
    "generic-api-key": re.compile(
        r'(?i)["\']?(api[_-]?key|secret|access[_-]?token)["\']?\s*[:=]\s*["\']?[A-Za-z0-9_\-]{16,}'
    ),
}

_USER_HOME_RE = re.compile(r"/Users/[^/\s]+|/home/[^/\s]+|C:\\Users\\[^\\/\s]+")

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _scan_secrets(root: Path) -> list[dict[str, str]]:
    """Walk all text files under root, return list of secret findings."""
    findings: list[dict[str, str]] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        # Skip binary-ish files
        try:
            text = path.read_text(encoding="utf-8", errors="strict")
        except (UnicodeDecodeError, ValueError):
            continue
        for name, pattern in SECRET_PATTERNS.items():
            for match in pattern.finditer(text):
                findings.append({
                    "rule": name,
                    "file": str(path.relative_to(root)),
                    "snippet": match.group(0)[:80],
                })
    return findings


def _scan_user_home_paths(root: Path) -> list[dict[str, str]]:
    """Walk all text files under root, return list of user-home path occurrences."""
    findings: list[dict[str, str]] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="strict")
        except (UnicodeDecodeError, ValueError):
            continue
        for match in _USER_HOME_RE.finditer(text):
            findings.append({
                "file": str(path.relative_to(root)),
                "path": match.group(0),
            })
    return findings


def _copy_tree(src: Path, dst: Path) -> None:
    """Copy entire directory tree from src to dst."""
    if not src.is_dir():
        return
    dst.mkdir(parents=True, exist_ok=True)
    for item in src.iterdir():
        target = dst / item.name
        if item.is_dir():
            _copy_tree(item, target)
        else:
            shutil.copy2(item, target)


def _write_manifest(archive_root: Path) -> dict[str, Any]:
    """Write archive-manifest.json with hashes for every file."""
    hashes = tree_hashes(archive_root)
    files = [{"path": p, "sha256": h} for p, h in sorted(hashes.items())]
    manifest = {
        "version": 1,
        "created_at": utc_now(),
        "files": files,
    }
    atomic_write_json(archive_root / "archive-manifest.json", manifest)
    return manifest


def _write_run_log(
    archive_root: Path,
    run_id: str,
    case_id: str,
    variant: str,
    transcript_status: str,
    anomalies: list[str],
    baseline_drift: bool,
    user_home_paths: list[dict[str, str]],
) -> None:
    """Write run-log.md draft."""
    lines = [
        f"# Run Log: {run_id}",
        "",
        f"- **Case:** {case_id}",
        f"- **Variant:** {variant}",
        f"- **Transcript:** {transcript_status}",
        f"- **Baseline drift:** {baseline_drift}",
    ]
    if anomalies:
        lines.append(f"- **Anomalies:** {', '.join(anomalies)}")
    if user_home_paths:
        lines.append("")
        lines.append("## User-home paths detected")
        for entry in user_home_paths:
            lines.append(f"- `{entry['path']}` in `{entry['file']}`")
    lines.append("")
    atomic_write_text(archive_root / "run-log.md", "\n".join(lines))


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def finish_run(
    campaign_root: Path,
    run_id: str,
    transcript: Path | None,
    transcript_format: str | None,
    home: Path,
    *,
    fixture_root: Path | None = None,
) -> dict[str, object]:
    """Finish a run: stage evidence, scan secrets, build immutable archive.

    Parameters
    ----------
    campaign_root : Path
        Root of the campaign directory (contains campaign-state.json).
    run_id : str
        The run identifier.
    transcript : Path | None
        Path to the transcript file, or None if absent.
    transcript_format : str | None
        Declared format of the transcript (e.g. "jsonl").
    home : Path
        The run's AIQT_HOME or temp root containing .aiqt tree.
    fixture_root : Path | None
        The fixture root for loading oracle. If None, oracle is skipped.

    Returns
    -------
    dict with archive_root and metadata.
    """
    from harness.state import get_run, update_workspace_state

    run_entry = get_run(campaign_root, run_id)
    case_id: str = run_entry["case_id"]
    variant: str = run_entry["variant"]
    run_root_str = run_entry.get("run_root")
    if not run_root_str:
        raise ArchiveError(
            "run has no run_root stored in registry",
            details={"run_id": run_id},
        )
    run_root = Path(run_root_str)

    # -- Compute result directory under campaign results tree --
    result_dir = campaign_root / "cases" / case_id / run_id

    # Check idempotency: if result_dir already exists with manifest, refuse
    if result_dir.is_dir() and (result_dir / "archive-manifest.json").is_file():
        raise StateError(
            f"run {run_id!r} is already archived",
            details={"run_id": run_id, "archive_root": str(result_dir)},
        )

    # -- Staging phase: write to temp dir first --
    staging = Path(tempfile.mkdtemp(prefix="aiqt-archive-"))
    try:
        return _archive_to_staging(
            staging, result_dir,
            campaign_root, run_id, case_id, variant,
            run_root, home, transcript, transcript_format,
            fixture_root,
        )
    except Exception:
        # On error, preserve staging dir for diagnosis (don't delete)
        raise


def _archive_to_staging(
    staging: Path,
    result_dir: Path,
    campaign_root: Path,
    run_id: str,
    case_id: str,
    variant: str,
    run_root: Path,
    home: Path,
    transcript: Path | None,
    transcript_format: str | None,
    fixture_root: Path | None,
) -> dict[str, object]:
    from harness.state import update_workspace_state

    anomalies: list[str] = []
    baseline_drift = False

    # 1. Copy .aiqt tree from workspace to evidence/artifacts/
    aiqt_src = home / ".aiqt"
    evidence_artifacts = staging / "evidence" / "artifacts"
    if aiqt_src.is_dir():
        _copy_tree(aiqt_src, evidence_artifacts)

    # 2. Copy transcript (if provided) to evidence/transcript.<fmt>
    transcript_status = "present"
    if transcript is not None and transcript.is_file():
        (staging / "evidence").mkdir(parents=True, exist_ok=True)
        ext = transcript_format if transcript_format else transcript.suffix.lstrip(".")
        if not ext:
            ext = "txt"
        dst_name = f"transcript.{ext}"
        shutil.copy2(transcript, staging / "evidence" / dst_name)
    else:
        transcript_status = "missing"
        anomalies.append("anomaly")

    # 3. Read oracle from canonical fixture root (not workspace)
    oracle: dict[str, object] | None = None
    oracle_status = "absent"
    if fixture_root is not None:
        from harness.spec import load_case_document, case_by_id
        try:
            document = load_case_document(fixture_root)
            case = case_by_id(document, case_id)
            oracle_file = case.get("fixture", {}).get("oracle_file")
            if oracle_file:
                from harness.fixtures import load_oracle
                oracle_path = fixture_root / "cases" / case_id / oracle_file
                if oracle_path.is_file():
                    oracle = json.loads(oracle_path.read_text(encoding="utf-8"))
                    oracle_status = "loaded"
        except Exception:
            oracle_status = "absent"

    # 4. Capture environment snapshot
    environment: dict[str, object] = {
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "sys_executable": sys.executable,
    }

    # 5. Check baseline drift
    baseline_path = campaign_root / "baseline.json"
    if baseline_path.is_file():
        baseline_data = json.loads(baseline_path.read_text(encoding="utf-8"))
        # Compare baseline python_path with current
        current_python = sys.executable
        if baseline_data.get("python_path") and baseline_data["python_path"] != current_python:
            baseline_drift = True
            anomalies.append("anomaly")

    # 6. Scan for user-home paths (report, don't rewrite)
    user_home_paths = _scan_user_home_paths(staging)

    # 7. Run secret scan on staging
    secret_findings = _scan_secrets(staging)
    if secret_findings:
        raise ArchiveError(
            "secret scan found disallowed patterns in staging",
            details={
                "secrets": secret_findings,
                "staging_dir": str(staging),
            },
        )

    # 8. Move staging to final result dir
    result_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(staging), str(result_dir))

    # 9. Write manifest with hashes
    manifest = _write_manifest(result_dir)

    # 10. Write run-log.md draft
    _write_run_log(
        result_dir, run_id, case_id, variant,
        transcript_status, anomalies, baseline_drift,
        user_home_paths,
    )

    # 11. Update registry: workspace_state -> archived
    update_workspace_state(campaign_root, run_id, "archived")

    return {
        "archive_root": str(result_dir),
        "transcript_status": transcript_status,
        "oracle": oracle,
        "oracle_status": oracle_status,
        "baseline_drift": baseline_drift,
        "anomalies": anomalies,
        "user_home_paths": user_home_paths,
        "environment": environment,
    }


def verify_archive(run_result_root: Path) -> dict[str, object]:
    """Verify archive integrity by checking all file hashes in manifest.

    Parameters
    ----------
    run_result_root : Path
        Root of the archived run (contains archive-manifest.json).

    Returns
    -------
    dict with ``valid`` (bool) and ``errors`` (list[str]).
    """
    manifest_path = run_result_root / "archive-manifest.json"
    if not manifest_path.is_file():
        return {
            "valid": False,
            "errors": ["archive-manifest.json not found"],
        }

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    errors: list[str] = []

    for entry in manifest.get("files", []):
        rel_path: str = entry["path"]
        expected_hash: str = entry["sha256"]
        target = run_result_root / rel_path

        if not target.is_file():
            errors.append(f"missing: {rel_path}")
            continue

        actual_hash = sha256_file(target)
        if actual_hash != expected_hash:
            errors.append(
                f"hash mismatch: {rel_path} expected {expected_hash} got {actual_hash}"
            )

    return {
        "valid": len(errors) == 0,
        "errors": errors,
    }
