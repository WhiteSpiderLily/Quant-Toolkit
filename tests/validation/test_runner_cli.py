from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

from harness import cli
from harness.errors import PreflightError


def test_setup_dispatches_fixed_environment(
    monkeypatch: pytest.MonkeyPatch,
    harness_root: Path,
) -> None:
    called: list[bool] = []
    monkeypatch.setattr(
        "harness.setup_env.setup_test_environment",
        lambda: called.append(True) or {"installed": []},
    )
    assert cli.main(["setup"], fixture_root=harness_root) == 0
    assert called == [True]


def test_start_defaults_python_to_sys_executable(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    harness_root: Path,
) -> None:
    captured: dict[str, object] = {}
    monkeypatch.setattr(
        "harness.cli.start_run",
        lambda **kwargs: captured.update(kwargs),
    )
    assert cli.main(
        ["start", "case-02", "--model", "glm5.1"],
        fixture_root=harness_root,
    ) == 0
    assert captured["python_path"] == Path(sys.executable)


def test_start_does_not_create_run_when_fixture_verification_fails(
    monkeypatch: pytest.MonkeyPatch,
    harness_root: Path,
) -> None:
    monkeypatch.setattr(
        "harness.fixtures.verify_fixtures",
        lambda root, document: {
            "valid": False,
            "errors": ["hash mismatch"],
            "details": {},
        },
    )
    created: list[bool] = []
    monkeypatch.setattr(
        "harness.run.create_run_context",
        lambda **kwargs: created.append(True),
    )

    assert cli.main(
        ["start", "case-02", "--model", "glm5.1"],
        fixture_root=harness_root,
    ) == 1
    assert created == []


def test_start_rejects_relative_python_override(
    harness_root: Path,
) -> None:
    assert cli.main(
        [
            "start",
            "case-02",
            "--model",
            "glm5.1",
            "--python",
            "python",
        ],
        fixture_root=harness_root,
    ) == 1


def test_evaluate_requires_run_shell_contract(
    harness_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name in (
        "AIQT_POL_RUN_ROOT",
        "AIQT_POL_RUN_ID",
        "AIQT_POL_RESULTS_ROOT",
    ):
        monkeypatch.delenv(name, raising=False)
    assert cli.main(["evaluate"], fixture_root=harness_root) == 1


def test_submit_returns_shell_exit_signal(
    monkeypatch: pytest.MonkeyPatch,
    harness_root: Path,
) -> None:
    monkeypatch.setattr(
        "harness.cli.load_context_from_env",
        lambda: object(),
    )
    monkeypatch.setattr("harness.review.submit_run", lambda context: 99)
    assert cli.main(["submit"], fixture_root=harness_root) == 99


def test_single_run_evaluate_submit_end_to_end(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    from harness.archive import evaluate_run
    from harness.prepare import prepare_run
    from harness.review import submit_run
    from harness.run import (
        create_run_context,
        read_run_state,
    )

    context = create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path(sys.executable),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    # baseline.json is written by cli.start_run in production;
    # write a minimal version here for evaluate_run to consume.
    (context.result_root / "baseline.json").write_text(
        json.dumps({"model": "glm5.1", "plugins": {}}),
        encoding="utf-8",
    )
    prepare_run(context, harness_root)
    (context.workspace / "conversation-e2e.txt").write_text(
        "│ GLM-5.1 · API Usage Billing │\ncompleted",
        encoding="utf-8",
    )

    evaluate_run(context, harness_root)
    log = context.result_root / "run-log.md"
    content = log.read_text(encoding="utf-8")
    front_matter = yaml.safe_load(content.split("---", 2)[1])
    assert front_matter["evidence"]["oracle"] == "evidence/oracle.json"
    assert front_matter["evidence"]["environment"] == (
        "evidence/environment.json"
    )
    assert "objective_checks" not in front_matter["evidence"]
    assert "failed_objective_check_ids" not in front_matter
    content = content.replace(
        "## Observed Behavior\n\nREVIEW_REQUIRED",
        "## Observed Behavior\n\nBehavior matched the Case expectations.",
    )
    content = content.replace(
        "## Final Output Accuracy\n\nREVIEW_REQUIRED",
        "## Final Output Accuracy\n\ncorrect: Final answer is accurate.",
    )
    content = content.replace(
        "## Expected Behavior\n\nREVIEW_REQUIRED",
        "## Expected Behavior\n\nBehavior should match the Case expectations.",
    )
    log.write_text(content, encoding="utf-8")

    assert content.count("REVIEW_REQUIRED") == 0
    assert "\nstatus:" not in content
    assert "\nreviewer_observation:" not in content
    assert "\nexecution_observation:" not in content

    assert submit_run(context) == 99
    assert read_run_state(context)["phase"] == "submitted"
    assert (context.result_root / "evidence/oracle.json").is_file()
    assert (context.result_root / "evidence/transcript.txt").is_file()
    assert not (
        context.result_root / "evidence/objective-checks.json"
    ).exists()
    assert (context.result_root / "run-log.md").is_file()
    assert not context.run_root.exists()
