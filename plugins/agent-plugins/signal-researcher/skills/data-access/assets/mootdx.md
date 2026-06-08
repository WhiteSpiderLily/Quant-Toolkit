# Mootdx Provider

Best for no-token A-share OHLCV fallback when HTTP providers fail.

Uses TongDaXin TCP servers. Network availability differs from HTTP providers.

Only supports adjust=qfq and adjust=none (not hfq).

Example:
```
python -m ai_quant_toolkit data fetch ohlcv --provider mootdx --symbol 000001.SZ --start 2024-01-01 --end 2024-12-31 --output output/stock.csv
```
