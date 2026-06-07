# Agent Skill SSOT Sync Design

## Problem

Agent plugins currently bundle local copies of skills under `plugins/agent-plugins/*/skills/`.
Those copies drift from `plugins/vertical-plugins/*/skills/`, creating multiple sources of truth.

The vertical plugin skill directories are the source of truth. Agent plugins should declare which
skills they need in their agent markdown, and a sync script should vendor those skills from the
vertical plugins into the agent plugin package.

Existing agent-local skill changes are legacy drift and should be discarded by the first sync.

## Goals

- Make `plugins/vertical-plugins/*/skills/*` the single source of truth for skill content.
- Make each agent plugin's required skills explicit in `plugins/agent-plugins/*/agents/*.md`.
- Replace agent-bundled skill directories from the vertical source during sync.
- Fail before mutation when the manifest or vertical skill sources are invalid.
- Add regression tests and a CI drift gate.

## Non-Goals

- Do not move agent-specific workflow text from stale bundled skills into vertical skills.
- Do not remove vendored agent skills entirely; agent plugins still bundle local `skills/` dirs.
- Do not add a general plugin packaging system.

## Manifest Contract

Each agent markdown file under `plugins/agent-plugins/<agent>/agents/*.md` must contain:

```md
## Skills this agent uses

`skill-one` · `skill-two`
```

Rules:

- The sync script parses only the `## Skills this agent uses` section.
- Any backticked token in that section is treated as a skill name.
- Parsing stops at the next `## ` heading or end of file.
- Multiple `agents/*.md` files in one agent plugin are merged into one plugin-level skill manifest.
- Missing or empty manifest sections are hard failures.
- Duplicate skill names within a manifest produce a stdout warning and are deduped, preserving first occurrence.

Initial manifests:

- `signal-researcher`: `signal-research`, `factor-research`, `quant-statistics`
- `strategy-builder`: `strategy-generate`, `backtest-diagnose`, `quant-statistics`

## Sync Script

Add `scripts/sync-agent-skills.py`.

CLI:

```bash
python3 scripts/sync-agent-skills.py
python3 scripts/sync-agent-skills.py --root /path/to/repo
```

Default root is the repository root inferred from the script location. Tests use `--root`.

The script runs in two phases.

### Preflight

The script validates all inputs before changing files:

- Build a vertical skill index from `plugins/vertical-plugins/*/skills/*`.
- Compute a tree hash for each vertical skill directory.
- Reject symlinks in skill directories.
- For duplicate vertical skill names:
  - identical tree hash: stdout warning, use the lexicographically first path.
  - different tree hash: hard failure with paths and short hash prefixes.
- Parse all agent plugin manifests.
- Hard fail if an agent plugin has no `agents/*.md` files.
- Hard fail if any manifest is missing or empty.
- Hard fail if any manifest skill has no vertical source.
- Compare existing bundled agent skill dirs to the manifest and warn for orphaned bundled skills.

No files are deleted or copied unless preflight succeeds for the whole repository.

### Mutation

For each agent plugin:

- Remove its existing `skills/` directory if present.
- Recreate `skills/`.
- Copy each manifest skill from the selected vertical source using `shutil.copytree`.
- Preserve manifest order for logging.
- Verify the copied agent skill tree hash equals the selected vertical source tree hash.

Output should use stable lines suitable for tests:

```text
WARN duplicate skill 'quant-statistics' identical in <path> <hash>, <path> <hash>; using <path>
WARN orphan bundled skill plugins/agent-plugins/<agent>/skills/<skill> not listed in manifest; removing
synced 6 skill dir(s) for 2 agent plugin(s)
```

Non-fatal warnings go to stdout. Hard-fail errors go to stderr and exit non-zero.

## Tree Hash

Tree hash compares full skill directories, not just `SKILL.md`.

Rules:

- Include all regular files, including dotfiles.
- Recurse into nested directories.
- Sort file paths by relative path.
- Hash each relative path and file bytes.
- Reject symlinks with a hard failure.

## Tests

Add `tests/scripts/test_sync_agent_skills.py` with fixture-based temp repositories.

Required scenarios:

1. Normal sync: manifest skills copy into agent `skills/`, stale copies are overwritten, and missing bundled skills are created.
2. Missing vertical source: manifest lists `nonexistent-skill`; sync exits non-zero and stderr lists the missing skill.
3. Duplicate vertical skill name with identical directory content: sync succeeds and stdout warns.
4. Duplicate vertical skill name with different directory content: sync hard fails and lists conflicting paths.
5. Orphan bundled skill not in manifest: sync warns and deletes the orphan.
6. Post-sync hash verification: copied agent skill tree hash matches the selected vertical source tree hash.

Tests should run the script with `--root <tmpdir>`.

## CI Gate

Add `.github/workflows/sync-agent-skills.yml`.

Use Python 3.11 and run from repo root:

```bash
python3 scripts/sync-agent-skills.py
git diff --exit-code plugins/agent-plugins
```

This makes stale bundled skills fail CI. The sync script itself may succeed with warnings, but the
diff gate catches repository drift.

## Verification

Implementation is complete when these pass:

```bash
python3 scripts/sync-agent-skills.py
pytest -q tests/scripts/test_sync_agent_skills.py
pytest -q
git diff --exit-code plugins/agent-plugins
```
