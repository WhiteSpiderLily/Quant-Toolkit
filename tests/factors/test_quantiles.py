from __future__ import annotations

import pandas as pd

from ai_quant_toolkit.factors.quantiles import quantile_returns


def test_quantile_returns_outputs_groups(fixture_data_dir) -> None:
    factor = pd.read_parquet(fixture_data_dir / "synthetic_factor_panel.parquet")
    returns = pd.read_parquet(fixture_data_dir / "synthetic_returns_panel.parquet")
    result = quantile_returns(factor, returns, n_groups=3)
    assert list(result.columns) == ["Group_1", "Group_2", "Group_3"]
    assert len(result) > 10
