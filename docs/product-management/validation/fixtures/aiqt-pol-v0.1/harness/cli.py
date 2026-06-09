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
