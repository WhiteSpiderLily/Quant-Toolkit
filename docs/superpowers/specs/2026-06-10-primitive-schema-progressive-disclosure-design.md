# Primitive Schema Progressive Disclosure Design

## Problem

AIQT exposes 14 research primitives through `_registry.py`, but current discovery returns only
`name`, `module`, and a short docstring. Skills tell the LLM to run
`python -m ai_quant_toolkit primitives list --json`, then expect it to infer function signatures,
pandas shapes, output keys, and output columns.

Recent validation runs showed avoidable API mistakes:

- `quantile_returns` was called with `n_quantiles` instead of `n_groups`.
- `ic_summary` output was read through nonexistent `mean` and `std` keys instead of
  `mean_ic` and `std_ic`.
- `quantile_returns` output was assumed to use integer group rows instead of date-indexed
  `Group_1` through `Group_N` columns.

The calculations were correct after retries, but primitive discovery did not expose enough
contract information for the LLM to write correct code on the first attempt.

## Goals

- Define an MCP `Tool`-style input and output contract for every registered primitive.
- Make the Python calculation library the single source of truth for primitive schemas.
- Give each skill only the schemas for the exact primitive modules it may use.
- Generate committed `assets/primitives.json` files under vertical skills.
- Include generated schema assets in existing skill tree hashes and bundle copies.
- Detect registry, schema, signature, skill declaration, and generated-asset drift before release.
- Keep primitive functions as direct, synchronous Python APIs without runtime wrappers.

## Non-Goals

- Do not implement an MCP server, RPC protocol, tool dispatcher, or central orchestrator.
- Do not add runtime argument validation around primitive calls.
- Do not serialize pandas values through JSON.
- Do not infer schemas from Python annotations.
- Do not add schema versioning or custom `x-*` JSON Schema fields.
- Do not remove or expand `primitives list --json`.
- Do not use package-prefix declarations that silently include future modules.
- Do not make agent plugin or package bundle copies authoritative.

## Sources of Truth

The ownership boundaries are:

- `plugins/vertical-plugins/*/skills/*/SKILL.md` is the source of truth for skill text and each
  skill's exact primitive module declaration.
- `src/ai_quant_toolkit/_primitive_schemas.py` is the source of truth for primitive schemas.
- `src/ai_quant_toolkit/_registry.py` is the source of truth for which primitives are public.
- `plugins/vertical-plugins/*/skills/*/assets/primitives.json` is a committed generated file.
- `plugins/agent-plugins/*/skills/` and `src/ai_quant_toolkit/bundles/*/skills/` contain generated
  copies and are not sources of truth.

`AGENTS.md` and `CLAUDE.md` must state these boundaries explicitly.

## Architecture

The data flow is:

```text
Python primitive implementations
        |
        +-- _registry.py: public primitive set
        +-- _primitive_schemas.py: canonical schema definitions
                         |
                         v
scripts/build-bundles.py
  1. load repository-local registry and schemas
  2. validate registry, schemas, signatures, and all build inputs
  3. parse each vertical SKILL.md "## Primitive modules" section
  4. generate or remove vertical assets/primitives.json
  5. calculate final skill tree hashes
  6. copy skills into agent plugins and package bundles
```

The build script filters and materializes schemas. It does not author, infer, or modify schema
meaning.

## Canonical Schema Module

Add:

```text
src/ai_quant_toolkit/_primitive_schemas.py
```

It exports:

```python
PRIMITIVE_SCHEMAS: list[dict[str, object]]


def validate_primitive_schemas(registry: list, schemas: list[dict]) -> list[str]:
    """Return schema contract errors. An empty list means valid."""
```

The module must not import `_registry.py`. Callers pass the registry explicitly, avoiding a circular
dependency. Validation has no filesystem writes, process exits, or other side effects.

The module begins with a maintenance comment that defines the type mapping convention:

```python
# Type mapping convention for JSON Schema:
# pd.Series -> {"type": "object", "description": "pandas.Series: ..."}
# pd.DataFrame -> {"type": "object", "description": "pandas.DataFrame: ..."}
# float/int/str/bool -> standard JSON Schema scalar types
# list[T] -> {"type": "array", "items": {...}}
# nullable T -> {"anyOf": [{"type": ...}, {"type": "null"}]}
# Callable -> {"type": "object", "description": "Callable[[...], ...]: ..."}
# dict with fixed keys -> {"type": "object", "properties": {...}, "required": [...]}
```

For nullable parameters with a Python default of `None`, the schema includes both `anyOf` with
`null` and `"default": null`. Such parameters are not required.

## Primitive Entry Contract

`PRIMITIVE_SCHEMAS` contains exactly one entry for every `(module, name)` in `REGISTRY`.
Generated JSON is a top-level array, not a versioned wrapper.

Each entry contains:

```json
{
  "module": "ai_quant_toolkit.factors.ic",
  "name": "ic_summary",
  "description": "Return summary statistics of an IC series.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "ic": {
        "type": "object",
        "description": "pandas.Series: IC values indexed by observation date."
      }
    },
    "required": ["ic"]
  },
  "outputSchema": {
    "type": "object",
    "description": "Dictionary containing IC summary metrics.",
    "properties": {
      "mean_ic": {
        "type": "number",
        "description": "Arithmetic mean of valid IC values."
      },
      "std_ic": {
        "type": "number",
        "description": "Sample standard deviation of valid IC values."
      },
      "ir": {
        "type": "number",
        "description": "Mean IC divided by standard deviation."
      },
      "positive_rate": {
        "type": "number",
        "description": "Fraction of valid IC values greater than zero."
      },
      "count": {
        "type": "number",
        "description": "Number of valid IC observations."
      }
    },
    "required": ["mean_ic", "std_ic", "ir", "positive_rate", "count"]
  }
}
```

Rules:

- `module`, `name`, `description`, `inputSchema`, and `outputSchema` are mandatory.
- Primitive descriptions are written for LLM callers. Function docstrings are written for Python
  developers. They may differ, but both must be non-empty.
- `inputSchema.type` is `object`.
- `inputSchema.properties` preserves the Python function parameter order.
- Parameters without defaults appear in `required`.
- Parameters with defaults include the exact JSON-compatible default and do not appear in
  `required`.
- Every input property has a non-empty `description`.
- `outputSchema` has a non-empty `description`.
- Fixed output properties have non-empty descriptions.
- Fixed dictionaries use `properties` and `required`.
- Lists use `array` and `items`.
- pandas Series/DataFrame type, shape, index, columns, alignment, and dynamic column semantics are
  described in natural language.
- Dynamic quantile columns explicitly state `Group_1` through `Group_N` and date-indexed row
  semantics.
- `outputSchema` describes Python return structure in MCP style. It does not promise JSON
  serialization.

## Schema Validation

`validate_primitive_schemas()` performs focused protocol validation without implementing a complete
JSON Schema validator or adding a `jsonschema` dependency.

It checks:

- Registry and schema `(module, name)` pairs are a strict one-to-one match.
- No schema pair is duplicated.
- Every required schema field and description is present.
- Each registry function is importable, callable, and documented.
- `inspect.signature()` parameter names and order match `inputSchema.properties`.
- Parameters without defaults exactly match `inputSchema.required`.
- Schema defaults equal Python defaults.
- No schema property is missing from or extra to the Python signature.

MCP arguments are represented as a named object. The schema does not encode positional-only or
keyword-only calling modes. Generated examples and skill guidance must prefer keyword arguments.

Both the build script and tests call the same validation function. The build fails before writing
assets if any error is returned.

## Skill Primitive Declaration

Skills that use calculation primitives end with:

```md
## Primitive modules

`ai_quant_toolkit.factors.ic` · `ai_quant_toolkit.factors.quantiles`
```

This is a body section, not front matter. It follows the existing agent manifest pattern while
remaining separate from fields used for LLM skill matching.

Rules:

- The section is optional. A skill without it receives no `primitives.json`.
- If present, it must be the final `##` section.
- Only backticked exact module names are accepted.
- The section must contain at least one module.
- Duplicate modules are an authoring error.
- Non-empty content outside the backticked module list is an authoring error.
- Package prefixes are not expanded.
- Every module must contain at least one registered primitive with a canonical schema.
- Generated primitive order follows `REGISTRY`, not declaration order.

Existing package-level `Primitives:` text is removed. `## Primitive modules` becomes the only
primitive module declaration in each skill.

Implementation must migrate all five existing calculation `SKILL.md` files in the same change that
enables the new parser. Legacy body declarations beginning with `Primitives:` and the new
`## Primitive modules` format must never coexist. After migration, the build treats any remaining
body line beginning with `Primitives:` as a hard authoring failure instead of ignoring it.

Initial declarations:

| Skill | Exact modules |
|---|---|
| `data-access` | none |
| `factor-research` | `ai_quant_toolkit.factors.ic`, `ai_quant_toolkit.factors.quantiles`, `ai_quant_toolkit.factors.leakage` |
| `quant-statistics` | `ai_quant_toolkit.statistics.returns`, `ai_quant_toolkit.statistics.drawdown`, `ai_quant_toolkit.statistics.metrics` |
| `signal-research` | `ai_quant_toolkit.factors.ic`, `ai_quant_toolkit.factors.quantiles`, `ai_quant_toolkit.factors.leakage`, `ai_quant_toolkit.statistics.returns` |
| `backtest-diagnose` | `ai_quant_toolkit.backtest.costs`, `ai_quant_toolkit.backtest.diagnostics`, `ai_quant_toolkit.statistics.metrics` |
| `strategy-generate` | `ai_quant_toolkit.backtest.costs`, `ai_quant_toolkit.backtest.diagnostics`, `ai_quant_toolkit.statistics.returns`, `ai_quant_toolkit.statistics.drawdown`, `ai_quant_toolkit.statistics.metrics` |

`signal-research` intentionally excludes drawdown and performance modules. Those are strategy
performance concerns, while signal research directly needs factor evaluation and return
construction.

## Skill Runtime Guidance

Calculation skills replace the mandatory:

```text
python -m ai_quant_toolkit primitives list --json
```

instruction with:

```text
Read assets/primitives.json before calling AIQT primitives.
```

The lightweight `primitives list --json` command remains available for human diagnostics and
general library discovery. It is not expanded to include full schemas and is no longer a required
skill runtime step.

Runtime resolution through `python -m ai_quant_toolkit env python` remains. Runtime failures still
fall back to `python -m ai_quant_toolkit doctor`.

## Build Integration

Primitive asset generation is integrated into `scripts/build-bundles.py`. A separate generator is
not added.

The script must load the repository being built, not an older installed package:

```python
sys.path.insert(0, str(root / "src"))
```

This occurs before the first import of `ai_quant_toolkit`. The supported build entry point is the
script CLI in a fresh process. The script does not clear `sys.modules` and does not promise
same-process builds across multiple repository roots.

### Read-Only Validation Phase

Before any asset mutation, the build:

1. Discovers all vertical skill paths without calculating final hashes.
2. Rejects symlinks and unsupported paths.
3. Detects conflicting vertical skill names.
4. Loads repository-local `REGISTRY` and `PRIMITIVE_SCHEMAS`.
5. Runs canonical schema and function signature validation.
6. Parses and validates every `## Primitive modules` section.
7. Validates vertical skill authoring rules.
8. Validates agent manifests and referenced skills.
9. Validates `skills.txt` references.

Any error leaves all vertical assets unchanged.

### Asset Mutation Phase

After all read-only validation succeeds:

- A skill with declared modules receives:

  ```text
  plugins/vertical-plugins/<vertical>/skills/<skill>/assets/primitives.json
  ```

- A skill without the section has any stale generated `assets/primitives.json` removed.
- Other files under `assets/` are never removed or changed.
- An empty `assets/` directory may remain.
- Each JSON file is written to a temporary file in the same directory, then atomically installed
  with `Path.replace()`.
- Stale asset deletion occurs after all new files have been written successfully.
- A repository-wide filesystem transaction is not introduced.
- Primitive assets use a new dedicated `write_primitive_json()` function with `sort_keys=False`,
  preserving registry, parameter, and fixed output property order.
- Existing `write_json()` remains unchanged with `sort_keys=True` for `bundle.json`.

### Hash and Copy Phase

After asset mutation:

1. `build_vertical_index()` calculates tree hashes that include `assets/primitives.json`.
2. Existing staging copy and post-copy hash checks synchronize agent plugin skills.
3. Existing vertical and agent package bundle writers copy the complete skill directories.

The generated asset therefore reaches:

```text
plugins/vertical-plugins/.../assets/primitives.json
plugins/agent-plugins/.../assets/primitives.json
src/ai_quant_toolkit/bundles/.../assets/primitives.json
```

without three independent schema writers.

## Failure Behavior

Build failures use existing stderr/error exit behavior and identify the relevant skill, module,
primitive, or path.

Hard failures include:

- Registry primitive without a schema.
- Schema entry outside the registry.
- Duplicate schema entry.
- Missing schema field or description.
- Signature/property/required/default drift.
- Missing or empty `SKILL.md`.
- Legacy body declaration beginning with `Primitives:`.
- More than one `## Primitive modules` section.
- Primitive section not in final position.
- Empty, duplicate, malformed, unknown, or unregistered module declaration.
- Existing vertical authoring, symlink, manifest, or `skills.txt` failures.
- Post-copy tree hash mismatch.

No fallback silently widens a skill from an exact module to a package prefix.

## Testing

### Canonical Schema Tests

Add `tests/test_primitive_schemas.py`.

Generic tests import the real registry, schema module, and primitive functions:

- Assert `validate_primitive_schemas(REGISTRY, PRIMITIVE_SCHEMAS)` returns no errors.
- Assert registry and schema contain exactly 14 matching entries.
- Assert every function signature matches property order, required parameters, and defaults.

Contract fixtures cover every registered primitive. A parameterized table supplies:

```python
(module, name, arguments, expected_contract)
```

Shared assertions verify return Python type, fixed keys, fixed columns, index/shape, and other
machine-testable structure. A small number of named tests cover special boundaries such as invalid
periods, invalid group count, empty inputs, insufficient aligned samples, nullable diagnostics, and
lookahead callback behavior.

These tests do not duplicate full numeric correctness tests already owned by
`tests/statistics/`, `tests/factors/`, and `tests/backtest/`.

Tests do not parse natural-language descriptions. Fixed dictionaries are compared with
`outputSchema.properties` and `required`; dynamic pandas behavior is asserted directly by fixtures.

### Bundle Build Tests

Extend `tests/scripts/test_build_bundles.py`.

The temporary repository helper seeds a minimal importable AIQT package containing:

- `__init__.py`
- `_registry.py`
- `_primitive_schemas.py`
- the primitive module/function needed by the fixture

Build always validates Python schema SSOT, even when no skill declares primitive modules.

Required scenarios:

1. Exact module declarations generate only matching registry entries.
2. Missing declaration generates no asset.
3. Empty, duplicate, malformed, unknown, and non-final declarations fail before mutation.
4. A legacy body declaration beginning with `Primitives:` fails before mutation.
5. Removing a declaration deletes a stale generated asset but preserves other assets.
6. Vertical, agent plugin, and package bundle copies contain identical JSON.
7. Tree hashes include the generated asset.
8. Repository `src/` wins over an installed `ai_quant_toolkit`.
9. Rebuilding after changing `_primitive_schemas.py` from marker A to marker B produces B, proving
   the build did not use an installed or cached old schema.
10. Existing asset copying, authoring gates, manifests, and bundle generation continue to work.

Each build invocation uses a fresh subprocess. The build script does not clear import caches.

## Generated File Policy

Generated primitive assets are committed to Git so vertical skills remain complete when read
directly and installed bundles do not require a second generation step.

The JSON remains a clean top-level MCP-style tool array. It does not include `_generated`,
`schemaVersion`, or other provenance metadata. The no-manual-edit rule is enforced through:

- `AGENTS.md` and `CLAUDE.md`
- deterministic build overwrite
- build tests
- generated-file drift checks

## Verification

Implementation is complete when these pass:

```bash
python scripts/build-bundles.py
pytest -q tests/test_primitive_schemas.py
pytest -q tests/scripts/test_build_bundles.py
pytest -q
git diff --check
```

CI or the implementation verification step must also run `git diff --exit-code` against generated
vertical skill assets, agent skill copies, and package bundle resources after rebuilding.

## Success Criteria

- All 14 public primitives have canonical MCP-style input and output schemas.
- Schema/signature drift blocks bundle generation before asset mutation.
- Each calculation skill exposes only its explicitly declared primitive modules.
- Skills read detailed contracts from generated assets instead of relying on trial-and-error calls.
- Generated assets are included in skill tree hashes and copied identically across bundle layers.
- Primitive computation APIs, runtime behavior, and lightweight CLI discovery remain unchanged.
- No new MCP runtime, validator wrapper, workflow engine, or schema versioning system is introduced.
