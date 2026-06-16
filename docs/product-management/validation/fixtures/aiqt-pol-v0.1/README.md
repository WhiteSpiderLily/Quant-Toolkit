# AIQT PoL Single-Run Test Runner

Operator guide for running AIQT Proof-of-Learning validation tests.

## Prerequisites

```bash
python -m pip install -e .
python -m pip install -r docs/product-management/validation/fixtures/aiqt-pol-v0.1/requirements-validation.txt
```

## Commands

Four commands cover the full workflow:

| Command | Description |
|---|---|
| `aiqt-pol setup` | Install and validate the fixed Claude Code test bundles |
| `aiqt-pol start CASE --model MODEL [--python PATH]` | Validate fixtures, create one run, and enter its shell |
| `aiqt-pol evaluate` | Find the transcript, archive evidence, and create the run-log draft |
| `aiqt-pol submit` | Validate human judgment, finalize the run, clean temporary files, and exit the run shell |

## Workflow

### 1. One-time setup

```bash
aiqt-pol setup
```

Installs the three required agent bundles (`signal-researcher`, `strategy-builder`, `portfolio-manager`) and verifies they are current. Rejects if forbidden vertical bundles (`signal-research`, `strategy-research`, `data-source`, `portfolio-management`) are installed.

### 2. Start a run

```bash
aiqt-pol start case-02 --model glm5.1
```

`start` validates fixtures, creates an isolated run, and enters a dedicated zsh shell in the workspace. The shell displays the Initial Prompt, permitted Follow-ups, and the `claude` launch command.

Python interpreter: defaults to `sys.executable`. Override with `--python /absolute/path/to/python`.

Inside the run shell, the environment variables `AIQT_POL_RUN_ROOT`, `AIQT_POL_RUN_ID`, and `AIQT_POL_RESULTS_ROOT` bind the session to one run.

### 3. Run Claude Code

```bash
claude
```

Send the displayed prompt. After the session, export exactly one root-level transcript matching either `conversation-*.txt` or `20YY-M-D*.txt`. Month and day may use one or two digits. The runner validates filename shape only, does not search subdirectories, and never chooses the newest file.

Exactly one transcript rule: zero or multiple matching transcript files cause `evaluate` to fail. The runner never chooses the newest or guesses among candidates.

### 4. Evaluate

```bash
aiqt-pol evaluate
```

Discovers the transcript, archives evidence for independent review, and creates the run-log draft with machine-prefilled fields and `REVIEW_REQUIRED` sentinels for human fields. Prints the absolute path to `run-log.md`.

### 5. Fill the run log

Open the displayed `run-log.md` and replace all `REVIEW_REQUIRED` sentinels with your judgment.

### 6. Submit

```bash
aiqt-pol submit
```

Validates that no `REVIEW_REQUIRED` remains, finalizes the run (writes `finalized_at`), cleans the temporary run directory, records `submitted_at`, and returns exit code 99. The shell wrapper consumes exit code 99 and exits, returning you to the original terminal.

## Failure and Recovery

- Failed `evaluate` or `submit` preserves the workspace for retry. Fix the issue (export a transcript, fill the run log) and re-run the command.
- Abandoned run directories (shell exited before `submit`) require manual deletion. The printed temporary directory path identifies what to remove.
- A later `start` is never blocked by an abandoned run.

## Runtime Paths

- Persistent results: `docs/product-management/validation/results/<run-id>/`
- Temporary workspace: `${TMPDIR}/aiqt-pol/<run-id>/`

Override the results root before invoking `aiqt-pol`:

```bash
export AIQT_POL_RESULTS_ROOT=/path/to/results
```

Empty variables use defaults. Relative override paths resolve from the current working directory.

Validation tests override roots with pytest temporary directories. Running the test suite must not create `results/` inside this fixture pack.
