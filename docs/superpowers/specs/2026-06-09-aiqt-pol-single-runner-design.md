# AIQT PoL Single-Run Test Runner Design

**Status:** Approved
**Date:** 2026-06-09

## 1. Decision

Replace the campaign-oriented operator workflow with a single-run test runner.

This document supersedes the user workflow, campaign lifecycle, routing variants,
verification command, and archive-integrity design in:

- `docs/superpowers/specs/2026-06-09-aiqt-pol-campaign-harness-design.md`
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/README.md`
- `docs/product-management/validation/fixtures/aiqt-pol-v0.1/test-instructions.md`

The old implementation remains valid only as migration input until the new runner
is implemented. It is not the target behavior.

## 2. Goal

Make exploratory product-defect testing convenient.

The human operator should only:

1. Start and use Claude Code.
2. Send the prescribed prompt and permitted follow-up.
3. Export one transcript.
4. Fill in the human judgment fields in `run-log.md`.

The operator must not copy or manage campaign IDs, run IDs, temporary paths,
environment scripts, or internal lifecycle commands.

## 3. Non-Goals

The runner is not:

- A campaign management system.
- A release-certification or scoring system.
- A multi-run scheduler.
- A run-resume service.
- An agent-routing test framework.
- An archive integrity or tamper-proofing system.
- An automated transcript judge.

No pipeline orchestration is added to AIQT product behavior. This runner only
automates validation-fixture setup and evidence handling.

## 4. User Workflow

One-time environment setup:

```bash
aiqt-pol setup
```

Start one independent test run:

```bash
aiqt-pol start case-02 --model glm5.1
```

Inside the run shell:

```bash
claude
# Send the displayed prompt, test the product, and export conversation-*.txt.

aiqt-pol evaluate
# Fill in the displayed run-log.md.

aiqt-pol submit
```

Successful `submit` exits the dedicated run shell and returns the user to the
directory from which `start` was invoked.

Every invocation of `start` creates an independent run. There is no rerun type,
linked-run relationship, campaign, or cross-run state.

## 5. Command Surface

`aiqt-pol` is installed as a Python project console script. It can be invoked from
any directory after `pip install -e .`.

The public commands are:

| Command | Responsibility |
|---|---|
| `aiqt-pol setup` | Install and validate the fixed Claude Code test bundles |
| `aiqt-pol start CASE --model MODEL [--python PATH]` | Validate fixtures, create one run, and enter its shell |
| `aiqt-pol evaluate` | Find the transcript, archive evidence, and create the run-log draft |
| `aiqt-pol submit` | Validate human judgment, finalize the run, clean temporary files, and exit the run shell |

There are no public commands for:

- `begin`
- `close`
- `resume`
- `discard`
- `prepare`
- `finish`
- `finalize`
- `clean`
- `verify`

## 6. `setup`

`setup` uses a fixed test environment:

```text
platform: claude-code
scope: user
required agent bundles:
  - signal-researcher
  - strategy-builder
forbidden vertical bundles:
  - signal-research
  - strategy-research
  - data-source
```

Behavior:

1. Inspect the tested user scope and fail before mutation if any forbidden
   vertical bundle is installed or enabled.
2. Install or update the two required agent bundles through the existing AIQT
   Claude installer; do not add a second plugin-install implementation.
3. Read the installed Claude Code plugin manifests, versions, and cache paths.
4. Compare installed bundle resources with the current source bundle resources.
5. Run a minimal plugin-resource smoke check.
6. Fail if the installed resources still point to stale content.

`setup` does not automatically uninstall or disable user plugins.

The existing installer already performs marketplace add/update and plugin
install/update with structured command failure reporting. `setup` stops on the
first failed required-bundle installation and reports any bundle installed
before that failure. It does not attempt rollback; rerunning `setup` is the
recovery path.

## 7. `start`

Example:

```bash
aiqt-pol start case-02 --model glm5.1
```

Python interpreter selection:

- Default: `sys.executable`.
- Override: `--python /absolute/path/to/python`.
- The resolved interpreter is recorded in `baseline.json` and used by run-local
  Python commands.

Before creating a run, `start`:

1. Loads and validates `cases.json` against its JSON Schema.
2. Verifies the complete fixture pack, including file hashes, schemas, row
   counts, and oracle references.
3. Checks that the current Claude Code plugin state matches the fixed `setup`
   requirements; no setup marker or global runner state is used.
4. Rejects an unknown or removed Case.
5. Creates `results/<run-id>/`, writes `baseline.json`, and writes the initial
   `run-state.json` with `phase: prepared` before entering the run shell.

Each run receives an internally generated run ID. The ID is used only in paths
and evidence metadata. The user never records or passes it.

Persistent result layout:

```text
docs/product-management/validation/results/<run-id>/
├── baseline.json
├── run-state.json
├── run-log.md                 # created by evaluate
└── evidence/                  # created by evaluate
```

Temporary layout:

```text
${TMPDIR}/aiqt-pol/<run-id>/
├── workspace/
├── aiqt-home/
├── bin/
├── env.sh
└── shell/
    └── .zshrc
```

`start` copies the Case inputs, creates an isolated `AIQT_HOME`, records the
baseline, and starts a dedicated interactive `zsh` shell in the workspace.

Version 0.1 supports `zsh` only. Other shells fail with an explicit unsupported
environment error.

## 8. Run Shell

The run shell:

- Starts in the isolated workspace.
- Loads the run-specific `AIQT_HOME`, Python path, provider shim, and other Case
  environment variables.
- Displays the Initial Prompt, permitted Fixed Follow-ups, and `claude` as the
  launch command.
- Does not start Claude Code.
- Does not copy text to the clipboard.
- Exposes `aiqt-pol evaluate` and `aiqt-pol submit`.

The run shell exports this explicit contract:

| Variable | Value | Consumer |
|---|---|---|
| `AIQT_POL_RUN_ROOT` | Absolute temporary run root containing `workspace/`, `aiqt-home/`, and `env.sh` | `evaluate`, `submit` |
| `AIQT_POL_RUN_ID` | Internal generated run ID | `evaluate`, `submit` |
| `AIQT_POL_RESULTS_ROOT` | Absolute persistent results root | `evaluate`, `submit` |
| `AIQT_CASE_WORKSPACE` | Absolute workspace path | Claude Code and `evaluate` |
| `AIQT_HOME` | Absolute isolated AIQT home | AIQT runtime |

`evaluate` reads the workspace through
`$AIQT_POL_RUN_ROOT/workspace` and writes persistent evidence under
`$AIQT_POL_RESULTS_ROOT/$AIQT_POL_RUN_ID`. `submit` uses the same result path and
cleans only the marked directory at `$AIQT_POL_RUN_ROOT`.

Both commands reject missing or relative contract variables. Before reading,
writing, or cleaning, they cross-check the three `AIQT_POL_*` values against
`run-state.json` and the temporary run marker. Environment variables identify
the run; they do not override its recorded identity or paths.

All Cases use ordinary:

```bash
claude
```

The runner does not select, force, or score an internal agent. Internal skill or
subagent activity may be recorded as diagnostic observation, but cannot be a
critical expectation or pass/fail condition.

### Shell Exit Signal

Python cannot exit its parent shell. The run shell defines a wrapper around the
real console script.

`start` resolves `zsh` to an absolute executable path, generates
`<run-root>/shell/.zshrc`, and sets:

```text
ZDOTDIR=<run-root>/shell
```

It then changes the Python process working directory to the workspace and uses
`os.execve` to replace the Python process:

```python
os.execve(
    zsh_path,
    [zsh_path, "-d", "-i"],
    run_environment,
)
```

`-d` disables global zsh startup files while leaving the generated local
`.zshrc` enabled through `ZDOTDIR`. The generated `.zshrc`:

1. Sources `<run-root>/env.sh`.
2. Defines the `aiqt-pol` wrapper.
3. Displays the launch instructions.
4. Leaves the user at an interactive prompt in the workspace.

The dedicated shell does not source the user's `.zshrc`; it inherits the parent
process environment and then applies only the generated run environment. This
keeps the control wrapper deterministic.

At `start`, the runner resolves the console script with
`shutil.which("aiqt-pol")`, converts it to an absolute path, and embeds that path
in the wrapper. This avoids PATH shadowing and recursive function calls.

Conceptual wrapper:

```zsh
aiqt-pol() {
    command "/absolute/path/to/aiqt-pol" "$@"
    status=$?

    if [ "$status" -eq 99 ]; then
        exit 0
    fi

    return "$status"
}
```

Exit code `99` is an internal shell-control signal. Only a successfully completed
`submit` returns it. `submit --help` and other successful commands return `0` and
do not exit the shell.

## 9. `evaluate`

`evaluate` only works inside a prepared run shell.

### Transcript Discovery

It searches only the current workspace with:

```text
conversation-*.txt
```

Rules:

- Zero matches: fail; do not archive.
- Exactly one match: use it.
- More than one match: fail and list all candidates.
- Never choose the newest file.
- Never scan outside the workspace.
- Version 0.1 supports only Claude Code text exports.

### Evidence Archival

`evaluate`:

1. Copies the transcript to `evidence/transcript.txt`.
2. Copies the complete workspace to `evidence/workspace/`, excluding the
   exported `conversation-*.txt`.
3. Captures environment, fixture validation, and objective-check facts.
4. Performs the Case oracle checks after the Claude run.
5. Creates a machine-prefilled `run-log.md`.
6. Updates `run-state.json`.
7. Prints the absolute `run-log.md` path.

Before persistent evidence is promoted, staging receives a secret scan.
Credential, token, or private-key findings stop evaluation. Persistent evidence
is not overwritten, and the temporary workspace remains available for manual
remediation.

### Model Observation

`--model` records the expected model. Because the runner does not start Claude,
it cannot guarantee the actual model.

`evaluate` attempts to parse the model shown in the transcript header:

```yaml
expected_model: glm5.1
observed_model: glm5.1 | unknown
model_match: true | false | unknown
```

- Unknown model does not block archival.
- A clear mismatch is recorded as baseline drift.
- The human reviewer decides whether the run is an anomaly.

### Machine and Human Fields

The runner pre-fills only machine facts:

- run ID, Case ID, expected model, observed model, Python path
- installed bundle facts
- timestamps
- transcript and workspace evidence paths
- fixture validation
- objective checks
- baseline drift
- critical expectations (from cases.json)
- failed objective check IDs

Human judgment goes in two Markdown body sections, each starting as
`REVIEW_REQUIRED`:

```markdown
## Observed Behavior

REVIEW_REQUIRED

## Expected Behavior

REVIEW_REQUIRED
```

The runner does not classify runs. It does not use an LLM or heuristic
rules to decide a status, severity, or taxonomy.

### Evaluate Idempotency

The transcript SHA-256 is stored only in `run-state.json` to detect repeated
evaluation. This is not an archive-integrity claim.

- Already evaluated with the same transcript: do not overwrite evidence or the
  run log; print the existing run-log path.
- Already evaluated with changed transcript content: fail.
- Never overwrite human edits.

## 10. `submit`

`submit` only works inside the run shell.

It validates:

- `run-log.md` exists.
- No `REVIEW_REQUIRED` sentinel remains.
- YAML front matter is parseable and contains `case_id`, `run_id`, `evidence`.
- `evidence/transcript.txt` exists.
- `run-state.json` exists.
- The run was evaluated.

It then executes the internal chain:

```text
finalize -> clean
```

`finalize` validates run-log completion (no sentinel remaining) and machine
identity (parseable front matter with required keys), then records
`finalized_at` in both `run-log.md` and `run-state.json`. It does not make
files read-only. The runner does not claim archive immutability or tamper-proofing.
It does not validate Markdown content or impose a result taxonomy.

`clean` removes only the marked temporary run directory. Persistent results
remain. After cleanup succeeds, `submit` records `submitted_at` in
`run-state.json`; this state timestamp means that cleanup completed and the run
entered the terminal `submitted` phase.

### Submit Recovery Matrix

Minimal run-local phase handling supports retry after partial failure:

| Phase | `submit` behavior |
|---|---|
| `prepared` | Error: run must be evaluated first |
| `evaluated` | Validate and finalize, then clean |
| `finalized` | Retry clean only |
| `submitted` | Return shell-exit signal `99` |
| cleaned before finalization | Error: illegal submit state |

On successful cleanup, the state becomes `submitted` and the command returns
`99`. The shell wrapper consumes `99`, exits with `0`, and returns control to the
original terminal.

Any failure returns a normal non-zero code, preserves the workspace and evidence,
and keeps the run shell open.

## 11. Minimal Run State

`run-state.json` is local to one run. It is not a registry.

It records only facts needed for the three-stage flow and partial submit retry:

```text
run_id
case_id
model
python_path
phase: prepared | evaluated | finalized | submitted
prepared_at
evaluated_at
finalized_at
submitted_at
transcript_sha256
temporary_run_root
```

`finalized_at` is set when human judgment validation succeeds.
`submitted_at` is set only after temporary cleanup succeeds.

There is no global current-run pointer, open campaign, cross-run lookup, linked
run, or automatic orphan discovery.

If the run shell exits before submission:

- The temporary directory remains.
- The runner does not offer resume or automatic cleanup.
- A later `start` is not blocked.
- The user may inspect or manually delete the printed temporary directory.

This is an accepted version 0.1 limitation.

## 12. Case Specification Changes

All Cases represent normal Claude Code usage. Remove these fields and concepts
from `cases.json`, its schema, generated Case Pack sections, and Harness code:

- `variants`
- `variant_kind`
- `linked_run`
- `target_agent`
- `routing_mode`
- `invocation_template`
- `forced-correct`
- `forced-wrong`
- `rerun`

Every `start` creates a new independent run. Repeated execution of a Case is
identified manually in the run log when relevant.

Delete Case 12. Its sole purpose was forced wrong-agent routing, which is outside
the product-result responsibility boundary.

Keep stable IDs:

```text
case-01 through case-11
```

Do not renumber Cases or existing fixtures.

### Migration Ordering

Case-spec migration is the first implementation unit and a prerequisite for the
single-runner code.

The unit must update together:

1. `cases.schema.json`: remove `variants` from required fields and properties;
   remove `forced-misrouting` from the `scenario` enum.
2. `cases.json`: remove every `variants` object and delete Case 12.
3. `spec.py`: remove rerun validation, `variant_for`, and variant rendering.
4. Case Pack generated sections and expectation-anchor tests.
5. Spec fixtures and tests that construct or assert variant data.

These changes are atomic: do not commit a schema that rejects the checked-in
`cases.json`, and do not begin new runner implementation while the old variant
schema remains the source of truth.

Only after `load_case_document()` and Case Pack rendering pass against the new
Case 1-11 document may implementation remove variant parameters from prepare,
state, archive, CLI, and their tests.

## 13. Removed Integrity Features

Delete:

- `archive-manifest.json`
- Whole-archive hash generation
- `verify_archive`
- `verify` CLI
- Verify tests
- Documentation claiming immutable or hash-verified evidence

The transcript SHA-256 retained in `run-state.json` exists only for evaluate
idempotency.

## 14. Existing Data and Migration

- Do not migrate or delete existing `results/campaign_*` directories.
- Treat them as historical evidence produced by the old Harness.
- New runs use `results/<run-id>/`.
- Remove the old campaign CLI, campaign registry, campaign summary, routing
  variants, and linked-run implementation.
- Reuse focused fixture, prepare, archive, secret-scan, objective-check, and
  run-log validation functions where they still match this design.
- Update the old Harness design, README, test instructions, and Case Pack so this
  document is the single source of truth for operator behavior.

## 15. Error Principles

Every error:

- Exits non-zero.
- States what failed.
- States what the operator must do next.
- Does not guess among ambiguous transcripts.
- Does not overwrite existing evidence.
- Does not delete the workspace after failed evaluation or submission.

No automatic repair is performed for plugin conflicts, secret findings, changed
transcripts, or invalid human judgment.

## 16. Test Strategy

### Unit Tests

- Fixed bundle setup and stale-install detection.
- Forbidden vertical-bundle rejection.
- Python default and override resolution.
- Fixture verification before run creation.
- Transcript discovery with zero, one, and multiple matches.
- Model header parsing: match, mismatch, unknown.
- `REVIEW_REQUIRED` validation.
- Evaluate idempotency with unchanged and changed transcripts.
- Submit recovery matrix.
- Exit-code `99` emitted only after successful submission.

### Shell Integration Tests

Using `zsh`:

- `start` enters the workspace with the expected environment.
- Wrapper invokes the baked absolute console-script path.
- PATH shadowing cannot redirect the wrapper.
- `submit --help` does not exit the shell.
- Successful `submit` exits the run shell and returns the parent command to its
  original directory.
- Failed `submit` leaves the shell and workspace active.

### End-to-End Test

In temporary result and staging roots:

```text
setup
-> start one fixture Case
-> create exactly one transcript export
-> evaluate
-> fill run log
-> submit
```

Assertions:

- No campaign or variant input is required.
- Persistent result lives under `results/<run-id>/`.
- Evidence and completed run log remain.
- Temporary run directory is removed only after successful submission.

## 17. Acceptance Criteria

- Main workflow uses `setup` once, then `start`, `evaluate`, and `submit`.
- Human work is limited to Claude interaction, transcript export, and run-log
  judgment.
- Users never copy IDs, paths, or environment setup commands.
- All Cases launch ordinary `claude`.
- Each `start` is an independent run.
- Ambiguous transcript discovery always stops.
- Failed evaluation or submission preserves the workspace.
- Successful submission validates judgment, cleans temporary data, and exits the
  run shell.
- No campaign, routing variant, verify command, archive manifest, resume system,
  or automatic transcript judgment remains.
