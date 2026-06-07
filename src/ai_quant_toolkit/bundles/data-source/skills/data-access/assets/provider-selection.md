# Provider Selection

Prefer `local-file` when the user has repo-local CSV or Parquet data.
Use `tushare` when a token is configured and China A-share data quality matters.
Use `mootdx` for no-token A-share OHLCV fallback when HTTP providers fail.
Use `akshare` for free exploratory data and ETF daily bars.
