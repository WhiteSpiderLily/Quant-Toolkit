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
