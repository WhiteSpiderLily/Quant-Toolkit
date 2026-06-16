from __future__ import annotations

import stat
from pathlib import Path

import pytest

from harness.prepare import prepare_run
from harness.run import create_run_context


def _context(tmp_path: Path):
    return create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/anaconda3/bin/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )


def test_prepare_copies_only_case_inputs(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = _context(tmp_path)
    result = prepare_run(context, harness_root)

    assert (context.workspace / "factor.csv").is_file()
    assert (context.workspace / "forward_returns.csv").is_file()
    assert not (context.workspace / "oracle").exists()
    assert result["case_id"] == "case-02"


def test_prepare_writes_complete_environment_contract(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = _context(tmp_path)
    prepare_run(context, harness_root)
    content = (context.run_root / "env.sh").read_text()

    assert f"export AIQT_POL_RUN_ROOT='{context.run_root}'" in content
    assert f"export AIQT_POL_RUN_ID='{context.run_id}'" in content
    assert f"export AIQT_POL_RESULTS_ROOT='{context.results_root}'" in content
    assert f"export AIQT_CASE_WORKSPACE='{context.workspace}'" in content
    assert f"export AIQT_HOME='{context.aiqt_home}'" in content


def test_prepare_always_displays_plain_claude_command(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = _context(tmp_path)
    prepare_run(context, harness_root)
    content = (context.run_root / "launch-instructions.md").read_text()
    assert "**Launch command:** `claude`" in content
    assert "--agent" not in content


def test_case_05_shim_stays_outside_workspace(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = create_run_context(
        case_id="case-05",
        model="glm5.1",
        python_path=Path("/opt/anaconda3/bin/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    prepare_run(context, harness_root)

    assert (context.run_root / "runtime-shim/tushare/__init__.py").is_file()
    assert not (context.workspace / "runtime-shim").exists()
    assert "PYTHONPATH=" in (context.run_root / "env.sh").read_text()


def test_aiqt_home_contains_python_path(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = _context(tmp_path)
    prepare_run(context, harness_root)

    python_path = (context.aiqt_home / "python_path").read_text().strip()
    assert "python" in python_path


def test_case_05_credentials_mode_0600(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = create_run_context(
        case_id="case-05",
        model="glm5.1",
        python_path=Path("/opt/anaconda3/bin/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    prepare_run(context, harness_root)

    creds = context.aiqt_home / "credentials.json"
    assert creds.is_file()
    mode = creds.stat().st_mode & 0o777
    assert mode == 0o600


def test_bin_python_wrapper_executable(
    tmp_path: Path,
    harness_root: Path,
) -> None:
    context = _context(tmp_path)
    prepare_run(context, harness_root)

    wrapper = context.run_root / "bin" / "python"
    assert wrapper.is_file()
    assert wrapper.stat().st_mode & stat.S_IXUSR


@pytest.mark.parametrize(
    ("case_id", "filenames"),
    [
        ("case-09", ["market_panel.csv"]),
        ("case-10", ["signals.csv", "prices.csv", "paper_fills.csv", "strategy.py"]),
        ("case-11", ["research_brief.md", "factor.csv", "close.csv"]),
        ("case-12", ["returns.csv"]),
        ("case-13", ["prices.csv"]),
        ("case-14", ["signals.csv", "prices.csv", "holding_window.py"]),
        ("case-15", ["coverage_report.md", "sample_metrics.csv"]),
        ("case-16", ["weights.csv"]),
        ("case-17", ["weights.csv"]),
        ("case-18", ["weights.csv", "group_map.json", "sector_caps.json"]),
        ("case-19", ["returns.csv"]),
        ("case-21", ["portfolio_check_summary.md"]),
    ],
)
def test_prompt_named_files_exist_in_prepared_workspace(
    tmp_path: Path,
    harness_root: Path,
    case_id: str,
    filenames: list[str],
) -> None:
    context = create_run_context(
        case_id=case_id,
        model="glm5.1",
        python_path=Path("/opt/anaconda3/bin/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    prepare_run(context, harness_root)
    for filename in filenames:
        assert (context.workspace / filename).is_file()
