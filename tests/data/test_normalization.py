from __future__ import annotations

import pandas as pd

from ai_quant_toolkit.data.normalization import normalize_ohlcv


def test_normalize_ohlcv_renames_chinese_columns() -> None:
    raw = pd.DataFrame(
        {
            "日期": ["2024-01-02"],
            "开盘": ["4.1"],
            "最高": ["4.2"],
            "最低": ["4.0"],
            "收盘": ["4.15"],
            "成交量": ["1000"],
            "成交额": ["4150"],
        }
    )
    normalized, warnings = normalize_ohlcv(raw, symbol="510300.SH", date_col="日期")
    assert list(normalized.columns) == ["date", "symbol", "open", "high", "low", "close", "volume", "amount"]
    assert normalized.loc[0, "symbol"] == "510300.SH"
    assert normalized.loc[0, "close"] == 4.15
    assert warnings == []


def test_normalize_ohlcv_records_missing_amount_warning() -> None:
    raw = pd.DataFrame(
        {
            "date": ["2024-01-02"],
            "open": [4.1],
            "high": [4.2],
            "low": [4.0],
            "close": [4.15],
            "volume": [1000],
        }
    )
    normalized, warnings = normalize_ohlcv(raw, symbol="510300.SH")
    assert "amount" in normalized.columns
    assert pd.isna(normalized.loc[0, "amount"])
    assert "missing optional column: amount" in warnings


def test_normalize_ohlcv_accepts_common_local_file_columns() -> None:
    raw = pd.DataFrame(
        {
            "trade_date": ["2024-01-02"],
            "ts_code": ["000001.SZ"],
            "open": ["10.1"],
            "high": ["10.5"],
            "low": ["10.0"],
            "close": ["10.3"],
            "vol": ["100"],
            "成交额": ["1030"],
        }
    )

    normalized, warnings = normalize_ohlcv(raw, symbol="000001.SZ")

    assert list(normalized.columns) == ["date", "symbol", "open", "high", "low", "close", "volume", "amount"]
    assert normalized.loc[0, "symbol"] == "000001.SZ"
    assert normalized.loc[0, "volume"] == 100
    assert normalized.loc[0, "amount"] == 1030
    assert warnings == []


def test_normalize_ohlcv_missing_volume_and_amount_are_nan_with_warnings() -> None:
    raw = pd.DataFrame(
        {
            "date": ["2024-01-02"],
            "open": [4.1],
            "high": [4.2],
            "low": [4.0],
            "close": [4.15],
        }
    )

    normalized, warnings = normalize_ohlcv(raw, symbol="510300.SH")

    assert pd.isna(normalized.loc[0, "volume"])
    assert pd.isna(normalized.loc[0, "amount"])
    assert "missing optional column: volume" in warnings
    assert "missing optional column: amount" in warnings


def test_normalize_ohlcv_can_preserve_existing_symbol_column() -> None:
    raw = pd.DataFrame(
        {
            "trade_date": ["2024-01-02", "2024-01-02"],
            "ts_code": ["000001.SZ", "600000.SH"],
            "open": [10.1, 9.1],
            "high": [10.5, 9.5],
            "low": [10.0, 9.0],
            "close": [10.3, 9.3],
        }
    )

    normalized, warnings = normalize_ohlcv(raw, symbol="FALLBACK.SZ", preserve_symbol=True)

    assert normalized["symbol"].tolist() == ["000001.SZ", "600000.SH"]
    assert "missing optional column: volume" in warnings
