from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from ai_quant_toolkit.portfolio.composition import concentration_ratio, exposure_breakdown


def test_concentration_ratio_computes_hhi_top_weights_and_effective_n() -> None:
    weights = pd.Series([0.4, 0.3, 0.2, 0.1, 0.0], index=["A", "B", "C", "D", "E"])

    result = concentration_ratio(weights)

    assert list(result) == ["hhi", "effective_n", "top1", "top5", "top10", "count", "total_weight"]
    assert result["hhi"] == pytest.approx(0.3)
    assert result["effective_n"] == pytest.approx(1.0 / 0.3)
    assert result["top1"] == pytest.approx(0.4)
    assert result["top5"] == pytest.approx(1.0)
    assert result["top10"] == pytest.approx(1.0)
    assert result["count"] == 5
    assert result["total_weight"] == pytest.approx(1.0)


def test_concentration_ratio_single_asset() -> None:
    result = concentration_ratio(pd.Series([1.0], index=["A"]))

    assert result == {
        "hhi": 1.0,
        "effective_n": 1.0,
        "top1": 1.0,
        "top5": 1.0,
        "top10": 1.0,
        "count": 1,
        "total_weight": 1.0,
    }


@pytest.mark.parametrize(
    "weights, message",
    [
        (pd.Series(dtype=float), "weights must not be empty"),
        (pd.Series([0.5, 0.4], index=["A", "B"]), "weights must sum to 1.0"),
        (pd.Series([0.5, -0.5, 1.0], index=["A", "B", "C"]), "weights must be non-negative"),
        (pd.Series([0.5, np.nan, 0.5], index=["A", "B", "C"]), "weights must be finite"),
        (pd.Series([0.5, np.inf, 0.5], index=["A", "B", "C"]), "weights must be finite"),
        (pd.Series([0.5, "bad", 0.5], index=["A", "B", "C"]), "weights must be numeric"),
        (pd.Series([0.5, 0.5], index=["A", "A"]), "weights index must be unique"),
        (pd.Series([1.0], index=pd.MultiIndex.from_tuples([("A", "x")])), "weights index must not be a MultiIndex"),
    ],
)
def test_concentration_ratio_rejects_invalid_weights(weights: pd.Series, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        concentration_ratio(weights)


def test_concentration_ratio_coerces_object_numeric_weights() -> None:
    result = concentration_ratio(pd.Series(["0.25", "0.75"], index=["A", "B"]))

    assert result["hhi"] == pytest.approx(0.625)
    assert result["total_weight"] == pytest.approx(1.0)


def test_concentration_ratio_accepts_negative_zero() -> None:
    result = concentration_ratio(pd.Series([-0.0, 1.0], index=["A", "B"]))

    assert result["count"] == 2
    assert result["hhi"] == pytest.approx(1.0)


def test_exposure_breakdown_groups_weights_and_counts_zero_weight_assets() -> None:
    weights = pd.Series([0.4, 0.0, 0.35, 0.25], index=["A", "B", "C", "D"])
    group_map = {"A": "Tech", "B": "Tech", "C": "Finance", "D": 1010, "EXTRA": "Ignored"}

    result = exposure_breakdown(weights, group_map)

    expected = pd.DataFrame(
        {
            "group": ["Tech", "Finance", "1010"],
            "weight": [0.4, 0.35, 0.25],
            "count": [2, 1, 1],
        }
    )
    assert_frame_equal(result.reset_index(drop=True), expected)


def test_exposure_breakdown_sorts_ties_by_group_string() -> None:
    weights = pd.Series([0.5, 0.5], index=["A", "B"])

    result = exposure_breakdown(weights, {"A": "beta", "B": 1010})

    expected = pd.DataFrame({"group": ["1010", "beta"], "weight": [0.5, 0.5], "count": [1, 1]})
    assert_frame_equal(result.reset_index(drop=True), expected)


def test_exposure_breakdown_requires_group_map_match_by_original_asset_key() -> None:
    weights = pd.Series([1.0], index=[1])

    with pytest.raises(ValueError, match="missing group mapping"):
        exposure_breakdown(weights, {"1": "Tech"})


@pytest.mark.parametrize(
    "group_value",
    [1.0, True, None, np.nan, ""],
)
def test_exposure_breakdown_rejects_invalid_group_values(group_value: object) -> None:
    weights = pd.Series([1.0], index=["A"])

    with pytest.raises(ValueError, match="group values must be non-empty strings or integers"):
        exposure_breakdown(weights, {"A": group_value})


def test_exposure_breakdown_rejects_duplicate_group_series_index() -> None:
    weights = pd.Series([1.0], index=["A"])
    group_map = pd.Series(["Tech", "Finance"], index=["A", "A"])

    with pytest.raises(ValueError, match="group_map index must be unique"):
        exposure_breakdown(weights, group_map)


def test_exposure_breakdown_rejects_group_series_multiindex() -> None:
    weights = pd.Series([1.0], index=["A"])
    group_map = pd.Series(["Tech"], index=pd.MultiIndex.from_tuples([("A", "x")]))

    with pytest.raises(ValueError, match="group_map index must not be a MultiIndex"):
        exposure_breakdown(weights, group_map)
