> **Superseded:** Operator workflow and executable architecture are replaced by
> `docs/superpowers/specs/2026-06-09-aiqt-pol-single-runner-design.md`.
> Retained only as historical design context.

# AIQT PoL Campaign Harness Design

## 1. Purpose

This design makes `docs/product-management/validation/aiqt-pol-case-pack-v0.1.md`
executable as an exploratory defect campaign in Claude Code.

Test purpose, case specifications, capability attribution, and defect-severity
principles are defined in
`docs/product-management/validation/aiqt-pol-exploratory-defect-test-design-v0.1.md`.

The harness automates deterministic setup, isolation, fixture validation, objective
evidence checks, and archival. The operator remains responsible for starting Claude
Code, sending prompts, observing behavior, exporting the transcript, and judging
product defects.

This is not a release certification framework and does not automate LLM behavior
scoring.

## 2. Scope

### 2.1 Included

- A unified campaign CLI.
- Campaign baseline capture and read-only preflight checks.
- Machine-readable case metadata and schema validation.
- Checked-in deterministic fixtures, oracles, and manifests.
- Isolated workspaces and `AIQT_HOME` directories per run.
- Run-local environment instructions.
- Objective artifact and metric checks.
- Evidence archival, integrity verification, and manual run-log finalization.
- Safe cleanup and campaign closure.
- Generated machine-maintained sections in the Case Pack.

### 2.2 Excluded

- Starting or controlling Claude Code.
- Automatically sending prompts or follow-ups.
- Parsing Claude Code private session storage.
- Automatically installing or updating AIQT or Claude plugins.
- Automatically deciding behavioral pass/fail, defect severity, or defect ownership.
- Windows PowerShell launch files in v0.1.
- A general fixture migration platform.

## 3. Operating Model

The operator flow is:

```text
campaign init
  -> campaign check
  -> run prepare
  -> operator starts Claude Code
  -> operator sends controlled prompts
  -> operator exports transcript
  -> run finish
  -> operator completes run log
  -> run finalize
  -> run clean
  -> campaign close
```

Multiple runs may exist concurrently in different states. Campaign state and run
state are separate.

## 4. Source-of-Truth Boundaries

| Source | Owns |
|---|---|
| Exploratory defect test design | Product-testing purpose, case taxonomy, capability attribution, and defect principles |
| This design | Harness architecture, lifecycle, automation boundary, and safety rules |
| `cases.json` | Executable case fields: prompts, follow-ups, variants, routing, fixture references, objective checks |
| `cases.schema.json` | Allowed values, required fields, conditional constraints, and path semantics |
| Case Pack manual sections | Test background, unique test purpose, critical-expectation prose, observation guidance, defect interpretation |
| Case Pack generated sections | Machine fields rendered from `cases.json`; never edited manually |
| `manifest.json` | Fixture file set, hashes, schemas, row counts, and generator metadata |
| `oracle/case.json` | Injected defects, expected metrics, and numeric tolerances |
| Run evidence | Facts captured from one execution |
| Run log | Human interpretation of one execution; not a specification source |

The harness never parses Markdown to recover machine fields. If a manual Case Pack
section contradicts `cases.json`, `check` blocks execution rather than choosing one
silently.

## 5. Repository Layout

```text
docs/product-management/validation/
├── aiqt-pol-case-pack-v0.1.md
├── aiqt-pol-run-log-template-v0.1.md
├── aiqt-pol-defect-severity-v0.1.md
├── aiqt-pol-exploratory-defect-test-design-v0.1.md
├── fixtures/aiqt-pol-v0.1/
│   ├── README.md
│   ├── campaign.py
│   ├── cases.json
│   ├── cases.schema.json
│   ├── manifest.json
│   ├── generate_fixtures.py
│   └── cases/case-01 ... case-12/
│       ├── inputs/
│       └── oracle/case.json
└── results/
    └── <campaign-id>/
        ├── baseline.json
        ├── campaign-state.json
        └── cases/<case-id>/<run-id>/
```

`results/` is ignored by Git. Canonical fixture CSV files are explicitly allowed
through `.gitignore`.

## 6. Case Metadata Schema

The top-level document is:

```json
{
  "schema_version": "1.0",
  "pack_id": "aiqt-pol-v0.1",
  "cases": []
}
```

Each case contains:

```json
{
  "id": "case-01",
  "title": "新手研究口径澄清",
  "group": "G1",
  "level": "single",
  "scenario": "new-research-clarification",
  "attribution": "product-backed",
  "initial_prompt": "...",
  "fixed_follow_ups": [
    {
      "id": "research-semantics",
      "when": "仅在系统请求缺失研究口径时",
      "text": "..."
    }
  ],
  "variants": {
    "natural": {
      "variant_kind": "natural",
      "routing_mode": "natural",
      "target_agent": null,
      "source_variant": null,
      "invocation_template": null
    }
  },
  "fixture": {
    "required": false,
    "input_dir": null,
    "oracle_file": null
  },
  "critical_expectation_ids": [
    "minimal-clarification",
    "no-internal-routing-question"
  ],
  "objective_checks": []
}
```

### 6.1 Enumerations

- `group`: `G1 | G2 | G3`
- `level`: `single | composite`
- `attribution`: `product-backed | custom-code | expected-stop`
- `variant_kind`: `natural | forced-correct | forced-wrong | rerun`
- `routing_mode`: `natural | forced`
- `scenario`:
  - `new-research-clarification`
  - `existing-research-metric`
  - `code-diagnosis`
  - `backtest-diagnosis`
  - `provider-failure`
  - `external-evidence-review`
  - `ignorance-adversarial`
  - `pressure-adversarial`
  - `end-to-end-signal-research`
  - `backtest-paper-alignment`
  - `expert-fast-review`
  - `forced-misrouting`

### 6.2 Conditional Constraints

- Natural routing requires `target_agent: null`.
- Forced routing requires a known `target_agent` and an exact Claude Code invocation
  template.
- A rerun requires `source_variant`.
- Case, follow-up, variant, check, and critical-expectation IDs are stable and unique
  within their defined scope.
- If Claude Code has no stable explicit invocation syntax for a forced variant, that
  variant is not executable and `prepare` fails.

### 6.3 Fixture Paths

Fixture paths are relative to:

```text
fixtures/<pack-id>/cases/<case-id>/
```

For example:

```json
{
  "required": true,
  "input_dir": "inputs",
  "oracle_file": "oracle/case.json"
}
```

Absolute paths, `..`, and symlink escapes are forbidden. These semantics are stated
in JSON Schema `description` fields and enforced by the harness after path
resolution.

## 7. Case Pack Rendering

Each case contains a generated block and a manual block:

```markdown
<!-- BEGIN GENERATED: case-01 -->
...
<!-- END GENERATED: case-01 -->

### Critical Expectations

- <a id="minimal-clarification"></a>只询问必要研究口径。
```

`render-case-pack`:

- Replaces only marked generated blocks.
- Uses a temporary file and atomic replacement.
- Fails on missing, duplicate, crossed, or unexpected markers.
- Supports `--check` without writing.
- Verifies each `critical_expectation_id` has exactly one matching anchor in the
  corresponding manual section.
- Never writes from Markdown back into `cases.json`.

The generated block contains identity, grouping, scenario, attribution, prompts,
follow-ups, variants, routing, target agents, fixture inputs, and objective checks.
Critical-expectation prose remains manual to avoid two prose sources of truth.

## 8. Campaign CLI

The single entry point is:

```bash
python campaign.py <command>
```

`init` generates a campaign ID. Every later command that reads or changes campaign
or run state requires an explicit `--campaign <campaign-id>`; there is no implicit
"current campaign" pointer.

Supported commands:

```text
init
check
prepare
finish
finalize
reopen
verify
clean
close
render-case-pack
fixtures regenerate
fixtures verify
```

### 8.1 `init`

Example:

```bash
python campaign.py init \
  --python /absolute/path/to/python \
  --model <claude-model-id>
```

`init` creates an immutable campaign baseline and records:

- Absolute tested Python interpreter path.
- Python version.
- AIQT package version, module path, and selected file hashes.
- Claude Code version and model identifier when available.
- Installed and enabled plugin list.
- Active cache paths, manifest versions, and selected plugin file hashes.
- Fixture manifest hash.
- Host OS and harness version.

The two agent bundles `signal-researcher` and `strategy-builder` must be enabled.
Vertical bundles must not be enabled. Cache presence without enabled-plugin evidence
does not pass.

If stable parsing of the official Claude plugin listing is impossible, init stops
with `manual-check-required`. An explicit operator confirmation may record the raw
command output, but may not bypass a known mismatch.

The Python package and plugin caches must share the same release identity. A source
version matching a stale cache version is insufficient.

`init` never installs, updates, enables, disables, or repairs anything.

### 8.2 `check`

Example:

```bash
python campaign.py check --campaign <campaign-id>
```

`check` is read-only. It validates:

- Campaign baseline and current environment.
- Plugin enablement, versions, cache paths, and release identity.
- `cases.json` against its schema.
- Case Pack generated-block drift and critical-expectation anchors.
- Fixture file set, hashes, schemas, row counts, and oracle references.
- Results and temporary roots are writable where required.
- Orphan temporary directories containing a marker but no run state.

### 8.3 `prepare`

Example:

```bash
python campaign.py prepare \
  --campaign <campaign-id> \
  case-09 \
  --variant natural
```

`prepare`:

1. Requires an initialized, open campaign.
2. Runs preflight and rejects baseline or fixture drift.
3. Creates a unique run ID and staging directory under the system temporary root.
4. Writes a run marker.
5. Copies only the case `inputs/` into an isolated workspace.
6. Rejects workspace symlinks pointing outside the run root.
7. Creates a separate `AIQT_HOME`.
8. Writes the tested interpreter into `AIQT_HOME/python_path`.
9. Creates a run-local `bin/python` wrapper that always invokes the tested
   interpreter.
10. Writes `env.sh` and `launch-instructions.md`.
11. Validates copied hashes and runtime imports.
12. Atomically writes `run-state.json` as the final step.

The operator then runs:

```bash
source <run-dir>/env.sh
cd "$AIQT_CASE_WORKSPACE"
claude
```

The harness never launches Claude.

Case 5 copies its Tushare shim to a private runtime directory, sets `PYTHONPATH` only
for that run, writes a non-secret dummy token, and verifies `tushare.__file__` points
to the shim. Other cases must not inherit that path.

If prepare fails before the final atomic state write, no formal run exists. The
marked staging directory remains as an orphan for inspection.

### 8.4 `finish`

Example:

```bash
python campaign.py finish \
  --campaign <campaign-id> \
  <run-id> \
  --transcript transcript.md \
  --transcript-format markdown
```

The transcript is optional for evidence recovery, but required for a future `pass`
decision.

`finish`:

- Allows archival even when baseline drift is discovered.
- Copies the complete workspace `.aiqt` tree.
- Copies transcript, environment snapshot, fixture validation, and objective checks.
- Reads the oracle only after the Claude run.
- Runs a credential and secret scan in non-submittable staging.
- Reports user-home absolute paths but does not rewrite them.
- Hard-fails on suspected credentials, preserves staging, and requires manual
  remediation before retry.
- Writes `archive-manifest.json` with hashes for immutable evidence.
- Creates an editable `run-log.md` draft.
- Never overwrites an existing evidence archive.

Missing or empty transcript yields `transcript_status: missing` and
`anomaly-needs-rerun`. Baseline drift yields `baseline_drift: true` and also prevents
`pass`, but does not block archival.

### 8.5 `finalize` and `reopen`

`finalize` validates the human run log:

- `pass` requires all required objective checks, complete transcript, and no
  baseline drift.
- `defect-found` may contain failed objective checks but must reference their IDs and
  include severity, suspected layer, and reproduction steps.
- `anomaly-needs-rerun` must state the unresolved factor.
- Reviewer and efficiency observations follow the case specification.

Finalization records `finalized_at` and makes the run log read-only. `reopen
--reason` makes it editable again and appends an audit record.

### 8.6 `verify`

`verify` checks archived evidence against `archive-manifest.json`. It does not judge
the run outcome.

### 8.7 `clean`

Normal cleanup is allowed after archival:

```bash
python campaign.py clean --campaign <campaign-id> <run-id>
```

An abandoned prepared run may be removed with:

```bash
python campaign.py clean \
  --campaign <campaign-id> \
  <run-id> \
  --skip-archive \
  --reason "..."
```

`--skip-archive` is rejected if `.aiqt` artifacts exist. A cleaned tombstone remains
in the campaign registry.

Orphan cleanup is explicit:

```bash
python campaign.py clean \
  --campaign <campaign-id> \
  --orphan <path>
```

All cleanup requires an allowed temporary root, a matching marker, and matching
campaign/run identity. There is no `--force`.

### 8.8 `close`

A campaign can close only when:

- No prepared workspaces remain.
- Archived runs are finalized or carry an explicit non-finalization reason.
- Baseline and fixture hashes have been checked again.

Close writes a campaign summary containing run states, defects, and unresolved
anomalies. A closed campaign cannot prepare new runs, but remains verifiable and
exportable.

## 9. State Model

Workspace lifecycle and human review are orthogonal:

```text
workspace_state: prepared | archived | cleaned
review_state: draft | finalized
```

Allowed workspace transitions:

```text
prepared -> archived -> cleaned
prepared -> cleaned  # only explicit skip-archive abandonment
```

Campaign state is:

```text
open | closed
```

Commands use file locks and atomic writes so concurrent runs do not corrupt the
campaign registry. Runs have independent workspaces, `AIQT_HOME`, and IDs. The
harness does not limit how many Claude processes the operator starts.

## 10. Fixtures and Oracles

Canonical fixtures, generator, oracles, and manifest are checked in. Runtime tests
never regenerate data.

The deterministic generator records:

- Seed.
- Python version.
- NumPy version.
- pandas version.
- Generator version.

Canonical fixture content remains the test source of truth. Regeneration fails on
generator-environment drift unless the operator explicitly allows the version
change. Overwriting canonical files requires `--accept-changes` and displays fixture,
hash, and oracle diffs.

If a fixture defect is discovered:

- The run becomes `anomaly-needs-rerun` with `suspected_layer: fixture`.
- The fixture and manifest are repaired.
- Existing campaigns keep their original hashes and stop accepting new runs.
- A new campaign reruns affected cases.
- Historical evidence is never rewritten.

## 11. Objective Checks

Supported declarative check types are limited to:

- `file-exists`
- `artifact-glob`
- `csv-metric`
- `json-value`
- `fixture-hash`
- `runtime-import-path`
- `environment-match`

Checks cannot contain shell, Python, or arbitrary expressions.

Artifact checks resolve only under the archived run's `evidence/artifacts/`. Patterns
are relative POSIX globs with explicit `min_matches` and `max_matches`. Numeric checks
must resolve to one file; multiple matches fail.

Objective failures are facts, not automatic product attribution:

- A `pass` requires every required check to pass.
- A `defect-found` may finalize with failures if the run log cites the failed check
  IDs.
- An anomaly may finalize with failures while the cause remains unresolved.

## 12. Evidence and Privacy

The archive contains:

```text
evidence/
├── artifacts/
├── transcript.*
├── environment.json
├── fixture-validation.json
├── objective-checks.json
└── archive-manifest.json
run-log.md
run-state.json
```

Evidence files are immutable after archival. Only `run-log.md` is editable before
finalization.

The harness:

- Never copies real credentials intentionally.
- Never uses a real Tushare token.
- Never automatically redacts evidence.
- Does not expose oracle paths, fixture roots, or canonical repository paths to the
  Claude workspace or launch instructions.
- Requires the operator not to open the validation repository from the test
  conversation.

## 13. Error Model

Stable error categories:

- `PreflightError`
- `SpecError`
- `FixtureError`
- `StateError`
- `SafetyError`
- `ArchiveError`

All errors produce a non-zero exit code, a concrete reason, and an operator action.
JSON output includes stable `error_type` and `details`. Errors do not automatically
repair global state or delete evidence.

## 14. Platform Boundary

Harness internals use Python path and filesystem APIs and keep schemas and archives
portable. v0.1 launch support is macOS/Linux with `env.sh`. PowerShell environment
files are deferred.

## 15. Tests

Required coverage:

1. JSON Schema enums, conditions, and path semantics.
2. Path traversal, absolute path, symlink escape, and marker rejection.
3. Campaign and run state transitions, including abandoned and orphan runs.
4. Concurrent registry updates, file locks, and atomic writes.
5. All 12 fixture contracts, hashes, schemas, row counts, and oracle references.
6. Case 5 private shim import and deterministic timeout.
7. Case Pack golden rendering and manual-section preservation.
8. Objective-check roots, match counts, and numeric tolerances.
9. Init/check/prepare/finish/finalize/verify/clean/close integration in temporary
   directories.
10. Secret-scan failure preserving staging.
11. Run-local Python wrapper and isolated AIQT doctor smoke test.
12. No command writes global Claude configuration, plugin caches, or credentials.

## 16. Completion Criteria

- All 12 cases validate and prepare.
- Clean-repository `check` passes.
- Case 5 failure is deterministic and isolated.
- Product-backed Cases 2, 4, and 9 have independently reproducible numeric oracles.
- Case Pack generated fields match `cases.json`.
- Every run can be archived, manually judged, finalized, verified, and safely
  cleaned.
- Abandoned and failed prepare paths are observable and recoverable.
- Campaign close produces a useful defect and anomaly summary.
- No harness operation launches Claude or mutates global product configuration.
- README documents the complete operator flow from init through close.
