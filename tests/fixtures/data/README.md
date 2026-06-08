# Test Fixture Data

These fixtures are deterministic synthetic data. Unit tests use these files and do not call live AKShare APIs.

Files:

- `510300_1y_daily.parquet`: synthetic daily OHLCV-like ETF data with standard AIQT columns.
- `510300_1y_daily.metadata.json`: metadata example for source, endpoint, version, symbol, adjust, and date range.
- `synthetic_factor_panel.parquet`: wide factor panel for IC and quantile tests.
- `synthetic_returns_panel.parquet`: wide return panel aligned to the factor fixture.

Live AKShare calls belong only in tests marked `integration`.
