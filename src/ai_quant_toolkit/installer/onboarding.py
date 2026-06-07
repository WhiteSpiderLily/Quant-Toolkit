from __future__ import annotations

import getpass
import sys

from ai_quant_toolkit.data._credentials import clear_tushare_token, read_tushare_token, write_tushare_token


def maybe_onboard_tushare(*, no_input: bool, token_arg: str | None) -> None:
    if token_arg:
        write_tushare_token(token_arg)
        return
    existing = read_tushare_token()
    if no_input or not sys.stdin.isatty():
        return
    if existing:
        print("Tushare token already configured.")
        print("Press Enter to keep existing token, type replace, clear, or skip.")
        decision = input("> ").strip().lower()
        if decision in {"", "keep", "skip"}:
            return
        if decision == "clear":
            clear_tushare_token()
            return
        if decision != "replace":
            return
    else:
        print("Enable Tushare for China A-share data? (optional)")
        print("Press Enter to skip, or type yes to paste a token.")
        decision = input("> ").strip().lower()
        if decision not in {"yes", "y"}:
            return
    token = getpass.getpass("Tushare token: ").strip()
    if token:
        write_tushare_token(token)
