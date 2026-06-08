from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from ai_quant_toolkit.data._credentials import clear_tushare_token, credential_status, write_tushare_token
from ai_quant_toolkit.data._probe import data_doctor_status
from ai_quant_toolkit.data.providers.local_file import LocalFileProvider
from ai_quant_toolkit.data.types import DataProviderError, DataResult


def column_overrides(args: argparse.Namespace) -> dict[str, str] | None:
    overrides: dict[str, str] = {}
    mapping = {
        "date_col": "date",
        "symbol_col": "symbol",
        "open_col": "open",
        "high_col": "high",
        "low_col": "low",
        "close_col": "close",
        "volume_col": "volume",
        "amount_col": "amount",
    }
    for attr, target in mapping.items():
        val = getattr(args, attr, None)
        if val:
            overrides[target] = val
    return overrides if overrides else None


def add_data_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    data = subparsers.add_parser("data")
    data_sub = data.add_subparsers(dest="data_command", required=True)

    sources = data_sub.add_parser("sources")
    sources.set_defaults(func=cmd_sources)

    doctor = data_sub.add_parser("doctor")
    doctor.add_argument("--json", action="store_true")
    doctor.add_argument("--probe", action="store_true")
    doctor.set_defaults(func=cmd_data_doctor)

    credentials = data_sub.add_parser("credentials")
    credentials_sub = credentials.add_subparsers(dest="credentials_command", required=True)
    credentials_set = credentials_sub.add_parser("set")
    credentials_set.add_argument("provider", choices=("tushare",))
    credentials_set.add_argument("--token")
    credentials_set.set_defaults(func=cmd_credentials_set)
    credentials_clear = credentials_sub.add_parser("clear")
    credentials_clear.add_argument("provider", choices=("tushare",))
    credentials_clear.set_defaults(func=cmd_credentials_clear)
    credentials_status = credentials_sub.add_parser("status")
    credentials_status.set_defaults(func=cmd_credentials_status)

    fetch = data_sub.add_parser("fetch")
    fetch_sub = fetch.add_subparsers(dest="fetch_command", required=True)
    ohlcv = fetch_sub.add_parser("ohlcv")
    ohlcv.add_argument("--provider", required=True, choices=("local-file", "akshare", "tushare", "mootdx"))
    ohlcv.add_argument("--symbol", action="append", default=[])
    ohlcv.add_argument("--symbols-file")
    ohlcv.add_argument("--start", required=True)
    ohlcv.add_argument("--end", required=True)
    ohlcv.add_argument("--interval", default="1d")
    ohlcv.add_argument("--adjust", default="qfq", choices=("qfq", "hfq", "none"))
    ohlcv.add_argument("--input")
    ohlcv.add_argument("--output")
    ohlcv.add_argument("--overwrite", action="store_true")
    ohlcv.add_argument("--tushare-token")
    ohlcv.add_argument("--date-col")
    ohlcv.add_argument("--symbol-col")
    ohlcv.add_argument("--open-col")
    ohlcv.add_argument("--high-col")
    ohlcv.add_argument("--low-col")
    ohlcv.add_argument("--close-col")
    ohlcv.add_argument("--volume-col")
    ohlcv.add_argument("--amount-col")
    ohlcv.set_defaults(func=cmd_fetch_ohlcv)


def print_json(data: object) -> None:
    print(json.dumps(data, ensure_ascii=False, sort_keys=True))


def cmd_sources(args: argparse.Namespace) -> int:
    print_json({"providers": ["local-file", "akshare", "tushare", "mootdx"]})
    return 0


def cmd_data_doctor(args: argparse.Namespace) -> int:
    status = data_doctor_status(probe=args.probe)
    if args.json:
        print_json(status)
    else:
        for name, row in status["data_providers"].items():
            print(f"{name}: installed={row['installed']} configured={row['configured']} working={row['working']}")
    return 0


def cmd_credentials_set(args: argparse.Namespace) -> int:
    token = args.token or input("Tushare token: ").strip()
    write_tushare_token(token)
    print_json({"ok": True, "provider": args.provider, "configured": True})
    return 0


def cmd_credentials_clear(args: argparse.Namespace) -> int:
    clear_tushare_token()
    print_json({"ok": True, "provider": args.provider, "configured": False})
    return 0


def cmd_credentials_status(args: argparse.Namespace) -> int:
    print_json(credential_status())
    return 0


def read_symbols(args: argparse.Namespace) -> list[str]:
    symbols = list(args.symbol or [])
    if args.symbols_file:
        for line in Path(args.symbols_file).read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                symbols.append(stripped)
    return symbols


def fetch_one_provider(args: argparse.Namespace, symbol: str) -> DataResult:
    if args.provider == "local-file":
        if not args.input:
            raise DataProviderError("local-file", "fetch_ohlcv", "MissingInput", "--input is required", [])
        return LocalFileProvider().fetch_ohlcv(
            input_path=args.input,
            symbols=[symbol],
            start_date=args.start,
            end_date=args.end,
            col_overrides=column_overrides(args),
        )
    if args.provider == "akshare":
        from ai_quant_toolkit.data.providers.akshare import AkshareClient

        return AkshareClient().fetch_ohlcv(symbol, args.start, args.end, args.adjust)
    if args.provider == "tushare":
        from ai_quant_toolkit.data.providers.tushare import TushareProvider

        return TushareProvider(token=args.tushare_token).fetch_ohlcv(
            symbol=symbol,
            start_date=args.start,
            end_date=args.end,
            adjust=args.adjust,
        )
    if args.provider == "mootdx":
        from ai_quant_toolkit.data.providers.mootdx import MootdxProvider

        return MootdxProvider().fetch_ohlcv(
            symbol=symbol,
            start_date=args.start,
            end_date=args.end,
            adjust=args.adjust,
        )
    raise DataProviderError(args.provider, "fetch_ohlcv", "UnknownProvider", args.provider, ["local-file"])


def cmd_fetch_ohlcv(args: argparse.Namespace) -> int:
    if args.interval != "1d":
        print_json({"ok": False, "error": {"error_type": "UnsupportedInterval", "message": args.interval}})
        return 1
    output = Path(args.output) if args.output else None
    if output and output.exists() and not args.overwrite:
        print_json({"ok": False, "error": {"error_type": "OutputExists", "message": str(output)}})
        return 1

    symbols = read_symbols(args)
    if not symbols:
        print_json({"ok": False, "error": {"error_type": "MissingSymbol", "message": "no symbols provided (use --symbol or --symbols-file)"}})
        return 1

    successes: list[tuple[str, DataResult]] = []
    errors: list[tuple[str, DataProviderError]] = []

    for symbol in symbols:
        try:
            result = fetch_one_provider(args, symbol)
            successes.append((symbol, result))
        except DataProviderError as exc:
            errors.append((symbol, exc))

    symbols_ok = [s for s, _ in successes]
    symbols_failed = [s for s, _ in errors]

    if not successes and errors:
        print_json({"ok": False, "error": errors[0][1].to_dict()})
        return 1

    all_data = pd.concat([r.data for _, r in successes], ignore_index=True)

    base_metadata = successes[0][1].metadata

    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        data = all_data.copy()
        data["date"] = data["date"].dt.strftime("%Y-%m-%d")
        data.to_csv(output, index=False)
        metadata_path = output.with_suffix(output.suffix + ".metadata.json")
        metadata = dict(base_metadata)
        if errors:
            metadata["partial"] = True
            metadata["symbols_ok"] = symbols_ok
            metadata["symbols_failed"] = symbols_failed
        metadata_path.write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    if errors and successes:
        print_json(
            {
                "ok": False,
                "partial": True,
                "rows": int(len(all_data)),
                "symbols_ok": symbols_ok,
                "symbols_failed": symbols_failed,
                "errors": [e.to_dict() for _, e in errors],
            }
        )
        return 2

    print_json(
        {
            "ok": True,
            "rows": int(len(all_data)),
            "provider": base_metadata["source"],
            "source": base_metadata["api_name"],
            "output": str(output) if output else None,
            "warnings": base_metadata.get("warnings", []),
            "metadata": base_metadata,
        }
    )
    return 0
