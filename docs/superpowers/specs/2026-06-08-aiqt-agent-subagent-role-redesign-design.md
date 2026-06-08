# AIQT Agent Subagent Role Redesign Design

## Problem

AIQT agent plugin markdown currently defines `signal-researcher` and `strategy-builder` as
Controller agents. Those files tell the agent to coordinate a Stage Executor and Stage Reviewer.

That shape is wrong for Claude Code plugin agents. Claude Code treats custom agents as subagents,
and subagents cannot spawn additional subagents. A Controller placed under `agents/` cannot reliably
run the intended Executor/Reviewer loop when it is invoked as a subagent.

The project design already says the Controller is a skill-level prompt protocol using host subagent
capability, not a self-built runtime. The main conversation is the host-level coordinator. The
plugin `agents/` directory should contain the focused subagents that the main conversation can
dispatch.

## Goals

- Replace Controller-style agent markdown with real Executor and Reviewer subagent roles.
- Keep the main conversation as the Controller.
- Keep vertical skills reusable across agent bundles.
- Avoid hard binding a vertical skill to a specific agent plugin.
- Attribute artifacts to the exact subagent that produced them.
- Add build-time guardrails that prevent vertical skills from hardcoding agent plugins or other
  skills as implementation dependencies.
- Preserve the existing bundle build model: agent manifests declare skill needs, and generated
  bundles include all agent markdown files.

## Non-Goals

- Do not create a self-managed agent runtime, scheduler, queue, or autonomous loop.
- Do not make Reviewer agents execute new research or alternative result generation.
- Do not bind each vertical skill to one specific Executor/Reviewer pair.
- Do not remove the existing agent skill manifest mechanism.
- Do not change artifact store semantics beyond the examples and expected slug usage.

## Architecture

Use the main conversation as the Controller:

```text
User request
  -> main conversation selects a vertical skill
  -> main conversation selects matching Executor and Reviewer subagents from the installed bundle
  -> Executor performs the work and writes evidence artifacts
  -> Reviewer checks the Executor draft and referenced artifacts
  -> main conversation publishes only after PASS or a reviewed stopped output
```

The main conversation owns:

- selecting the suitable skill and bundle roles
- building explicit context for the Executor
- passing allowed outputs, handoff outputs, forbidden outputs, and artifact requirements
- passing the draft and artifact references to the Reviewer
- looping on Reviewer issues
- publishing the final user-visible answer

The main conversation does not need its own agent markdown file.

## Agent Markdown

Agent plugin `agents/` files become role subagents, not Controllers.

For the `signal-researcher` bundle:

```text
plugins/agent-plugins/signal-researcher/agents/
  signal-research-executor.md
  signal-research-reviewer.md
```

For the `strategy-builder` bundle:

```text
plugins/agent-plugins/strategy-builder/agents/
  strategy-build-executor.md
  strategy-build-reviewer.md
```

Executor agents:

- perform bundle-scope research, calculation, scripts, diagnostics, and draft generation
- use bundled skills and AIQT primitives to produce traceable evidence
- write artifact calls using `AGENT=<executor-subagent-slug>`
- return a draft and artifact references to the main conversation
- do not publish the final user-visible answer
- must not give buy/sell advice, live order instructions, portfolio weights, or risk
  pass/hold/reject decisions
- must not fabricate data, silently change fallback scope, or use synthetic data as evidence

Reviewer agents:

- independently review the Executor draft and referenced artifacts
- do not do new research
- do not calculate alternative results
- may re-run AIQT primitives to verify Executor evidence accuracy; this is verification, not
  replacement research
- do not rewrite the final report
- may write review artifacts or summaries using `AGENT=<reviewer-subagent-slug>`
- return exactly `PASS` or `ISSUES:` with specific required corrections

Reviewer agents do not need skills.

## Agent Skill Manifest

The existing manifest rule remains:

```md
## Skills this agent uses

`skill-one` · `skill-two`
```

Only Executor agent markdown should include this section. Reviewer agent markdown should omit it.

`scripts/build-bundles.py` already supports this shape:

- it scans all `agents/*.md`
- files without `## Skills this agent uses` are skipped
- a bundle fails only if no agent file has a manifest section
- manifest skills are deduped and synced from `plugins/vertical-plugins`
- generated `bundle.json.agents` includes all agent markdown files, not only files with manifests

Add a regression test to lock this invariant:

- an agent bundle with one Executor manifest and one Reviewer without a manifest passes
- generated `bundle.json.agents` lists both agent files
- generated `bundle.json.skills` comes only from the Executor manifest
- synced `plugins/agent-plugins/<bundle>/skills/` contains only manifest skills

## Vertical Skills

Vertical skills remain the source of truth for capability instructions. They should not know which
agent plugin consumes them.

Remove from vertical `SKILL.md` files:

- `Agent protocol: plugins/agent-plugins/...`
- statements that say an agent plugin manages the Executor/Reviewer loop
- old hardcoded agent role names such as `Signal Researcher` and `Strategy Builder`
- old artifact examples using `signal-researcher` or `strategy-builder`

Use generic capability wording. For example, data access should say:

```text
Use this skill when a research task needs market data.
```

Artifact Protocol examples should use current subagent slugs:

```bash
AGENT=signal-research-executor
SKILL=signal-research
```

or:

```bash
AGENT=strategy-build-executor
SKILL=strategy-generate
```

The core rule is:

```text
AGENT=current-subagent-slug
```

Executor research evidence uses the Executor slug. Reviewer review artifacts, if any, use the
Reviewer slug. This preserves role-level attribution:

```text
.aiqt/runs/<run>/signal-research-executor/signal-research/<call_id>/
.aiqt/runs/<run>/signal-research-reviewer/<review-skill-or-review>/<call_id>/
```

The main conversation publishes the final answer and references Executor/Reviewer artifacts. It does
not need to create a fake `signal-researcher` or `strategy-builder` artifact directory.

## Authoring Gates

Add build-time validation for vertical skills. This should run during bundle build before generated
resources are trusted.

Scope:

```text
plugins/vertical-plugins/**/skills/*/SKILL.md
```

Hard fail if a vertical skill hardcodes an agent plugin name:

- slugs from `plugins/agent-plugins/*`, currently `signal-researcher` and `strategy-builder`
- display names derived from those slugs, currently `Signal Researcher` and `Strategy Builder`

Do not include vertical bundle names such as `data-source` in this gate.

Hard fail if a vertical skill writes another skill as an implementation dependency. Detect high-risk
contexts rather than banning all skill-name text:

- `use`, `invoke`, `call`, `delegate`, `dispatch`, `run`, or `apply` followed by a known other skill
- paths or links pointing at another `skills/<skill>/SKILL.md`
- headings such as `## Depends on skills`

Allow legitimate current-skill and artifact text:

- `SKILL=<current-skill>`
- CLI commands using `--skill "$SKILL"`
- artifact paths for the current skill
- generated agent bundle manifests outside vertical skill source files

The gate is about authoring source truth. Generated `plugins/agent-plugins/*/skills` and
`src/ai_quant_toolkit/bundles/*` inherit vertical text after build.

## Tests

Add focused regression tests:

1. `build-bundles.py` allows an Executor agent with manifest and a Reviewer agent without manifest.
2. Generated `bundle.json.agents` includes both Executor and Reviewer files.
3. Generated `bundle.json.skills` and synced agent `skills/` come only from manifest skills.
4. Vertical skill text containing `Agent protocol:` fails.
5. Vertical skill text containing old agent plugin slugs or display names fails. This covers
   protocol lines, capability descriptions, artifact examples, and front matter.
6. Vertical skill text that calls or depends on another skill fails.
7. Artifact examples in source vertical skills use Executor subagent slugs.

## Success Criteria

- Agent plugin markdown represents true subagent roles.
- Controller responsibility lives in the main conversation.
- Vertical skills contain no agent plugin hard bindings.
- Executor and Reviewer artifacts are attributed by subagent slug.
- Reviewer agents can exist without skill manifests.
- Bundle build preserves all agent files while syncing only manifest-declared skills.
- Build validation catches vertical skill hard bindings and skill-dependency authoring drift.
