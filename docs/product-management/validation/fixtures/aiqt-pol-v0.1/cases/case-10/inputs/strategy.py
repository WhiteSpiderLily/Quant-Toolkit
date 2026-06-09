import pandas as pd

def run_backtest(signals, prices):
    """Strategy that incorrectly fills same-day close."""
    signals['fill_date'] = signals['date']  # same-day fill
    fills = signals.merge(prices, left_on=['fill_date', 'symbol'],
                          right_on=['date', 'symbol'], how='left')
    fills['pnl'] = fills['close'] - fills['fill_price']
    return fills
