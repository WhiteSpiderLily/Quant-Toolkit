from __future__ import annotations


_ETF_PREFIXES = ("15", "16", "50", "51", "52", "56", "58")


def normalize_symbol(symbol: str) -> str:
    return symbol.strip().upper()


def is_a_share(symbol: str) -> bool:
    normalized = normalize_symbol(symbol)
    return normalized.endswith((".SH", ".SZ", ".BJ"))


def is_etf_like(symbol: str) -> bool:
    normalized = normalize_symbol(symbol)
    if not normalized.endswith((".SH", ".SZ")):
        return False
    code = normalized.split(".")[0]
    return len(code) == 6 and code.isdigit() and code.startswith(_ETF_PREFIXES)
