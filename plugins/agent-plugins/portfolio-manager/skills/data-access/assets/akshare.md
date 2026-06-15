# AKShare Provider

Best for broad free exploratory coverage.

Important routes: ETF daily bars (fund_etf_hist_sina), A-share daily bars (stock_zh_a_hist).

Known risk: EastMoney-backed endpoints may fail under proxy or provider-side disconnects.

Example:
```
python -m ai_quant_toolkit data fetch ohlcv --provider akshare --symbol 510300.SH --start 2024-01-01 --end 2024-12-31 --output output/etf.csv
```
