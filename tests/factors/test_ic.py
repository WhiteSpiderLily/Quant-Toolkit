from __future__ import annotations

import pandas as pd

from ai_quant_toolkit.factors.ic import compute_ic_series, ic_summary


def test_compute_ic_series_structure(fixture_data_dir) -> None:
    factor = pd.read_parquet(fixture_data_dir / "synthetic_factor_panel.parquet")
    returns = pd.read_parquet(fixture_data_dir / "synthetic_returns_panel.parquet")
    ic = compute_ic_series(factor, returns)
    assert len(ic) > 10
    summary = ic_summary(ic)
    assert "mean_ic" in summary
    assert "ir" in summary
