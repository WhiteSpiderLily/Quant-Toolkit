from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from ai_quant_toolkit.data._credentials import read_tushare_token
from ai_quant_toolkit.data.normalization import normalize_ohlcv
from ai_quant_toolkit.data.types import DataProviderError, DataResult


class TushareProvider:
    name = "tushare"

    def __init__(self, api: Any | None = None, token: str | None = None) -> None:
        self._token = read_tushare_token(token)
        self._api = api

    def _get_api(self):
        if self._api is None:
            try:
                import tushare as ts
                self._api = ts.pro_api(self._token or "")
            except ImportError as exc:
                raise DataProviderError(
                    provider=self.name,
                    operation="fetch_ohlcv",
                    error_type="ModuleNotFoundError",
                    message=f"tushare package not installed: {exc}",
                    fallback_options=["mootdx", "akshare", "local-file"],
                ) from exc
        return self._api

    def fetch_ohlcv(self, *, symbol: str, start_date: str, end_date: str, adjust: str = "qfq") -> DataResult:
        if not self._token:
            raise DataProviderError(
                provider=self.name,
                operation="fetch_ohlcv",
                error_type="MissingCredential",
                message="Tushare token is not configured",
                fallback_options=["mootdx", "akshare", "local-file"],
            )
        try:
            raw = self._get_api().daily(
                ts_code=symbol,
                start_date=start_date.replace("-", ""),
                end_date=end_date.replace("-", ""),
            )
            data, warnings = normalize_ohlcv(raw, symbol=symbol, date_col="trade_date")
            return DataResult(
                data=data.sort_values(["date", "symbol"]).reset_index(drop=True),
                metadata={
                    "source": self.name,
                    "provider": self.name,
                    "api_name": "daily",
                    "symbols": [symbol],
                    "start_date": start_date,
                    "end_date": end_date,
                    "interval": "1d",
                    "adjust": adjust,
                    "credential_used": True,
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
                fallback_options=["mootdx", "akshare", "local-file"],
            ) from exc
