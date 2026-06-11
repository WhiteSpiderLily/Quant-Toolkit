"""Transcript discovery, evidence archival, model parsing, and evaluate."""
from __future__ import annotations

import json
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

from harness.errors import ArchiveError, FixtureError, StateError
from harness.io import atomic_write_json, sha256_file, utc_now
from harness.run import RunContext, read_run_state, transition_phase

# ---------------------------------------------------------------------------
# Secret scanning patterns
# ---------------------------------------------------------------------------

_SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("api_key", re.compile(r'["\']?(?:api[_-]?key|apikey|access[_-]?token)["\']?\s*[:=]\s*["\'][\w\-]{16,}["\']', re.IGNORECASE)),
    ("bearer_token", re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE)),
    ("private_key", re.compile(r"-----BEGIN\s+(?:RSA\s+)?PRIVATE\s+KEY-----")),
    ("aws_secret", re.compile(r"(?:AKIA|ABIA|ACCA|ASIA)[0-9A-Z]{16}")),
]


def _scan_secrets(root: Path) -> list[dict[str, str]]:
    """Scan files under root for secret patterns. Return findings without match text."""
    findings: list[dict[str, str]] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for name, pattern in _SECRET_PATTERNS:
            if pattern.search(text):
                findings.append({
                    "rule": name,
                    "file": path.relative_to(root).as_posix(),
                })
    return findings


def _scan_user_home_paths(root: Path) -> list[str]:
    """Find file paths referencing user home directories."""
    findings: list[str] = []
    home_patterns = (
        re.compile(r"/Users/\w+/"),
        re.compile(r"/home/\w+/"),
        re.compile(r"C:\\Users\\\\\w+\\\\"),
    )
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for pattern in home_patterns:
            for match in pattern.finditer(text):
                matched = match.group(0)
                if matched not in findings:
                    findings.append(matched)
    return findings


# ---------------------------------------------------------------------------
# Transcript and model helpers
# ---------------------------------------------------------------------------

_MODEL_RE = re.compile(
    r"\b((?:claude-)?(?:glm|sonnet|opus|haiku)[-._a-zA-Z0-9]+)\b",
    re.IGNORECASE,
)

_DATE_TRANSCRIPT_RE = re.compile(
    r"^20[0-9]{2}-[0-9]{1,2}-[0-9]{1,2}.*\.txt$"
)
_TRANSCRIPT_PATTERNS = ("conversation-*.txt", "20YY-M-D*.txt")


def find_transcript(workspace: Path) -> Path:
    """Find exactly one accepted transcript in the workspace root."""
    candidates = sorted(
        (
            path
            for path in workspace.glob("*.txt")
            if path.is_file()
            and (
                path.match("conversation-*.txt")
                or _DATE_TRANSCRIPT_RE.fullmatch(path.name)
            )
        ),
        key=lambda path: path.name,
    )
    accepted = ", ".join(_TRANSCRIPT_PATTERNS)
    if not candidates:
        raise ArchiveError(
            f"no transcript found; accepted patterns: {accepted}"
        )
    if len(candidates) > 1:
        raise ArchiveError(
            f"multiple transcripts found; keep exactly one matching: {accepted}",
            details={"candidates": [path.name for path in candidates]},
        )
    return candidates[0]


def parse_observed_model(text: str) -> str | None:
    """Extract model identifier from transcript text."""
    match = _MODEL_RE.search(text[:4000])
    return match.group(1) if match else None


def canonical_model_id(value: str) -> str:
    """Normalize model ID for comparison."""
    return re.sub(r"[^a-z0-9]+", "", value.lower())


# ---------------------------------------------------------------------------
# Workspace validation
# ---------------------------------------------------------------------------


def _reject_workspace_symlinks(workspace: Path) -> None:
    symlinks = [
        path.relative_to(workspace).as_posix()
        for path in workspace.rglob("*")
        if path.is_symlink()
    ]
    if symlinks:
        raise ArchiveError(
            "workspace contains symlinks; remove them before evaluation",
            details={"symlinks": symlinks},
        )


def _copy_workspace_without_transcript(
    workspace: Path,
    destination: Path,
    transcript: Path,
) -> None:
    destination.mkdir(parents=True)
    for item in workspace.iterdir():
        if item.resolve() == transcript.resolve():
            continue
        target = destination / item.name
        if item.is_dir():
            shutil.copytree(item, target, symlinks=False)
        else:
            shutil.copy2(item, target)


def _copy_artifacts(workspace: Path, evidence: Path) -> bool:
    """Copy the complete .aiqt directory when present."""
    source = workspace / ".aiqt"
    if not source.is_dir():
        return False
    shutil.copytree(source, evidence / "artifacts", symlinks=False)
    return True


# ---------------------------------------------------------------------------
# Evaluate run
# ---------------------------------------------------------------------------


def evaluate_run(
    context: RunContext,
    fixture_root: Path,
) -> dict[str, object]:
    """Discover transcript, archive evidence, prefill run-log draft."""
    state = read_run_state(context)
    transcript = find_transcript(context.workspace)
    transcript_hash = sha256_file(transcript)

    # Idempotent: if already evaluated, verify transcript unchanged
    if state["phase"] == "evaluated":
        if state.get("transcript_sha256") != transcript_hash:
            raise ArchiveError("transcript changed after evaluation")
        return {
            "run_log": str(context.result_root / "run-log.md"),
            "observed_model": state.get("observed_model"),
            "model_match": state.get("model_match"),
        }
    if state["phase"] != "prepared":
        raise StateError(
            f"cannot evaluate run in phase {state['phase']}"
        )

    _reject_workspace_symlinks(context.workspace)

    # Stage evidence in temp dir
    staging = Path(
        tempfile.mkdtemp(prefix="evidence-", dir=context.run_root)
    )
    evidence = staging / "evidence"
    evidence.mkdir()
    shutil.copy2(transcript, evidence / "transcript.txt")
    _copy_workspace_without_transcript(
        context.workspace,
        evidence / "workspace",
        transcript,
    )
    artifacts_copied = _copy_artifacts(context.workspace, evidence)

    # Parse model
    transcript_text = transcript.read_text(
        encoding="utf-8",
        errors="replace",
    )
    observed_model = parse_observed_model(transcript_text)
    model_match = (
        None
        if observed_model is None
        else canonical_model_id(observed_model)
        == canonical_model_id(context.model)
    )
    model_match_record = (
        "unknown" if model_match is None else model_match
    )
    observed_model_record = observed_model or "unknown"

    # Load case document for fixture checks
    from harness.spec import load_case_document, case_by_id
    from harness.fixtures import verify_fixtures

    document = load_case_document(fixture_root)
    case = case_by_id(document, context.case_id)
    fixture_result = verify_fixtures(fixture_root, document)
    baseline = json.loads(
        (context.result_root / "baseline.json").read_text(encoding="utf-8")
    )

    # Archive oracle if present
    oracle_archived = False
    oracle_file = case["fixture"].get("oracle_file")
    if oracle_file:
        from harness.fixtures import resolve_oracle_path

        case_root = fixture_root / "cases" / context.case_id
        oracle_path = resolve_oracle_path(case_root, oracle_file)
        try:
            json.loads(oracle_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise FixtureError(
                f"invalid oracle JSON: {oracle_file}",
                details={"path": oracle_file},
            ) from exc
        shutil.copy2(oracle_path, evidence / "oracle.json")
        oracle_archived = True

    evaluated_at = utc_now()

    # Write evidence files
    atomic_write_json(evidence / "fixture-validation.json", fixture_result)
    atomic_write_json(
        evidence / "environment.json",
        {
            "expected_model": context.model,
            "observed_model": observed_model_record,
            "model_match": model_match_record,
            "python_path": str(context.python_path),
            "enabled_bundles": baseline.get("plugins", {}),
            "prepared_at": state["prepared_at"],
            "evaluated_at": evaluated_at,
        },
    )

    # Build evidence mapping
    evidence_paths: dict[str, str] = {
        "transcript": "evidence/transcript.txt",
        "workspace": "evidence/workspace",
        "environment": "evidence/environment.json",
        "fixture_validation": "evidence/fixture-validation.json",
    }
    if artifacts_copied:
        evidence_paths["artifacts"] = "evidence/artifacts"
    if oracle_archived:
        evidence_paths["oracle"] = "evidence/oracle.json"

    # Write run-log draft
    user_home_paths = _scan_user_home_paths(evidence)
    from harness.review import write_run_log_draft
    staged_run_log = write_run_log_draft(
        staging,
        {
            "case_id": context.case_id,
            "run_id": context.run_id,
            "host": "claude-code",
            "expected_model": context.model,
            "observed_model": observed_model_record,
            "model_match": model_match_record,
            "python_path": str(context.python_path),
            "enabled_bundles": baseline.get("plugins", {}),
            "prepared_at": state["prepared_at"],
            "evaluated_at": evaluated_at,
            "critical_expectations": case["critical_expectation_ids"],
            "evidence": evidence_paths,
            "baseline_drift": model_match is False,
            "user_home_paths": user_home_paths,
        },
    )

    # Secret scan on staging
    secret_findings = _scan_secrets(staging)
    if secret_findings:
        raise ArchiveError(
            "secret scan found disallowed patterns",
            details={
                "secrets": secret_findings,
                "staging_dir": str(staging),
            },
        )

    # Promote staging to final location
    destination = context.result_root / "evidence"
    run_log = context.result_root / "run-log.md"
    if destination.exists() or run_log.exists():
        raise ArchiveError("evidence or run log already exists")
    shutil.move(str(evidence), destination)
    shutil.move(str(staged_run_log), run_log)
    transition_phase(
        context,
        "evaluated",
        evaluated_at=evaluated_at,
        transcript_sha256=transcript_hash,
        observed_model=observed_model_record,
        model_match=model_match_record,
    )
    shutil.rmtree(staging, ignore_errors=True)
    return {
        "run_log": str(run_log),
        "observed_model": observed_model_record,
        "model_match": model_match_record,
    }
