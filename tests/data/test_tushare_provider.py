from __future__ import annotations

import pandas as pd
import pytest

from ai_quant_toolkit.data.providers.tushare import TushareProvider
from ai_quant_toolkit.data.types import DataProviderError


class FakeTushareApi:
    def daily(self, ts_code, start_date, end_date):
        return pd.DataFrame(
            {
                "ts_code": [ts_code],
                "trade_date": ["20240102"],
                "open": [10.0],
                "high": [10.5],
                "low": [9.9],
                "close": [10.2],
                "vol": [100.0],
                "amount": [1000.0],
            }
        )


def test_tushare_fetch_ohlcv_normalizes_daily_data() -> None:
    result = TushareProvider(api=FakeTushareApi(), token="fixture-token").fetch_ohlcv(
        symbol="000001.SZ",
        start_date="2024-01-01",
        end_date="2024-01-31",
    )

    assert result.data.loc[0, "symbol"] == "000001.SZ"
    assert result.data.loc[0, "close"] == 10.2
    assert result.metadata["source"] == "tushare"
    assert result.metadata["credential_used"] is True


def test_tushare_requires_token(monkeypatch) -> None:
    monkeypatch.setattr(
        "ai_quant_toolkit.data.providers.tushare.read_tushare_token",
        lambda token=None: None,
    )
    with pytest.raises(DataProviderError) as exc:
        TushareProvider(api=FakeTushareApi(), token=None).fetch_ohlcv(
            symbol="000001.SZ",
            start_date="2024-01-01",
            end_date="2024-01-31",
        )

    assert exc.value.error_type == "MissingCredential"
    assert "local-file" in exc.value.fallback_options
