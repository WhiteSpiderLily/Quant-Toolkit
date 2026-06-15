from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from ai_quant_toolkit._registry import primitives_as_dicts
from ai_quant_toolkit.artifacts._cli import add_artifact_parser
from ai_quant_toolkit.data._cli import add_data_parser


PLATFORMS = ("claude-code", "codex")
BUNDLES = (
    "signal-researcher",
    "strategy-builder",
    "portfolio-manager",
    "signal-research",
    "strategy-research",
    "portfolio-management",
    "data-source",
)
SCOPES = ("user", "project")


def aiqt_home() -> Path:
    return Path(os.environ.get("AIQT_HOME", Path.home() / ".aiqt")).expanduser()


def runtime_python() -> str:
    path = aiqt_home() / "python_path"
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    return sys.executable


def require_option(value: str | None, name: str, choices: tuple[str, ...]) -> str:
    if value:
        return value
    print(f"ERROR: --{name} is required.", file=sys.stderr)
    print(f"Available {name}s:", file=sys.stderr)
    for choice in choices:
        print(f"  {choice}", file=sys.stderr)
    raise SystemExit(1)


def add_install_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--platform", choices=PLATFORMS)
    parser.add_argument("--bundle", choices=BUNDLES)
    parser.add_argument("--scope", choices=SCOPES, default="user")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-input", action="store_true")
    parser.add_argument("--tushare-token")


def cmd_env(args: argparse.Namespace) -> int:
    if args.env_command != "python":
        print("ERROR: only 'python' is supported for env", file=sys.stderr)
        return 1
    print(runtime_python())
    return 0


def cmd_primitives(args: argparse.Namespace) -> int:
    if args.primitives_command != "list":
        print("ERROR: only 'list' is supported for primitives", file=sys.stderr)
        return 1
    rows = primitives_as_dicts()
    if args.json:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
    else:
        for row in rows:
            print(f"{row['module']}:{row['name']} - {row['description']}")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    from ai_quant_toolkit._doctor import run
    return run(json_output=args.json)


def verify_importable() -> None:
    import ai_quant_toolkit  # noqa: F401


def write_runtime_registry() -> None:
    home = aiqt_home()
    home.mkdir(parents=True, exist_ok=True)
    (home / "python_path").write_text(sys.executable + "\n", encoding="utf-8")


def cmd_install(args: argparse.Namespace) -> int:
    platform = require_option(args.platform, "platform", PLATFORMS)
    bundle = require_option(args.bundle, "bundle", BUNDLES)
    try:
        verify_importable()
    except (ImportError, ModuleNotFoundError):
        print("ERROR: ai_quant_toolkit is not importable from current Python.", file=sys.stderr)
        print('Fix: python -m pip install "ai-quant-toolkit[data]"', file=sys.stderr)
        print(f"Then re-run: python -m ai_quant_toolkit install --platform {platform} --bundle {bundle}", file=sys.stderr)
        return 1
    from ai_quant_toolkit.installer.onboarding import maybe_onboard_tushare
    maybe_onboard_tushare(no_input=args.no_input or args.dry_run, token_arg=args.tushare_token)
    if platform == "claude-code":
        from ai_quant_toolkit.installer.claude import install
        write_runtime_registry()
        return install(bundle, args.scope, aiqt_home(), dry_run=args.dry_run)
    if platform == "codex":
        from ai_quant_toolkit.installer.codex import install
        write_runtime_registry()
        return install(bundle, args.scope, dry_run=args.dry_run)
    print(f"ERROR: unsupported install platform: {platform}", file=sys.stderr)
    return 2


def cmd_uninstall(args: argparse.Namespace) -> int:
    platform = require_option(args.platform, "platform", PLATFORMS)
    bundle = require_option(args.bundle, "bundle", BUNDLES)
    if platform == "claude-code":
        from ai_quant_toolkit.installer.claude import uninstall
        return uninstall(bundle, args.scope)
    if platform == "codex":
        from ai_quant_toolkit.installer.codex import uninstall
        return uninstall(bundle, args.scope)
    print(f"ERROR: unsupported uninstall platform: {platform}", file=sys.stderr)
    return 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m ai_quant_toolkit")
    subparsers = parser.add_subparsers(dest="command", required=True)

    add_data_parser(subparsers)
    add_artifact_parser(subparsers)

    install = subparsers.add_parser("install")
    add_install_args(install)
    install.set_defaults(func=cmd_install)

    uninstall = subparsers.add_parser("uninstall")
    add_install_args(uninstall)
    uninstall.set_defaults(func=cmd_uninstall)

    doctor = subparsers.add_parser("doctor")
    doctor.add_argument("--json", action="store_true")
    doctor.set_defaults(func=cmd_doctor)

    env = subparsers.add_parser("env")
    env.add_argument("env_command")
    env.set_defaults(func=cmd_env)

    primitives = subparsers.add_parser("primitives")
    primitives_sub = primitives.add_subparsers(dest="primitives_command", required=True)
    primitives_list = primitives_sub.add_parser("list")
    primitives_list.add_argument("--json", action="store_true")
    primitives_list.set_defaults(func=cmd_primitives)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))
