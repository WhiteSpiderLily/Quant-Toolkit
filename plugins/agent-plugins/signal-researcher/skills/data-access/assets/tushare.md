# Tushare Provider

Best for China A-share research when the user has a token.

Requires a Tushare token. Configure with:
```
python -m ai_quant_toolkit data credentials set tushare --token YOUR_TOKEN
```

Example:
```
python -m ai_quant_toolkit data fetch ohlcv --provider tushare --symbol 000001.SZ --start 2024-01-01 --end 2024-12-31 --output output/stock.csv
```
