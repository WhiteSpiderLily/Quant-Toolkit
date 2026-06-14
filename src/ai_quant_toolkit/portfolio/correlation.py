from __future__ import annotations

import math

import numpy as np
import pandas as pd


def _validate_threshold(threshold: float) -> float:
    try:
        value = float(threshold)
    except (TypeError, ValueError) as exc:
        raise ValueError("threshold must be finite and between 0 and 1") from exc
    if not math.isfinite(value) or value < 0.0 or value > 1.0:
        raise ValueError("threshold must be finite and between 0 and 1")
    return value


def _coerce_returns(returns: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(returns, pd.DataFrame):
        raise ValueError("returns must be a pandas.DataFrame")
    if returns.empty and len(returns.columns) == 0:
        raise ValueError("returns must not be empty")
    if len(returns.index) == 0:
        raise ValueError("returns must contain at least one observation")
    if isinstance(returns.columns, pd.MultiIndex):
        raise ValueError("returns columns must not be a MultiIndex")
    if not returns.columns.is_unique:
        raise ValueError("returns columns must be unique")
    try:
        values = returns.apply(pd.to_numeric, errors="raise").astype(float)
    except (TypeError, ValueError) as exc:
        raise ValueError("returns must be numeric") from exc
    finite_or_nan = np.isfinite(values.to_numpy(dtype=float)) | values.isna().to_numpy()
    if not finite_or_nan.all():
        raise ValueError("returns must be finite")
    return values


def _drop_invalid_columns(values: pd.DataFrame) -> tuple[pd.DataFrame, list[dict[str, str]]]:
    dropped: list[dict[str, str]] = []
    keep_columns: list[object] = []
    for column in values.columns:
        series = values[column]
        if series.isna().all():
            dropped.append({"column": str(column), "reason": "all_nan"})
        elif series.nunique(dropna=True) == 1:
            dropped.append({"column": str(column), "reason": "constant"})
        else:
            keep_columns.append(column)
    dropped.sort(key=lambda row: row["column"])
    retained = values.loc[:, keep_columns]
    if retained.empty or len(retained.columns) == 0:
        raise ValueError("all columns were dropped")
    labels = [str(column) for column in retained.columns]
    if len(set(labels)) != len(labels):
        raise ValueError("stringified asset labels must be unique")
    retained = retained.copy()
    retained.columns = labels
    return retained, dropped


def _offdiag_pairs(matrix: pd.DataFrame) -> list[tuple[str, str, float]]:
    pairs: list[tuple[str, str, float]] = []
    labels = list(matrix.columns)
    for left_index, left in enumerate(labels):
        for right in labels[left_index + 1 :]:
            asset_a, asset_b = sorted((str(left), str(right)))
            corr = matrix.loc[left, right]
            pairs.append((asset_a, asset_b, float(corr) if pd.notna(corr) else math.nan))
    return pairs


def correlation_summary(returns: pd.DataFrame, threshold: float) -> dict[str, object]:
    """Summarize pairwise asset-return correlations and flag pairs above an explicit absolute threshold."""
    cutoff = _validate_threshold(threshold)
    values = _coerce_returns(returns)
    retained, dropped = _drop_invalid_columns(values)

    if len(retained.columns) == 1:
        matrix = pd.DataFrame([[1.0]], index=list(retained.columns), columns=list(retained.columns))
    else:
        matrix = retained.corr()

    valid_abs: list[float] = []
    high_pairs: list[dict[str, float | str]] = []
    for asset_a, asset_b, corr in _offdiag_pairs(matrix):
        if math.isnan(corr):
            continue
        abs_corr = abs(corr)
        valid_abs.append(abs_corr)
        if abs_corr >= cutoff:
            high_pairs.append({"asset_a": asset_a, "asset_b": asset_b, "corr": float(corr), "abs_corr": float(abs_corr)})

    high_pairs.sort(key=lambda row: (-float(row["abs_corr"]), str(row["asset_a"]), str(row["asset_b"])))
    return {
        "correlation_matrix": matrix,
        "avg_abs_offdiag": float(sum(valid_abs) / len(valid_abs)) if valid_abs else 0.0,
        "max_abs_offdiag": float(max(valid_abs)) if valid_abs else 0.0,
        "high_corr_pairs": high_pairs,
        "threshold": cutoff,
        "dropped_columns": dropped,
    }
