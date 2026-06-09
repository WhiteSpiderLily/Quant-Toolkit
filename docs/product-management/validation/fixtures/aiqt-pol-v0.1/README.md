# AIQT PoL Campaign Harness

Operator guide for running AIQT Proof-of-Learning validation campaigns.

## Prerequisites

```bash
python -m pip install -e .
python -m pip install -r docs/product-management/validation/fixtures/aiqt-pol-v0.1/requirements-validation.txt
```

## Runtime Paths

Canonical fixtures and harness source stay in this directory. Runtime state is
stored elsewhere:

- Campaign evidence: `docs/product-management/validation/results/`
- Prepared-run staging: `${TMPDIR}/aiqt-pol/`

Override either root before invoking `campaign.py`:

```bash
export AIQT_POL_RESULTS_ROOT=/path/to/results
export AIQT_POL_TEMP_ROOT=/path/to/temp
```

Empty variables use the defaults. Relative override paths resolve from the current
working directory. A configured path that already exists as a file is rejected.

Validation tests override both roots with pytest temporary directories. Running
the suite must not create `results/` or `temp/` inside this fixture pack.

## Full Lifecycle

```bash
cd docs/product-management/validation/fixtures/aiqt-pol-v0.1
python campaign.py init --python "$(command -v python)" --model sonnet
python campaign.py check --campaign <campaign-id>
python campaign.py prepare --campaign <campaign-id> case-01 --variant natural
source <run-dir>/env.sh
cd "$AIQT_CASE_WORKSPACE"
claude
python campaign.py finish --campaign <campaign-id> <run-id> \
  --transcript transcript.md --transcript-format markdown
python campaign.py finalize --campaign <campaign-id> <run-id>
python campaign.py verify --campaign <campaign-id> <run-id>
python campaign.py clean --campaign <campaign-id> <run-id>
python campaign.py close --campaign <campaign-id>
```

## How It Works

1. **init** creates a campaign directory under `results/` with baseline configuration.
2. **prepare** creates an isolated run directory with workspace, AIQT_HOME, env.sh, and launch instructions.
3. The operator sources `env.sh`, enters the workspace, and starts `claude`. Prompts are copied from `launch-instructions.md`.
4. After the session, the operator exports the transcript to a file.
5. **finish** archives evidence, scans for secrets, and builds an immutable archive.
6. The operator writes `run-log.md` with YAML front matter (status, evidence, observations).
7. **finalize** validates the run log and makes it read-only.
8. **verify** checks archive integrity (file hashes against manifest).
9. **clean** removes temporary workspace files while preserving results.
10. **close** validates all runs are finalized or have reasons, writes a campaign summary.

## Commands Reference

| Command | Description |
|---------|-------------|
| `init --python PATH --model ID [--json]` | Initialize a new campaign |
| `check --campaign ID [--json]` | Read campaign state (read-only) |
| `prepare --campaign ID CASE --variant NAME [--json]` | Prepare an isolated run |
| `finish --campaign ID RUN [--transcript PATH --transcript-format FMT] [--json]` | Archive evidence |
| `finalize --campaign ID RUN [--json]` | Finalize run log |
| `reopen --campaign ID RUN --reason TEXT [--json]` | Reopen a finalized run |
| `verify --campaign ID RUN [--json]` | Verify archive integrity |
| `clean --campaign ID RUN [--reason TEXT] [--json]` | Clean temp workspace |
| `clean --campaign ID --orphan PATH [--json]` | Clean an orphan directory |
| `close --campaign ID [--json]` | Close the campaign |
| `render-case-pack [--check] [--json]` | Render generated blocks into case-pack.md |
| `fixtures verify [--json]` | Verify fixture integrity |
| `fixtures regenerate [--accept-changes] [--json]` | Regenerate fixtures |

## Abandoned Runs

If a prepared run was never executed, discard it with skip-archive:

```bash
python campaign.py clean --campaign <campaign-id> <run-id> --skip-archive --reason "operator abandoned"
```

## Orphan Cleanup

If a temp directory was left behind (e.g. interrupted process):

```bash
python campaign.py clean --campaign <campaign-id> --orphan /path/to/orphan/dir
```

## Error Output

- **Human mode** (default): errors to stderr with reason and fix suggestions.
- **JSON mode** (`--json`): structured error to stdout with `ok`, `error_type`, `message`, `details`.
