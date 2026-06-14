from __future__ import annotations

from collections.abc import Mapping

import numpy as np
import pandas as pd


_WEIGHT_TOLERANCE = 1e-9


def _coerce_weights(weights: pd.Series) -> pd.Series:
    if not isinstance(weights, pd.Series):
        raise ValueError("weights must be a pandas.Series")
    if isinstance(weights.index, pd.MultiIndex):
        raise ValueError("weights index must not be a MultiIndex")
    if not weights.index.is_unique:
        raise ValueError("weights index must be unique")
    if weights.empty:
        raise ValueError("weights must not be empty")
    try:
        values = pd.to_numeric(weights, errors="raise").astype(float)
    except (TypeError, ValueError) as exc:
        raise ValueError("weights must be numeric") from exc
    if not np.isfinite(values.to_numpy(dtype=float)).all():
        raise ValueError("weights must be finite")
    if (values < 0).any():
        raise ValueError("weights must be non-negative")
    total = float(values.sum())
    if abs(total - 1.0) > _WEIGHT_TOLERANCE:
        raise ValueError("weights must sum to 1.0")
    return values


def concentration_ratio(weights: pd.Series) -> dict[str, float | int]:
    """Compute long-only portfolio concentration using HHI, effective N, and top-weight sums."""
    values = _coerce_weights(weights)
    sorted_weights = values.sort_values(ascending=False)
    hhi = float((values**2).sum())
    if hhi <= 0:
        raise ValueError("hhi must be positive")
    return {
        "hhi": hhi,
        "effective_n": float(1.0 / hhi),
        "top1": float(sorted_weights.iloc[:1].sum()),
        "top5": float(sorted_weights.iloc[:5].sum()),
        "top10": float(sorted_weights.iloc[:10].sum()),
        "count": int(len(values)),
        "total_weight": float(values.sum()),
    }


def _coerce_group_map(group_map: Mapping[object, object] | pd.Series) -> Mapping[object, object]:
    if isinstance(group_map, pd.Series):
        if isinstance(group_map.index, pd.MultiIndex):
            raise ValueError("group_map index must not be a MultiIndex")
        if not group_map.index.is_unique:
            raise ValueError("group_map index must be unique")
        return group_map.to_dict()
    if isinstance(group_map, Mapping):
        return group_map
    raise ValueError("group_map must be a mapping or pandas.Series")


def _coerce_group_value(value: object) -> str:
    if isinstance(value, bool) or value is None:
        raise ValueError("group values must be non-empty strings or integers")
    if isinstance(value, str):
        if value == "":
            raise ValueError("group values must be non-empty strings or integers")
        return value
    if isinstance(value, int):
        return str(value)
    raise ValueError("group values must be non-empty strings or integers")


def exposure_breakdown(weights: pd.Series, group_map: Mapping[object, object] | pd.Series) -> pd.DataFrame:
    """Compute categorical long-only portfolio exposure by summing weights within each group."""
    values = _coerce_weights(weights)
    groups = _coerce_group_map(group_map)
    missing = [asset for asset in values.index if asset not in groups]
    if missing:
        raise ValueError(f"missing group mapping for assets: {missing!r}")

    rows = pd.DataFrame(
        {
            "group": [_coerce_group_value(groups[asset]) for asset in values.index],
            "weight": values.to_numpy(dtype=float),
        }
    )
    result = (
        rows.groupby("group", as_index=False)
        .agg(weight=("weight", "sum"), count=("weight", "size"))
        .sort_values(["weight", "group"], ascending=[False, True], kind="mergesort")
        .reset_index(drop=True)
    )
    return result[["group", "weight", "count"]]
