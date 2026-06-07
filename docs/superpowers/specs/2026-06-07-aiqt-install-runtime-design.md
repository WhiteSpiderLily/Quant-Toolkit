# AIQT Install And Runtime Design

## Problem

AIQT currently has plugin source files, synced agent skills, and Python primitives, but it lacks a
user-facing installation and runtime discovery path for Claude Code and Codex.

The MVP must let users install one explicit AIQT bundle into one explicit AI coding platform, then
let installed skills find the Python runtime and reusable primitives without adding a CLI wrapper
around each primitive.

## Goals

- Install AIQT bundles into Claude Code or Codex with explicit platform, bundle, and scope choices.
- Keep primitives as direct Python imports, not `aiqt run` commands.
- Give skills a stable way to discover the Python executable that has AIQT installed.
- Provide `doctor` and `primitives list` read-only diagnostics for users and agents.
- Package installable bundle resources inside the AIQT wheel.
- Preserve `plugins/vertical-plugins/*/skills/*` as the skill content source of truth.

## Non-Goals

- Do not create or manage virtual environments.
- Do not install Python dependencies during `install`.
- Do not auto-detect and auto-install into every available platform.
- Do not add `[project.scripts]` or a PATH-level `aiqt` command for MVP.
- Do not expose `primitives run`.
- Do not support Claude or Codex remote marketplace publishing.
- Do not support vertical `commands/` in MVP.
- Do not bundle or install vertical `hooks/` in MVP. Existing hook directories remain authoring-only
  until a post-MVP hook use case exists.

## External References

- Claude Code supports local plugin marketplaces and plugin install from marketplace entries.
- Claude Code plugin packages support `.claude-plugin/plugin.json`, `agents/`, `skills/`, hooks,
  commands, and MCP resources. AIQT only uses agents and skills for MVP.
- Codex supports custom agents in TOML files under `~/.codex/agents/` or `.codex/agents/`.
- Codex supports skills under `~/.agents/skills/`, `.agents/skills/`, and related configured paths.
- Graphify and code-review-graph provide useful installation UX references, but AIQT differs because
  its core work is a Python library, not a heavy CLI job runner.

## Command Surface

MVP exposes only module execution:

```bash
python -m ai_quant_toolkit install --platform <platform> --bundle <bundle> [--scope user|project] [--dry-run]
python -m ai_quant_toolkit uninstall --platform <platform> --bundle <bundle> [--scope user|project]
python -m ai_quant_toolkit doctor [--json]
python -m ai_quant_toolkit env python
python -m ai_quant_toolkit primitives list [--json]
```

Allowed values are hardcoded:

- `--platform`: `claude-code`, `codex`
- `--bundle`: `signal-researcher`, `strategy-builder`, `signal-research`, `strategy-research`
- `--scope`: `user`, `project`; default `user`

`--platform` and `--bundle` are required for `install` and `uninstall`. Missing values are hard
failures with available choices listed.

`install` has no interactive confirmation. `--dry-run` generates planned resources where needed and
prints the actions without executing platform commands or writing Codex platform files.

## Runtime Registry

`install` verifies that `ai_quant_toolkit` is importable from the current Python. If it is not
importable, it fails with:

```text
ERROR: ai_quant_toolkit is not importable from current Python.
Fix: python -m pip install "ai-quant-toolkit[data]"
Then re-run: python -m ai_quant_toolkit install --platform <X> --bundle <Y>
```

After validation, `install` writes:

```text
~/.aiqt/python_path
```

The file contains the current `sys.executable`. Reinstall overwrites it with the current Python.

`python -m ai_quant_toolkit env python` only prints a path and exits 0:

1. If `~/.aiqt/python_path` exists, print its content.
2. Otherwise print `sys.executable`.

`env python` does not validate the path. Validation belongs to `doctor`.

`AIQT_HOME` may override `~/.aiqt` for tests and advanced usage. Normal users use `Path.home() /
".aiqt"`.

## Module Layout

Implementation uses focused internal modules:

```text
src/ai_quant_toolkit/
  __init__.py          # __version__
  __main__.py          # python -m entry point
  _cli.py              # argparse and subcommand dispatch
  _registry.py         # PrimitiveEntry and REGISTRY
  _doctor.py           # read-only diagnostics and JSON/human rendering
  installer/
    __init__.py
    bundles.py         # importlib.resources bundle loading
    claude.py          # Claude marketplace generation and subprocess calls
    codex.py           # Codex TOML and skill file writes
    markers.py         # AIQT_MANAGED JSON read/write and safety checks
```

This layout keeps CLI parsing, platform installers, marker handling, primitive registry, and doctor
logic separate without introducing public APIs beyond `python -m ai_quant_toolkit`.

## Bundle Model

`plugins/vertical-plugins/` remains the authoring source of truth. Agent plugin manifests remain in
`plugins/agent-plugins/*/agents/*.md`. Generated install resources live under:

```text
src/ai_quant_toolkit/bundles/
```

`src/ai_quant_toolkit/bundles/` is committed to git, marked generated in `.gitattributes`, and
included in the wheel as package data. Installer code reads only package resources via
`importlib.resources`; it never reads repo-root `plugins/`.

Packaging must explicitly include non-Python bundle files. For setuptools, add package-data entries
for bundle Markdown, JSON, and TOML resources, for example:

```toml
[tool.setuptools.package-data]
"ai_quant_toolkit.bundles" = ["**/*.md", "**/*.json", "**/*.toml"]
```

`scripts/build-bundles.py` replaces `scripts/sync-agent-skills.py`.

Inputs:

- `plugins/vertical-plugins/*/skills/*`
- `plugins/agent-plugins/*/agents/*.md`

Outputs:

- `plugins/agent-plugins/*/skills/` for reviewable synced agent skills.
- `src/ai_quant_toolkit/bundles/*` for package install resources.

The old `commands/` directories under vertical plugins are removed. Bundle schema has no commands
field. Vertical `hooks/` directories are not copied into bundles, and bundle schema has no hooks
field.

CI runs:

```bash
python3 scripts/build-bundles.py
git diff --exit-code src/ai_quant_toolkit/bundles plugins/agent-plugins
```

## Bundle Schema

Each bundle contains `bundle.json`:

```json
{
  "bundle": "signal-researcher",
  "plugin_name": "aiqt-signal-researcher",
  "kind": "agent",
  "version": "0.1.0",
  "agents": ["agents/signal-researcher.md"],
  "skills": [
    "skills/signal-research/SKILL.md",
    "skills/factor-research/SKILL.md",
    "skills/quant-statistics/SKILL.md"
  ],
  "skill_sources": {
    "signal-research": "vertical://signal-research",
    "factor-research": "vertical://signal-research",
    "quant-statistics": "vertical://signal-research"
  }
}
```

Rules:

- `kind` is `agent` or `vertical`.
- `plugin_name` is `aiqt-<bundle>`.
- `version` comes from `ai_quant_toolkit.__version__`; the build script may fall back to parsing
  `src/ai_quant_toolkit/__init__.py`.
- `agents` is empty for vertical bundles.
- `skills` contains relative paths under the bundle.
- `skill_sources` is optional debug metadata.
- `commands` must not appear.

## Claude Code Install

Claude uses a single local AIQT marketplace:

```text
~/.aiqt/marketplace/
  .claude-plugin/marketplace.json
  plugins/
    aiqt-signal-researcher/
      .claude-plugin/plugin.json
      agents/signal-researcher.md
      skills/...
    aiqt-strategy-builder/
      .claude-plugin/plugin.json
      agents/strategy-builder.md
      skills/...
    aiqt-signal-research/
      .claude-plugin/plugin.json
      skills/...
    aiqt-strategy-research/
      .claude-plugin/plugin.json
      skills/...
```

`install --platform claude-code --bundle signal-researcher --scope user`:

1. Regenerates the full `~/.aiqt/marketplace` directory from package bundle resources.
2. If `--dry-run`, prints planned commands and exits 0.
3. Checks that `claude` exists on PATH.
4. Runs:

```bash
claude plugin marketplace add ~/.aiqt/marketplace
claude plugin install aiqt-signal-researcher@aiqt -s user
```

`--scope project` passes `-s project`. AIQT does not implement its own Claude scope logic.

The generated marketplace always contains all AIQT bundles. Installing one bundle does not remove or
invalidate other bundles from the marketplace directory.

If `claude plugin marketplace add` fails because marketplace `aiqt` already exists or points
elsewhere, AIQT does not automatically remove it. It prints stderr and manual recovery commands:

```bash
claude plugin marketplace remove aiqt
claude plugin marketplace add ~/.aiqt/marketplace
```

If a Claude platform command fails, AIQT keeps the generated marketplace directory, prints the
failed command, stderr, and manual retry commands, then exits non-zero.

`uninstall --platform claude-code` calls Claude's platform uninstall command for the selected plugin
and scope. It does not delete unrelated marketplace entries.

## Codex Install

Codex MVP installs files directly. It does not call Codex marketplace commands.

For Codex, `--dry-run` prints the target agent files, skill directories, and a short content summary.
It does not write Codex agent files, skill files, or markers.

User scope:

```text
~/.codex/agents/aiqt-signal-researcher.toml
~/.agents/skills/aiqt-signal-researcher/
  signal-research/SKILL.md
  factor-research/SKILL.md
  quant-statistics/SKILL.md
  AIQT_MANAGED
```

Project scope:

```text
.codex/agents/aiqt-signal-researcher.toml
.codex/skills/aiqt-signal-researcher/
  signal-research/SKILL.md
  factor-research/SKILL.md
  quant-statistics/SKILL.md
  AIQT_MANAGED
```

Vertical bundles omit the agent TOML file. Codex installs only the bundle skill directory and its
`AIQT_MANAGED` marker for `signal-research` and `strategy-research`.

Agent TOML contains:

```toml
name = "aiqt-signal-researcher"
description = "AIQT Signal Researcher - validates signal definitions, leakage, IC, and stability"
developer_instructions = """..."""

[aiqt]
managed = true
version = "0.1.0"
bundle = "signal-researcher"
platform = "codex"
scope = "user"
installed_at = "2026-06-07T17:00:00Z"

[[skills.config]]
path = "/Users/example/.agents/skills/aiqt-signal-researcher/signal-research/SKILL.md"
enabled = true
```

User scope uses absolute skill paths. Project scope must use paths relative to the project root,
such as `.codex/skills/aiqt-signal-researcher/signal-research/SKILL.md`.

Codex agent TOML explicitly binds its bundled skills using `[[skills.config]]`. It does not rely on
global skill discovery.

If project-scope relative `skills.config.path` is not supported by Codex, Codex project install must
hard fail and tell the user to use `--scope user`.

Codex uninstall deletes the managed agent TOML and skill directory for the selected bundle and
scope. It reads AIQT ownership markers before deleting. If a target is missing or lacks an AIQT
marker, uninstall skips that target and prints a warning.

## Managed Files And Reinstall

AIQT writes marker metadata to every managed directory or file set:

- Directories use `AIQT_MANAGED` JSON files.
- Codex agent TOML uses `[aiqt] managed = true` plus version, bundle, platform, scope, and
  `installed_at` fields.

Marker JSON includes at least:

```json
{
  "managed": true,
  "version": "0.1.0",
  "bundle": "signal-researcher",
  "platform": "codex",
  "scope": "user",
  "installed_at": "2026-06-07T17:00:00Z"
}
```

`installed_at` is an ISO-8601 UTC timestamp generated with `datetime.now(timezone.utc).isoformat()`.
`scope` lets `doctor` and `uninstall` distinguish user-scope and project-scope installs of the same
bundle.

Reinstall rules:

1. If the target exists and has an AIQT marker, overwrite it.
2. If the target exists without an AIQT marker, hard fail and tell the user to move or delete it.
3. If the target does not exist, create it.

There is no merge, backup, or preservation of edits inside AIQT-managed files.

`uninstall` only deletes AIQT-managed files and directories for the selected platform, bundle, and
scope.

## Primitive Registry

Primitive metadata is a static string registry:

```python
from typing import NamedTuple


class PrimitiveEntry(NamedTuple):
    module: str
    name: str


REGISTRY: list[PrimitiveEntry] = [
    PrimitiveEntry("ai_quant_toolkit.factors.ic", "compute_ic_series"),
]
```

`primitives list` imports entries on demand and reads descriptions with `inspect.getdoc`.

Human output is table-like. JSON output contains:

```json
{
  "name": "compute_ic_series",
  "module": "ai_quant_toolkit.factors.ic",
  "description": "Compute Rank IC time series between factor and returns panels"
}
```

No `input_kind`, `output_kind`, or `skill_tags` fields are included in MVP.

CI validates every registry entry:

- module imports successfully.
- named function exists.
- function is callable.
- docstring is non-empty.

## Skill Runtime Block

Each vertical SSOT `SKILL.md` includes a short shared runtime pointer. Agent bundle copied skills
keep this block.

```md
## Runtime

Resolve AIQT Python with:

`python -m ai_quant_toolkit env python`

Use that interpreter to import modules listed above. For available functions, run:

`python -m ai_quant_toolkit primitives list --json`

If runtime fails, run:

`python -m ai_quant_toolkit doctor`
```

Skill files keep module-level primitive references, such as `ai_quant_toolkit.factors.ic`. They do
not embed the full primitive registry.

## Doctor

`doctor` is read-only. It validates and reports:

- current Python executable.
- AIQT importability and current version.
- runtime registry path, content, and validity.
- required dependencies: `numpy`, `pandas`.
- optional dependencies: `akshare`, `pyarrow`.
- Claude detection and installed AIQT bundle status.
- Codex detection and installed AIQT bundle status.
- stale installed bundles by comparing installed version markers with current package version.

`doctor --json` emits structured data. Bundle status includes:

```json
{
  "status": "installed",
  "scope": "user",
  "installed_version": "0.1.0",
  "current_version": "0.2.0",
  "installed_at": "2026-06-07T17:00:00Z",
  "stale": true
}
```

Platform detection is read-only:

- Claude: check `~/.claude/`, generated marketplace, and platform install state where available.
- Codex: check `~/.codex/agents`, `.codex/agents`, `~/.agents/skills`, and `.codex/skills`.

Doctor may call validation commands such as `claude plugin validate` when the CLI exists, but it must
not mutate platform configuration.

## Required Implementation Spike

Before implementing the Codex project-scope happy path, verify whether Codex supports relative
`[[skills.config]].path` values in `.codex/agents/*.toml`.

Acceptance:

- If relative paths work relative to project root, implement Codex `--scope project`.
- If relative paths do not work, Codex `--scope project` hard fails with a clear message and suggests
  `--scope user`.

This spike blocks Codex project-scope implementation.

## Tests

Installer tests must isolate all filesystem and platform effects:

- Use `AIQT_HOME` pointing to a temp directory.
- Use temp `HOME` for user-level Codex and agent skill paths.
- Use temp working directories for project scope.
- Use fake `claude` executables on temp `PATH`.
- Do not touch the real `~/.aiqt`, `~/.claude`, `~/.codex`, or `~/.agents`.

Required scenarios:

1. Missing `--platform` fails and lists supported platforms.
2. Missing `--bundle` fails and lists available bundles.
3. Unknown platform, bundle, or scope fails.
4. `install --platform claude-code --bundle signal-researcher --dry-run` prints Claude commands and
   does not call subprocesses.
5. Claude install with fake successful `claude` exits 0 and leaves marketplace resources.
6. Claude install with missing `claude` exits non-zero after generating marketplace and prints manual
   commands.
7. Claude install with fake failing `claude` exits non-zero, preserves marketplace resources, and
   prints stderr.
8. Codex user-scope agent bundle writes TOML, bundled skills, and markers under temp HOME.
9. Codex vertical bundle writes only skills and markers.
10. Codex project-scope behavior follows the implementation spike result.
11. Reinstall overwrites AIQT-managed targets.
12. Same-name unmanaged target hard fails.
13. Uninstall deletes only AIQT-managed targets.
14. `env python` prints registered path or `sys.executable`.
15. `doctor --json` reports dependencies, runtime registry, installed bundles, and stale versions.
16. `primitives list --json` returns name, module, and docstring description.
17. Registry test imports every primitive and verifies callable functions with docstrings.
18. `build-bundles.py` output is idempotent and CI diff checks pass.
19. Install with `ai_quant_toolkit` not importable exits non-zero and prints the fix command.
20. `doctor --json` in a clean state with no runtime registry or installed bundles reports missing
    state without failing.

## Verification

Implementation is complete when these pass:

```bash
python3 scripts/build-bundles.py
python -m pytest -q
git diff --exit-code src/ai_quant_toolkit/bundles plugins/agent-plugins
python -m ai_quant_toolkit primitives list --json
python -m ai_quant_toolkit doctor --json
```
