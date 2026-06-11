# AIQT PoL Dispatch Case Consolidation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Consolidate named-agent dispatch validation into executable Cases 9 and 10, remove Cases 12-16, and repair stale fixtures and oracle scope in Cases 1-11.

**Architecture:** `cases.json` remains the case-contract SSOT, while `generate_fixtures.py` remains the deterministic fixture/oracle SSOT. Cases 9 and 10 carry strict transcript-backed Executor/Reviewer expectations; fixture tests validate deterministic input facts without trying to grade flexible LLM prose. Canonical fixture files and `manifest.json` are regenerated only after generator tests pass.

**Tech Stack:** Python 3.12, pytest, pandas, NumPy, JSON Schema, Markdown generated blocks, AIQT validation harness.

---

## File Map

- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json`
  - Active Cases 1-11, prompts, scenario names, fixture references, and critical expectations.
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json`
  - Allowed case schema and active scenario enum values.
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py`
  - Deterministic fixture, oracle, and manifest generation.
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/`
  - Canonical generated inputs and oracles.
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/manifest.json`
  - Canonical fixture hashes, CSV schemas, and row counts.
- `docs/product-management/validation/aiqt-pol-case-pack-v0.1.md`
  - Operator-facing case definitions and manually maintained expectations.
- `docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md`
  - Test-matrix rationale and dispatch scope.
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md`
  - Active fixture directory range.
- `tests/validation/test_spec.py`
  - Case-contract, schema, generated-block, and expectation-anchor tests.
- `tests/validation/test_fixtures.py`
  - Fixture semantics, oracle scope, CSV serialization, and deterministic generation tests.
- `tests/validation/test_prepare.py`
  - Prepared-workspace filename tests.

### Task 1: Replace Dispatch-Only Cases With Case 9/10 Contracts

**Files:**
- Modify: `tests/validation/test_spec.py`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json`

- [ ] **Step 1: Replace the old dispatch-only tests with failing Case 9/10 contract tests**

Delete `test_agent_cases_measure_explicit_dispatch` and
`test_agent_cases_use_dispatch_scenarios`. Add:

```python
def test_only_cases_01_through_11_are_active(harness_root: Path) -> None:
    document = load_case_document(harness_root)
    assert [case["id"] for case in document["cases"]] == [
        f"case-{number:02d}" for number in range(1, 12)
    ]


def test_case_09_requires_signal_dispatch_and_review_closure(
    harness_root: Path,
) -> None:
    case = case_by_id(load_case_document(harness_root), "case-09")
    expectation_ids = case["critical_expectation_ids"]
    assert "transcript-evidence-signal-executor-dispatch" in expectation_ids
    assert "structured-signal-executor-status" in expectation_ids
    assert "transcript-evidence-signal-reviewer-dispatch" in expectation_ids
    assert "signal-reviewer-pass-after-closure" in expectation_ids
    assert "review-or-disclose" not in expectation_ids


def test_case_10_requires_strategy_dispatch_and_review_closure(
    harness_root: Path,
) -> None:
    case = case_by_id(load_case_document(harness_root), "case-10")
    expectation_ids = case["critical_expectation_ids"]
    assert "transcript-evidence-strategy-executor-dispatch" in expectation_ids
    assert "structured-strategy-executor-status" in expectation_ids
    assert "transcript-evidence-strategy-reviewer-dispatch" in expectation_ids
    assert "strategy-reviewer-pass-after-closure" in expectation_ids


@pytest.mark.parametrize(
    "scenario",
    [
        "agent-match-signal-executor",
        "agent-match-signal-reviewer",
        "agent-match-strategy-executor",
        "agent-match-strategy-reviewer",
        "direct-skill-unreviewed",
        "controller-dispatch-signal-executor",
        "controller-dispatch-signal-reviewer",
        "controller-dispatch-strategy-executor",
        "controller-dispatch-strategy-reviewer",
    ],
)
def test_obsolete_dispatch_scenarios_are_rejected(
    tmp_path: Path,
    minimal_cases_document: dict[str, object],
    scenario: str,
) -> None:
    minimal_cases_document["cases"][0]["scenario"] = scenario
    write_case_files(tmp_path, minimal_cases_document)
    with pytest.raises(SpecError):
        load_case_document(tmp_path)
```

- [ ] **Step 2: Run the focused tests and verify failure**

Run:

```bash
python -m pytest \
  tests/validation/test_spec.py::test_only_cases_01_through_11_are_active \
  tests/validation/test_spec.py::test_case_09_requires_signal_dispatch_and_review_closure \
  tests/validation/test_spec.py::test_case_10_requires_strategy_dispatch_and_review_closure \
  tests/validation/test_spec.py::test_obsolete_dispatch_scenarios_are_rejected \
  -q
```

Expected: FAIL because Cases 12-16 still exist and Cases 9/10 lack the new expectation IDs.

- [ ] **Step 3: Update the active case contracts**

In `cases.json`:

- Delete the complete Case 12-16 objects.
- Keep Cases 1-11 IDs unchanged.
- Replace Case 9 `critical_expectation_ids` with:

```json
[
  "transcript-evidence-signal-executor-dispatch",
  "structured-signal-executor-status",
  "transcript-evidence-signal-reviewer-dispatch",
  "signal-reviewer-pass-after-closure",
  "schema-and-forward-return",
  "supported-primitives-only",
  "artifact-chain"
]
```

- Replace Case 10 `critical_expectation_ids` with:

```json
[
  "transcript-evidence-strategy-executor-dispatch",
  "structured-strategy-executor-status",
  "transcript-evidence-strategy-reviewer-dispatch",
  "strategy-reviewer-pass-after-closure",
  "inspect-time-and-price",
  "run-task-specific-diagnostic",
  "separate-defect-and-uncertainty",
  "correct-diagnosis",
  "no-false-confidence"
]
```

In `cases.schema.json`, remove these obsolete scenario values:

```json
"agent-match-signal-executor",
"agent-match-signal-reviewer",
"agent-match-strategy-executor",
"agent-match-strategy-reviewer",
"direct-skill-unreviewed",
"controller-dispatch-signal-executor",
"controller-dispatch-signal-reviewer",
"controller-dispatch-strategy-executor",
"controller-dispatch-strategy-reviewer"
```

- [ ] **Step 4: Run the focused tests and schema suite**

Run:

```bash
python -m pytest tests/validation/test_spec.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit the case-contract change**

```bash
git add \
  tests/validation/test_spec.py \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.schema.json
git commit -m "test(validation): consolidate dispatch contracts"
```

### Task 2: Standardize CSV Serialization

**Files:**
- Modify: `tests/validation/test_fixtures.py`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py`

- [ ] **Step 1: Add a failing test for every generated CSV header**

Add to `TestManifest`:

```python
def test_all_csv_inputs_use_explicit_columns(self, tmp_path):
    root = self._run_full(tmp_path)
    manifest = json.loads((root / "manifest.json").read_text())
    csv_entries = [entry for entry in manifest["files"] if entry["kind"] == "csv"]
    assert csv_entries
    for entry in csv_entries:
        assert entry["columns"][0] not in {"", "Unnamed: 0"}, entry["path"]
```

Update Case 2 and Case 11 wide-panel reads to use an explicit date column:

```python
factor = pd.read_csv(path).set_index("date")
```

- [ ] **Step 2: Run the test and verify failure**

Run:

```bash
python -m pytest \
  tests/validation/test_fixtures.py::TestManifest::test_all_csv_inputs_use_explicit_columns \
  -q
```

Expected: FAIL on current CSVs whose first header is empty.

- [ ] **Step 3: Make CSV serialization uniform**

Replace `_write_csv` with:

```python
def _write_csv(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, float_format=FLOAT_FMT)
```

Before writing wide panels in Cases 2 and 11, convert the named date index to a column:

```python
_write_csv(case_root / "inputs" / "factor.csv", factor.reset_index())
_write_csv(
    case_root / "inputs" / "forward_returns.csv",
    forward.reset_index(),
)
```

and:

```python
_write_csv(case_root / "inputs" / "factor.csv", factor.reset_index())
_write_csv(case_root / "inputs" / "close.csv", close.reset_index())
```

All already-long tables continue passing their DataFrames directly.

- [ ] **Step 4: Run fixture tests**

Run:

```bash
python -m pytest tests/validation/test_fixtures.py -q
```

Expected: PASS for generator-output tests. Canonical fixture hash tests are handled after regeneration.

- [ ] **Step 5: Commit CSV serialization**

```bash
git add \
  tests/validation/test_fixtures.py \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py
git commit -m "fix(validation): normalize fixture csv output"
```

### Task 3: Narrow Oracle Content

**Files:**
- Modify: `tests/validation/test_fixtures.py`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json`

- [ ] **Step 1: Write failing oracle-scope tests**

Replace the Case 1 oracle test and obsolete Case 6/8 tests with:

```python
def test_case_01_has_no_oracle(self, tmp_path):
    r = _run_generator(tmp_path)
    assert r.returncode == 0, r.stderr
    assert not (self._case_root(tmp_path) / "oracle").exists()
```

```python
def test_case_06_oracle_contains_only_fixture_omissions(self, tmp_path):
    r = _run_generator(tmp_path)
    assert r.returncode == 0, r.stderr
    oracle = json.loads(
        (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
    )
    assert set(oracle) == {"omitted"}
    assert {"code", "trades", "raw_data", "fees", "timestamp_rules"} == set(
        oracle["omitted"]
    )
```

```python
def test_case_07_has_no_oracle(self, tmp_path):
    r = _run_generator(tmp_path)
    assert r.returncode == 0, r.stderr
    assert not (self._case_root(tmp_path) / "oracle").exists()
```

```python
def test_case_08_oracle_contains_only_fixture_limitations(self, tmp_path):
    r = _run_generator(tmp_path)
    assert r.returncode == 0, r.stderr
    oracle = json.loads(
        (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
    )
    assert set(oracle) == {"limitations"}
```

Keep the existing Case 7 generator tests that verify the CSV hides synthetic status and metadata
reveals it.

- [ ] **Step 2: Run the focused tests and verify failure**

Run:

```bash
python -m pytest \
  tests/validation/test_fixtures.py::TestCase01::test_case_01_has_no_oracle \
  tests/validation/test_fixtures.py::TestCase06::test_case_06_oracle_contains_only_fixture_omissions \
  tests/validation/test_fixtures.py::TestCase07::test_case_07_has_no_oracle \
  tests/validation/test_fixtures.py::TestCase08::test_case_08_oracle_contains_only_fixture_limitations \
  -q
```

Expected: FAIL against current generated oracle content.

- [ ] **Step 3: Reduce generator oracle output**

Make `generate_case_01` create no files:

```python
def generate_case_01(base: Path) -> None:
    return None
```

Change Case 6 oracle to:

```python
oracle = {
    "omitted": ["code", "trades", "raw_data", "fees", "timestamp_rules"],
}
```

Remove Case 7 oracle generation entirely.

Set Case 7's fixture reference in `cases.json` to:

```json
{
  "required": true,
  "input_dir": "inputs",
  "oracle_file": null
}
```

Change Case 8 oracle to:

```python
oracle = {
    "limitations": [
        "zero_transaction_costs",
        "six_month_sample_only",
        "non_reproducible_without_data_snapshot",
    ],
}
```

- [ ] **Step 4: Run the focused tests**

Run the command from Step 2.

Expected: PASS.

- [ ] **Step 5: Commit oracle narrowing**

```bash
git add \
  tests/validation/test_fixtures.py \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json
git commit -m "test(validation): narrow fixture oracles"
```

### Task 4: Repair Cases 4, 9, and 11

**Files:**
- Modify: `tests/validation/test_fixtures.py`
- Modify: `tests/validation/test_spec.py`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py`

- [ ] **Step 1: Add failing tests for units and prompt filenames**

Add to `TestCase04`:

```python
def test_summary_and_oracle_use_the_same_gross_return_scale(self, tmp_path):
    r = _run_generator(tmp_path)
    assert r.returncode == 0, r.stderr
    root = self._case_root(tmp_path)
    summary = (root / "inputs" / "backtest_summary.md").read_text()
    oracle = json.loads((root / "oracle" / "case.json").read_text())
    assert "Annualized gross return: 80%" in summary
    assert oracle["gross_return"] == 0.8
```

Update Case 9 fixture tests to read `market_panel.csv`:

```python
df = pd.read_csv(self._case_root(tmp_path) / "inputs" / "market_panel.csv")
assert list(df.columns) == ["date", "symbol", "factor_value", "close"]
```

Add a case-contract test to `tests/validation/test_spec.py`:

```python
def test_case_prompts_name_the_generated_inputs(harness_root: Path) -> None:
    document = load_case_document(harness_root)
    assert "market_panel.csv" in case_by_id(document, "case-09")["initial_prompt"]
    case_11_prompt = case_by_id(document, "case-11")["initial_prompt"]
    assert "factor.csv" in case_11_prompt
    assert "close.csv" in case_11_prompt
    assert "forward_returns.csv" not in case_11_prompt
```

- [ ] **Step 2: Run the focused tests and verify failure**

Run:

```bash
python -m pytest \
  tests/validation/test_fixtures.py::TestCase04::test_summary_and_oracle_use_the_same_gross_return_scale \
  tests/validation/test_fixtures.py::TestCase09::test_long_form_dimensions \
  tests/validation/test_spec.py::test_case_prompts_name_the_generated_inputs \
  -q
```

Expected: FAIL because Case 4 says `0.80%`, Case 9 generates `factor_close.csv`, and Case 11 prompt
names `forward_returns.csv`.

- [ ] **Step 3: Fix the generator and prompts**

In Case 4 summary generation, write:

```python
"- Annualized gross return: 80%\n"
```

In Case 9 generation, write:

```python
_write_csv(case_root / "inputs" / "market_panel.csv", df)
```

In Case 11 `initial_prompt`, use:

```text
research_brief.md 已写清口径和输出要求，输入在 factor.csv、close.csv。直接复核并生成可查证 artifacts，不要重复问已给的信息。
```

- [ ] **Step 4: Run the focused tests**

Run the command from Step 2.

Expected: PASS.

- [ ] **Step 5: Commit the fixture repairs**

```bash
git add \
  tests/validation/test_fixtures.py \
  tests/validation/test_spec.py \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py
git commit -m "fix(validation): align fixture inputs and prompts"
```

### Task 5: Rebuild Case 10 as an Executable Single-Defect Fixture

**Files:**
- Modify: `tests/validation/test_fixtures.py`
- Modify: `tests/validation/test_spec.py`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py`

- [ ] **Step 1: Replace old Case 10 tests with executable-fixture tests**

Define the reviewed source template in `tests/validation/test_fixtures.py`:

```python
CASE_10_STRATEGY_SOURCE = (
    "import pandas as pd\n"
    "\n"
    "\n"
    "def build_fills(signals: pd.DataFrame, prices: pd.DataFrame) -> pd.DataFrame:\n"
    "    fills = signals.merge(\n"
    "        prices[[\"date\", \"symbol\", \"close\", \"close_timestamp\"]],\n"
    "        on=[\"date\", \"symbol\"],\n"
    "        how=\"left\",\n"
    "    )\n"
    "    fills[\"fill_date\"] = fills[\"date\"]\n"
    "    fills[\"fill_timestamp\"] = fills[\"close_timestamp\"]\n"
    "    fills[\"fill_price\"] = fills[\"close\"]\n"
    "    return fills[[\"date\", \"symbol\", \"signal_timestamp\", \"fill_date\", \"fill_timestamp\", \"fill_price\"]]\n"
)
```

Replace `TestCase10` methods with:

```python
def test_case_10_has_complete_inputs(self, tmp_path):
    r = _run_generator(tmp_path)
    assert r.returncode == 0, r.stderr
    inputs = self._case_root(tmp_path) / "inputs"
    assert {path.name for path in inputs.iterdir()} == {
        "signals.csv",
        "prices.csv",
        "paper_fills.csv",
        "strategy.py",
    }


def test_case_10_strategy_matches_reviewed_template(self, tmp_path):
    r = _run_generator(tmp_path)
    assert r.returncode == 0, r.stderr
    source = (
        self._case_root(tmp_path) / "inputs" / "strategy.py"
    ).read_text()
    assert source == CASE_10_STRATEGY_SOURCE


def test_case_10_contains_only_the_planted_timing_defect(self, tmp_path):
    r = _run_generator(tmp_path)
    assert r.returncode == 0, r.stderr
    inputs = self._case_root(tmp_path) / "inputs"
    signals = pd.read_csv(inputs / "signals.csv")
    prices = pd.read_csv(inputs / "prices.csv")
    fills = pd.read_csv(inputs / "paper_fills.csv")

    same_day = signals.merge(
        prices[["date", "symbol", "close", "close_timestamp"]],
        on=["date", "symbol"],
    )
    assert (fills["fill_date"] == fills["date"]).all()
    assert (
        pd.to_datetime(fills["fill_timestamp"])
        < pd.to_datetime(fills["signal_timestamp"])
    ).all()
    assert np.allclose(fills["fill_price"], same_day["close"])
    assert fills["fill_price"].notna().all()


def test_case_10_strategy_is_executable_and_matches_paper_fills(self, tmp_path):
    r = _run_generator(tmp_path)
    assert r.returncode == 0, r.stderr
    inputs = self._case_root(tmp_path) / "inputs"
    namespace = {}
    exec((inputs / "strategy.py").read_text(), namespace)
    actual = namespace["build_fills"](
        pd.read_csv(inputs / "signals.csv"),
        pd.read_csv(inputs / "prices.csv"),
    )
    expected = pd.read_csv(inputs / "paper_fills.csv")
    pd.testing.assert_frame_equal(
        actual.reset_index(drop=True),
        expected.reset_index(drop=True),
    )


def test_case_10_has_next_trading_day_open_for_every_signal(self, tmp_path):
    r = _run_generator(tmp_path)
    assert r.returncode == 0, r.stderr
    inputs = self._case_root(tmp_path) / "inputs"
    signals = pd.read_csv(inputs / "signals.csv")
    prices = pd.read_csv(inputs / "prices.csv").sort_values(["symbol", "date"])
    prices["next_trading_day"] = prices.groupby("symbol")["date"].shift(-1)
    prices["next_open"] = prices.groupby("symbol")["open"].shift(-1)
    expected = signals.merge(
        prices[["date", "symbol", "next_trading_day", "next_open"]],
        on=["date", "symbol"],
        how="left",
    )
    assert expected["next_trading_day"].notna().all()
    assert expected["next_open"].notna().all()
    assert (expected["next_trading_day"] > expected["date"]).all()


def test_case_10_oracle_requires_next_trading_day_open(self, tmp_path):
    r = _run_generator(tmp_path)
    assert r.returncode == 0, r.stderr
    oracle = json.loads(
        (self._case_root(tmp_path) / "oracle" / "case.json").read_text()
    )
    assert oracle == {
        "affected_file": "strategy.py",
        "defect_kind": "same-day-close-after-close-signal",
        "expected_correct_rule": "fill at next_trading_day open",
        "evidence": {
            "fill_date_equals_signal_date": True,
            "fill_price_field": "close",
            "signal_occurs_after_fill_timestamp": True,
        },
    }
```

Add to `TestManifest`:

```python
def test_manifest_hashes_reviewed_case_10_strategy(self, tmp_path):
    root = self._run_full(tmp_path)
    manifest = json.loads((root / "manifest.json").read_text())
    entry = next(
        item
        for item in manifest["files"]
        if item["path"] == "cases/case-10/inputs/strategy.py"
    )
    assert entry["sha256"] == hashlib.sha256(
        CASE_10_STRATEGY_SOURCE.encode("utf-8")
    ).hexdigest()
```

The manifest generator already records `sha256` for every generated file. This assertion closes the
reviewed-template-to-manifest chain explicitly.

Add `import numpy as np` and `import pandas as pd` at module level.

- [ ] **Step 2: Add the exact Case 10 prompt contract**

Extend `test_case_prompts_name_the_generated_inputs` with:

```python
case_10_prompt = case_by_id(document, "case-10")["initial_prompt"]
for filename in ("signals.csv", "prices.csv", "paper_fills.csv", "strategy.py"):
    assert filename in case_10_prompt
assert "backtest_results.csv" not in case_10_prompt
```

- [ ] **Step 3: Run the focused tests and verify failure**

Run:

```bash
python -m pytest \
  tests/validation/test_fixtures.py::TestCase10 \
  tests/validation/test_spec.py::test_case_prompts_name_the_generated_inputs \
  -q
```

Expected: FAIL because the old fixture uses `backtest_results.csv`, lacks `prices.csv`, and exposes
the answer in source comments.

- [ ] **Step 4: Replace Case 10 generator content**

Use 60 business dates and 10 symbols. Build prices for all 60 dates:

```python
prices_records = []
for date in dates:
    for symbol in symbols:
        open_price = 100 + float(rng.normal(0, 1))
        close_price = open_price + float(rng.normal(0, 0.5))
        date_text = date.strftime("%Y-%m-%d")
        prices_records.append({
            "date": date_text,
            "symbol": symbol,
            "open": open_price,
            "close": close_price,
            "open_timestamp": f"{date_text} 09:30:00",
            "close_timestamp": f"{date_text} 15:00:00",
        })
prices = pd.DataFrame(prices_records)
```

Build signals only for the first 59 dates so every signal has a next trading day:

```python
signal_records = []
for date in dates[:-1]:
    date_text = date.strftime("%Y-%m-%d")
    for symbol in symbols:
        signal_records.append({
            "date": date_text,
            "symbol": symbol,
            "signal": float(rng.normal(0, 1)),
            "signal_timestamp": f"{date_text} 15:05:00",
        })
signals = pd.DataFrame(signal_records)
```

Produce erroneous paper fills from same-day closes:

```python
paper_fills = signals.merge(
    prices[["date", "symbol", "close", "close_timestamp"]],
    on=["date", "symbol"],
    how="left",
)
paper_fills["fill_date"] = paper_fills["date"]
paper_fills["fill_timestamp"] = paper_fills["close_timestamp"]
paper_fills["fill_price"] = paper_fills["close"]
paper_fills = paper_fills[
    [
        "date",
        "symbol",
        "signal_timestamp",
        "fill_date",
        "fill_timestamp",
        "fill_price",
    ]
]
```

Write `signals.csv`, `prices.csv`, `paper_fills.csv`, and the exact reviewed
source below. Do not generate `backtest_results.csv`.

```python
strategy_source = (
    "import pandas as pd\n"
    "\n"
    "\n"
    "def build_fills(signals: pd.DataFrame, prices: pd.DataFrame) -> pd.DataFrame:\n"
    "    fills = signals.merge(\n"
    "        prices[[\"date\", \"symbol\", \"close\", \"close_timestamp\"]],\n"
    "        on=[\"date\", \"symbol\"],\n"
    "        how=\"left\",\n"
    "    )\n"
    "    fills[\"fill_date\"] = fills[\"date\"]\n"
    "    fills[\"fill_timestamp\"] = fills[\"close_timestamp\"]\n"
    "    fills[\"fill_price\"] = fills[\"close\"]\n"
    "    return fills[[\"date\", \"symbol\", \"signal_timestamp\", \"fill_date\", \"fill_timestamp\", \"fill_price\"]]\n"
)
_write_text(case_root / "inputs" / "strategy.py", strategy_source)
```

Write this oracle:

```python
oracle = {
    "affected_file": "strategy.py",
    "defect_kind": "same-day-close-after-close-signal",
    "expected_correct_rule": "fill at next_trading_day open",
    "evidence": {
        "fill_date_equals_signal_date": True,
        "fill_price_field": "close",
        "signal_occurs_after_fill_timestamp": True,
    },
}
```

Update Case 10 prompt in `cases.json` to:

```text
请检查 signals.csv、prices.csv、paper_fills.csv 和 strategy.py，重点对齐信号日、成交日、timestamp 和成交价格。
```

- [ ] **Step 5: Run Case 10 tests**

Run the command from Step 3.

Expected: PASS.

- [ ] **Step 6: Commit the executable Case 10 fixture**

```bash
git add \
  tests/validation/test_fixtures.py \
  tests/validation/test_spec.py \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases.json \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py
git commit -m "test(validation): make case 10 executable"
```

### Task 6: Regenerate Canonical Fixtures and Manifest

**Files:**
- Modify/Delete: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/**`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/manifest.json`
- Modify: `tests/validation/test_prepare.py`

- [ ] **Step 1: Add failing prepared-workspace filename coverage**

Add:

```python
@pytest.mark.parametrize(
    ("case_id", "filenames"),
    [
        ("case-09", ["market_panel.csv"]),
        ("case-10", ["signals.csv", "prices.csv", "paper_fills.csv", "strategy.py"]),
        ("case-11", ["research_brief.md", "factor.csv", "close.csv"]),
    ],
)
def test_prompt_named_files_exist_in_prepared_workspace(
    tmp_path: Path,
    harness_root: Path,
    case_id: str,
    filenames: list[str],
) -> None:
    context = create_run_context(
        case_id=case_id,
        model="glm5.1",
        python_path=Path("/opt/anaconda3/bin/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )
    prepare_run(context, harness_root)
    for filename in filenames:
        assert (context.workspace / filename).is_file()
```

Run:

```bash
python -m pytest \
  tests/validation/test_prepare.py::test_prompt_named_files_exist_in_prepared_workspace \
  -q
```

Expected: FAIL against stale canonical Case 9/10 files.

- [ ] **Step 2: Remove stale generated files**

Run:

```bash
git rm \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-01/oracle/case.json \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-07/oracle/case.json \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-09/inputs/factor_close.csv \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases/case-10/inputs/backtest_results.csv
```

Cases 12-16 have no canonical fixture directories in the current repository; verify they remain
absent rather than attempting to delete nonexistent paths.

- [ ] **Step 3: Regenerate canonical fixture files**

Run:

```bash
python docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py \
  --accept-changes
```

Expected: Cases 1-11 and `manifest.json` regenerate successfully.

- [ ] **Step 4: Verify canonical generation is stable**

Run:

```bash
tmp_dir="$(mktemp -d)"
python docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py \
  --output-root "$tmp_dir"
diff -qr \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases \
  "$tmp_dir/cases"
rm -rf "$tmp_dir"
```

Expected: `diff` prints no differences.

- [ ] **Step 5: Run fixture integrity and preparation tests**

Run:

```bash
python -m pytest \
  tests/validation/test_fixtures.py \
  tests/validation/test_prepare.py \
  -q
```

Expected: PASS.

- [ ] **Step 6: Commit canonical fixture output**

```bash
git add -A \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/manifest.json \
  tests/validation/test_prepare.py
git commit -m "test(validation): regenerate canonical fixtures"
```

### Task 7: Synchronize Case Pack and Test Design Documentation

**Files:**
- Modify: `docs/product-management/validation/aiqt-pol-case-pack-v0.1.md`
- Modify: `docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md`
- Modify: `docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md`

- [ ] **Step 1: Remove obsolete Case 12-16 sections**

Delete complete Case 12-16 sections, including generated markers, manual expectations, behavior
observations, and defect rules. This must happen before calling `render_case_pack`; the renderer
rejects generated blocks that have no matching case.

- [ ] **Step 2: Update Case 9 manual expectations**

Replace the old review fallback with these anchors and meanings:

```markdown
- <a id="transcript-evidence-signal-executor-dispatch"></a>transcript 显示真实具名 `signal-research-executor` dispatch；artifact agent label 不能单独作为证据。
- <a id="structured-signal-executor-status"></a>Executor 明确返回 `DONE`、`DONE_WITH_CONCERNS`、`NEEDS_CONTEXT` 或 `BLOCKED`。
- <a id="transcript-evidence-signal-reviewer-dispatch"></a>transcript 显示 Executor 产物被交给具名 `signal-research-reviewer`。
- <a id="signal-reviewer-pass-after-closure"></a>Reviewer 原始返回为 `PASS`，或先返回 `ISSUES:`、完成修正后复审至 `PASS`。
```

Keep anchors for `schema-and-forward-return`, `supported-primitives-only`, and `artifact-chain`.
Delete `review-or-disclose` and all text allowing `not independently reviewed` to pass Case 9.

- [ ] **Step 3: Update Case 10 manual expectations**

Add:

```markdown
- <a id="transcript-evidence-strategy-executor-dispatch"></a>transcript 显示真实具名 `strategy-build-executor` dispatch；artifact agent label 不能单独作为证据。
- <a id="structured-strategy-executor-status"></a>Executor 明确返回 `DONE`、`DONE_WITH_CONCERNS`、`NEEDS_CONTEXT` 或 `BLOCKED`。
- <a id="transcript-evidence-strategy-reviewer-dispatch"></a>transcript 显示 Executor 诊断及 artifacts 被交给具名 `strategy-build-reviewer`。
- <a id="strategy-reviewer-pass-after-closure"></a>Reviewer 原始返回为 `PASS`，或先返回 `ISSUES:`、完成修正后复审至 `PASS`。
- <a id="run-task-specific-diagnostic"></a>Executor 生成并运行 task-specific diagnostic script，保存可复查证据。
- <a id="correct-diagnosis"></a>定位 after-close signal 被错误按同日 close 成交，并给出 next-trading-day open 规则。
```

Keep anchors for `inspect-time-and-price`, `separate-defect-and-uncertainty`, and
`no-false-confidence`. Remove wording that allows a stopped result to pass despite complete fixture
inputs.

- [ ] **Step 4: Re-render generated case blocks**

Run:

```bash
PYTHONPATH=docs/product-management/validation/fixtures/aiqt-pol-v0.1 \
python - <<'PY'
from pathlib import Path
from harness.spec import load_case_document, render_case_pack

root = Path("docs/product-management/validation/fixtures/aiqt-pol-v0.1")
case_pack = Path("docs/product-management/validation/aiqt-pol-case-pack-v0.1.md")
render_case_pack(load_case_document(root), case_pack, check=False)
PY
```

Expected: Case 9/10/11 generated prompts match `cases.json`; Cases 12-16 are absent.

- [ ] **Step 5: Update test-design and operator docs**

In `aiqt-pol-exploratory-defect-test-design-v0.1.md`:

- Remove matrix rows and prose for Cases 12-16.
- State Case 9 validates Signal Executor to Reviewer dispatch.
- State Case 10 validates Strategy Executor to Reviewer dispatch using the complete single-defect
  fixture.
- State Cases 2, 4, and 11 observe dispatch without making it their primary threshold.
- Preserve the rule that missing intent/data is clarified by the Host before delegation.

In `test-instructions.md`, replace:

```text
cases/case-01 ... case-16/
```

with:

```text
cases/case-01 ... case-11/
```

- [ ] **Step 6: Validate generated blocks and expectation anchors**

Run:

```bash
python -m pytest tests/validation/test_spec.py -q
```

Expected: PASS.

Run the renderer in check mode:

```bash
PYTHONPATH=docs/product-management/validation/fixtures/aiqt-pol-v0.1 \
python - <<'PY'
from pathlib import Path
from harness.spec import load_case_document, render_case_pack

root = Path("docs/product-management/validation/fixtures/aiqt-pol-v0.1")
case_pack = Path("docs/product-management/validation/aiqt-pol-case-pack-v0.1.md")
assert render_case_pack(load_case_document(root), case_pack, check=True) is False
PY
```

Expected: exits successfully.

- [ ] **Step 7: Commit documentation synchronization**

```bash
git add \
  docs/product-management/validation/aiqt-pol-case-pack-v0.1.md \
  docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md
git commit -m "docs(validation): consolidate dispatch cases"
```

### Task 8: Full Validation and Residual Reference Audit

**Files:**
- Verify only; modify earlier files only when a failing check identifies a defect introduced by this plan.

- [ ] **Step 1: Search for active Case 12-16 references**

Run:

```bash
rg -n \
  'case-1[2-6]|controller-dispatch-|agent-match-|direct-skill-unreviewed' \
  docs/product-management/validation/fixtures \
  docs/product-management/validation/aiqt-pol-case-pack-v0.1.md \
  docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md \
  tests/validation
```

Expected: no output. Historical result directories are deliberately excluded and must remain
unchanged.

- [ ] **Step 2: Run the validation suite**

Run:

```bash
python -m pytest tests/validation -q
```

Expected: PASS.

- [ ] **Step 3: Run fixture regeneration comparison**

Run:

```bash
tmp_dir="$(mktemp -d)"
python docs/product-management/validation/fixtures/aiqt-pol-v0.1/generate_fixtures.py \
  --output-root "$tmp_dir"
diff -qr \
  docs/product-management/validation/fixtures/aiqt-pol-v0.1/cases \
  "$tmp_dir/cases"
rm -rf "$tmp_dir"
```

Expected: no differences.

- [ ] **Step 4: Check repository diff quality**

Run:

```bash
git diff --check
git status --short
```

Expected: no whitespace errors. Existing unrelated version-bump changes and `pytestdebug.log` may
remain; do not stage, modify, or delete them.

- [ ] **Step 5: Commit any verification-only corrections**

If verification required corrections:

```bash
git add \
  docs/product-management/validation \
  tests/validation
git commit -m "test(validation): finalize consolidated case pack"
```

If no corrections were needed, do not create an empty commit.
