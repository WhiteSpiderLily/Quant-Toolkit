from __future__ import annotations

import pandas as pd

from ai_quant_toolkit.factors.leakage import detect_future_return_factor_name, lookahead_perturbation_check


def test_detect_future_return_factor_name() -> None:
    assert detect_future_return_factor_name("future_20d_return")
    assert detect_future_return_factor_name("next_5_day_return_rank")
    assert not detect_future_return_factor_name("past_20d_return")


def test_lookahead_perturbation_check_detects_future_dependency() -> None:
    panel = pd.DataFrame({"close": [1.0, 2.0, 3.0, 4.0, 5.0]})

    def leaking_factor(df: pd.DataFrame) -> pd.Series:
        return df["close"].shift(-1)

    result = lookahead_perturbation_check(panel, leaking_factor, probe_index=1, perturb_from=2)
    assert not result["passed"]
