from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd

from ai_quant_toolkit.data.normalization import normalize_ohlcv
from ai_quant_toolkit.data.symbols import is_etf_like, normalize_symbol
from ai_quant_toolkit.data.types import DataProviderError, DataResult


class AkshareClient:
    name = "akshare"

    def __init__(self, ak: Any | None = None) -> None:
        if ak is None:
            import akshare as ak_module

            self._ak = ak_module
        else:
            self._ak = ak

    def fetch_ohlcv(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        adjust: str = "qfq",
    ) -> DataResult:
        try:
            normalized_symbol = normalize_symbol(symbol)
            if is_etf_like(normalized_symbol):
                return self.fetch_etf_ohlcv(normalized_symbol, start_date, end_date, adjust)
            raw = self._ak.stock_zh_a_hist(
                symbol=normalized_symbol.split(".")[0],
                period="daily",
                start_date=start_date.replace("-", ""),
                end_date=end_date.replace("-", ""),
                adjust=adjust,
            )
            data, warnings = normalize_ohlcv(raw, symbol=normalized_symbol, date_col="日期")
            return DataResult(
                data=data,
                metadata=self._metadata("stock_zh_a_hist", normalized_symbol, adjust, start_date, end_date, warnings),
            )
        except DataProviderError:
            raise
        except Exception as exc:
            raise DataProviderError(
                provider=self.name,
                operation="fetch_ohlcv",
                error_type=type(exc).__name__,
                message=str(exc),
                fallback_options=["mootdx", "tushare", "local-file"],
            ) from exc

    def fetch_etf_ohlcv(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        adjust: str = "qfq",
    ) -> DataResult:
        normalized_symbol = normalize_symbol(symbol)
        digits, _, suffix = normalized_symbol.partition(".")
        sina_symbol = f"{suffix.lower()}{digits}"
        raw = self._ak.fund_etf_hist_sina(symbol=sina_symbol)
        data, warnings = normalize_ohlcv(raw, symbol=normalized_symbol, date_col="date")
        start = pd.to_datetime(start_date)
        end = pd.to_datetime(end_date)
        data = data[(data["date"] >= start) & (data["date"] <= end)].reset_index(drop=True)
        return DataResult(
            data=data,
            metadata=self._metadata("fund_etf_hist_sina", normalized_symbol, adjust, start_date, end_date, warnings),
        )

    def _metadata(
        self,
        api_name: str,
        symbol: str,
        adjust: str,
        start_date: str,
        end_date: str,
        warnings: list[str],
    ) -> dict[str, object]:
        return {
            "source": self.name,
            "provider": self.name,
            "api_name": api_name,
            "provider_version": getattr(self._ak, "__version__", "unknown"),
            "akshare_version": getattr(self._ak, "__version__", "unknown"),
            "symbol": symbol,
            "symbols": [symbol],
            "adjust": adjust,
            "interval": "1d",
            "start_date": start_date,
            "end_date": end_date,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "warnings": warnings,
            "normalize_warnings": warnings,
        }
