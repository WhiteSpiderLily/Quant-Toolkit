from __future__ import annotations

import pandas as pd
import pytest

from ai_quant_toolkit.data.providers.local_file import LocalFileProvider


def test_local_file_fetch_csv_filters_symbols_and_dates(tmp_path) -> None:
    source = tmp_path / "prices.csv"
    pd.DataFrame(
        {
            "trade_date": ["2024-01-02", "2024-01-03", "2024-01-03"],
            "ts_code": ["000001.SZ", "000001.SZ", "600000.SH"],
            "open": [10.0, 10.1, 9.0],
            "high": [10.5, 10.6, 9.5],
            "low": [9.9, 10.0, 8.9],
            "close": [10.2, 10.4, 9.2],
            "vol": [100, 110, 200],
            "amount": [1000, 1100, 1800],
        }
    ).to_csv(source, index=False)

    result = LocalFileProvider().fetch_ohlcv(
        input_path=source,
        symbols=["000001.SZ"],
        start_date="2024-01-03",
        end_date="2024-01-03",
    )

    assert len(result.data) == 1
    assert list(result.data["symbol"].unique()) == ["000001.SZ"]
    assert result.data["date"].dt.strftime("%Y-%m-%d").tolist() == ["2024-01-03"]
    assert result.data["close"].tolist() == [10.4]
    assert result.metadata["source"] == "local-file"
    assert result.metadata["symbols"] == ["000001.SZ"]


def test_local_file_fetch_uses_explicit_column_overrides(tmp_path) -> None:
    source = tmp_path / "custom.csv"
    pd.DataFrame(
        {
            "交易日期": ["2024-01-02"],
            "证券代码": ["510300.SH"],
            "开": [4.1],
            "高": [4.2],
            "低": [4.0],
            "收": [4.15],
        }
    ).to_csv(source, index=False)

    result = LocalFileProvider().fetch_ohlcv(
        input_path=source,
        symbols=["510300.SH"],
        start_date="2024-01-01",
        end_date="2024-01-31",
        col_overrides={
            "date": "交易日期",
            "symbol": "证券代码",
            "open": "开",
            "high": "高",
            "low": "低",
            "close": "收",
        },
    )

    assert result.data.loc[0, "symbol"] == "510300.SH"
    assert result.data.loc[0, "close"] == 4.15


def test_local_file_fetch_parquet(tmp_path) -> None:
    source = tmp_path / "prices.parquet"
    pd.DataFrame(
        {
            "date": ["2024-01-02"],
            "symbol": ["510300.SH"],
            "open": [4.1],
            "high": [4.2],
            "low": [4.0],
            "close": [4.15],
        }
    ).to_parquet(source)

    result = LocalFileProvider().fetch_ohlcv(
        input_path=source,
        symbols=["510300.SH"],
        start_date="2024-01-01",
        end_date="2024-01-31",
    )

    assert result.data.loc[0, "close"] == 4.15
    assert "missing optional column: volume" in result.metadata["warnings"]
    assert "missing optional column: amount" in result.metadata["warnings"]


def test_local_file_requires_supported_extension(tmp_path) -> None:
    source = tmp_path / "prices.xlsx"
    source.write_text("not supported", encoding="utf-8")

    with pytest.raises(ValueError, match="unsupported local-file input"):
        LocalFileProvider().fetch_ohlcv(
            input_path=source,
            symbols=["510300.SH"],
            start_date="2024-01-01",
            end_date="2024-01-31",
        )
