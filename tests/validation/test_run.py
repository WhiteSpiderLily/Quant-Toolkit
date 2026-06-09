from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from harness.errors import SafetyError, StateError
from harness.run import (
    RunContext,
    create_run_context,
    load_context_from_env,
    read_run_state,
    transition_phase,
    write_run_state,
)


def test_create_run_context_writes_persistent_prepared_state(
    tmp_path: Path,
) -> None:
    context = create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )

    assert context.result_root == context.results_root / context.run_id
    assert context.run_root == tmp_path / "temp" / context.run_id
    assert json.loads((context.result_root / "run-state.json").read_text())[
        "phase"
    ] == "prepared"
    assert json.loads((context.result_root / "baseline.json").read_text())[
        "model"
    ] == "glm5.1"
    assert (context.run_root / ".aiqt-pol-fixture").is_file()


def test_load_context_rejects_missing_contract(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name in (
        "AIQT_POL_RUN_ROOT",
        "AIQT_POL_RUN_ID",
        "AIQT_POL_RESULTS_ROOT",
    ):
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(SafetyError, match="run shell"):
        load_context_from_env()


def test_load_context_rejects_environment_marker_mismatch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    context = create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    monkeypatch.setenv("AIQT_POL_RUN_ROOT", str(context.run_root))
    monkeypatch.setenv("AIQT_POL_RUN_ID", "run_wrong")
    monkeypatch.setenv("AIQT_POL_RESULTS_ROOT", str(context.results_root))

    with pytest.raises(SafetyError):
        load_context_from_env()


@pytest.mark.parametrize("phase", ["finalized", "submitted"])
def test_load_context_allows_missing_temp_after_finalization(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    phase: str,
) -> None:
    context = create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    state = read_run_state(context)
    state["phase"] = phase
    write_run_state(context, state)
    shutil.rmtree(context.run_root)
    monkeypatch.setenv("AIQT_POL_RUN_ROOT", str(context.run_root))
    monkeypatch.setenv("AIQT_POL_RUN_ID", context.run_id)
    monkeypatch.setenv("AIQT_POL_RESULTS_ROOT", str(context.results_root))

    loaded = load_context_from_env()
    assert loaded.run_id == context.run_id


def test_load_context_rejects_missing_temp_before_finalization(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    context = create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    shutil.rmtree(context.run_root)
    monkeypatch.setenv("AIQT_POL_RUN_ROOT", str(context.run_root))
    monkeypatch.setenv("AIQT_POL_RUN_ID", context.run_id)
    monkeypatch.setenv("AIQT_POL_RESULTS_ROOT", str(context.results_root))

    with pytest.raises(SafetyError, match="temporary run marker"):
        load_context_from_env()


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("prepared", "evaluated"),
        ("evaluated", "finalized"),
        ("finalized", "submitted"),
    ],
)
def test_transition_phase_accepts_linear_transitions(
    tmp_path: Path,
    old: str,
    new: str,
) -> None:
    context = create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    state_path = context.result_root / "run-state.json"
    state = json.loads(state_path.read_text())
    state["phase"] = old
    state_path.write_text(json.dumps(state))

    result = transition_phase(context, new)
    assert result["phase"] == new


def test_transition_phase_rejects_prepared_to_finalized(
    tmp_path: Path,
) -> None:
    context = create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )

    with pytest.raises(StateError, match="prepared -> finalized"):
        transition_phase(context, "finalized")
