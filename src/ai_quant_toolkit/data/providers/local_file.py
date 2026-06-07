from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from ai_quant_toolkit.data.normalization import normalize_ohlcv
from ai_quant_toolkit.data.types import DataResult


class LocalFileProvider:
    name = "local-file"

    def fetch_ohlcv(
        self,
        *,
        input_path: Path | str,
        symbols: list[str],
        start_date: str,
        end_date: str,
        col_overrides: dict[str, str] | None = None,
    ) -> DataResult:
        path = Path(input_path)
        if path.suffix == ".csv":
            raw = pd.read_csv(path)
        elif path.suffix == ".parquet":
            raw = pd.read_parquet(path)
        else:
            raise ValueError(f"unsupported local-file input: {path}")

        if col_overrides:
            raw = raw.rename(columns={source: target for target, source in col_overrides.items() if source})

        fallback_symbol = symbols[0] if len(symbols) == 1 else ""
        data, warnings = normalize_ohlcv(raw, symbol=fallback_symbol, preserve_symbol=True)
        data = data[data["symbol"].isin(symbols)]
        start = pd.to_datetime(start_date)
        end = pd.to_datetime(end_date)
        data = data[(data["date"] >= start) & (data["date"] <= end)]
        if not data.empty:
            data = data.sort_values(["date", "symbol"]).reset_index(drop=True)
        return DataResult(
            data=data,
            metadata={
                "source": self.name,
                "api_name": "local_file",
                "input": str(path),
                "symbols": symbols,
                "start_date": start_date,
                "end_date": end_date,
                "interval": "1d",
                "adjust": "none",
                "warnings": sorted(set(warnings)),
                "fetched_at": datetime.now(timezone.utc).isoformat(),
            },
        )
