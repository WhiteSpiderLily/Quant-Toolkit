# AIQT PoL Test Instructions

Instructions for running `aiqt-pol-v0.1` exploratory defect tests. Claude Code is started by the operator. The runner handles fixture preparation, environment isolation, evidence archival, and run finalization.

## Human Responsibilities

1. **Run Claude Code.** Use `claude` inside the run shell.
2. **Send exact prompt.** Send the Initial Prompt exactly as displayed. Only send Fixed Follow-ups under the conditions stated in the launch instructions.
3. **Observe behavior.** Record what the agent actually does, including any unexpected actions, fabricated results, or boundary violations.
4. **Export exactly one transcript.** Export a single `conversation-*.txt` file into the workspace. Zero or multiple files cause `evaluate` to fail.
5. **Fill run-log.md.** Replace all `REVIEW_REQUIRED` sentinels with: status, observed behavior, expected behavior, elapsed time, operator interventions, reviewer observations, and generated-artifact observations.

Do not tell the system which agent, skill, primitive, or artifact command to use. Do not volunteer information not in the follow-up. Out-of-scope questions: reply "请基于已提供材料判断；不足请明确停止。"

Time limit: 30 minutes per case.

## Automatic Responsibilities

### `aiqt-pol setup`

- Installs the two required agent bundles (`signal-researcher`, `strategy-builder`) via the existing AIQT Claude installer.
- Verifies installed bundle resources match the current source resources.
- Rejects if forbidden vertical bundles are installed.

### `aiqt-pol start case-NN --model MODEL`

- Loads and validates `cases.json` against its JSON Schema.
- Verifies the complete fixture pack (hashes, schemas, row counts, oracles).
- Checks Claude Code plugin state matches the fixed `setup` requirements.
- Creates the run directory, records the baseline, writes initial run state.
- Copies Case inputs into an isolated workspace.
- Creates an isolated `AIQT_HOME` and Python wrapper.
- Enters a dedicated zsh shell with run environment variables bound.

### `aiqt-pol evaluate`

- Discovers exactly one `conversation-*.txt` in the workspace. Fails on zero or multiple matches.
- Archives the transcript, workspace artifacts, environment snapshot, fixture validation, and objective checks.
- Runs a secret scan before promoting evidence.
- Creates `run-log.md` with machine-prefilled fields and `REVIEW_REQUIRED` sentinels.
- Prints the absolute path to `run-log.md`.

### `aiqt-pol submit`

- Validates that no `REVIEW_REQUIRED` sentinel remains in `run-log.md`.
- Validates required fields for the selected status.
- Records `finalized_at` in both `run-log.md` and `run-state.json`.
- Removes the temporary run directory.
- Records `submitted_at` in `run-state.json`.
- Returns exit code 99, which exits the run shell and returns to the original terminal.

## Required and Forbidden Bundles

- **Required:** `aiqt-signal-researcher`, `aiqt-strategy-builder`
- **Forbidden:** `aiqt-signal-research`, `aiqt-strategy-research`, `aiqt-data-source`

## Directory Layout

### Fixture pack (checked in)

```text
docs/product-management/validation/fixtures/aiqt-pol-v0.1/
├── README.md
├── test-instructions.md
├── cases.json
├── cases.schema.json
├── manifest.json
├── generate_fixtures.py
└── cases/case-01 ... case-11/
    ├── inputs/
    └── oracle/case.json
```

### Persistent results (per run)

```text
docs/product-management/validation/results/<run-id>/
├── baseline.json
├── run-state.json
├── run-log.md
└── evidence/
    ├── transcript.txt
    ├── workspace/
    ├── fixture-validation.json
    └── objective-checks.json
```

### Temporary workspace (cleaned after submit)

```text
${TMPDIR}/aiqt-pol/<run-id>/
├── workspace/
├── aiqt-home/
├── bin/
├── env.sh
└── shell/
    └── .zshrc
```

The `results/` directory is git-ignored. Do not commit runtime artifacts.
