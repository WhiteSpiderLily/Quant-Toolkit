from __future__ import annotations

from collections.abc import Callable

import pandas as pd


_FUTURE_TOKENS = ("future", "next_", "forward", "lead", "shift_-")


def detect_future_return_factor_name(name: str) -> bool:
    """Return True if a factor name suggests lookahead bias via future-return tokens."""
    lowered = name.lower()
    return any(token in lowered for token in _FUTURE_TOKENS) and "return" in lowered


def lookahead_perturbation_check(
    panel: pd.DataFrame,
    factor_func: Callable[[pd.DataFrame], pd.Series],
    *,
    probe_index: int,
    perturb_from: int,
    perturb_value: float = 1e10,
    tolerance: float = 1e-9,
) -> dict[str, object]:
    """Perturb future data and check if a factor's past output changes (lookahead leak)."""
    baseline = factor_func(panel.copy())
    corrupted = panel.copy()
    numeric_cols = corrupted.select_dtypes(include="number").columns
    corrupted.loc[corrupted.index[perturb_from]:, numeric_cols] = perturb_value
    changed = factor_func(corrupted)
    before = baseline.iloc[probe_index]
    after = changed.iloc[probe_index]
    if pd.isna(before) and pd.isna(after):
        passed = True
    else:
        passed = abs(float(before) - float(after)) <= tolerance
    return {
        "passed": passed,
        "probe_index": probe_index,
        "perturb_from": perturb_from,
        "baseline_value": None if pd.isna(before) else float(before),
        "perturbed_value": None if pd.isna(after) else float(after),
    }
