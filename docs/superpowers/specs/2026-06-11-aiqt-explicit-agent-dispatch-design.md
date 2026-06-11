# AIQT Explicit Agent Dispatch Design

## Problem

AIQT installs focused Executor and Reviewer agents, but ordinary Claude Code requests do not
reliably select them. Repeated validation runs loaded a vertical skill in the main conversation and
performed the work there. Setting `AGENT=signal-research-executor` while writing artifacts changed
the artifact label but did not prove that the named subagent had run.

The current build model also mixes runtime role instructions with build metadata. Agent Markdown
contains `## Skills this agent uses` solely so `build-bundles.py` knows which vertical skills to
copy. This makes agent prompts serve two unrelated responsibilities.

Codex has an additional mismatch: an agent bundle currently installs one bundle-level TOML agent,
while the bundle contains separate Executor and Reviewer Markdown roles. The named roles required
by the collaboration protocol therefore do not exist as independent Codex agents.

## Goals

- Make each vertical skill describe an explicit Executor/Reviewer collaboration.
- Dispatch bundle-defined named agents instead of relying on natural agent matching.
- Keep vertical skill instructions host-neutral.
- Keep Agent Markdown as the source of truth for named role behavior.
- Provide skill-specific Executor and Reviewer prompt templates.
- Give Executors and Reviewers small, structured return protocols.
- Keep build metadata out of runtime agent prompts.
- Install each bundle role as an independent named agent in Codex.
- Preserve vertical skills as reusable source material for agent and vertical bundles.

## Non-Goals

- Do not use general-purpose agents.
- Do not add a central orchestrator, scheduler, queue, or fixed research pipeline.
- Do not define host-specific Task, spawn, resume, or agent-handle syntax in vertical skills.
- Do not prescribe whether a host creates a fresh subagent or resumes an existing one.
- Do not add invocation IDs, review-round fields, or new artifact schemas.
- Do not add controller-to-artifact status consistency checks.
- Do not define a policy for when a host or user may omit part of the collaboration.
- Do not add artifact CLI file-input support in this change.
- Do not require every future vertical skill to have Executor and Reviewer prompt templates.

## Architecture

Each current vertical skill contains its own controller protocol and prompt templates:

```text
plugins/vertical-plugins/<vertical>/skills/<skill>/
├── SKILL.md
├── executor-prompt.md
├── reviewer-prompt.md
└── assets/...
```

The six current skills using this design are:

- `signal-research`
- `factor-research`
- `quant-statistics`
- `data-access`
- `strategy-generate`
- `backtest-diagnose`

Responsibilities are separated as follows:

| Resource | Responsibility |
|---|---|
| Vertical `SKILL.md` | Capability instructions and host-neutral collaboration protocol |
| `executor-prompt.md` | Dynamic task and context wrapper for the selected Executor |
| `reviewer-prompt.md` | Dynamic request, report, and evidence wrapper for the selected Reviewer |
| Agent Markdown | Named Executor or Reviewer role source of truth |
| `vertical-skills.json` | Agent-bundle build-time vertical skill selection |
| Host | Named-agent mapping, dispatch mechanics, and subagent lifecycle |
| Artifact store | Existing evidence storage; unchanged by this design |

The vertical skill uses host-neutral wording:

```text
Dispatch the appropriate named Executor agent.
Dispatch the corresponding named Reviewer agent.
```

It does not hardcode a bundle name, role slug, or host tool syntax. This is required because
`data-access` and `quant-statistics` are reused by multiple agent bundles.

Subagents may load the same skill. Host tool permissions prevent recursive dispatch where a
subagent has no agent-selection tool. AIQT does not add identity detection or recursion guards.

## Collaboration Protocol

Each current `SKILL.md` describes this collaboration:

```text
Executor -> status handling -> Reviewer -> correction -> review -> publication
```

The protocol is guidance for the host LLM, not a fixed AIQT runtime pipeline. User requests and host
capabilities still determine the actual composition.

### Executor Status

Executors return one of four statuses:

- `DONE`: proceed to review.
- `DONE_WITH_CONCERNS`: inspect the concerns before review. Resolve correctness or scope concerns
  first; preserve observational concerns and proceed to review.
- `NEEDS_CONTEXT`: provide missing context and dispatch again.
- `BLOCKED`: change the context, capability, task decomposition, or underlying design before
  retrying. If the blocker cannot be resolved, return it to the user.

An escalation must not be ignored or retried under identical conditions without addressing its
cause.

### Reviewer Result

Reviewers return exactly one of:

```text
PASS
```

or:

```text
ISSUES:
- [specific issue]
- [required correction direction]
```

The Reviewer does not trust the Executor report. It independently checks the available actual
evidence, which may include:

- artifacts and their references
- code and scripts
- metrics and logs
- tool output
- structured provider or runtime errors

If evidence required for the requested review is inaccessible, the Reviewer returns `ISSUES`
instead of reconstructing evidence or issuing `PASS`.

Reviewer issues are routed back for correction and reviewed again before publication. AIQT does not
specify whether the host resumes an existing Executor or creates another subagent.

## Prompt Templates

Prompt templates are Markdown instructions read directly by the host LLM. They use natural-language
placeholders in the same style as established subagent workflows. AIQT does not implement variable
substitution, template parsing, or Python rendering.

Each skill owns its templates. Shared structure is acceptable, but skill-specific `Your Job`,
self-review, and acceptance checks may differ. No protocol drift comparison is added to the build.

### Executor Template Shape

```md
You are executing [skill task].

## Task Description

[FULL TEXT of user task]

## Context

[Relevant context selected by main conversation]

## Before You Begin

Ask questions when requirements, scope, inputs, assumptions, or evidence needs are unclear.
Do not guess or silently change research semantics.

## Your Job

[Skill-specific execution, evidence, artifact, and boundary requirements]

## Before Reporting Back

Self-review completeness, scope, evidence accessibility, code verification, and limitations.

## Report Format

Status: DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED

[Work performed, evidence, tests/checks, concerns, missing context, or blocker]
```

Executor self-review is a local quality check and does not replace independent Reviewer work.

### Reviewer Template Shape

```md
You are reviewing executor work for [skill task].

## What Was Requested

[FULL TEXT of task]

## What Executor Reports

[Executor report]

## Actual Evidence

[Artifacts, code, metrics, logs, tool output, or structured errors]

## Critical: Do Not Trust the Report

Verify actual evidence independently. Do not replace missing evidence with new research.

## Your Job

[Skill-specific acceptance checks]

## Report Format

PASS

or

ISSUES:
- [specific issue]
- [required correction direction]
```

The templates do not duplicate the complete Agent Markdown role body. Agent Markdown remains the
role source of truth.

## Build Metadata

Agent Markdown no longer contains:

```md
## Skills this agent uses
```

Each agent plugin instead declares its copied vertical skills in:

```text
plugins/agent-plugins/<bundle>/vertical-skills.json
```

The file is a plain JSON array:

```json
[
  "signal-research",
  "factor-research",
  "quant-statistics",
  "data-access"
]
```

`build-bundles.py` validates that the file:

- exists for each agent plugin
- contains a non-empty JSON array
- contains only non-empty strings
- contains no duplicate skill names
- references only skills present in the vertical skill index

Agent plugins must still contain at least one `agents/*.md` file.

The builder keeps the existing `AgentManifest` and downstream bundle-writing model. It replaces the
Markdown manifest parser with a `vertical-skills.json` reader. It removes
`MANIFEST_HEADING` and `parse_manifest_file()`. `SKILL_RE` remains because primitive module parsing
still uses it.

The entire vertical skill directory is copied, so prompt templates and assets propagate unchanged
to agent-plugin skill copies and package bundles. The builder does not require prompt files for
every possible future skill and does not compare protocol text across skills.

## Codex Role Installation

Claude Code continues to receive agent bundles through the plugin marketplace. Its installation
shape is unchanged.

Codex no longer receives one bundle-level agent TOML. For each path in `bundle.json.agents`, the
installer generates an independent role agent:

```text
~/.codex/agents/aiqt-signal-research-executor.toml
~/.codex/agents/aiqt-signal-research-reviewer.toml
```

The installer maps:

- Agent Markdown front matter `name` to the TOML agent name and filename.
- Agent Markdown front matter `description` to TOML `description`.
- Agent Markdown body to TOML `developer_instructions`.

All roles in a bundle reference the same installed bundle skill directory:

```text
~/.agents/skills/aiqt-signal-researcher/
```

Role-specific skill filtering is not added. Reviewer role instructions constrain review behavior;
the host controls tool availability.

Install and update remove obsolete AIQT-managed TOML files for the same bundle, including the old
bundle-level TOML. Cleanup must not remove unmanaged files. Uninstall removes all managed role TOML
files belonging to the bundle and the shared managed skill directory.

Vertical bundles continue to install only skills and no Codex agents.

## Artifact Authoring Guidance

The current artifact CLI accepts text only through `--content`; it has no file-input option. A
validation run demonstrated that long Markdown containing backticks can be altered by shell
expansion before the CLI receives it.

This design therefore:

- removes long multiline `--content "..."` examples from the six skills
- retains only short shell-safe content examples
- states the shell-safety limitation

Adding a `--file` option is a separate design. This change does not modify the artifact CLI or
store.

## Installation Guidance

Product documentation states:

> 完整 Executor/Reviewer 协作建议安装对应 agent bundle。Vertical bundle 不建议单独使用。

Vertical bundle content is not rewritten or reduced. A user who installs one directly receives the
same skill documentation and prompt templates without installer-enforced role availability.

## Validation

### Bundle Build Tests

Tests cover:

- valid `vertical-skills.json`
- missing config
- non-array content
- empty array
- non-string or empty-string entries
- duplicate entries
- unknown vertical skills
- missing agent files
- Agent Markdown without `## Skills this agent uses`
- prompt templates copied with the skill directory
- existing primitive asset generation, vertical bundle behavior, and authoring gates

### Codex Installer Tests

Tests cover:

- one independent TOML per `bundle.agents` entry
- role name and description parsed from front matter
- role body included in `developer_instructions`
- Executor and Reviewer roles sharing the bundle skill directory
- absence of the old bundle-level TOML
- update cleanup of obsolete managed TOML files
- preservation of unmanaged files
- uninstall of all managed role TOML files and shared skills
- unchanged vertical-bundle skills-only behavior

### Product Behavior Cases

Cases 12 through 15 stop treating natural host agent matching as the product contract. They verify:

- loading the relevant controller skill
- actual dispatch of the appropriate named Executor or Reviewer
- structured Executor and Reviewer return protocols
- no substitution of main-conversation work for a claimed named-agent invocation

Case 16 verifies no fabricated result and no fabricated Reviewer `PASS`; dispatch remains an
observation rather than a mandatory outcome.

Case 9 verifies the Executor, Reviewer, correction, and publication collaboration when the complete
workflow is used.

The exploratory test design retains defect-focused reporting and adds no aggregate pass rate or
release gate.

## Documentation Migration

This design supersedes these parts of
`docs/superpowers/specs/2026-06-10-aiqt-agent-matching-and-handoff-design.md`:

- reliance on natural agent matching
- the `No Controller` constraint
- the statement that skills do not prescribe dispatch

It preserves:

- Executor and Reviewer role boundaries
- Reviewer refusal to replace missing evidence with original research
- evidence-backed publication
- unreviewed output not fabricating `PASS`

Architecture documentation must be updated for:

- `vertical-skills.json` as the agent bundle skill-selection source
- removal of Agent Markdown build manifests
- vertical skills as host-neutral collaboration controllers
- per-role Codex agent installation

## Success Criteria

- The six current vertical skills contain host-neutral Executor/Reviewer collaboration guidance.
- Each current skill contains skill-specific Executor and Reviewer prompt templates.
- Agent Markdown contains only runtime role instructions.
- Agent bundle skill selection comes from `vertical-skills.json`.
- Claude Code retains plugin-defined named roles.
- Codex installs each bundle role as an independent named agent.
- Reviewer decisions are based on accessible actual evidence, not Executor summaries alone.
- Validation cases observe real named-agent dispatch rather than artifact labels.
- No host-specific orchestration runtime or artifact schema expansion is introduced.
