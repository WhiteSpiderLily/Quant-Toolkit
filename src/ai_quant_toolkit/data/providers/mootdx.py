from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from ai_quant_toolkit.data.normalization import normalize_ohlcv
from ai_quant_toolkit.data.types import DataProviderError, DataResult


class MootdxProvider:
    name = "mootdx"

    def __init__(self, client: Any | None = None) -> None:
        self._client = client

    def _get_client(self):
        if self._client is None:
            from mootdx.quotes import Quotes

            self._client = Quotes.factory(market="std")
        return self._client

    def fetch_ohlcv(self, *, symbol: str, start_date: str, end_date: str, adjust: str = "qfq") -> DataResult:
        if adjust not in {"qfq", "none"}:
            raise DataProviderError(
                provider=self.name,
                operation="fetch_ohlcv",
                error_type="UnsupportedAdjust",
                message=f"mootdx does not support adjust={adjust}",
                fallback_options=["tushare", "akshare", "local-file"],
            )
        try:
            raw = self._get_client().get_k_data(
                code=symbol.split(".")[0],
                start_date=start_date,
                end_date=end_date,
            )
            data, warnings = normalize_ohlcv(raw, symbol=symbol, date_col="date")
            return DataResult(
                data=data.sort_values(["date", "symbol"]).reset_index(drop=True),
                metadata={
                    "source": self.name,
                    "provider": self.name,
                    "api_name": "get_k_data",
                    "symbols": [symbol],
                    "start_date": start_date,
                    "end_date": end_date,
                    "interval": "1d",
                    "adjust": adjust,
                    "credential_used": False,
                    "warnings": warnings,
                    "fetched_at": datetime.now(timezone.utc).isoformat(),
                },
            )
        except DataProviderError:
            raise
        except Exception as exc:
            raise DataProviderError(
                provider=self.name,
                operation="fetch_ohlcv",
                error_type=type(exc).__name__,
                message=str(exc),
                fallback_options=["tushare", "akshare", "local-file"],
            ) from exc
