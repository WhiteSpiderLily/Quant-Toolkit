from __future__ import annotations

import pandas as pd

from ai_quant_toolkit.data.akshare_client import AkshareClient


class FakeAkshare:
    __version__ = "fixture"

    def stock_zh_a_hist(self, **kwargs):
        return pd.DataFrame(
            {
                "日期": ["2024-01-02"],
                "开盘": [4.1],
                "最高": [4.2],
                "最低": [4.0],
                "收盘": [4.15],
                "成交量": [1000],
                "成交额": [4150],
            }
        )

    def fund_etf_hist_sina(self, symbol):
        return pd.DataFrame(
            {
                "date": ["2024-01-02"],
                "open": [4.1],
                "high": [4.2],
                "low": [4.0],
                "close": [4.15],
                "volume": [1000],
            }
        )


def test_fetch_ohlcv_normalizes_and_records_metadata() -> None:
    client = AkshareClient(ak=FakeAkshare())
    result = client.fetch_ohlcv("600000.SH", "2024-01-01", "2024-01-31")
    assert list(result.data.columns) == [
        "date", "symbol", "open", "high", "low", "close", "volume", "amount",
    ]
    assert result.metadata["source"] == "akshare"
    assert result.metadata["api_name"] == "stock_zh_a_hist"
    assert result.metadata["provider_version"] == "fixture"


def test_fetch_ohlcv_strips_suffix_for_api_call() -> None:
    """verify the symbol passed to stock_zh_a_hist is digits-only"""
    received: dict = {}

    class SpyAkshare:
        __version__ = "spy"

        def stock_zh_a_hist(self, **kwargs):
            received.update(kwargs)
            return pd.DataFrame({
                "日期": ["2024-01-02"],
                "开盘": [4.1], "最高": [4.2], "最低": [4.0],
                "收盘": [4.15], "成交量": [1000], "成交额": [4150],
            })

    client = AkshareClient(ak=SpyAkshare())
    client.fetch_ohlcv("600000.SH", "2024-01-01", "2024-01-31")
    assert received["symbol"] == "600000"
    assert received["start_date"] == "20240101"
    assert received["end_date"] == "20240131"


def test_fetch_etf_ohlcv_routes_correctly() -> None:
    """ETF-like symbols should use fund_etf_hist_sina"""
    received: dict = {}

    class SpyAkshare:
        __version__ = "spy"

        def fund_etf_hist_sina(self, **kwargs):
            received.update(kwargs)
            return pd.DataFrame({
                "date": ["2024-01-02"],
                "open": [4.1], "high": [4.2], "low": [4.0],
                "close": [4.15], "volume": [1000],
            })

    client = AkshareClient(ak=SpyAkshare())
    result = client.fetch_ohlcv("510300.SH", "2024-01-01", "2024-01-31")
    assert received["symbol"] == "sh510300"
    assert result.metadata["api_name"] == "fund_etf_hist_sina"
    assert result.data["symbol"].iloc[0] == "510300.SH"


def test_fetch_ohlcv_auto_routes_etf() -> None:
    """fetch_ohlcv should delegate to ETF path for ETF-like symbols"""
    client = AkshareClient(ak=FakeAkshare())
    result = client.fetch_ohlcv("510300.SH", "2024-01-01", "2024-01-31")
    assert result.metadata["api_name"] == "fund_etf_hist_sina"


from ai_quant_toolkit.data.types import DataProviderError


class FailingAkshare:
    __version__ = "fixture"

    def stock_zh_a_hist(self, **kwargs):
        raise RuntimeError("proxy blocked")


def test_fetch_ohlcv_wraps_provider_failure_with_fallback_options() -> None:
    client = AkshareClient(FailingAkshare())

    try:
        client.fetch_ohlcv("600000.SH", "2024-01-01", "2024-01-31")
    except DataProviderError as exc:
        assert exc.provider == "akshare"
        assert exc.operation == "fetch_ohlcv"
        assert exc.error_type == "RuntimeError"
        assert "proxy blocked" in exc.message
        assert exc.fallback_options == ["mootdx", "tushare", "local-file"]
    else:
        raise AssertionError("expected DataProviderError")
