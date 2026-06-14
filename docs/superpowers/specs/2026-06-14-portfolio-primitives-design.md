# Portfolio Primitives Phase 1 Design

Date: 2026-06-14

## Purpose

Add the deterministic calculation layer needed for the future `portfolio-check` capability. Phase 1 is computation-core only: four portfolio primitives, registry entries, primitive schemas, and tests.

This phase does not create `portfolio-management` vertical skills, `portfolio-manager` agents, or generated skill assets. Those belong to phase 2 after these primitives are implemented and verified.

## Scope

Add:

- `src/ai_quant_toolkit/portfolio/composition.py`
  - `concentration_ratio(weights)`
  - `exposure_breakdown(weights, group_map)`
- `src/ai_quant_toolkit/portfolio/correlation.py`
  - `correlation_summary(returns, threshold)`
- `src/ai_quant_toolkit/portfolio/constraints.py`
  - `evaluate_limit(current, limit, *, higher_is_worse=True)`
- `src/ai_quant_toolkit/portfolio/__init__.py`
- Four entries in `_registry.py`
- Four matching schemas in `_primitive_schemas.py`
- Unit and wiring tests under `tests/portfolio/` and existing schema/build tests

Do not add:

- `plugins/vertical-plugins/portfolio-management/`
- `plugins/agent-plugins/portfolio-manager/`
- `portfolio-check` skill files
- Optimizers, target weights, allocation engines, trading instructions, attribution, VaR, stress tests, or tail-risk engines

## Design Rationale

The first portfolio primitives must cover PRD portfolio-check facts without turning AIQT into an allocator. The selected set maps to concentration, categorical exposure, correlation, and constraint-threshold facts.

The primitives stay long-only and strict. Invalid or ambiguous portfolio inputs fail fast instead of silently changing portfolio semantics. Formatting, rounding, candidate adjustment wording, and report narration remain skill/report responsibilities.

`evaluate_limit` is included in phase 1 because PRD portfolio-check includes constraint conflicts. It stays atomic and does not become a constraint engine.

## Shared Input Rules

Weights:

- `weights` is a `pd.Series[float]` indexed by asset id/name.
- Index must be unique.
- MultiIndex is rejected.
- Values must be numeric and finite.
- Numeric object values may be coerced with `pd.to_numeric`.
- Failed numeric coercion raises `ValueError`.
- `None`, `NaN`, `inf`, and `-inf` raise `ValueError`.
- Negative weights raise `ValueError`; `-0.0` is allowed.
- Weights must be normalized: `abs(weights.sum() - 1.0) <= 1e-9`.
- Inputs inside the tolerance are not renormalized. Calculations use the provided values.
- Empty weights raise `ValueError`.

Asset ids:

- Asset id type is not restricted for `weights` and `group_map` matching.
- Asset ids must be unique where they appear as an index or DataFrame columns.
- Asset id matching in `exposure_breakdown` uses original values. `1` and `"1"` are different assets.

Numbers:

- Primitives do not round output values.
- Tests should compare floating values with approximate assertions where needed.

## `concentration_ratio`

Signature:

```python
concentration_ratio(weights: pd.Series) -> dict[str, float | int]
```

Behavior:

- Applies the shared weights rules.
- Computes HHI as `sum(weight ** 2)`.
- Computes `effective_n` as `1 / hhi`.
- `top1`, `top5`, and `top10` are sums of the largest `min(k, n)` weights.
- `count` is `len(weights)`, including zero-weight assets.
- `total_weight` is the actual input sum, not forced to `1.0`.
- Single asset returns `hhi=1.0`, `effective_n=1.0`, `top1=1.0`, `top5=1.0`, `top10=1.0`, `count=1`.
- If an internal guard observes `hhi <= 0`, raise `ValueError`.

Output keys:

- `hhi`
- `effective_n`
- `top1`
- `top5`
- `top10`
- `count`
- `total_weight`

## `exposure_breakdown`

Signature:

```python
exposure_breakdown(weights: pd.Series, group_map: dict | pd.Series) -> pd.DataFrame
```

Behavior:

- Applies the shared weights rules.
- `group_map` maps asset id to categorical group.
- `group_map` may be a `dict` or `pd.Series`.
- If `group_map` is a Series, its index must be unique and non-MultiIndex.
- Every asset in `weights.index` must have a group mapping. Missing mapping raises `ValueError`.
- Extra `group_map` entries are ignored.
- Group values may be `str` or `int`.
- Group values that are `float`, `bool`, `None`, `NaN`, or empty string raise `ValueError`.
- Group values are output as strings. Example: `1010` becomes `"1010"`.
- Group names are case-sensitive. No trim, lower-case conversion, or other normalization is performed.
- Asset ids are not coerced and do not appear in the output.
- `count` is the number of assets in the group, including zero-weight assets.

Output DataFrame:

- Columns: `group`, `weight`, `count`
- Sorted by `weight` descending, then `group` ascending.
- `weight` is the sum of weights for the group.

## `correlation_summary`

Signature:

```python
correlation_summary(returns: pd.DataFrame, threshold: float) -> dict[str, object]
```

Input rules:

- `returns` is a `pd.DataFrame` with rows as observations and columns as assets.
- `returns` must have at least one row and one column.
- Columns must be unique and non-MultiIndex.
- Values must be numeric and finite.
- Numeric object values may be coerced with `pd.to_numeric`.
- Failed numeric coercion raises `ValueError`.
- `inf` and `-inf` raise `ValueError`.
- `threshold` is required, finite, and must satisfy `0 <= threshold <= 1`.
- The function accepts returns only. It does not convert prices to returns.

Column filtering:

- All-NaN columns are dropped and recorded with reason `"all_nan"`.
- Constant columns are dropped and recorded with reason `"constant"`.
- All-NaN is `series.isna().all()`.
- Constant means at least one non-NaN value and `series.nunique(dropna=True) == 1`.
- All-NaN is checked before constant, so reasons are mutually exclusive.
- If all columns are dropped, raise `ValueError`.
- Dropped column names are stringified in output.

Correlation behavior:

- Uses pandas pairwise correlation on retained columns.
- Missing values are handled by pandas pairwise complete observations.
- If a pair has fewer than two overlapping observations, the matrix cell remains `NaN`.
- NaN off-diagonal pairs are excluded from average, maximum, and high-correlation pairs.
- No `min_periods` parameter is added in phase 1.
- Single retained asset returns a 1x1 matrix with value `1.0`.

Asset label output:

- Retained asset labels are converted to strings for `correlation_matrix` index/columns.
- `high_corr_pairs.asset_a`, `high_corr_pairs.asset_b`, and `dropped_columns.column` are strings.
- If stringification would collide, raise `ValueError`. Example: columns `[1, "1"]` are invalid.

Pair behavior:

- A high-correlation pair is any off-diagonal pair where `abs(corr) >= threshold`.
- Each pair appears once.
- `asset_a < asset_b` by string sort.
- `corr` keeps the signed correlation.
- `abs_corr` is used for thresholding and sorting.
- Sort by `abs_corr` descending, then `asset_a` ascending, then `asset_b` ascending.

Output keys:

- `correlation_matrix`: `pd.DataFrame`
- `avg_abs_offdiag`: float
- `max_abs_offdiag`: float
- `high_corr_pairs`: list of dicts with `asset_a`, `asset_b`, `corr`, `abs_corr`
- `threshold`: float
- `dropped_columns`: list of dicts with `column`, `reason`

When there are no valid off-diagonal pairs, `avg_abs_offdiag=0.0`, `max_abs_offdiag=0.0`, and `high_corr_pairs=[]`.

## `evaluate_limit`

Signature:

```python
evaluate_limit(current: float, limit: float, *, higher_is_worse: bool = True) -> dict[str, float | str | bool]
```

Behavior:

- `current` and `limit` must be finite numbers.
- `None`, `NaN`, `inf`, and `-inf` raise `ValueError`.
- Direct float comparison is used. No epsilon or hidden tolerance is applied.
- Caller is responsible for passing sanitized or rounded values when the mandate requires a tolerance.
- `higher_is_worse=True`: `current > limit` is violated.
- `higher_is_worse=False`: `current < limit` is violated.
- At-limit is within: `current == limit` is not violated.
- `position` is one of `over`, `under`, or `within`.
- `slack < 0` if and only if `violated=True`.
- The output field is `position`, not `direction`, because PRD candidate adjustment direction belongs to the skill/report layer.

Output keys:

- `current`
- `limit`
- `slack`
- `position`
- `violated`

This primitive does not include constraint type, scope, suggested weights, target allocation, or adjustment instructions.

## Schema Design

Four schemas are added to `_primitive_schemas.py` and must match registry order.

Nested list-of-dict outputs use existing schema support:

- `high_corr_pairs` uses `{"type": "array", "items": _object_output(...)}`
- `dropped_columns` uses `{"type": "array", "items": _object_output(...)}`

No schema validator changes are needed. Existing recursive validation covers array items when `items.type == "object"`.

The schema required keys must match actual output keys for object outputs.

## Registry Design

Add these entries to `_registry.py`:

- `PrimitiveEntry("ai_quant_toolkit.portfolio.composition", "concentration_ratio")`
- `PrimitiveEntry("ai_quant_toolkit.portfolio.composition", "exposure_breakdown")`
- `PrimitiveEntry("ai_quant_toolkit.portfolio.correlation", "correlation_summary")`
- `PrimitiveEntry("ai_quant_toolkit.portfolio.constraints", "evaluate_limit")`

## Testing

Unit tests cover:

- negative weights raise
- NaN, None, and inf weights raise
- non-numeric weights raise
- object numeric weights coerce
- empty weights raise
- unnormalized weights raise
- zero-weight assets are allowed and counted
- single-asset concentration output
- duplicated weights index raises
- weights MultiIndex raises
- missing group mapping raises
- extra group mapping is ignored
- group int code outputs string
- group float, bool, None, NaN, and empty string raise
- mixed int/string groups sort deterministically
- group_map Series duplicate index raises
- returns empty DataFrame raises
- returns with columns but no rows raises
- returns duplicate columns raises
- returns MultiIndex columns raises
- returns non-numeric values raise unless safely numeric-coercible
- returns inf raises
- all-NaN columns are dropped and recorded
- constant columns are dropped and recorded
- all columns dropped raises
- single retained asset returns 1x1 matrix and empty pairs
- two assets produce one pair
- insufficient overlap leaves NaN matrix cells and empty pair stats
- threshold equality counts as high correlation
- high-correlation pairs are unique, signed, sorted, and string-labeled
- stringified asset label collisions raise
- `evaluate_limit` covers over, under, within, at-limit, both modes, and invalid numeric inputs
- `slack < 0` if and only if `violated=True`

Wiring tests cover:

- `REGISTRY` contains four `ai_quant_toolkit.portfolio.*` entries.
- `PRIMITIVE_SCHEMAS` contains matching schemas.
- `validate_primitive_schemas(REGISTRY, PRIMITIVE_SCHEMAS) == []`.
- `python scripts/build-bundles.py` exits successfully for the real repo.
- Optional CLI smoke: `python -m ai_quant_toolkit primitives list` includes all four primitive names.

Phase 1 tests do not assert generated `assets/primitives.json`, because no portfolio skill exists yet. Skill asset assertions belong to phase 2.

## Phase 1 Completion Criteria

- Four primitive functions exist and have docstrings.
- Four registry entries exist.
- Four schemas exist and validate.
- Unit tests pass for all locked edge cases.
- Real-repo bundle build exits successfully.
- No portfolio vertical or agent files are created.

## Phase 2 Boundary

Phase 2 may add `portfolio-management` vertical skills and `portfolio-manager` agent files. That phase can use the four primitives to build `portfolio-check`, including constraint-conflict reporting and "portfolio plan insufficient" failure reports.

Phase 2 must still avoid target weights, optimization, buy/sell instructions, order placement, performance attribution, pair trading, VaR, stress tests, and return promises.
