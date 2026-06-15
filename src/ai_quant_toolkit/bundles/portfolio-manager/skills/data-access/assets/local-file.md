# Local File Provider

Best for reproducible research and user-provided data.

Supports CSV and Parquet inputs with automatic column mapping.

Example:
```
python -m ai_quant_toolkit data fetch ohlcv --provider local-file --input data/prices.csv --symbol 000001.SZ --start 2024-01-01 --end 2024-12-31 --output output/prices.csv
```

For custom column names, use --date-col, --symbol-col, --open-col, etc.
