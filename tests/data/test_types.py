from __future__ import annotations

import pandas as pd

from ai_quant_toolkit.data.types import DataProviderError, DataResult


def test_data_result_is_success_only() -> None:
    result = DataResult(data=pd.DataFrame({"close": [1.0]}), metadata={"source": "fixture"})

    assert result.data.loc[0, "close"] == 1.0
    assert result.metadata["source"] == "fixture"
    assert not hasattr(result, "error")


def test_data_provider_error_has_machine_readable_payload() -> None:
    error = DataProviderError(
        provider="akshare",
        operation="fetch_ohlcv",
        error_type="ProxyError",
        message="Cannot connect to proxy",
        fallback_options=["mootdx", "tushare", "local-file"],
    )

    assert str(error) == "akshare fetch_ohlcv failed: ProxyError: Cannot connect to proxy"
    assert error.args == ("akshare fetch_ohlcv failed: ProxyError: Cannot connect to proxy",)
    assert error.to_dict() == {
        "provider": "akshare",
        "operation": "fetch_ohlcv",
        "error_type": "ProxyError",
        "message": "Cannot connect to proxy",
        "fallback_options": ["mootdx", "tushare", "local-file"],
    }
