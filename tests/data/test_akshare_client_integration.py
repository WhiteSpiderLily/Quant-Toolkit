from __future__ import annotations

import pytest

from ai_quant_toolkit.data.akshare_client import AkshareClient


@pytest.mark.integration
def test_fetch_live_etf_ohlcv() -> None:
    client = AkshareClient()
    result = client.fetch_ohlcv("510300.SH", "2024-01-01", "2024-01-31")
    assert not result.data.empty
    assert result.metadata["source"] == "akshare"
