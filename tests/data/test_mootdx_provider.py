from __future__ import annotations

import pandas as pd

from ai_quant_toolkit.data.providers.mootdx import MootdxProvider


class FakeQuotes:
    def get_k_data(self, code, start_date, end_date):
        return pd.DataFrame(
            {
                "date": ["2024-01-02"],
                "open": [10.0],
                "high": [10.5],
                "low": [9.9],
                "close": [10.2],
                "vol": [100.0],
            }
        )


def test_mootdx_fetch_ohlcv_normalizes_daily_data() -> None:
    result = MootdxProvider(client=FakeQuotes()).fetch_ohlcv(
        symbol="000001.SZ",
        start_date="2024-01-01",
        end_date="2024-01-31",
    )

    assert result.data.loc[0, "symbol"] == "000001.SZ"
    assert result.data.loc[0, "volume"] == 100.0
    assert result.metadata["source"] == "mootdx"
