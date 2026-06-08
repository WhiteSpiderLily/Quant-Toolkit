from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


OUT_DIR = Path(__file__).parent / "data"


def build_ohlcv_fixture() -> pd.DataFrame:
    rng = np.random.default_rng(42)
    dates = pd.bdate_range("2024-01-02", periods=252)
    returns = rng.normal(0.0003, 0.012, len(dates))
    close = 4.0 * pd.Series(1 + returns, index=dates).cumprod()
    open_ = close.shift(1).fillna(close.iloc[0])
    high = pd.concat([open_, close], axis=1).max(axis=1) * (1 + rng.uniform(0.001, 0.01, len(dates)))
    low = pd.concat([open_, close], axis=1).min(axis=1) * (1 - rng.uniform(0.001, 0.01, len(dates)))
    volume = rng.integers(50_000_000, 300_000_000, len(dates))
    amount = volume * close
    return pd.DataFrame(
        {
            "date": dates,
            "symbol": "510300.SH",
            "open": open_.to_numpy(),
            "high": high.to_numpy(),
            "low": low.to_numpy(),
            "close": close.to_numpy(),
            "volume": volume.astype(float),
            "amount": amount.to_numpy(),
        }
    )


def build_factor_fixtures() -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(7)
    dates = pd.bdate_range("2024-01-02", periods=80)
    symbols = [f"S{i:03d}" for i in range(12)]
    factor = pd.DataFrame(rng.normal(size=(len(dates), len(symbols))), index=dates, columns=symbols)
    noise = pd.DataFrame(rng.normal(0, 0.01, size=factor.shape), index=dates, columns=symbols)
    returns = factor.rank(axis=1, pct=True).sub(0.5).mul(0.01).shift(1).fillna(0) + noise
    factor.index.name = "date"
    returns.index.name = "date"
    return factor, returns


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ohlcv = build_ohlcv_fixture()
    ohlcv.to_parquet(OUT_DIR / "510300_1y_daily.parquet", index=False)
    metadata = {
        "source": "synthetic",
        "api_name": "fixture_builder",
        "akshare_version": None,
        "symbol": "510300.SH",
        "adjust": "synthetic",
        "fetched_at": None,
        "date_range": [str(ohlcv["date"].min().date()), str(ohlcv["date"].max().date())],
    }
    (OUT_DIR / "510300_1y_daily.metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    factor, returns = build_factor_fixtures()
    factor.to_parquet(OUT_DIR / "synthetic_factor_panel.parquet")
    returns.to_parquet(OUT_DIR / "synthetic_returns_panel.parquet")


if __name__ == "__main__":
    main()
