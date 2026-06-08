from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from ai_quant_toolkit.artifacts._paths import resolve_artifact_root
from ai_quant_toolkit.artifacts._store import ArtifactStore


def _store(args: argparse.Namespace, *, for_run_create: bool = False) -> ArtifactStore:
    root = resolve_artifact_root(
        cwd=Path.cwd(),
        explicit_root=getattr(args, "root", None),
        for_run_create=for_run_create,
    )
    return ArtifactStore(root=root)


def _print(payload: dict[str, Any] | list[dict[str, Any]], *, as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(payload)


def _handle_error(exc: Exception) -> int:
    print(f"ERROR: {exc}", file=sys.stderr)
    return 1


def cmd_run_create(args: argparse.Namespace) -> int:
    try:
        result = _store(args, for_run_create=True).create_run(title=args.title)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_run_list(args: argparse.Namespace) -> int:
    try:
        rows = _store(args).list_runs()
        payload = {"runs": rows}
        _print(payload, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_run_show(args: argparse.Namespace) -> int:
    try:
        result = _store(args).show_run(args.run_id)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_run_use(args: argparse.Namespace) -> int:
    try:
        result = _store(args).use_run(args.run_id, client=args.client, session_id=args.session_id)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_run_close(args: argparse.Namespace) -> int:
    try:
        result = _store(args).close_run(args.run_id, status=args.status, reason=args.reason)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_run_reopen(args: argparse.Namespace) -> int:
    try:
        result = _store(args).reopen_run(args.run_id, reason=args.reason)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_run_rename(args: argparse.Namespace) -> int:
    try:
        result = _store(args).rename_run(args.run_id, title=args.title)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_agent_write_summary(args: argparse.Namespace) -> int:
    try:
        store = _store(args)
        run_id = store.resolve_run_id(args.run_id, client=args.client, session_id=args.session_id)
        result = store.write_agent_summary(run_id, agent=args.agent, status=args.status, content=args.content)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_call_create(args: argparse.Namespace) -> int:
    try:
        store = _store(args)
        run_id = store.resolve_run_id(args.run_id, client=args.client, session_id=args.session_id)
        result = store.create_call(run_id, agent=args.agent, skill=args.skill)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_call_write_artifact(args: argparse.Namespace) -> int:
    try:
        store = _store(args)
        run_id = store.resolve_run_id(args.run_id, client=args.client, session_id=args.session_id)
        result = store.write_call_file(
            run_id,
            agent=args.agent,
            skill=args.skill,
            call_id=args.call_id,
            kind="artifacts",
            name=args.name,
            content=args.content,
            overwrite=args.overwrite,
        )
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_call_write_code(args: argparse.Namespace) -> int:
    try:
        store = _store(args)
        run_id = store.resolve_run_id(args.run_id, client=args.client, session_id=args.session_id)
        result = store.write_call_file(
            run_id,
            agent=args.agent,
            skill=args.skill,
            call_id=args.call_id,
            kind="code",
            name=args.name,
            content=args.content,
            overwrite=args.overwrite,
        )
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_call_append_log(args: argparse.Namespace) -> int:
    try:
        store = _store(args)
        run_id = store.resolve_run_id(args.run_id, client=args.client, session_id=args.session_id)
        result = store.append_log(
            run_id,
            agent=args.agent,
            skill=args.skill,
            call_id=args.call_id,
            stream=args.stream,
            content=args.content,
        )
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_call_complete(args: argparse.Namespace) -> int:
    try:
        store = _store(args)
        run_id = store.resolve_run_id(args.run_id, client=args.client, session_id=args.session_id)
        result = store.complete_call(run_id, agent=args.agent, skill=args.skill, call_id=args.call_id)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_call_fail(args: argparse.Namespace) -> int:
    try:
        store = _store(args)
        run_id = store.resolve_run_id(args.run_id, client=args.client, session_id=args.session_id)
        result = store.fail_call(run_id, agent=args.agent, skill=args.skill, call_id=args.call_id)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def cmd_call_show(args: argparse.Namespace) -> int:
    try:
        result = _store(args).show_call(args.run_id, agent=args.agent, skill=args.skill, call_id=args.call_id)
        _print(result, as_json=args.json)
        return 0
    except Exception as exc:
        return _handle_error(exc)


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--json", action="store_true")


def _add_session(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--client")
    parser.add_argument("--session-id")


def _add_optional_run(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--run-id")


def _add_call_identity(parser: argparse.ArgumentParser, *, require_run: bool) -> None:
    if require_run:
        parser.add_argument("--run-id", required=True)
    else:
        parser.add_argument("--run-id")
    parser.add_argument("--agent", required=True)
    parser.add_argument("--skill", required=True)
    parser.add_argument("--call-id", required=True)


def add_artifact_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    artifact = subparsers.add_parser("artifact")
    artifact.add_argument("--root")
    artifact_sub = artifact.add_subparsers(dest="artifact_command", required=True)

    run = artifact_sub.add_parser("run")
    run_sub = run.add_subparsers(dest="run_command", required=True)

    create = run_sub.add_parser("create")
    create.add_argument("--title")
    _add_common(create)
    create.set_defaults(func=cmd_run_create)

    list_cmd = run_sub.add_parser("list")
    _add_common(list_cmd)
    list_cmd.set_defaults(func=cmd_run_list)

    show = run_sub.add_parser("show")
    show.add_argument("--run-id", required=True)
    _add_common(show)
    show.set_defaults(func=cmd_run_show)

    use = run_sub.add_parser("use")
    use.add_argument("--run-id", required=True)
    _add_session(use)
    _add_common(use)
    use.set_defaults(func=cmd_run_use)

    close = run_sub.add_parser("close")
    close.add_argument("--run-id", required=True)
    close.add_argument("--status", choices=("completed", "stopped"), required=True)
    close.add_argument("--reason", required=True)
    _add_common(close)
    close.set_defaults(func=cmd_run_close)

    reopen = run_sub.add_parser("reopen")
    reopen.add_argument("--run-id", required=True)
    reopen.add_argument("--reason", required=True)
    _add_common(reopen)
    reopen.set_defaults(func=cmd_run_reopen)

    rename = run_sub.add_parser("rename")
    rename.add_argument("--run-id", required=True)
    rename.add_argument("--title")
    _add_common(rename)
    rename.set_defaults(func=cmd_run_rename)

    agent = artifact_sub.add_parser("agent")
    agent_sub = agent.add_subparsers(dest="agent_command", required=True)
    summary = agent_sub.add_parser("write-summary")
    _add_optional_run(summary)
    _add_session(summary)
    summary.add_argument("--agent", required=True)
    summary.add_argument("--status", choices=("in_progress", "completed", "stopped"), required=True)
    summary.add_argument("--content", required=True)
    _add_common(summary)
    summary.set_defaults(func=cmd_agent_write_summary)

    call = artifact_sub.add_parser("call")
    call_sub = call.add_subparsers(dest="call_command", required=True)

    call_create = call_sub.add_parser("create")
    _add_optional_run(call_create)
    _add_session(call_create)
    call_create.add_argument("--agent", required=True)
    call_create.add_argument("--skill", required=True)
    _add_common(call_create)
    call_create.set_defaults(func=cmd_call_create)

    write_artifact = call_sub.add_parser("write-artifact")
    _add_call_identity(write_artifact, require_run=False)
    _add_session(write_artifact)
    write_artifact.add_argument("--name", required=True)
    write_artifact.add_argument("--content", required=True)
    write_artifact.add_argument("--overwrite", action="store_true")
    _add_common(write_artifact)
    write_artifact.set_defaults(func=cmd_call_write_artifact)

    write_code = call_sub.add_parser("write-code")
    _add_call_identity(write_code, require_run=False)
    _add_session(write_code)
    write_code.add_argument("--name", required=True)
    write_code.add_argument("--content", required=True)
    write_code.add_argument("--overwrite", action="store_true")
    _add_common(write_code)
    write_code.set_defaults(func=cmd_call_write_code)

    append_log = call_sub.add_parser("append-log")
    _add_call_identity(append_log, require_run=False)
    _add_session(append_log)
    append_log.add_argument("--stream", choices=("stdout", "stderr"), required=True)
    append_log.add_argument("--content", required=True)
    _add_common(append_log)
    append_log.set_defaults(func=cmd_call_append_log)

    complete = call_sub.add_parser("complete")
    _add_call_identity(complete, require_run=False)
    _add_session(complete)
    _add_common(complete)
    complete.set_defaults(func=cmd_call_complete)

    fail = call_sub.add_parser("fail")
    _add_call_identity(fail, require_run=False)
    _add_session(fail)
    _add_common(fail)
    fail.set_defaults(func=cmd_call_fail)

    show = call_sub.add_parser("show")
    _add_call_identity(show, require_run=True)
    _add_common(show)
    show.set_defaults(func=cmd_call_show)
