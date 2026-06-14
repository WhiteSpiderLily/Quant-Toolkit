from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from ai_quant_toolkit.portfolio.correlation import correlation_summary


def test_correlation_summary_matrix_stats_and_high_pairs() -> None:
    returns = pd.DataFrame(
        {
            "B": [0.01, 0.02, 0.03, 0.04],
            "A": [0.02, 0.04, 0.06, 0.08],
            "C": [0.04, 0.03, 0.02, 0.01],
        }
    )

    result = correlation_summary(returns, threshold=1.0)

    assert list(result) == [
        "correlation_matrix",
        "avg_abs_offdiag",
        "max_abs_offdiag",
        "high_corr_pairs",
        "threshold",
        "dropped_columns",
    ]
    matrix = result["correlation_matrix"]
    assert list(matrix.index) == ["B", "A", "C"]
    assert list(matrix.columns) == ["B", "A", "C"]
    assert result["avg_abs_offdiag"] == pytest.approx(1.0)
    assert result["max_abs_offdiag"] == pytest.approx(1.0)
    assert result["high_corr_pairs"] == [
        {"asset_a": "A", "asset_b": "B", "corr": pytest.approx(1.0), "abs_corr": pytest.approx(1.0)},
        {"asset_a": "A", "asset_b": "C", "corr": pytest.approx(-1.0), "abs_corr": pytest.approx(1.0)},
        {"asset_a": "B", "asset_b": "C", "corr": pytest.approx(-1.0), "abs_corr": pytest.approx(1.0)},
    ]
    assert result["threshold"] == 1.0
    assert result["dropped_columns"] == []


def test_correlation_summary_drops_all_nan_and_constant_columns() -> None:
    returns = pd.DataFrame({"A": [0.01, 0.02, 0.03], "Z": [np.nan, np.nan, np.nan], "C": [1.0, 1.0, 1.0]})

    result = correlation_summary(returns, threshold=0.8)

    matrix = result["correlation_matrix"]
    expected = pd.DataFrame([[1.0]], index=["A"], columns=["A"])
    assert_frame_equal(matrix, expected)
    assert result["dropped_columns"] == [
        {"column": "C", "reason": "constant"},
        {"column": "Z", "reason": "all_nan"},
    ]
    assert result["high_corr_pairs"] == []
    assert result["avg_abs_offdiag"] == 0.0
    assert result["max_abs_offdiag"] == 0.0


def test_correlation_summary_keeps_nan_pair_when_overlap_is_insufficient() -> None:
    returns = pd.DataFrame({"A": [0.01, 0.02, np.nan, np.nan], "B": [np.nan, np.nan, 0.03, 0.04]})

    result = correlation_summary(returns, threshold=0.8)

    matrix = result["correlation_matrix"]
    assert pd.isna(matrix.loc["A", "B"])
    assert result["high_corr_pairs"] == []
    assert result["avg_abs_offdiag"] == 0.0
    assert result["max_abs_offdiag"] == 0.0


def test_correlation_summary_threshold_equality_counts_as_high_pair() -> None:
    returns = pd.DataFrame({"A": [1.0, 0.0, 0.0], "B": [0.0, 0.5, 1.0]})

    result = correlation_summary(returns, threshold=0.5)

    assert result["high_corr_pairs"] == [
        {"asset_a": "A", "asset_b": "B", "corr": pytest.approx(-0.8660254), "abs_corr": pytest.approx(0.8660254)}
    ]


def test_correlation_summary_stringifies_output_asset_labels() -> None:
    returns = pd.DataFrame({600519: [0.01, 0.02, 0.03], 600520: [0.03, 0.02, 0.01]})

    result = correlation_summary(returns, threshold=0.8)

    matrix = result["correlation_matrix"]
    assert list(matrix.index) == ["600519", "600520"]
    assert list(matrix.columns) == ["600519", "600520"]
    assert result["high_corr_pairs"][0]["asset_a"] == "600519"


@pytest.mark.parametrize(
    "returns, message",
    [
        (pd.DataFrame(), "returns must not be empty"),
        (pd.DataFrame(columns=["A"]), "returns must contain at least one observation"),
        (pd.DataFrame([[0.01, 0.02]], columns=["A", "A"]), "returns columns must be unique"),
        (pd.DataFrame([[0.01]], columns=pd.MultiIndex.from_tuples([("A", "x")])), "returns columns must not be a MultiIndex"),
        (pd.DataFrame({"A": [0.01], "B": [np.inf]}), "returns must be finite"),
        (pd.DataFrame({"A": [0.01], "B": ["bad"]}), "returns must be numeric"),
        (pd.DataFrame({"A": [np.nan], "B": [1.0]}), "all columns were dropped"),
        (pd.DataFrame([[0.01, 0.02], [0.03, 0.04]], columns=[1, "1"]), "stringified asset labels must be unique"),
    ],
)
def test_correlation_summary_rejects_invalid_returns(returns: pd.DataFrame, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        correlation_summary(returns, threshold=0.8)


@pytest.mark.parametrize("threshold", [-0.1, 1.1, np.nan, np.inf])
def test_correlation_summary_rejects_invalid_threshold(threshold: float) -> None:
    with pytest.raises(ValueError, match="threshold must be finite and between 0 and 1"):
        correlation_summary(pd.DataFrame({"A": [0.01, 0.02]}), threshold=threshold)
