from __future__ import annotations

import sys
from pathlib import Path

import pytest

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
