"""CLI dispatcher for campaign harness."""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

from harness.errors import HarnessError
from harness.state import get_campaign, init_campaign


def _fixture_root() -> Path:
    """Canonical fixture root directory."""
    return Path(__file__).resolve().parent.parent


def _resolve_runtime_root(env_name: str, default: Path) -> Path:
    raw_value = os.environ.get(env_name, "").strip()
    root = Path(raw_value).expanduser() if raw_value else default
    if not root.is_absolute():
        root = Path.cwd() / root
    root = root.resolve()
    if root.exists() and not root.is_dir():
        raise HarnessError(
            f"configured runtime root is not a directory: {root}",
            details={"environment_variable": env_name, "path": str(root)},
        )
    return root


def _results_root() -> Path:
    """Campaign evidence root."""
    default = _fixture_root().parent.parent / "results"
    return _resolve_runtime_root("AIQT_POL_RESULTS_ROOT", default)


def _temp_root() -> Path:
    """Prepared-run staging root."""
    default = Path(tempfile.gettempdir()) / "aiqt-pol"
    return _resolve_runtime_root("AIQT_POL_TEMP_ROOT", default)


def _require_campaign(args: argparse.Namespace) -> Path:
    """Validate --campaign flag and return campaign root."""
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
    return campaign_root


def _cmd_init(args: argparse.Namespace) -> int:
    baseline = {
        "python_path": args.python,
        "model": args.model,
    }
    if args.plugin_list_file:
        baseline["plugin_list_file"] = args.plugin_list_file
    results = _results_root()
    info = init_campaign(results, baseline)
    if args.json:
        print(json.dumps({"ok": True, **info}, indent=2))
    else:
        print(f"Campaign created: {info['campaign_id']}")
        print(f"State: {info['state']}")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    campaign_root = _require_campaign(args)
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

    campaign_root = _require_campaign(args)

    temp_root = _temp_root()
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
    for key in ("run_root", "workspace", "aiqt_home", "env_sh", "launch_instructions"):
        output[key] = str(output[key])
    if args.json:
        print(json.dumps(output, indent=2))
    else:
        print(f"Prepared run: {result['run_id']}")
        print(f"  Run root:    {result['run_root']}")
        print(f"  Workspace:   {result['workspace']}")
    return 0


def _cmd_finish(args: argparse.Namespace) -> int:
    from harness.archive import finish_run

    campaign_root = _require_campaign(args)
    if not args.run_id:
        raise HarnessError(
            "RUN argument is required",
            details={"command": "finish"},
        )

    from harness.state import get_run
    run_entry = get_run(campaign_root, args.run_id)
    run_root = Path(run_entry.get("run_root", ""))

    result = finish_run(
        campaign_root=campaign_root,
        run_id=args.run_id,
        transcript=Path(args.transcript) if args.transcript else None,
        transcript_format=args.transcript_format,
        home=run_root / "aiqt-home",
        fixture_root=_fixture_root(),
    )
    output = {"ok": True, **result}
    if args.json:
        print(json.dumps(output, indent=2))
    else:
        print(f"Finished run: {args.run_id}")
        print(f"  Archive root:       {result.get('archive_root')}")
        print(f"  Transcript status:  {result.get('transcript_status')}")
        print(f"  Baseline drift:     {result.get('baseline_drift')}")
    return 0


def _cmd_finalize(args: argparse.Namespace) -> int:
    from harness.review import finalize_run

    campaign_root = _require_campaign(args)
    if not args.run_id:
        raise HarnessError(
            "RUN argument is required",
            details={"command": "finalize"},
        )

    result = finalize_run(campaign_root, args.run_id)
    output = {"ok": True, **result}
    if args.json:
        print(json.dumps(output, indent=2))
    else:
        print(f"Finalized run: {args.run_id}")
        print(f"  Review state:  {result.get('review_state')}")
        print(f"  Finalized at:  {result.get('finalized_at')}")
    return 0


def _cmd_reopen(args: argparse.Namespace) -> int:
    from harness.review import reopen_run

    campaign_root = _require_campaign(args)
    if not args.run_id:
        raise HarnessError(
            "RUN argument is required",
            details={"command": "reopen"},
        )
    if not args.reason:
        raise HarnessError(
            "--reason is required for reopen",
            details={"command": "reopen"},
        )

    result = reopen_run(campaign_root, args.run_id, args.reason)
    output = {"ok": True, **result}
    if args.json:
        print(json.dumps(output, indent=2))
    else:
        print(f"Reopened run: {args.run_id}")
        print(f"  Review state:  {result.get('review_state')}")
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    from harness.archive import verify_archive

    campaign_root = _require_campaign(args)
    if not args.run_id:
        raise HarnessError(
            "RUN argument is required",
            details={"command": "verify"},
        )

    from harness.state import get_run
    run_entry = get_run(campaign_root, args.run_id)
    run_result_root = campaign_root / "cases" / run_entry["case_id"] / args.run_id

    result = verify_archive(run_result_root)
    output = {"ok": True, **result}
    if args.json:
        print(json.dumps(output, indent=2))
    else:
        valid = result.get("valid")
        print(f"Verify run: {args.run_id}")
        print(f"  Valid:  {valid}")
        if result.get("errors"):
            for err in result["errors"]:
                print(f"  Error:  {err}")
    return 0


def _cmd_clean(args: argparse.Namespace) -> int:
    from harness.prepare import clean_orphan, discard_prepared_run

    campaign_root = _require_campaign(args)

    if args.orphan:
        result = clean_orphan(campaign_root, Path(args.orphan))
    else:
        if not args.run_id:
            raise HarnessError(
                "RUN argument or --orphan PATH is required",
                details={"command": "clean"},
            )
        if args.skip_archive:
            if not args.reason:
                raise HarnessError(
                    "--reason is required for --skip-archive",
                    details={"command": "clean"},
                )
            result = discard_prepared_run(campaign_root, args.run_id, reason=args.reason)
        else:
            from harness.review import clean_run
            result = clean_run(
                campaign_root, args.run_id,
                skip_archive=False, reason=args.reason,
            )

    output = {"ok": True, **result}
    if args.json:
        print(json.dumps(output, indent=2))
    else:
        for key, val in output.items():
            if key != "ok":
                print(f"  {key}: {val}")
    return 0


def _cmd_close(args: argparse.Namespace) -> int:
    from harness.review import close_campaign

    campaign_root = _require_campaign(args)
    result = close_campaign(campaign_root)
    output = {"ok": True, **result}
    if args.json:
        print(json.dumps(output, indent=2))
    else:
        print(f"Closed campaign: {result.get('campaign_id')}")
        summary = result.get("summary", {})
        counts = summary.get("run_counts", {})
        print(f"  Total:      {counts.get('total', 0)}")
        print(f"  Cleaned:    {counts.get('cleaned', 0)}")
        print(f"  Finalized:  {counts.get('finalized', 0)}")
    return 0


def _cmd_render_case_pack(args: argparse.Namespace) -> int:
    from harness.spec import load_case_document, render_case_pack

    fixture_root = _fixture_root()
    document = load_case_document(fixture_root)

    # Find case-pack markdown file
    case_pack = fixture_root.parent.parent / "aiqt-pol-case-pack-v0.1.md"
    if not case_pack.is_file():
        raise HarnessError(
            "case-pack.md not found in fixture root",
            details={"path": str(case_pack)},
        )

    changed = render_case_pack(document, case_pack, check=args.check)
    output = {"ok": True, "changed": changed, "path": str(case_pack)}
    if args.json:
        print(json.dumps(output, indent=2))
    else:
        if args.check:
            if changed:
                print("case-pack.md is out of date (would be changed)")
                return 1
            else:
                print("case-pack.md is up to date")
        else:
            print(f"Rendered case-pack.md (changed={changed})")
    return 0


def _cmd_fixtures_verify(args: argparse.Namespace) -> int:
    from harness.spec import load_case_document
    from harness.fixtures import verify_fixtures

    fixture_root = _fixture_root()
    document = load_case_document(fixture_root)
    result = verify_fixtures(fixture_root, document)
    output = {"ok": True, **result}
    if args.json:
        print(json.dumps(output, indent=2))
    else:
        valid = result.get("valid")
        print(f"Fixture verification: {'PASS' if valid else 'FAIL'}")
        for err in result.get("errors", []):
            print(f"  Error: {err}")
    return 0 if result.get("valid") else 1


def _cmd_fixtures_regenerate(args: argparse.Namespace) -> int:
    if not args.accept_changes:
        raise HarnessError(
            "fixtures regenerate requires --accept-changes to overwrite canonical fixtures",
            details={"command": "fixtures regenerate"},
        )
    import subprocess
    gen_script = _fixture_root() / "generate_fixtures.py"
    cmd = [sys.executable, str(gen_script), "--accept-changes"]
    if args.allow_generator_version_change:
        cmd.append("--allow-generator-version-change")
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise HarnessError(
            f"fixture regeneration failed: {proc.stderr.strip()}",
            details={"returncode": proc.returncode},
        )
    output = {"ok": True, "output": proc.stdout.strip()}
    if args.json:
        print(json.dumps(output, indent=2))
    else:
        print(proc.stdout.strip())
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="campaign",
        description="AIQT PoL campaign harness",
    )

    sub = parser.add_subparsers(dest="command")

    # init
    init_parser = sub.add_parser("init", help="Initialize a new campaign")
    init_parser.add_argument("--python", required=True, help="Python interpreter path")
    init_parser.add_argument("--model", required=True, help="Model identifier")
    init_parser.add_argument("--plugin-list-file", default=None, help="Plugin list file path")
    init_parser.add_argument("--json", action="store_true", help="JSON output mode")

    # check
    check_parser = sub.add_parser("check", help="Check campaign state")
    check_parser.add_argument("--campaign", required=True, help="Campaign ID")
    check_parser.add_argument("--json", action="store_true", help="JSON output mode")

    # prepare
    prepare_parser = sub.add_parser("prepare", help="Prepare an isolated case run")
    prepare_parser.add_argument("--campaign", required=True, help="Campaign ID")
    prepare_parser.add_argument("case", help="Case ID (e.g. case-02)")
    prepare_parser.add_argument("--variant", required=True, help="Variant name")
    prepare_parser.add_argument("--linked-run", default=None, help="Linked run ID for reruns")
    prepare_parser.add_argument("--json", action="store_true", help="JSON output mode")

    # finish
    finish_parser = sub.add_parser("finish", help="Finish a run: stage evidence, build archive")
    finish_parser.add_argument("--campaign", required=True, help="Campaign ID")
    finish_parser.add_argument("run_id", nargs="?", default=None, help="Run ID")
    finish_parser.add_argument("--transcript", default=None, help="Path to transcript file")
    finish_parser.add_argument("--transcript-format", choices=["markdown", "text", "json"], default=None, help="Transcript format")
    finish_parser.add_argument("--json", action="store_true", help="JSON output mode")

    # finalize
    finalize_parser = sub.add_parser("finalize", help="Finalize a run log")
    finalize_parser.add_argument("--campaign", required=True, help="Campaign ID")
    finalize_parser.add_argument("run_id", nargs="?", default=None, help="Run ID")
    finalize_parser.add_argument("--json", action="store_true", help="JSON output mode")

    # reopen
    reopen_parser = sub.add_parser("reopen", help="Reopen a finalized run")
    reopen_parser.add_argument("--campaign", required=True, help="Campaign ID")
    reopen_parser.add_argument("run_id", nargs="?", default=None, help="Run ID")
    reopen_parser.add_argument("--reason", required=True, help="Reason for reopening")
    reopen_parser.add_argument("--json", action="store_true", help="JSON output mode")

    # verify
    verify_parser = sub.add_parser("verify", help="Verify archive integrity")
    verify_parser.add_argument("--campaign", required=True, help="Campaign ID")
    verify_parser.add_argument("run_id", nargs="?", default=None, help="Run ID")
    verify_parser.add_argument("--json", action="store_true", help="JSON output mode")

    # clean
    clean_parser = sub.add_parser("clean", help="Clean prepared runs or orphans")
    clean_parser.add_argument("--campaign", required=True, help="Campaign ID")
    clean_parser.add_argument("run_id", nargs="?", default=None, help="Run ID to clean")
    clean_parser.add_argument("--skip-archive", action="store_true", help="Skip archive step (prepared runs only)")
    clean_parser.add_argument("--reason", default=None, help="Reason for skip-archive or clean")
    clean_parser.add_argument("--orphan", default=None, help="Path to orphan directory")
    clean_parser.add_argument("--json", action="store_true", help="JSON output mode")

    # close
    close_parser = sub.add_parser("close", help="Close a campaign")
    close_parser.add_argument("--campaign", required=True, help="Campaign ID")
    close_parser.add_argument("--json", action="store_true", help="JSON output mode")

    # render-case-pack
    rcp_parser = sub.add_parser("render-case-pack", help="Render generated blocks into case-pack.md")
    rcp_parser.add_argument("--check", action="store_true", help="Check if up-to-date without writing")
    rcp_parser.add_argument("--json", action="store_true", help="JSON output mode")

    # fixtures subcommands
    fixtures_parser = sub.add_parser("fixtures", help="Fixture management commands")
    fixtures_sub = fixtures_parser.add_subparsers(dest="fixtures_command")

    fixtures_verify_parser = fixtures_sub.add_parser("verify", help="Verify fixture integrity")
    fixtures_verify_parser.add_argument("--json", action="store_true", help="JSON output mode")

    fixtures_regen_parser = fixtures_sub.add_parser("regenerate", help="Regenerate fixtures")
    fixtures_regen_parser.add_argument("--accept-changes", action="store_true", help="Overwrite canonical fixtures")
    fixtures_regen_parser.add_argument("--allow-generator-version-change", action="store_true", help="Allow version changes")
    fixtures_regen_parser.add_argument("--json", action="store_true", help="JSON output mode")

    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help(sys.stderr)
        return 1

    # Handle "fixtures" as a compound command
    if args.command == "fixtures":
        if not getattr(args, "fixtures_command", None):
            fixtures_parser.print_help(sys.stderr)
            return 1
        args.command = f"fixtures {args.fixtures_command}"
        # Propagate --json from fixtures sub-parser
        args.json = getattr(args, "json", False)

    use_json = getattr(args, "json", False)

    try:
        if args.command == "init":
            return _cmd_init(args)
        elif args.command == "check":
            return _cmd_check(args)
        elif args.command == "prepare":
            return _cmd_prepare(args)
        elif args.command == "finish":
            return _cmd_finish(args)
        elif args.command == "finalize":
            return _cmd_finalize(args)
        elif args.command == "reopen":
            return _cmd_reopen(args)
        elif args.command == "verify":
            return _cmd_verify(args)
        elif args.command == "clean":
            return _cmd_clean(args)
        elif args.command == "close":
            return _cmd_close(args)
        elif args.command == "render-case-pack":
            return _cmd_render_case_pack(args)
        elif args.command == "fixtures verify":
            return _cmd_fixtures_verify(args)
        elif args.command == "fixtures regenerate":
            return _cmd_fixtures_regenerate(args)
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
