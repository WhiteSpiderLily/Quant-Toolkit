"""Public CLI: setup, start, evaluate, submit."""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

from harness.errors import HarnessError, PreflightError, StateError
from harness.io import atomic_write_json
from harness.run import (
    RunContext,
    create_run_context,
    load_context_from_env,
    read_run_state,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="aiqt-pol",
        description="AIQT PoL single-run test runner",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("setup", help="Install and validate test bundles")

    start = sub.add_parser("start", help="Start one isolated Case run")
    start.add_argument("case", help="Case ID, for example case-02")
    start.add_argument("--model", required=True)
    start.add_argument("--python", type=Path, default=Path(sys.executable))

    sub.add_parser("evaluate", help="Archive one exported transcript")
    sub.add_parser("submit", help="Finalize review and clean the run")
    return parser


def _results_root(fixture_root: Path) -> Path:
    override = os.environ.get("AIQT_POL_RESULTS_ROOT")
    if override:
        p = Path(override)
        if not p.is_absolute():
            raise PreflightError("AIQT_POL_RESULTS_ROOT must be absolute")
        return p
    return fixture_root.parent.parent / "results"


def _temp_root() -> Path:
    override = os.environ.get("AIQT_POL_TEMP_ROOT")
    if override:
        p = Path(override)
        if not p.is_absolute():
            raise PreflightError("AIQT_POL_TEMP_ROOT must be absolute")
        return p
    return Path(tempfile.gettempdir()) / "aiqt-pol"


def start_run(
    *,
    fixture_root: Path,
    case_id: str,
    model: str,
    python_path: Path,
) -> None:
    if not python_path.is_absolute():
        raise PreflightError(
            "--python must be an absolute path",
            details={"python_path": str(python_path)},
        )
    from harness.spec import load_case_document, case_by_id
    from harness.fixtures import verify_fixtures
    from harness.preflight import collect_baseline
    from harness.prepare import prepare_run, launch_run_shell

    document = load_case_document(fixture_root)
    case_by_id(document, case_id)
    fixture_result = verify_fixtures(fixture_root, document)
    if not fixture_result["valid"]:
        raise PreflightError(
            "fixture verification failed",
            details={"errors": fixture_result["errors"]},
        )
    baseline = collect_baseline(
        python=python_path,
        model=model,
        home=Path.home(),
        fixture_root=fixture_root,
    )
    context = create_run_context(
        case_id=case_id,
        model=model,
        python_path=python_path,
        results_root=_results_root(fixture_root),
        temp_root=_temp_root(),
    )
    prepared_at = read_run_state(context)["prepared_at"]
    baseline.update(
        {
            "run_id": context.run_id,
            "case_id": case_id,
            "prepared_at": prepared_at,
        }
    )
    atomic_write_json(context.result_root / "baseline.json", baseline)
    try:
        prepare_run(context, fixture_root)
        launch_run_shell(context)
    except HarnessError as exc:
        exc.details.setdefault("run_id", context.run_id)
        exc.details.setdefault("temporary_run_root", str(context.run_root))
        exc.details.setdefault("result_root", str(context.result_root))
        raise
    except OSError as exc:
        raise StateError(
            "failed to prepare or launch the run shell",
            details={
                "run_id": context.run_id,
                "temporary_run_root": str(context.run_root),
                "result_root": str(context.result_root),
                "recovery": "inspect or manually delete the temporary run root",
            },
        ) from exc


def main(
    argv: list[str] | None = None,
    *,
    fixture_root: Path,
) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "setup":
            from harness.setup_env import setup_test_environment
            setup_test_environment()
            return 0
        if args.command == "start":
            start_run(
                fixture_root=fixture_root,
                case_id=args.case,
                model=args.model,
                python_path=args.python,
            )
            return 0
        context = load_context_from_env()
        if args.command == "evaluate":
            from harness.archive import evaluate_run
            result = evaluate_run(context, fixture_root)
            print(f"Run log: {result['run_log']}")
            return 0
        from harness.review import submit_run
        return submit_run(context)
    except HarnessError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        if exc.details:
            print(json.dumps(exc.details, ensure_ascii=False), file=sys.stderr)
        return 1
