# Codex Relative Skill Path Spike

## Result

Unsupported in this implementation pass.

## Evidence

Codex CLI is present at `/opt/homebrew/bin/codex`. Project-scope relative `[[skills.config]].path` could not be verified because confirming skill resolution requires an interactive Codex session with an active API key. The non-interactive CLI (`codex --help`, `codex --version`) does not exercise the agent skill loading path.

## Product Decision

`python -m ai_quant_toolkit install --platform codex --bundle <bundle> --scope project` must fail with:

```text
ERROR: Codex project scope requires verified relative skills.config paths. Use --scope user.
```

Post-MVP: run an interactive Codex session with a project-scoped agent TOML and relative skill paths to verify support, then set `PROJECT_SCOPE_SUPPORTED = True`.
