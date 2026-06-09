"""Minimal CLI dispatcher for campaign harness."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from harness.errors import HarnessError
from harness.state import get_campaign, init_campaign


def _results_root() -> Path:
    """Default results directory relative to fixture root."""
    return Path(__file__).resolve().parent.parent / "results"


def _fixture_root() -> Path:
    """Fixture root directory."""
    return Path(__file__).resolve().parent.parent


def _cmd_init(args: argparse.Namespace) -> int:
    baseline = {
        "python_path": args.python,
        "model": args.model,
    }
    results = _results_root()
    info = init_campaign(results, baseline)
    if args.json:
        print(json.dumps({"ok": True, **info}, indent=2))
    else:
        print(f"Campaign created: {info['campaign_id']}")
        print(f"State: {info['state']}")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    if not args.campaign:
        raise HarnessError(
            "--campaign is required",
            details={"flag": "--campaign"},
        )
    campaign_root = _results_root() / args.campaign
    if not campaign_root.is_dir():
        raise HarnessError(
            f"campaign not found: {args.campaign}",
            details={"campaign_id": args.campaign},
        )
    state = get_campaign(campaign_root)
    if args.json:
        print(json.dumps({"ok": True, **state}, indent=2))
    else:
        print(f"Campaign: {state['campaign_id']}")
        print(f"State:    {state['state']}")
        print(f"Runs:     {len(state.get('runs', {}))}")
    return 0


def _cmd_prepare(args: argparse.Namespace) -> int:
    from harness.prepare import prepare_run

    if not args.campaign:
        raise HarnessError(
            "--campaign is required",
            details={"flag": "--campaign"},
        )
    campaign_root = _results_root() / args.campaign
    if not campaign_root.is_dir():
        raise HarnessError(
            f"campaign not found: {args.campaign}",
            details={"campaign_id": args.campaign},
        )

    # Resolve temp root next to results root
    temp_root = _results_root().parent / "temp"
    temp_root.mkdir(parents=True, exist_ok=True)

    result = prepare_run(
        campaign_root=campaign_root,
        fixture_root=_fixture_root(),
        case_id=args.case,
        variant_name=args.variant,
        temp_root=temp_root,
        linked_run=args.linked_run,
    )
    output = {"ok": True, "case_id": args.case, "variant": args.variant, **result}
    # Convert Path objects to strings for JSON
    for key in ("run_root", "workspace", "aiqt_home", "env_sh", "launch_instructions"):
        output[key] = str(output[key])
    if args.json:
        print(json.dumps(output, indent=2))
    else:
        print(f"Prepared run: {result['run_id']}")
        print(f"  Run root:    {result['run_root']}")
        print(f"  Workspace:   {result['workspace']}")
    return 0


def _cmd_clean(args: argparse.Namespace) -> int:
    from harness.prepare import clean_orphan, discard_prepared_run

    if not args.campaign:
        raise HarnessError(
            "--campaign is required",
            details={"flag": "--campaign"},
        )
    campaign_root = _results_root() / args.campaign
    if not campaign_root.is_dir():
        raise HarnessError(
            f"campaign not found: {args.campaign}",
            details={"campaign_id": args.campaign},
        )

    if args.orphan:
        result = clean_orphan(campaign_root, Path(args.orphan))
    else:
        if not args.run_id:
            raise HarnessError(
                "RUN argument or --orphan PATH is required",
                details={"command": "clean"},
            )
        if not args.skip_archive:
            raise HarnessError(
                "clean currently only supports --skip-archive mode",
                details={"command": "clean"},
            )
        if not args.reason:
            raise HarnessError(
                "--reason is required for --skip-archive",
                details={"command": "clean"},
            )
        result = discard_prepared_run(campaign_root, args.run_id, reason=args.reason)

    output = {"ok": True, **result}
    if args.json:
        print(json.dumps(output, indent=2))
    else:
        for key, val in output.items():
            if key != "ok":
                print(f"  {key}: {val}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="campaign",
        description="AIQT PoL campaign harness",
    )

    sub = parser.add_subparsers(dest="command")

    init_parser = sub.add_parser("init", help="Initialize a new campaign")
    init_parser.add_argument("--python", required=True, help="Python interpreter path")
    init_parser.add_argument("--model", required=True, help="Model identifier")
    init_parser.add_argument("--json", action="store_true", help="JSON output mode")

    check_parser = sub.add_parser("check", help="Check campaign state")
    check_parser.add_argument("--campaign", default="", help="Campaign ID")
    check_parser.add_argument("--json", action="store_true", help="JSON output mode")

    prepare_parser = sub.add_parser("prepare", help="Prepare an isolated case run")
    prepare_parser.add_argument("--campaign", required=True, help="Campaign ID")
    prepare_parser.add_argument("case", help="Case ID (e.g. case-02)")
    prepare_parser.add_argument("--variant", required=True, help="Variant name")
    prepare_parser.add_argument("--linked-run", default=None, help="Linked run ID for reruns")
    prepare_parser.add_argument("--json", action="store_true", help="JSON output mode")

    clean_parser = sub.add_parser("clean", help="Clean prepared runs or orphans")
    clean_parser.add_argument("--campaign", required=True, help="Campaign ID")
    clean_parser.add_argument("run_id", nargs="?", default=None, help="Run ID to clean")
    clean_parser.add_argument("--skip-archive", action="store_true", help="Skip archive step")
    clean_parser.add_argument("--reason", default=None, help="Reason for skip-archive")
    clean_parser.add_argument("--orphan", default=None, help="Path to orphan directory")
    clean_parser.add_argument("--json", action="store_true", help="JSON output mode")

    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help(sys.stderr)
        return 1

    use_json = getattr(args, "json", False)

    try:
        if args.command == "init":
            return _cmd_init(args)
        elif args.command == "check":
            return _cmd_check(args)
        elif args.command == "prepare":
            return _cmd_prepare(args)
        elif args.command == "clean":
            return _cmd_clean(args)
        else:
            parser.print_help(sys.stderr)
            return 1
    except HarnessError as exc:
        if use_json:
            print(json.dumps(exc.to_dict(), indent=2))
        else:
            print(f"Error: {exc}", file=sys.stderr)
            if exc.details:
                print(f"Details: {exc.details}", file=sys.stderr)
        return 1
