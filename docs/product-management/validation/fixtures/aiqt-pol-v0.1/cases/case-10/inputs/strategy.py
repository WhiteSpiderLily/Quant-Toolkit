import pandas as pd


def build_fills(signals: pd.DataFrame, prices: pd.DataFrame) -> pd.DataFrame:
    fills = signals.merge(
        prices[["date", "symbol", "close", "close_timestamp"]],
        on=["date", "symbol"],
        how="left",
    )
    fills["fill_date"] = fills["date"]
    fills["fill_timestamp"] = fills["close_timestamp"]
    fills["fill_price"] = fills["close"]
    return fills[["date", "symbol", "signal_timestamp", "fill_date", "fill_timestamp", "fill_price"]]
