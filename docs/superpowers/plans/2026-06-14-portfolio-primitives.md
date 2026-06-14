# Portfolio Primitives Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add four deterministic portfolio primitives for concentration, exposure, correlation, and limit evaluation.

**Architecture:** Add a focused `ai_quant_toolkit.portfolio` package with three modules: `composition`, `correlation`, and `constraints`. The package only contains pure synchronous pandas/numeric calculations; registry and schema exposure remain in `_registry.py` and `_primitive_schemas.py`.

**Tech Stack:** Python, pandas, numpy, pytest, existing AIQT primitive registry/schema validator, `scripts/build-bundles.py`.

---

## File Structure

- Create `src/ai_quant_toolkit/portfolio/__init__.py`: package marker only.
- Create `src/ai_quant_toolkit/portfolio/composition.py`: shared weight validation, `concentration_ratio`, `exposure_breakdown`.
- Create `src/ai_quant_toolkit/portfolio/correlation.py`: returns validation and `correlation_summary`.
- Create `src/ai_quant_toolkit/portfolio/constraints.py`: finite-number validation and `evaluate_limit`.
- Modify `src/ai_quant_toolkit/_registry.py`: add four `PrimitiveEntry` rows.
- Modify `src/ai_quant_toolkit/_primitive_schemas.py`: add four matching schemas, including nested array object schemas.
- Create `tests/portfolio/__init__.py`: test package marker.
- Create `tests/portfolio/test_composition.py`: concentration and exposure behavior.
- Create `tests/portfolio/test_correlation.py`: correlation summary behavior.
- Create `tests/portfolio/test_constraints.py`: limit evaluation behavior.
- Modify `tests/test_primitive_schemas.py`: update registry count/order and runtime contract cases for the four new primitives.
- Modify `tests/scripts/test_build_bundles.py`: add real-repo build smoke that asserts `scripts/build-bundles.py` exits successfully, without asserting generated `assets/primitives.json`.

Do not create `plugins/vertical-plugins/portfolio-management/`, `plugins/agent-plugins/portfolio-manager/`, skill files, or generated portfolio skill assets.

---

### Task 1: Composition Primitive Tests

**Files:**
- Create: `tests/portfolio/__init__.py`
- Create: `tests/portfolio/test_composition.py`

- [ ] **Step 1: Add the portfolio test package marker**

Create `tests/portfolio/__init__.py` as an empty file.

- [ ] **Step 2: Write failing composition tests**

Create `tests/portfolio/test_composition.py`:

```python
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
```

- [ ] **Step 3: Run composition tests and verify failure**

Run:

```bash
pytest tests/portfolio/test_composition.py -v
```

Expected: FAIL with `ModuleNotFoundError: No module named 'ai_quant_toolkit.portfolio'`.

---

### Task 2: Composition Implementation

**Files:**
- Create: `src/ai_quant_toolkit/portfolio/__init__.py`
- Create: `src/ai_quant_toolkit/portfolio/composition.py`
- Test: `tests/portfolio/test_composition.py`

- [ ] **Step 1: Create the portfolio package marker**

Create `src/ai_quant_toolkit/portfolio/__init__.py`:

```python
from __future__ import annotations
```

- [ ] **Step 2: Implement composition primitives**

Create `src/ai_quant_toolkit/portfolio/composition.py`:

```python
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
```

- [ ] **Step 3: Run composition tests**

Run:

```bash
pytest tests/portfolio/test_composition.py -v
```

Expected: PASS.

- [ ] **Step 4: Commit composition primitives**

Run:

```bash
git add src/ai_quant_toolkit/portfolio/__init__.py src/ai_quant_toolkit/portfolio/composition.py tests/portfolio/__init__.py tests/portfolio/test_composition.py
git commit -m "feat: add portfolio composition primitives"
```

---

### Task 3: Correlation Primitive

**Files:**
- Create: `src/ai_quant_toolkit/portfolio/correlation.py`
- Create: `tests/portfolio/test_correlation.py`

- [ ] **Step 1: Write failing correlation tests**

Create `tests/portfolio/test_correlation.py`:

```python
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
        (pd.DataFrame([[0.01, 0.02]], columns=[1, "1"]), "stringified asset labels must be unique"),
    ],
)
def test_correlation_summary_rejects_invalid_returns(returns: pd.DataFrame, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        correlation_summary(returns, threshold=0.8)


@pytest.mark.parametrize("threshold", [-0.1, 1.1, np.nan, np.inf])
def test_correlation_summary_rejects_invalid_threshold(threshold: float) -> None:
    with pytest.raises(ValueError, match="threshold must be finite and between 0 and 1"):
        correlation_summary(pd.DataFrame({"A": [0.01, 0.02]}), threshold=threshold)
```

- [ ] **Step 2: Run correlation tests and verify failure**

Run:

```bash
pytest tests/portfolio/test_correlation.py -v
```

Expected: FAIL with `ModuleNotFoundError: No module named 'ai_quant_toolkit.portfolio.correlation'`.

- [ ] **Step 3: Implement correlation primitive**

Create `src/ai_quant_toolkit/portfolio/correlation.py`:

```python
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
```

- [ ] **Step 4: Run correlation tests**

Run:

```bash
pytest tests/portfolio/test_correlation.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit correlation primitive**

Run:

```bash
git add src/ai_quant_toolkit/portfolio/correlation.py tests/portfolio/test_correlation.py
git commit -m "feat: add portfolio correlation primitive"
```

---

### Task 4: Constraint Primitive

**Files:**
- Create: `src/ai_quant_toolkit/portfolio/constraints.py`
- Create: `tests/portfolio/test_constraints.py`

- [ ] **Step 1: Write failing constraint tests**

Create `tests/portfolio/test_constraints.py`:

```python
from __future__ import annotations

import math

import pytest

from ai_quant_toolkit.portfolio.constraints import evaluate_limit


def test_evaluate_limit_higher_is_worse_over_within_and_at_limit() -> None:
    assert evaluate_limit(0.35, 0.30) == {
        "current": 0.35,
        "limit": 0.30,
        "slack": pytest.approx(-0.05),
        "position": "over",
        "violated": True,
    }
    assert evaluate_limit(0.20, 0.30) == {
        "current": 0.20,
        "limit": 0.30,
        "slack": pytest.approx(0.10),
        "position": "within",
        "violated": False,
    }
    assert evaluate_limit(0.30, 0.30) == {
        "current": 0.30,
        "limit": 0.30,
        "slack": 0.0,
        "position": "within",
        "violated": False,
    }


def test_evaluate_limit_lower_is_worse_under_within_and_at_limit() -> None:
    assert evaluate_limit(0.03, 0.05, higher_is_worse=False) == {
        "current": 0.03,
        "limit": 0.05,
        "slack": pytest.approx(-0.02),
        "position": "under",
        "violated": True,
    }
    assert evaluate_limit(0.08, 0.05, higher_is_worse=False) == {
        "current": 0.08,
        "limit": 0.05,
        "slack": pytest.approx(0.03),
        "position": "within",
        "violated": False,
    }
    assert evaluate_limit(0.05, 0.05, higher_is_worse=False)["position"] == "within"


@pytest.mark.parametrize(
    "current, limit, higher_is_worse",
    [(0.35, 0.30, True), (0.20, 0.30, True), (0.03, 0.05, False), (0.08, 0.05, False)],
)
def test_evaluate_limit_slack_sign_matches_violation(current: float, limit: float, higher_is_worse: bool) -> None:
    result = evaluate_limit(current, limit, higher_is_worse=higher_is_worse)

    assert (result["slack"] < 0) is result["violated"]


@pytest.mark.parametrize("bad", [None, math.nan, math.inf, -math.inf])
def test_evaluate_limit_rejects_invalid_current(bad: float | None) -> None:
    with pytest.raises(ValueError, match="current must be finite"):
        evaluate_limit(bad, 0.30)


@pytest.mark.parametrize("bad", [None, math.nan, math.inf, -math.inf])
def test_evaluate_limit_rejects_invalid_limit(bad: float | None) -> None:
    with pytest.raises(ValueError, match="limit must be finite"):
        evaluate_limit(0.30, bad)
```

- [ ] **Step 2: Run constraint tests and verify failure**

Run:

```bash
pytest tests/portfolio/test_constraints.py -v
```

Expected: FAIL with `ModuleNotFoundError: No module named 'ai_quant_toolkit.portfolio.constraints'`.

- [ ] **Step 3: Implement constraint primitive**

Create `src/ai_quant_toolkit/portfolio/constraints.py`:

```python
from __future__ import annotations

import math


def _finite_number(value: float, name: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be finite") from exc
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def evaluate_limit(current: float, limit: float, *, higher_is_worse: bool = True) -> dict[str, float | str | bool]:
    """Evaluate one numeric threshold and return slack, position, and violation status."""
    current_value = _finite_number(current, "current")
    limit_value = _finite_number(limit, "limit")

    if higher_is_worse:
        slack = limit_value - current_value
        violated = current_value > limit_value
        position = "over" if violated else "within"
    else:
        slack = current_value - limit_value
        violated = current_value < limit_value
        position = "under" if violated else "within"

    return {
        "current": current_value,
        "limit": limit_value,
        "slack": float(slack),
        "position": position,
        "violated": bool(violated),
    }
```

- [ ] **Step 4: Run constraint tests**

Run:

```bash
pytest tests/portfolio/test_constraints.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit constraint primitive**

Run:

```bash
git add src/ai_quant_toolkit/portfolio/constraints.py tests/portfolio/test_constraints.py
git commit -m "feat: add portfolio limit primitive"
```

---

### Task 5: Registry and Schema Wiring

**Files:**
- Modify: `src/ai_quant_toolkit/_registry.py`
- Modify: `src/ai_quant_toolkit/_primitive_schemas.py`
- Modify: `tests/test_primitive_schemas.py`
- Test: `tests/portfolio/*.py`

- [ ] **Step 1: Write failing registry/schema contract tests**

Modify `tests/test_primitive_schemas.py`.

Change `test_primitive_schemas_match_registry_and_signatures`:

```python
def test_primitive_schemas_match_registry_and_signatures() -> None:
    assert validate_primitive_schemas(REGISTRY, PRIMITIVE_SCHEMAS) == []
    assert len(PRIMITIVE_SCHEMAS) == len(REGISTRY) == 18
    assert [(schema["module"], schema["name"]) for schema in PRIMITIVE_SCHEMAS] == [
        (entry.module, entry.name) for entry in REGISTRY
    ]
```

Change `test_primitive_schema_names_follow_registry_order` expected list:

```python
    assert [schema["name"] for schema in PRIMITIVE_SCHEMAS] == [
        "simple_returns",
        "forward_returns",
        "cumulative_returns",
        "drawdown_series",
        "compute_ic_series",
        "ic_summary",
        "quantile_returns",
        "detect_future_return_factor_name",
        "lookahead_perturbation_check",
        "turnover_cost",
        "cost_sensitivity",
        "diagnose_backtest",
        "performance_summary",
        "max_drawdown",
        "concentration_ratio",
        "exposure_breakdown",
        "correlation_summary",
        "evaluate_limit",
    ]
```

Append four contract cases to `CONTRACT_CASES`:

```python
    (
        "ai_quant_toolkit.portfolio.composition",
        "concentration_ratio",
        {"weights": pd.Series([0.6, 0.4], index=["A", "B"])},
        dict,
        ["hhi", "effective_n", "top1", "top5", "top10", "count", "total_weight"],
    ),
    (
        "ai_quant_toolkit.portfolio.composition",
        "exposure_breakdown",
        {"weights": pd.Series([0.6, 0.4], index=["A", "B"]), "group_map": {"A": "Tech", "B": "Finance"}},
        pd.DataFrame,
        ["group", "weight", "count"],
    ),
    (
        "ai_quant_toolkit.portfolio.correlation",
        "correlation_summary",
        {"returns": pd.DataFrame({"A": [0.01, 0.02, 0.03], "B": [0.03, 0.02, 0.01]}), "threshold": 0.8},
        dict,
        ["correlation_matrix", "avg_abs_offdiag", "max_abs_offdiag", "high_corr_pairs", "threshold", "dropped_columns"],
    ),
    (
        "ai_quant_toolkit.portfolio.constraints",
        "evaluate_limit",
        {"current": 0.35, "limit": 0.30, "higher_is_worse": True},
        dict,
        ["current", "limit", "slack", "position", "violated"],
    ),
```

Add a dedicated portfolio wiring test:

```python
def test_portfolio_primitives_are_registered_and_schema_backed() -> None:
    expected = [
        ("ai_quant_toolkit.portfolio.composition", "concentration_ratio"),
        ("ai_quant_toolkit.portfolio.composition", "exposure_breakdown"),
        ("ai_quant_toolkit.portfolio.correlation", "correlation_summary"),
        ("ai_quant_toolkit.portfolio.constraints", "evaluate_limit"),
    ]

    registry_pairs = [(entry.module, entry.name) for entry in REGISTRY]
    schema_pairs = [(schema["module"], schema["name"]) for schema in PRIMITIVE_SCHEMAS]

    for pair in expected:
        assert pair in registry_pairs
        assert pair in schema_pairs
```

Add output schema stability tests:

```python
def test_portfolio_output_keys_match_schemas() -> None:
    cases = [
        ("concentration_ratio", {"weights": pd.Series([1.0], index=["A"])}),
        (
            "correlation_summary",
            {"returns": pd.DataFrame({"A": [0.01, 0.02], "B": [0.02, 0.01]}), "threshold": 0.8},
        ),
        ("evaluate_limit", {"current": 0.1, "limit": 0.2, "higher_is_worse": True}),
    ]

    for function_name, arguments in cases:
        schema = next(schema for schema in PRIMITIVE_SCHEMAS if schema["name"] == function_name)
        function = getattr(importlib.import_module(schema["module"]), function_name)
        result = function(**arguments)
        assert list(result) == schema["outputSchema"]["required"]
```

- [ ] **Step 2: Run schema tests and verify failure**

Run:

```bash
pytest tests/test_primitive_schemas.py -v
```

Expected: FAIL because registry has 14 entries and no portfolio schemas.

- [ ] **Step 3: Register portfolio primitives**

Modify `src/ai_quant_toolkit/_registry.py` by appending four entries after `max_drawdown`:

```python
    PrimitiveEntry("ai_quant_toolkit.portfolio.composition", "concentration_ratio"),
    PrimitiveEntry("ai_quant_toolkit.portfolio.composition", "exposure_breakdown"),
    PrimitiveEntry("ai_quant_toolkit.portfolio.correlation", "correlation_summary"),
    PrimitiveEntry("ai_quant_toolkit.portfolio.constraints", "evaluate_limit"),
```

- [ ] **Step 4: Add primitive schemas**

Modify `src/ai_quant_toolkit/_primitive_schemas.py` by appending these entries to `PRIMITIVE_SCHEMAS` in the same order as registry:

```python
    _entry(
        "ai_quant_toolkit.portfolio.composition",
        "concentration_ratio",
        "Compute long-only portfolio concentration using HHI, effective N, and top-weight sums.",
        {"weights": _parameter(SERIES, "pandas.Series: long-only normalized weights indexed by unique asset id/name.")},
        ["weights"],
        _object_output(
            "Dictionary containing portfolio concentration metrics.",
            {
                "hhi": _parameter(NUMBER, "Herfindahl-Hirschman Index computed as sum(weight squared)."),
                "effective_n": _parameter(NUMBER, "Effective number of holdings, computed as 1 / HHI."),
                "top1": _parameter(NUMBER, "Sum of the largest min(1, n) weights."),
                "top5": _parameter(NUMBER, "Sum of the largest min(5, n) weights."),
                "top10": _parameter(NUMBER, "Sum of the largest min(10, n) weights."),
                "count": _parameter(INTEGER, "Number of assets in weights, including zero-weight assets."),
                "total_weight": _parameter(NUMBER, "Actual sum of input weights after numeric coercion."),
            },
        ),
    ),
    _entry(
        "ai_quant_toolkit.portfolio.composition",
        "exposure_breakdown",
        "Compute categorical long-only portfolio exposure by summing weights within each group.",
        {
            "weights": _parameter(SERIES, "pandas.Series: long-only normalized weights indexed by unique asset id/name."),
            "group_map": _parameter({"type": "object"}, "dict or pandas.Series mapping each asset id to a string or integer group."),
        },
        ["weights", "group_map"],
        {
            "type": "object",
            "description": "pandas.DataFrame: columns group, weight, count; sorted by weight descending then group ascending.",
        },
    ),
    _entry(
        "ai_quant_toolkit.portfolio.correlation",
        "correlation_summary",
        "Summarize pairwise asset-return correlations and flag pairs above an explicit absolute threshold.",
        {
            "returns": _parameter(DATAFRAME, "pandas.DataFrame: rows are observations and columns are unique asset id/name labels."),
            "threshold": _parameter(NUMBER, "Required absolute-correlation cutoff between 0 and 1 inclusive."),
        },
        ["returns", "threshold"],
        _object_output(
            "Dictionary containing correlation matrix, off-diagonal summary metrics, flagged pairs, threshold, and dropped columns.",
            {
                "correlation_matrix": _parameter(DATAFRAME, "pandas.DataFrame: retained asset labels stringified on index and columns."),
                "avg_abs_offdiag": _parameter(NUMBER, "Average absolute off-diagonal correlation excluding NaN pairs; 0.0 when none."),
                "max_abs_offdiag": _parameter(NUMBER, "Maximum absolute off-diagonal correlation excluding NaN pairs; 0.0 when none."),
                "high_corr_pairs": _parameter(
                    {
                        "type": "array",
                        "items": _object_output(
                            "Dictionary describing one pair whose absolute correlation meets the threshold.",
                            {
                                "asset_a": _parameter(STRING, "Stringified first asset label; lexicographically <= asset_b."),
                                "asset_b": _parameter(STRING, "Stringified second asset label."),
                                "corr": _parameter(NUMBER, "Signed Pearson correlation for the pair."),
                                "abs_corr": _parameter(NUMBER, "Absolute correlation used for thresholding and sorting."),
                            },
                        ),
                    },
                    "Pairs with abs(corr) >= threshold, sorted by abs_corr descending then asset labels ascending.",
                ),
                "threshold": _parameter(NUMBER, "Input threshold after float coercion."),
                "dropped_columns": _parameter(
                    {
                        "type": "array",
                        "items": _object_output(
                            "Dictionary describing one dropped returns column.",
                            {
                                "column": _parameter(STRING, "Stringified dropped column label."),
                                "reason": _parameter(STRING, "Drop reason: all_nan or constant."),
                            },
                        ),
                    },
                    "Columns dropped before correlation because they were all-NaN or constant.",
                ),
            },
        ),
    ),
    _entry(
        "ai_quant_toolkit.portfolio.constraints",
        "evaluate_limit",
        "Evaluate one numeric threshold and return slack, position, and violation status.",
        {
            "current": _parameter(NUMBER, "Current finite numeric metric value."),
            "limit": _parameter(NUMBER, "Finite numeric threshold value."),
            "higher_is_worse": _parameter(BOOLEAN, "When true, current > limit violates; when false, current < limit violates.", default=True),
        },
        ["current", "limit"],
        _object_output(
            "Dictionary containing threshold evaluation results.",
            {
                "current": _parameter(NUMBER, "Current value after float coercion."),
                "limit": _parameter(NUMBER, "Limit value after float coercion."),
                "slack": _parameter(NUMBER, "Positive or zero when within limit; negative when violated."),
                "position": _parameter(STRING, "Position status: over, under, or within."),
                "violated": _parameter(BOOLEAN, "True when the limit is violated."),
            },
        ),
    ),
```

- [ ] **Step 5: Run schema and primitive tests**

Run:

```bash
pytest tests/portfolio tests/test_primitive_schemas.py -v
```

Expected: PASS.

- [ ] **Step 6: Commit registry and schema wiring**

Run:

```bash
git add src/ai_quant_toolkit/_registry.py src/ai_quant_toolkit/_primitive_schemas.py tests/test_primitive_schemas.py
git commit -m "feat: register portfolio primitives"
```

---

### Task 6: Build and CLI Smoke

**Files:**
- Modify: `tests/scripts/test_build_bundles.py`
- Test: build script and CLI

- [ ] **Step 1: Add real-repo build smoke test**

Append to `tests/scripts/test_build_bundles.py`:

```python
def test_real_repo_build_bundles_smoke() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/build-bundles.py"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr + result.stdout
```

If `sys` or `subprocess` is not imported at the top of the file, add imports:

```python
import subprocess
import sys
```

Use the existing repo-root constant if the file already defines one. If it does not, add:

```python
ROOT = Path(__file__).resolve().parents[2]
```

- [ ] **Step 2: Run the build smoke test**

Run:

```bash
pytest tests/scripts/test_build_bundles.py::test_real_repo_build_bundles_smoke -v
```

Expected: PASS.

- [ ] **Step 3: Run CLI primitive smoke**

Run:

```bash
python -m ai_quant_toolkit primitives list
```

Expected output includes:

```text
concentration_ratio
exposure_breakdown
correlation_summary
evaluate_limit
```

- [ ] **Step 4: Run focused test suite**

Run:

```bash
pytest tests/portfolio tests/test_primitive_schemas.py tests/test_registry.py tests/scripts/test_build_bundles.py -v
```

Expected: PASS.

- [ ] **Step 5: Inspect build-generated diffs**

Run:

```bash
git status --short
git diff -- src/ai_quant_toolkit/bundles plugins
```

Expected:

- No new portfolio vertical or agent files.
- Build script may refresh existing generated bundle files if primitive catalogs are embedded in current skills.
- If generated bundle files changed, inspect that diffs contain schema/catalog changes only.

- [ ] **Step 6: Commit build smoke test and any generated catalog diffs**

If no generated bundle files changed:

```bash
git add tests/scripts/test_build_bundles.py
git commit -m "test: add real bundle build smoke"
```

If generated bundle files changed and inspection confirms only primitive catalog/schema updates:

```bash
git add tests/scripts/test_build_bundles.py src/ai_quant_toolkit/bundles plugins
git commit -m "test: add real bundle build smoke"
```

---

### Task 7: Final Verification

**Files:**
- All files changed in Tasks 1-6

- [ ] **Step 1: Run final focused verification**

Run:

```bash
pytest tests/portfolio tests/test_primitive_schemas.py tests/test_registry.py tests/scripts/test_build_bundles.py -v
```

Expected: PASS.

- [ ] **Step 2: Run full test suite if runtime is acceptable**

Run:

```bash
pytest
```

Expected: PASS. If unrelated pre-existing failures occur, record exact failing tests and failure summaries before stopping.

- [ ] **Step 3: Verify no phase 2 files were created**

Run:

```bash
test ! -e plugins/vertical-plugins/portfolio-management
test ! -e plugins/agent-plugins/portfolio-manager
```

Expected: both commands exit 0.

- [ ] **Step 4: Review final diff**

Run:

```bash
git status --short
git diff --stat HEAD
git diff -- src/ai_quant_toolkit/portfolio src/ai_quant_toolkit/_registry.py src/ai_quant_toolkit/_primitive_schemas.py tests/portfolio tests/test_primitive_schemas.py tests/scripts/test_build_bundles.py
```

Expected:

- Only phase 1 computation-core, registry/schema, tests, and generated catalog diffs if any.
- No `portfolio-management` vertical.
- No `portfolio-manager` agent.
- No target-weight, optimization, trade, attribution, VaR, stress-test, or tail-risk implementation.

- [ ] **Step 5: Final commit if uncommitted verification-only changes remain**

If Task 6 left no uncommitted changes, skip this step. If there are verified changes:

```bash
git add <verified files>
git commit -m "test: verify portfolio primitive wiring"
```

---

## Self-Review

Spec coverage:

- Four primitive functions: Tasks 1-4.
- Registry/schema: Task 5.
- Nested list-of-dict schemas: Task 5.
- Real-repo build exit check without `assets/primitives.json` assertion: Task 6.
- CLI smoke: Task 6.
- No vertical/agent files: Tasks 6-7.
- Edge-case tests from the design spec: Tasks 1, 3, 4, and 5.

Gap scan:

- No unresolved gaps or unspecified implementation steps.
- Each code-writing step includes concrete code.
- Each verification step includes command and expected result.

Type consistency:

- Function names match the design spec and registry/schema rows.
- Output keys match schema stability tests.
- `position` is used instead of `direction`.
- `threshold` is required and has no default.
