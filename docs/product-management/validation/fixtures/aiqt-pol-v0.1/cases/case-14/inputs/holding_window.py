import pandas as pd


def compute_trade_return(signals: pd.DataFrame, prices: pd.DataFrame) -> pd.DataFrame:
    dates = sorted(prices['date'].unique())
    rows = []
    for _, signal in signals.iterrows():
        signal_idx = dates.index(signal['signal_date'])
        entry_date = dates[signal_idx + 1]
        exit_date = dates[signal_idx + 2]
        symbol_prices = prices[prices['symbol'] == signal['symbol']]
        entry_price = symbol_prices.loc[symbol_prices['date'] == entry_date, 'open'].iloc[0]
        exit_price = symbol_prices.loc[symbol_prices['date'] == exit_date, 'close'].iloc[0]
        rows.append({
            'symbol': signal['symbol'],
            'entry_date': entry_date,
            'exit_date': exit_date,
            'return': exit_price / entry_price - 1,
        })
    return pd.DataFrame(rows)
