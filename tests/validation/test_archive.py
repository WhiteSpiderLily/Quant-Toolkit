from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import yaml

from harness.archive import (
    canonical_model_id,
    evaluate_run,
    find_transcript,
    parse_observed_model,
)
from harness.errors import ArchiveError, FixtureError
from harness.run import create_run_context, read_run_state


def _context(tmp_path: Path):
    ctx = create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    # baseline.json is written by cli.start_run in production.
    (ctx.result_root / "baseline.json").write_text(
        json.dumps({"model": "glm5.1", "plugins": {}}),
        encoding="utf-8",
    )
    return ctx


def test_find_transcript_rejects_zero_files_with_accepted_patterns(
    tmp_path: Path,
) -> None:
    with pytest.raises(ArchiveError) as exc:
        find_transcript(tmp_path)

    message = str(exc.value)
    assert "conversation-*.txt" in message
    assert "20YY-M-D*.txt" in message


@pytest.mark.parametrize(
    "name",
    [
        "conversation-export.txt",
        "conversation-.txt",
        "2026-06-08.txt",
        "2026-6-8-session.txt",
        "2026-99-99.txt",
    ],
)
def test_find_transcript_accepts_supported_names(
    tmp_path: Path,
    name: str,
) -> None:
    transcript = tmp_path / name
    transcript.write_text("conversation", encoding="utf-8")

    assert find_transcript(tmp_path) == transcript


@pytest.mark.parametrize(
    "name",
    [
        "conversation-export.md",
        "26-6-8.txt",
        "2026-6.txt",
        "notes.txt",
    ],
)
def test_find_transcript_ignores_unsupported_names(
    tmp_path: Path,
    name: str,
) -> None:
    (tmp_path / name).write_text("not a transcript", encoding="utf-8")

    with pytest.raises(ArchiveError, match="no transcript"):
        find_transcript(tmp_path)


def test_find_transcript_does_not_search_recursively(
    tmp_path: Path,
) -> None:
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "2026-6-8.txt").write_text("nested", encoding="utf-8")

    with pytest.raises(ArchiveError, match="no transcript"):
        find_transcript(tmp_path)


def test_find_transcript_rejects_multiple_families(
    tmp_path: Path,
) -> None:
    for name in ("conversation-a.txt", "2026-6-8.txt"):
        (tmp_path / name).write_text(name, encoding="utf-8")

    with pytest.raises(ArchiveError) as exc:
        find_transcript(tmp_path)

    assert exc.value.details["candidates"] == [
        "2026-6-8.txt",
        "conversation-a.txt",
    ]


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("│ glm-5.1 · API Usage Billing │", "glm-5.1"),
        ("plain transcript without model", None),
    ],
)
def test_parse_observed_model(
    header: str,
    expected: str | None,
) -> None:
    assert parse_observed_model(header) == expected


def test_model_comparison_normalizes_display_separators() -> None:
    assert canonical_model_id("glm5.1") == canonical_model_id("GLM-5.1")


def test_evaluate_archives_workspace_and_prefills_review(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = _context(tmp_path)
    (context.workspace / "analysis.py").write_text("print('ok')\n")
    (context.workspace / "conversation-test.txt").write_text(
        "│ glm-5.1 · API Usage Billing │\nconversation"
    )

    result = evaluate_run(context, harness_root)

    assert (context.result_root / "evidence/transcript.txt").is_file()
    assert (
        context.result_root / "evidence/workspace/analysis.py"
    ).is_file()
    assert not (
        context.result_root
        / "evidence/workspace/conversation-test.txt"
    ).exists()
    assert "REVIEW_REQUIRED" in (
        context.result_root / "run-log.md"
    ).read_text()
    assert read_run_state(context)["phase"] == "evaluated"
    assert result["observed_model"] == "glm-5.1"
    assert result["model_match"] is True

    # Step 1: verify evidence mapping in front matter
    run_log = (
        context.result_root / "run-log.md"
    ).read_text(encoding="utf-8")
    front_matter = yaml.safe_load(run_log.split("---", 2)[1])
    assert front_matter["evidence"] == {
        "transcript": "evidence/transcript.txt",
        "workspace": "evidence/workspace",
        "environment": "evidence/environment.json",
        "fixture_validation": "evidence/fixture-validation.json",
        "oracle": "evidence/oracle.json",
    }
    assert "failed_objective_check_ids" not in front_matter
    assert not (
        context.result_root / "evidence/objective-checks.json"
    ).exists()

    # Oracle bytes match the fixture source
    archived_oracle = context.result_root / "evidence/oracle.json"
    source_oracle = harness_root / "cases/case-02/oracle/case.json"
    assert archived_oracle.read_bytes() == source_oracle.read_bytes()


@pytest.mark.parametrize(
    ("transcript_text", "observed_model", "model_match"),
    [
        ("│ Claude-Sonnet-4.5 · API Usage Billing │", "Claude-Sonnet-4.5", False),
        ("plain transcript without model header", "unknown", "unknown"),
    ],
)
def test_evaluate_records_model_mismatch_and_unknown(
    tmp_path: Path,
    harness_root: Path,
    transcript_text: str,
    observed_model: str,
    model_match: bool | str,
) -> None:
    context = _context(tmp_path)
    (context.workspace / "conversation-test.txt").write_text(transcript_text)

    result = evaluate_run(context, harness_root)

    assert result["observed_model"] == observed_model
    assert result["model_match"] is model_match
    environment = json.loads(
        (
            context.result_root / "evidence/environment.json"
        ).read_text(encoding="utf-8")
    )
    assert environment["model_match"] == model_match


def test_evaluate_secret_failure_preserves_workspace_and_no_evidence(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = _context(tmp_path)
    (context.workspace / "conversation-test.txt").write_text("conversation")
    (context.workspace / "secret.json").write_text(
        '{"api_key": "abcdefghijklmnop123456"}'
    )

    with pytest.raises(ArchiveError, match="secret"):
        evaluate_run(context, harness_root)

    assert context.workspace.is_dir()
    assert not (context.result_root / "evidence").exists()
    assert read_run_state(context)["phase"] == "prepared"


def test_evaluate_rejects_workspace_symlink(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = _context(tmp_path)
    outside = tmp_path / "outside.txt"
    outside.write_text("outside")
    (context.workspace / "conversation-test.txt").write_text("conversation")
    (context.workspace / "outside-link").symlink_to(outside)

    with pytest.raises(ArchiveError, match="symlink"):
        evaluate_run(context, harness_root)

    assert not (context.result_root / "evidence").exists()
    assert read_run_state(context)["phase"] == "prepared"


def test_evaluate_same_transcript_is_idempotent(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = _context(tmp_path)
    transcript = context.workspace / "conversation-test.txt"
    transcript.write_text("conversation")
    first = evaluate_run(context, harness_root)
    log = context.result_root / "run-log.md"
    log.write_text(log.read_text() + "\nhuman edit\n")

    second = evaluate_run(context, harness_root)

    assert second["run_log"] == first["run_log"]
    assert "human edit" in log.read_text()


def test_evaluate_changed_transcript_is_rejected(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = _context(tmp_path)
    transcript = context.workspace / "conversation-test.txt"
    transcript.write_text("first")
    evaluate_run(context, harness_root)
    transcript.write_text("changed")

    with pytest.raises(ArchiveError, match="changed"):
        evaluate_run(context, harness_root)


def test_evaluate_adds_artifact_key_when_aiqt_exists(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = _context(tmp_path)
    (context.workspace / "conversation-test.txt").write_text("conversation")
    (context.workspace / ".aiqt").mkdir()

    evaluate_run(context, harness_root)

    log = (context.result_root / "run-log.md").read_text(encoding="utf-8")
    front_matter = yaml.safe_load(log.split("---", 2)[1])
    assert front_matter["evidence"]["artifacts"] == "evidence/artifacts"
    assert (context.result_root / "evidence/artifacts").is_dir()


def test_evaluate_omits_oracle_and_artifacts_when_absent(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = create_run_context(
        case_id="case-01",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    (context.result_root / "baseline.json").write_text(
        json.dumps({"model": "glm5.1", "plugins": {}}),
        encoding="utf-8",
    )
    (context.workspace / "conversation-test.txt").write_text("conversation")

    evaluate_run(context, harness_root)

    log = (context.result_root / "run-log.md").read_text(encoding="utf-8")
    evidence = yaml.safe_load(log.split("---", 2)[1])["evidence"]
    assert "oracle" not in evidence
    assert "artifacts" not in evidence


def test_evaluate_invalid_oracle_json_preserves_prepared_state(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    fixture_root = tmp_path / "fixtures"
    shutil.copytree(harness_root, fixture_root)
    oracle = fixture_root / "cases/case-02/oracle/case.json"
    oracle.write_text("{invalid", encoding="utf-8")
    context = _context(tmp_path)
    (context.workspace / "conversation-test.txt").write_text("conversation")

    with pytest.raises(FixtureError, match="invalid oracle JSON"):
        evaluate_run(context, fixture_root)

    assert read_run_state(context)["phase"] == "prepared"
    assert not (context.result_root / "evidence").exists()
    assert not (context.result_root / "run-log.md").exists()
