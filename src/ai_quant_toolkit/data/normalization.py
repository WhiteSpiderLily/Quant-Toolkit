from __future__ import annotations

import pandas as pd


STANDARD_COLUMNS = ["date", "symbol", "open", "high", "low", "close", "volume", "amount"]

_COLUMN_MAP = {
    "日期": "date",
    "date": "date",
    "trade_date": "date",
    "datetime": "date",
    "交易日期": "date",
    "symbol": "symbol",
    "ts_code": "symbol",
    "code": "symbol",
    "代码": "symbol",
    "开盘": "open",
    "open": "open",
    "最高": "high",
    "high": "high",
    "最低": "low",
    "low": "low",
    "收盘": "close",
    "close": "close",
    "成交量": "volume",
    "volume": "volume",
    "vol": "volume",
    "成交额": "amount",
    "amount": "amount",
}


def normalize_ohlcv(
    df: pd.DataFrame,
    *,
    symbol: str,
    date_col: str | None = None,
    preserve_symbol: bool = False,
) -> tuple[pd.DataFrame, list[str]]:
    warnings: list[str] = []
    normalized = df.copy()
    if date_col and date_col in normalized.columns:
        normalized = normalized.rename(columns={date_col: "date"})
    normalized = normalized.rename(columns={col: _COLUMN_MAP.get(col, col) for col in normalized.columns})
    if "date" not in normalized.columns:
        raise ValueError("OHLCV data missing required date column")
    for col in ["open", "high", "low", "close"]:
        if col not in normalized.columns:
            raise ValueError(f"OHLCV data missing required column: {col}")
    normalized["date"] = pd.to_datetime(normalized["date"])
    if "symbol" not in normalized.columns or not preserve_symbol:
        normalized["symbol"] = symbol
    for col in ["open", "high", "low", "close"]:
        normalized[col] = pd.to_numeric(normalized[col], errors="coerce")
    for col in ["volume", "amount"]:
        if col not in normalized.columns:
            normalized[col] = pd.NA
            warnings.append(f"missing optional column: {col}")
        normalized[col] = pd.to_numeric(normalized[col], errors="coerce")
    normalized = normalized[STANDARD_COLUMNS].sort_values("date").reset_index(drop=True)
    normalized = normalized.dropna(subset=["open", "high", "low", "close"])
    return normalized, warnings
