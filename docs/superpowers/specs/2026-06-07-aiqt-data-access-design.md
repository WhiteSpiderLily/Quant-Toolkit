# AIQT Data Access Design

Source documents:

- `docs/product-management/ai-quant-toolkit-prd-v0.3.md`
- `docs/superpowers/specs/2026-06-06-ai-quant-toolkit-mvp-design.md`
- `docs/superpowers/specs/2026-06-07-aiqt-install-runtime-design.md`

Reference implementation reviewed:

- `/Users/Stoney/Desktop/dev/quant/Vibe-Trading/agent/backtest/loaders/`
- `/Users/Stoney/Desktop/dev/quant/financial-services/scripts/sync-agent-skills.py`

This spec defines the MVP data-access layer for AIQT. It intentionally avoids a full financial data-domain platform. AIQT is a skill-driven plugin and computation library; it should give LLM agents enough runtime facts, provider guidance, and stable helper commands to fetch research data without turning AIQT into a data warehouse.

## 1. Goal

AIQT needs reliable data access for Signal Researcher and Strategy Builder runs, especially when a live provider such as AKShare fails under the user's network or proxy.

The goal is:

- Provide a stable daily OHLCV helper path.
- Give LLM agents structured provider failures and fallback options.
- Keep fallback decisions transparent and skill-guided.
- Support optional Tushare credentials without blocking installation.
- Keep provider documentation close to the `data-access` skill.
- Preserve provenance for fetched data.

The goal is not to build a full data domain ontology or vendor-neutral financial data platform.

## 2. Non-Goals

Do not build in this MVP:

- A generic `DataRequest(data_type=...)` system.
- A full financial data-domain registry.
- Automatic silent provider fallback in Python.
- Mixed-provider panels.
- Minute, tick, or intraday data.
- A cache manager for fetched datasets.
- Corporate actions, symbol-master, full fundamentals, macro, text, or alternative-data domains.
- A general provider router that decides research semantics without the LLM.

Only daily OHLCV receives a hard interface in this MVP.

## 3. Design Principles

### Skill-Driven, Not Data-Platform-Driven

The LLM does not need a complete financial data type ontology. It needs:

- What providers exist.
- Which providers are installed and configured.
- Which provider is suitable for the current research task.
- How to call the helper commands.
- What failed, why it failed, and what fallback options exist.
- Whether a fallback changes research scope.

These belong in a `data-access` skill plus runtime doctor output, not in a large data-domain abstraction.

### One Hard Schema

The only hard MVP schema is daily OHLCV:

```text
date, symbol, open, high, low, close, volume, amount
```

Rules:

- `date` is `YYYY-MM-DD`.
- `symbol` is normalized to `000001.SZ`, `600000.SH`, `510300.SH`.
- Rows are sorted by `date` ascending, then `symbol` ascending.
- `amount` may be missing and represented as `NaN` with a warning.
- `volume` may be missing and represented as `NaN` with a warning.
- Providers must not fill missing `amount` or `volume` with `0` unless the source explicitly reports zero.

### Normalization Is Core

All provider clients must normalize raw provider output through the shared OHLCV normalization path before returning data. Provider-specific raw schemas must not leak into stage code or LLM-generated analysis.

The flow is:

```text
provider raw output
  -> provider client
  -> normalize_ohlcv()
  -> DataResult
```

### LLM-Guided Fallback

Python helpers do not silently switch providers. On failure, they raise a structured `DataProviderError` with sorted `fallback_options`. The CLI catches that error and prints machine-readable stdout JSON. The LLM uses `data-access` rules to decide the next provider call, ask for missing user input, or stop.

Fallback is part of the research judgment. It must be visible in the final stage output.

## 4. Skill Structure

Create a standalone vertical plugin:

```text
plugins/vertical-plugins/data-source/
  .claude-plugin/
    plugin.json
  skills.txt
  skills/
    data-access/
      SKILL.md
      assets/
        provider-selection.md
        fallback-policy.md
        local-file.md
        akshare.md
        tushare.md
        mootdx.md
```

The installable bundle name is `data-source`.

The skill name is `data-access`.

`data-source` has no agents. It is a capability bundle.

### Plugin Manifest

The `data-source` plugin manifest description should be:

```json
{
  "name": "aiqt-data-source",
  "version": "0.1.0",
  "description": "AIQT data access skill for local files, AKShare, Tushare, and Mootdx provider guidance."
}
```

The actual generated manifest version comes from `ai_quant_toolkit.__version__`.

### data-access SKILL.md

`SKILL.md` contains LLM decision rules, not long provider docs.

It must instruct the LLM to:

- Prefer user-provided local files for reproducible research.
- Run `python -m ai_quant_toolkit data doctor --json` before relying on live data providers.
- Run `python -m ai_quant_toolkit data doctor --json --probe` only when live network status matters.
- Use `python -m ai_quant_toolkit data fetch ohlcv ...` for daily OHLCV.
- Prefer AIQT helpers over direct SDK imports such as `import akshare` or `import tushare`.
- Inspect structured errors and sorted `fallback_options`.
- Try at most three providers total for each data request: one initial provider and two fallback providers.
- Avoid synthetic data as research evidence.
- Record provider attempts, failures, fallback decisions, and data limitations in the stage output.

Runtime block:

```md
## Runtime

Check local data provider status with:

`python -m ai_quant_toolkit data doctor --json`

Probe live provider endpoints only when needed:

`python -m ai_quant_toolkit data doctor --json --probe`

Fetch daily OHLCV with:

`python -m ai_quant_toolkit data fetch ohlcv ...`
```

### Provider Assets

Provider details live under `assets/`.

Each provider doc should cover:

- Best use cases.
- Limits.
- Required package.
- Required credentials, if any.
- Recommended CLI calls.
- Common failure modes.
- How fallback decisions should be made.

Provider docs should not tell the LLM to call raw provider SDKs first. Direct SDK use bypasses normalization, metadata, `DataProviderError`, and fallback options.

## 5. Bundle Inclusion

`data-access` is included in these bundles:

- `data-source`
- `signal-research`
- `strategy-research`
- `signal-researcher`
- `strategy-builder`

Agent manifests must declare concrete skill folder names:

Signal Researcher:

```md
## Skills this agent uses

`signal-research` · `factor-research` · `quant-statistics` · `data-access`
```

Strategy Builder:

```md
## Skills this agent uses

`strategy-generate` · `backtest-diagnose` · `quant-statistics` · `data-access`
```

Codex agent TOML generation must bind `skills/data-access/SKILL.md` for both agent bundles.

## 6. Authoring And Bundle Build

Vertical plugins remain the skill SSOT.

`scripts/build-bundles.py` must build a global skill index:

```text
skill_name -> plugins/vertical-plugins/<vertical>/skills/<skill_name>/
```

Rules:

- Duplicate skill names across vertical plugins hard fail.
- Missing skill names hard fail.
- Skill directory copy must include the entire directory, including `assets/`.
- Skill order is preserved.
- If `skills.txt` exists for a vertical bundle, local `skills/*` directory discovery is not used for that bundle. The bundle includes only the skill names listed in `skills.txt`, resolved through the global skill index.

### Agent Bundles

Agent bundles continue to read skill names from the agent Markdown section:

```md
## Skills this agent uses
```

The listed concrete skill names define the bundled skills.

### Vertical Bundles

Vertical bundles may add a lightweight `skills.txt` source file:

```text
# one skill name per line
signal-research
factor-research
quant-statistics
data-access
```

Rules:

- Empty lines are ignored.
- `#` comments are ignored.
- Order is preserved.
- If `skills.txt` exists, it defines the vertical bundle skills.
- If `skills.txt` does not exist, the bundle uses local `skills/*` directories.
- A local skill directory is included in its vertical bundle only if it is listed in `skills.txt` when `skills.txt` exists.

Examples:

`plugins/vertical-plugins/signal-research/skills.txt`:

```text
signal-research
factor-research
quant-statistics
data-access
```

`plugins/vertical-plugins/strategy-research/skills.txt`:

```text
strategy-generate
backtest-diagnose
quant-statistics
data-access
```

`plugins/vertical-plugins/data-source/skills.txt`:

```text
data-access
```

Do not encode these relationships in `.claude-plugin/plugin.json`. Claude plugin manifests should not carry AIQT build semantics.

`plugins/agent-plugins/*/skills/` remains generated. Do not edit it directly.

CI drift check:

```bash
python3 scripts/build-bundles.py
git diff --exit-code plugins/agent-plugins src/ai_quant_toolkit/bundles
```

## 7. Provider Scope

MVP providers:

- `local-file`
- `akshare`
- `tushare`
- `mootdx`

BaoStock is deferred.

`[data]` extra should include:

```text
akshare
tushare
mootdx
pyarrow
```

Provider installation docs belong in `data-access/assets/*.md`. Skills must not auto-install dependencies.

## 8. Module Layout

New data-access code should use this module layout:

```text
src/ai_quant_toolkit/data/
  __init__.py
  types.py              # DataResult, DataProviderError
  normalization.py      # existing OHLCV normalization
  symbols.py            # existing symbol helpers
  providers/
    __init__.py
    akshare.py          # AKShare provider, migrated from akshare_client.py
    tushare.py
    mootdx.py
    local_file.py
  _cli.py               # data sources/doctor/credentials/fetch command handlers
  _credentials.py       # credentials.json read/write
  _probe.py             # provider health probe and TTL cache
```

Compatibility requirement:

- Existing imports from `ai_quant_toolkit.data.akshare_client` should keep working during the MVP migration, either by keeping a thin compatibility module or updating all internal references and tests in the same change.
- `normalize_ohlcv()` and symbol helpers remain stable shared modules.

## 9. DataResult And DataProviderError

`DataResult` remains success-only. Do not add an optional `error` field to `DataResult`.

Reason:

- Existing callers use `result.data` directly.
- A success-and-error union inside one dataclass makes it easy to run analysis on an empty failure DataFrame.
- The CLI already has to translate failures into stdout JSON, so the provider layer can use a typed exception.

```python
@dataclass(frozen=True)
class DataResult:
    data: pd.DataFrame
    metadata: dict[str, Any]


class DataProviderError(Exception):
    provider: str
    operation: str
    error_type: str
    message: str
    fallback_options: list[str]
```

Successful `fetch_ohlcv` returns:

- Non-empty or empty normalized DataFrame.
- `metadata`.

Failed `fetch_ohlcv` raises `DataProviderError`.

The CLI catches `DataProviderError` and converts it to stdout JSON. LLM-generated Python snippets should catch `DataProviderError` when calling providers directly, but provider assets should prefer the CLI for routine LLM use.

Minimum metadata:

```text
source
api_name
fetched_at
```

Recommended metadata:

```text
provider
api_name
symbols
start_date
end_date
adjust
interval
provider_version
credential_used
warnings
```

## 10. Fallback Options

Python helpers attach sorted fallback options to `DataProviderError`. They do not execute fallback.

Sorting inputs:

- Provider installed.
- Provider configured.
- Provider supports the market and symbol type.
- Provider supports interval and adjust.
- Provider requires credentials.
- Recent probe/cache status.

The LLM may choose a lower-ranked fallback only if it records the reason.

Hard rules:

- Do not replace `CSI300 stocks` with `510300 ETF proxy` without asking the user or stopping.
- Do not use synthetic data as research evidence.
- Do not silently mix providers in a single panel.
- Try at most three providers total per data request.
- If fallback requires a missing credential or a missing local file path, ask the user or stop.

`local-file` fallback search is limited to the current project. The LLM may inspect likely repo-local paths such as:

```text
data/
datasets/
fixtures/
*.csv
*.parquet
```

It must not scan the user's home directory.

## 11. CLI

Add a `data` subcommand group.

Commands:

```bash
python -m ai_quant_toolkit data sources
python -m ai_quant_toolkit data doctor --json
python -m ai_quant_toolkit data doctor --json --probe
python -m ai_quant_toolkit data credentials set tushare
python -m ai_quant_toolkit data credentials clear tushare
python -m ai_quant_toolkit data credentials status
python -m ai_quant_toolkit data fetch ohlcv ...
```

Main runtime doctor stays separate:

```bash
python -m ai_quant_toolkit doctor --json
```

Runtime/plugin problems use the main doctor. Data provider problems use `data doctor`.

### data fetch ohlcv

Only daily OHLCV is supported in MVP.

Supported arguments:

```text
--provider local-file|akshare|tushare|mootdx
--symbol SYMBOL            # repeatable
--symbols-file PATH        # optional, one symbol per line
--start YYYY-MM-DD
--end YYYY-MM-DD
--interval 1d              # default 1d; other values fail
--adjust qfq|hfq|none
--output PATH
--overwrite
--input PATH               # required for local-file
--tushare-token TOKEN      # optional one-shot token
--date-col NAME            # local-file override
--symbol-col NAME
--open-col NAME
--high-col NAME
--low-col NAME
--close-col NAME
--volume-col NAME
--amount-col NAME
```

There is no `--provider auto` in MVP.

### Symbols File

`--symbols-file` format:

- Plain text.
- One symbol per line.
- Empty lines ignored.
- Lines starting with `#` ignored.
- CSV symbol-column inference is not supported.

### Local File Provider

`--provider local-file` requires `--input`.

Supported input formats:

- `.csv`
- `.parquet`

Default column normalization should recognize common names:

```text
date, trade_date, datetime, 日期
symbol, ts_code, code, 代码
open, high, low, close, volume, amount
开盘, 最高, 最低, 收盘, 成交量, 成交额
```

If automatic mapping fails, the LLM may pass explicit `--*-col` arguments.

The provider must not recursively scan directories. The LLM finds candidate files in the current project and passes an explicit path.

### Output Behavior

All machine-readable command results are printed to stdout.

stderr is reserved for human/debug logs.

Exit codes:

```text
0 = full success
1 = full failure
2 = partial success
```

On success with `--output`:

- Write output CSV.
- Write sidecar metadata JSON at `<output>.metadata.json`.
- Print stdout JSON summary.

Example:

```json
{
  "ok": true,
  "rows": 244,
  "provider": "akshare",
  "source": "fund_etf_hist_sina",
  "output": "artifacts/510300.csv",
  "warnings": [],
  "metadata": {
    "source": "akshare",
    "api_name": "fund_etf_hist_sina",
    "fetched_at": "2026-06-07T12:00:00+00:00"
  }
}
```

Sidecar metadata example:

```json
{
  "provider": "akshare",
  "api_name": "fund_etf_hist_sina",
  "symbols": ["510300.SH"],
  "start_date": "2025-01-01",
  "end_date": "2025-12-31",
  "interval": "1d",
  "adjust": "qfq",
  "rows": 244,
  "warnings": [],
  "fetched_at": "2026-06-07T12:00:00+00:00"
}
```

If `--output` exists and `--overwrite` is not passed, fail with `OutputExists`.

On failure:

- Do not write output.
- Do not write error sidecar.
- Print stdout JSON error.
- Exit `1`.

Example:

```json
{
  "ok": false,
  "error": {
    "provider": "akshare",
    "operation": "fetch_ohlcv",
    "error_type": "ProxyError",
    "message": "Cannot connect to proxy",
    "fallback_options": ["mootdx", "tushare", "local-file"]
  }
}
```

On partial success:

- Write successful rows if `--output` is provided.
- Write sidecar metadata noting partial status.
- Print stdout JSON with failed symbols and errors.
- Exit `2`.

Example:

```json
{
  "ok": false,
  "partial": true,
  "rows": 68000,
  "symbols_ok": ["000001.SZ"],
  "symbols_failed": ["600000.SH"],
  "errors": [
    {
      "provider": "mootdx",
      "operation": "fetch_ohlcv",
      "error_type": "ProviderError",
      "message": "failed to fetch 600000.SH",
      "fallback_options": ["tushare", "local-file"]
    }
  ]
}
```

Partial success sidecar metadata should include failed symbols and partial status:

```json
{
  "provider": "mootdx",
  "api_name": "get_k_data",
  "symbols": ["000001.SZ", "600000.SH"],
  "symbols_ok": ["000001.SZ"],
  "symbols_failed": ["600000.SH"],
  "partial": true,
  "start_date": "2025-01-01",
  "end_date": "2025-12-31",
  "interval": "1d",
  "adjust": "qfq",
  "rows": 244,
  "warnings": [],
  "fetched_at": "2026-06-07T12:00:00+00:00"
}
```

Without `--output`, success prints summary plus a small preview. It does not dump the full DataFrame to stdout.

## 12. Doctor And Probe

`python -m ai_quant_toolkit data doctor --json` must be fast and local-only.

It checks:

- Package installed.
- Credential configured.
- Helper module importable.
- Cached probe status, if present.

It does not access the network.

Default provider output:

```json
{
  "data_providers": {
    "akshare": {
      "installed": true,
      "configured": true,
      "working": null,
      "last_probe": null
    },
    "tushare": {
      "installed": true,
      "configured": false,
      "working": null,
      "last_probe": null
    },
    "mootdx": {
      "installed": false,
      "configured": false,
      "working": null,
      "last_probe": null
    }
  }
}
```

`--probe` performs network checks and refreshes cache:

```bash
python -m ai_quant_toolkit data doctor --json --probe
```

Probe scope:

```text
akshare:
  fund_etf_hist_sina
  stock_zh_a_hist

tushare:
  trade_cal or one small daily query

mootdx:
  000001 get_k_data or server connection
```

Probe symbols:

```text
ETF: 510300.SH
A-share: 000001.SZ
```

Probe limits:

- Per endpoint timeout: 5 seconds.
- Total budget: 15 seconds.
- Probe is smoke only. Passing probe does not prove all symbols or endpoints work.

Probe cache path:

```text
$AIQT_HOME/cache/provider_health.json
```

Default `AIQT_HOME`:

```text
~/.aiqt
```

Cache schema:

```json
{
  "created_at": "2026-06-07T12:00:00+00:00",
  "ttl_seconds": 3600,
  "providers": {
    "akshare": {
      "working": {
        "fund_etf_hist_sina": true,
        "stock_zh_a_hist": false
      },
      "probe_errors": {
        "stock_zh_a_hist": "ProxyError: Cannot connect to proxy"
      }
    }
  }
}
```

`data doctor --json` may read cache but must not refresh it. If cache is older than one hour, it should still report the last cached `working` values and also report:

```json
"probe_cache_stale": true
```

Stale cache does not make doctor exit non-zero.

`data doctor --probe` writes cache even if some probes fail. Partial probe results are useful runtime facts.

## 13. Credentials

Tushare enters MVP as an optional provider.

Install may collect a Tushare token, but token is optional.

Credential path:

```text
$AIQT_HOME/credentials.json
```

Default:

```text
~/.aiqt/credentials.json
```

Write behavior:

- Use atomic write.
- Use a partial file during write if needed.
- Set file mode to `0600`.
- Do not print tokens.
- Do not write tokens to stage output.

Credential JSON:

```json
{
  "tushare": {
    "token": "redacted-example-token",
    "configured_at": "2026-06-07T12:00:00+00:00"
  }
}
```

Credential source priority:

```text
--tushare-token
> $AIQT_HOME/credentials.json
> TUSHARE_TOKEN env
```

`data fetch ohlcv --provider tushare` supports one-shot `--tushare-token`.

### Install Onboarding

Every interactive install asks about Tushare.

If a token is already configured:

```text
Tushare token already configured.
> Keep existing token
  Replace token
  Clear token
  Skip
```

Enter with no input keeps the existing token.

If no token is configured:

```text
Enable Tushare for China A-share data? (optional)
> No, skip
  Yes, paste my Tushare token
```

Token input is masked.

`--no-input` must not prompt:

- Existing token: keep it.
- No token: skip.

`--tushare-token` writes the token directly and bypasses the prompt.

Installing should not require the `tushare` Python package to be installed. A token may be saved before the optional dependency exists. `data doctor` reports:

```json
"tushare": {"installed": false, "configured": true}
```

Credential maintenance commands:

```bash
python -m ai_quant_toolkit data credentials set tushare
python -m ai_quant_toolkit data credentials clear tushare
python -m ai_quant_toolkit data credentials status
```

If `credentials.json` has unsafe permissions, doctor reports a warning. It should not silently chmod user-modified files. AIQT-created credential writes use `0600`.

## 14. Provider Notes

### local-file

Best for reproducible research and user-provided data.

It is the preferred provider when the user already has a price panel, factor panel, signal series, or backtest result in the repo.

MVP local-file CLI only supports OHLCV fetch. User factor panels and backtest results are documented for LLM inspection but not fetched through the OHLCV CLI.

### AKShare

Best for broad free exploratory coverage.

Important routes:

- ETF daily bars through `fund_etf_hist_sina`.
- A-share daily bars through `stock_zh_a_hist`.

AKShare provider must route ETF-like listed funds before A-share stock routes. Symbols such as `510300.SH` must not be sent to `stock_zh_a_hist`.

Known risk:

- EastMoney-backed endpoints may fail under proxy or provider-side disconnects.
- Endpoint schemas can change.

### Tushare

Best for China A-share research when the user has a token.

MVP uses Tushare for OHLCV and provider health. Broader Tushare fundamentals and point-in-time joins are deferred, but assets may explain that Tushare is a future candidate for fundamentals, index members, index weights, and trading calendars.

### Mootdx

Best for no-token A-share OHLCV fallback when HTTP providers fail.

Mootdx should enter MVP implementation because it directly addresses AKShare/EastMoney HTTP failures without requiring a token.

Known limits:

- It is not a fundamentals provider.
- It may not support all exchanges or symbol classes.
- It uses 通达信 TCP servers, so network availability differs from HTTP providers.

## 15. Symbol And Adjust Rules

Canonical output symbols:

```text
000001.SZ
600000.SH
510300.SH
```

Accepted inputs:

```text
000001.SZ
SZ000001
sz000001
```

Bare six-digit symbols are not guessed for live providers when exchange is ambiguous. If the provider cannot resolve the exchange, surface a structured provider error. Local files may preserve or normalize based on their symbol column.

Adjust values:

```text
qfq
hfq
none
```

Providers must fail if they cannot satisfy the requested adjust value. They must not silently change `adjust`.

`metadata` must record actual `adjust`.

## 16. Stage Behavior

Signal Researcher and Strategy Builder should use `data-access` for data operations.

When a data fetch fails:

1. Read stdout JSON.
2. Inspect `error.fallback_options`.
3. Choose the next provider if it preserves the requested universe, data type, timing, and adjust semantics.
4. Stop after three providers total for that data request.
5. Ask the user only when a required input is truly missing, such as a Tushare token or local file path.
6. Do not substitute an ETF proxy, synthetic data, or a smaller universe without asking or stopping.
7. Record the provider attempts and final data limitation in the stage output.

If real CSI 300 stock panel data cannot be fetched, the stage should produce a stopped output or request user data. Synthetic data may be used only for pipeline smoke testing and must not be presented as signal evidence.

## 17. Tests

Required tests:

- `DataResult` success construction.
- `DataProviderError` contains provider, operation, error type, message, and fallback options.
- `normalize_ohlcv` preserves required columns and emits warnings for missing `volume` or `amount`.
- local-file CSV fetch with default column mapping.
- local-file Parquet fetch.
- local-file explicit column overrides.
- AKShare ETF route uses `fund_etf_hist_sina` before A-share route.
- Provider failure raises `DataProviderError` with sorted fallback options.
- `data fetch ohlcv` success writes CSV and metadata sidecar.
- `data fetch ohlcv` refuses existing output without `--overwrite`.
- `data fetch ohlcv` failure writes no output and exits `1`.
- `data fetch ohlcv` partial success exits `2`.
- `data doctor --json` does not call network probes.
- `data doctor --json --probe` writes provider health cache, including partial failures.
- stale provider cache is reported but exits `0`.
- Tushare credential write uses `0600`.
- credential source priority is command arg, credentials file, env.
- install onboarding keeps existing token on empty input.
- install `--no-input` does not prompt.
- build-bundles copies `data-access/assets`.
- build-bundles honors `skills.txt` ordering.
- build-bundles hard fails duplicate skill names.
- build-bundles hard fails missing skill names.
- build-bundles ignores local `skills/*` discovery when `skills.txt` exists and bundles only names listed there.
- partial success sidecar metadata contains `partial`, `symbols_ok`, and `symbols_failed`.

Live provider integration tests must be marked and skipped by default.

## 18. Implementation Impact

Expected file changes:

```text
plugins/vertical-plugins/data-source/
plugins/vertical-plugins/signal-research/skills.txt
plugins/vertical-plugins/strategy-research/skills.txt
plugins/agent-plugins/signal-researcher/agents/signal-researcher.md
plugins/agent-plugins/strategy-builder/agents/strategy-builder.md
scripts/build-bundles.py
src/ai_quant_toolkit/data/
src/ai_quant_toolkit/_cli.py
src/ai_quant_toolkit/_doctor.py
src/ai_quant_toolkit/installer/
pyproject.toml
tests/
```

`sync-agent-skills.py` is already gone. `build-bundles.py` owns agent skill sync and package bundle generation.

## 19. Open Risks

- Skill text is not unit-testable behavior. Mitigation: `data doctor` and CLI JSON provide runtime facts; tests cover helper outputs.
- Live provider behavior may change. Mitigation: probe is explicit, cached, and smoke-only; unit tests do not depend on live providers.
- LLM may still make poor fallback choices. Mitigation: data-access skill limits attempts, forbids scope-changing fallback without user input, and requires provider attempts in stage output.
- Tushare token storage creates secret-handling risk. Mitigation: `0600`, no token in stdout, no token in stage output, and doctor warns on unsafe file mode.
- Adding Mootdx increases optional dependency surface. Mitigation: it lives under `[data]`, is skipped when not installed, and is justified by current EastMoney HTTP failure mode.

## 20. Decisions Locked

- Use a standalone `data-source` vertical plugin and `data-access` skill.
- Include `data-access` in Signal Researcher, Strategy Builder, signal-research, strategy-research, and data-source bundles.
- Do not build a generic data-domain abstraction in MVP.
- Use daily OHLCV as the only hard schema.
- Keep `DataResult` success-only and use `DataProviderError` for provider failures.
- Keep normalization as the provider boundary.
- Do not auto fallback in Python.
- Return sorted fallback options for LLM-guided fallback.
- Add `data` CLI group.
- Add minimal `data fetch ohlcv`.
- Use stdout JSON for machine-readable command results.
- Use exit code `2` for partial success.
- Write output metadata sidecars on successful fetch.
- Default data doctor is local-only and fast.
- Network probe requires `data doctor --probe`.
- Cache probe results for one hour.
- Tushare token is optional, collected during interactive install, and stored under `$AIQT_HOME/credentials.json`.
- `skills.txt` is the lightweight vertical bundle skill declaration mechanism.
