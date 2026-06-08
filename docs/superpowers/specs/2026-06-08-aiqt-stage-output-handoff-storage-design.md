# AIQT Stage Output And Handoff Storage Design

## Status

Approved design for implementation planning.

## Context

AIQT is a plugin-first quant research toolkit. It depends on AI coding tools such as Codex and Claude Code for interaction and reasoning. It must persist research artifacts inside the user's project without becoming a standalone agent runtime, trading workstation, or autonomous agent loop.

The PRD requires stage output and handoff behavior:

- Each stage output's primary artifact is Markdown.
- Code, data, charts, images, logs, and similar files are attachments referenced from Markdown.
- Existing user assets are external references. AIQT must not automatically move, copy, or reorganize them.
- Stages can be invoked freely. A user may run one stage, combine several agents and skills in one task, stop, resume later, or use outputs from older work.

Vibe-Trading's run persistence is useful as a reference for durable run directories, state files, event logs, artifacts, code, logs, and run cards. AIQT must not copy Vibe-Trading's single `AgentLoop.run()` assumption, run-level prompt file, or autonomous execution model.

## Design Goal

Provide a small, durable storage protocol for AIQT-generated research output:

- one run directory per research task or work packet;
- agent-level Markdown summaries as the human-readable source of truth;
- skill-call directories for generated code, artifacts, logs, and machine-readable manifests;
- per-session write cursors that support multiple AI coding tool sessions without shared-state overwrite bugs;
- enough CLI structure for agents to write and find outputs predictably.

## Non-Goals

- No autonomous agent loop.
- No complete transcript capture.
- No run-level request file.
- No run-level inputs file.
- No run-level summary in MVP.
- No stage object graph in MVP.
- No separate handoff object in MVP.
- No central run index in MVP.
- No delete, move, merge, or garbage-collection commands in MVP.
- No machine-readable JSON copy of agent summaries.

## Storage Root

AIQT stores run data under the user's project:

```text
.aiqt/
```

This project-local artifact root is separate from AIQT's global runtime home such as `~/.aiqt`.
Global runtime discovery keeps using the existing `AIQT_HOME` and `aiqt_home()` behavior. Artifact
storage uses a project root resolver.

Artifact root resolution:

1. If `--root <path>` is provided, use `<path>/.aiqt`.
2. Otherwise walk upward from the current working directory and use the first ancestor that already
   contains `.aiqt/`.
3. If no ancestor contains `.aiqt/`, `run create` creates `.aiqt/` in the current working directory.
4. If no ancestor contains `.aiqt/`, write commands other than `run create` fail unless `--root`
   points at a project root.

This keeps first use simple while avoiding accidental writes to the global AIQT configuration
directory.

The MVP uses this layout:

```text
.aiqt/
├── sessions/
│   ├── codex/
│   │   └── <session_hash>.json
│   └── claude/
│       └── <session_hash>.json
└── runs/
    └── run_20260608_111300_a1b2c3/
        ├── state.json
        ├── events.jsonl
        ├── signal-researcher/
        │   ├── signal-researcher-summary.md
        │   ├── data-access/
        │   │   └── call_20260608_111420_d4e5f6/
        │   │       ├── manifest.json
        │   │       ├── artifacts/
        │   │       ├── code/
        │   │       └── logs/
        │   │           ├── stdout.txt
        │   │           └── stderr.txt
        │   └── factor-research/
        │       └── call_20260608_111500_a1b2c3/
        │           ├── manifest.json
        │           ├── artifacts/
        │           ├── code/
        │           └── logs/
        │               ├── stdout.txt
        │               └── stderr.txt
        └── strategy-builder/
            ├── strategy-builder-summary.md
            └── backtest-diagnose/
                └── call_20260608_112000_9a8b7c/
                    ├── manifest.json
                    ├── artifacts/
                    ├── code/
                    └── logs/
                        ├── stdout.txt
                        └── stderr.txt
```

## Core Model

A run is a research task or work packet. It is not a pipeline and it is not a single prompt. One run may contain one or more agent directories. Each agent directory may contain one or more skill directories. Each skill invocation gets a unique `call_id` directory.

Agent summaries are the primary stage output surface. Skill calls do not produce mandatory Markdown summaries. Skill calls persist evidence: generated artifacts, generated code, logs, and a manifest.

This model supports a free-form AI coding workflow:

- a user can stop after one agent summary;
- a user can return later and add more calls to the same run;
- a user can use previous run outputs as external references in a new run's agent summary;
- multiple Codex or Claude Code sessions can work independently or explicitly target the same run.

## Identifiers

Run IDs use a stable machine-readable format:

```text
run_yyyymmdd_hhmmss_xxxxxx
```

Call IDs use the same timestamp plus random suffix shape:

```text
call_yyyymmdd_hhmmss_xxxxxx
```

Run titles are optional metadata in `state.json`. Titles are not used in directory names.

Agent and skill names are open slugs. The CLI must not maintain a hard-coded whitelist because AIQT uses a small core with extensible edge skills and agents. The CLI only validates path safety:

- lower-case letters, numbers, and hyphens;
- length from 1 to 64 characters;
- no slash;
- no dot path components;
- no spaces;
- no `..`.

Examples:

```text
signal-researcher
strategy-builder
portfolio-manager
risk-manager
data-access
factor-research
```

## Session Cursors

AIQT must support multiple AI coding tool sessions, including several sessions from the same tool. A shared `.aiqt/state.json` sessions map would be unsafe because concurrent writers can lose each other's entries with last-write-wins JSON writes.

The MVP shards session cursors into one file per client session:

```text
.aiqt/sessions/<client>/<session_hash>.json
```

Example:

```json
{
  "schema_version": "0.1",
  "client": "claude",
  "session_id": "340e107b-2cd3-4c7e-9948-4facd5b4d12c",
  "write_run_id": "run_20260608_111300_a1b2c3",
  "updated_at": "2026-06-08T11:20:00+08:00"
}
```

The filename uses a session ID hash. The file content may store the original session ID for debugging.

Session key resolution order:

1. `CODEX_THREAD_ID` resolves to a Codex session.
2. `CLAUDE_CODE_SESSION_ID` resolves to a Claude Code session.
3. Explicit `--client <name> --session-id <id>` resolves to that session.
4. If no session key exists, there is no session cursor.

There is no PID-based or recent-run fallback. Without a session cursor, write operations require `--run-id`.

Run creation behavior:

- if a session key exists, `run create` automatically binds the session cursor to the new run;
- if no session key exists, `run create` creates the run but does not bind a session;

`run use --run-id <id>` updates the resolved session cursor's `write_run_id`. It does not modify
run state and it does not validate that the run is writable. It may bind a closed run so a user or
agent can inspect it as the session's default target. Later content writes still check run state and
reject writes to closed runs unless the run is reopened first.

`run reopen` changes run state only. It does not automatically bind the current session.

## Run State

`run/state.json` stores run lifecycle metadata only:

```json
{
  "schema_version": "0.1",
  "run_id": "run_20260608_111300_a1b2c3",
  "status": "in_progress",
  "title": "510300 momentum signal validation",
  "created_at": "2026-06-08T11:13:00+08:00",
  "updated_at": "2026-06-08T11:13:00+08:00",
  "closed_at": null
}
```

Allowed run statuses:

```text
in_progress
completed
stopped
```

`completed` and `stopped` map to the PRD's stage state vocabulary. Labels such as invalid, failed, insufficient, warning, and fragile are not run or agent states. They belong in Markdown sections such as `Why`, `Result`, or `Evidence And Limits`.

Only run-level operations update `run/state.json`:

- `run create`
- `run close`
- `run reopen`
- `run rename`

Content-level operations do not update `run/state.json`:

- agent summary writes
- skill call creation
- artifact writes
- code writes
- log appends
- call completion or failure

This avoids unnecessary shared mutable writes. Recent activity is read from `events.jsonl` when needed.

Closed runs reject content writes by default. A user or agent must explicitly reopen the run:

```bash
python -m ai_quant_toolkit artifact run reopen --run-id run_20260608_111300_a1b2c3 --reason "continue diagnostics after user follow-up"
```

The reopen reason is written to `events.jsonl` in the `run_reopened` event payload. It is not stored
in `state.json`.

## Events

Each run has append-only `events.jsonl`. It records AIQT lifecycle events. It is not a complete conversation trace and does not capture host transcripts.

Events use a strict envelope and flexible payload:

```json
{
  "ts": "2026-06-08T11:20:00+08:00",
  "type": "agent_summary_written",
  "run_id": "run_20260608_111300_a1b2c3",
  "payload": {
    "agent": "signal-researcher",
    "status": "completed",
    "path": "signal-researcher/signal-researcher-summary.md",
    "sha256": "..."
  }
}
```

The `run_id` is redundant because the file is inside the run directory, but it is useful for future cross-run aggregation.

MVP event writes use append mode and one JSON line per write, followed by flush. No central event index is created. The CLI may tail the last event line to show `last_activity_at` in `run list`; if tailing fails, it falls back to `state.updated_at`.

Programmatic agent status queries must read the latest matching `agent_summary_written` event for that agent. The CLI must not parse the Markdown `## State` section.

MVP event types:

| Type | When Emitted | Required Payload Fields |
|------|--------------|-------------------------|
| `run_created` | `run create` creates a run directory. | `status`, `title` |
| `run_closed` | `run close` changes run status to `completed` or `stopped`. | `status`, `reason` |
| `run_reopened` | `run reopen` changes run status to `in_progress`. | `reason` |
| `run_renamed` | `run rename` changes run title. | `old_title`, `new_title` |
| `session_bound` | `run create` or `run use` writes a session cursor. | `client`, `session_id`, `write_run_id` |
| `agent_summary_written` | `agent write-summary` writes an agent summary. | `agent`, `status`, `path`, `sha256`, `size_bytes` |
| `skill_call_created` | `call create` creates a call directory. | `agent`, `skill`, `call_id`, `path` |
| `skill_call_manifest_written` | `call complete`, `call fail`, or another manifest update writes `manifest.json`. | `agent`, `skill`, `call_id`, `status`, `path` |
| `artifact_written` | `call write-artifact` writes an artifact file. | `agent`, `skill`, `call_id`, `path`, `sha256`, `size_bytes`, `overwrite` |
| `code_written` | `call write-code` writes a code file. | `agent`, `skill`, `call_id`, `path`, `sha256`, `size_bytes`, `overwrite` |
| `log_appended` | `call append-log` appends to stdout or stderr. | `agent`, `skill`, `call_id`, `stream`, `path`, `size_bytes` |
| `external_ref_added` | A CLI command records an external user asset reference. | `agent`, `path`, `sha256` |

Event payloads may add fields over time. Existing required fields should remain stable for the
schema version.

## Agent Summaries

An agent summary is the primary human-readable stage output. It is the source of truth for that agent's result within the run.

Path:

```text
<run>/<agent>/<agent>-summary.md
```

Example:

```text
signal-researcher/signal-researcher-summary.md
```

The summary file is overwritten as the latest version. The MVP does not create versioned summary backups. The `agent_summary_written` event records the new file hash and size. If users need historical versions, they can use git or a future summary-history feature.

Recommended Markdown shell:

```markdown
# Signal Researcher Summary

## State
completed

## Input
...

## Why
...

## Summary
...

## Result
...

## Evidence And Limits
...

## Attachments
- `factor-research/call_20260608_111500_a1b2c3/artifacts/ic.csv` - IC table
- `data-access/call_20260608_111420_d4e5f6/artifacts/ohlcv.csv` - source OHLCV

## Recommended Next
- Handoff to: strategy-builder
- Reason: signal definition is testable; strategy rules and backtest diagnosis are missing
- Carry forward: `factor-research/call_20260608_111500_a1b2c3/artifacts/ic.csv`
```

The `Attachments` bullets use an agent-relative path in backticks, followed by a short description. The CLI does not validate this Markdown convention in MVP; skill and agent documentation instruct agents to follow it.

There is no `agent-summary.json`. Markdown is the SSOT. Machine-readable status comes from `events.jsonl`.

## Skill Calls

A skill call is a durable directory for one invocation of one skill by one agent:

```text
<run>/<agent>/<skill>/<call_id>/
```

Each call has:

```text
manifest.json
artifacts/
code/
logs/stdout.txt
logs/stderr.txt
```

The MVP does not create `tool-events.jsonl` inside calls. Run-level events plus raw stdout/stderr are enough.

Skill call manifest example:

```json
{
  "schema_version": "0.1",
  "agent": "signal-researcher",
  "skill": "factor-research",
  "call_id": "call_20260608_111500_a1b2c3",
  "status": "completed",
  "started_at": "2026-06-08T11:15:00+08:00",
  "updated_at": "2026-06-08T11:18:00+08:00",
  "completed_at": "2026-06-08T11:18:00+08:00",
  "artifacts": [
    {
      "path": "artifacts/ic.csv",
      "sha256": "...",
      "size_bytes": 1234
    }
  ],
  "code": [
    {
      "path": "code/factor_probe.py",
      "sha256": "...",
      "size_bytes": 4321
    }
  ],
  "logs": [
    {
      "path": "logs/stdout.txt",
      "size_bytes": 600
    },
    {
      "path": "logs/stderr.txt",
      "size_bytes": 0
    }
  ]
}
```

Allowed skill call statuses:

```text
in_progress
completed
failed
```

`failed` is allowed at skill-call level because tool execution can fail. It is not an agent conclusion state.

Manifest paths are call-relative. Agent summary attachment paths are agent-relative. CLI `show` commands can render absolute paths for convenience.

Manifest writes use atomic replace. Within one call directory, the creating session is expected to own updates. Cross-session sharing should use separate `call_id` directories.

## File Write Rules

Default write policy:

```text
artifacts/*       reject overwrite unless --overwrite
code/*            reject overwrite unless --overwrite
logs/stdout.txt   append
logs/stderr.txt   append
manifest.json     atomic replace
*-summary.md      overwrite latest summary
events.jsonl      append
state.json        atomic replace for run-level operations only
session cursor    atomic replace
```

Artifact and code names are explicit safe filenames supplied with `--name`. The CLI sanitizes file names and rejects unsafe paths.

## External References

AIQT must not move, copy, or reorganize user assets. External references appear in agent summary `Input`, `Evidence And Limits`, or `Attachments` sections.

If the CLI records external references, it records them as events with optional hash metadata:

```json
{
  "ts": "2026-06-08T11:16:00+08:00",
  "type": "external_ref_added",
  "run_id": "run_20260608_111300_a1b2c3",
  "payload": {
    "agent": "signal-researcher",
    "path": "notebooks/factor_probe.ipynb",
    "sha256": null
  }
}
```

Hashing is optional because external files may be large or may change during user work.

## Handoff

The MVP does not create a separate handoff file or object.

Handoff intent lives in the agent summary's `Recommended Next` section:

```markdown
## Recommended Next
- Handoff to: strategy-builder
- Reason: signal definition is valid enough to test strategy rules
- Carry forward: `factor-research/call_20260608_111500_a1b2c3/artifacts/ic.csv`
```

This keeps MVP storage small while satisfying the PRD's requirement that stage output include recommended next steps and carry-forward context.

A later feature may add `handoffs/` if handoffs gain their own lifecycle, review state, or cross-run query needs.

## CLI Surface

Minimal MVP commands:

```bash
python -m ai_quant_toolkit artifact run create
python -m ai_quant_toolkit artifact run list
python -m ai_quant_toolkit artifact run show
python -m ai_quant_toolkit artifact run use
python -m ai_quant_toolkit artifact run close
python -m ai_quant_toolkit artifact run reopen
python -m ai_quant_toolkit artifact run rename

python -m ai_quant_toolkit artifact agent write-summary

python -m ai_quant_toolkit artifact call create
python -m ai_quant_toolkit artifact call write-artifact
python -m ai_quant_toolkit artifact call write-code
python -m ai_quant_toolkit artifact call append-log
python -m ai_quant_toolkit artifact call complete
python -m ai_quant_toolkit artifact call fail
python -m ai_quant_toolkit artifact call show
```

No delete, move, merge, or garbage collection commands in MVP.

Write target resolution:

1. explicit `--run-id`;
2. session cursor `write_run_id`;
3. fail with a clear error.

There is no fallback to the most recent run or fuzzy title matching.

Tool-facing commands support `--json`. Skill documentation should instruct agents to use `--json`.

Example `run create --json` output:

```json
{
  "run_id": "run_20260608_111300_a1b2c3",
  "path": ".aiqt/runs/run_20260608_111300_a1b2c3",
  "bound_session": true
}
```

Example `run list --json` output:

```json
{
  "runs": [
    {
      "run_id": "run_20260608_111300_a1b2c3",
      "path": ".aiqt/runs/run_20260608_111300_a1b2c3",
      "status": "in_progress",
      "title": "510300 momentum signal validation",
      "created_at": "2026-06-08T11:13:00+08:00",
      "updated_at": "2026-06-08T11:13:00+08:00",
      "closed_at": null,
      "last_activity_at": "2026-06-08T11:20:00+08:00"
    }
  ]
}
```

Example `call create --json` output:

```json
{
  "run_id": "run_20260608_111300_a1b2c3",
  "agent": "signal-researcher",
  "skill": "factor-research",
  "call_id": "call_20260608_111500_a1b2c3",
  "path": ".aiqt/runs/run_20260608_111300_a1b2c3/signal-researcher/factor-research/call_20260608_111500_a1b2c3"
}
```

## Skill Documentation Updates

Agent plugin skill files under `plugins/agent-plugins` are generated resources. They must not be edited directly.

Artifact protocol guidance should be added to the vertical skill sources under:

```text
plugins/vertical-plugins/*/skills/*/SKILL.md
```

After editing vertical sources, run:

```bash
python3 scripts/build-bundles.py
```

## Testing Approach

Implementation should add focused tests for:

- run directory creation and state schema;
- session cursor sharding and binding;
- run target resolution from explicit `--run-id` and session cursor;
- no write without `--run-id` when no session exists;
- closed run write rejection and explicit reopen;
- agent summary write path, overwrite behavior, event entry, and hash;
- call directory creation;
- manifest atomic update behavior;
- artifact/code overwrite rejection and `--overwrite`;
- log append behavior;
- run list sorting by last event timestamp with fallback to state timestamp;
- path slug and filename safety;
- existing `write_text_artifact()` compatibility.

## Risks And Mitigations

Risk: multiple sessions write the same run concurrently.

Mitigation: session cursors are sharded; skill calls are isolated by `call_id`; central events are append-only; shared state writes are limited to explicit run-level operations.

Risk: Markdown SSOT is hard for programs to parse.

Mitigation: programs query agent status from `events.jsonl` and skill artifacts from `manifest.json`. The CLI does not parse summary Markdown.

Risk: no run summary makes run browsing less rich.

Mitigation: `run list` uses `state.json` and latest event timestamp. A later research-path-review feature can add run summaries when closure semantics are clearer.

Risk: handoff as Markdown section is less queryable.

Mitigation: MVP prioritizes low-maintenance, human-readable stage output. A future handoff object can be added only when handoff lifecycle requirements are proven.

Risk: not updating `state.updated_at` on content writes makes `updated_at` less useful as activity time.

Mitigation: `updated_at` means run metadata update time. `last_activity_at` comes from `events.jsonl`.

## Acceptance Criteria

- AIQT can create a run under `.aiqt/runs`.
- AIQT can bind a session cursor without a shared sessions map.
- AIQT can create agent and skill call directories with safe slug validation.
- Agent summaries are Markdown-only and overwrite latest summary.
- Skill calls store machine-readable manifests and generated files under isolated call directories.
- Closed runs reject writes unless reopened.
- Artifact/code writes reject overwrite by default.
- Logs append.
- Events append lifecycle records with strict envelope and flexible payload.
- Handoff guidance is represented in agent summary `Recommended Next`.
- Existing `write_text_artifact()` behavior remains compatible.
