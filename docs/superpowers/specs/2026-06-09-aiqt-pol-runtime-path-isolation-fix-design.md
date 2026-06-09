# AIQT PoL Runtime Path Isolation Fix Design

## 1. Problem

The campaign harness currently places runtime state under the canonical fixture
pack:

```text
docs/product-management/validation/fixtures/aiqt-pol-v0.1/
├── results/
└── temp/
```

This contradicts the approved harness design. Canonical fixtures should contain
versioned test inputs, oracles, schemas, and harness code. Campaign evidence
belongs under the validation results directory, while staging workspaces belong
under the operating system temporary directory.

The CLI integration tests copied the same incorrect path assumption and therefore
passed while writing hundreds of files into the repository.

## 2. Scope

This change fixes runtime path resolution and test isolation. It does not move the
harness code, change fixture formats, alter campaign state semantics, or migrate
historical campaigns.

Existing `results/` and `temp/` directories inside the fixture pack are test
pollution and will be deleted.

## 3. Path Model

Canonical fixture root remains:

```text
docs/product-management/validation/fixtures/aiqt-pol-v0.1/
```

Default campaign results root becomes:

```text
docs/product-management/validation/results/
```

Default staging root becomes:

```text
${TMPDIR}/aiqt-pol/
```

Each prepared run remains isolated under its own run ID.

Two environment variables provide explicit path overrides:

- `AIQT_POL_RESULTS_ROOT`
- `AIQT_POL_TEMP_ROOT`

Resolution order is environment override, then default. An unset or empty
environment variable uses the default. Relative override paths resolve from the
current working directory and are converted to absolute paths.

Missing roots are created when required. If a configured root exists but is not a
directory, the command fails with a clear harness error and does not overwrite it.

## 4. Test Isolation

CLI integration tests inject both path variables for every subprocess:

```text
AIQT_POL_RESULTS_ROOT=<tmp_path>/results
AIQT_POL_TEMP_ROOT=<tmp_path>/temp
```

No CLI test writes into the repository. Tests assert:

- campaigns exist only under the overridden results root;
- prepared run roots exist under the overridden temporary root;
- the canonical fixture root does not gain `results/` or `temp/`;
- empty overrides fall back to default path resolution;
- a configured path that points to a file fails clearly.

The unused `tmp_results` helper parameter is removed rather than preserved as a
misleading isolation mechanism.

## 5. Cleanup and Git Boundaries

Delete current fixture-local `results/` and `temp/` directories. They contain
automated test artifacts, not product evidence.

Keep the existing ignore rule for:

```text
docs/product-management/validation/results/
```

Add defensive ignore rules for fixture-local `results/` and `temp/`. These rules
prevent accidental commits from older harness versions, but they are not the
primary correctness mechanism. Regression tests must fail if the current harness
recreates those directories.

## 6. Documentation

Update the fixture pack README to document:

- default campaign result location;
- default system temporary location;
- both environment overrides;
- relative-path behavior;
- test isolation expectations.

The original harness design already specifies the correct boundaries. No
architectural decision changes are required.

## 7. Verification

Verification must include:

1. Focused path-resolution tests.
2. CLI lifecycle integration tests using temporary roots.
3. Full `tests/validation/` suite.
4. `campaign.py fixtures verify`.
5. Git status inspection proving no runtime artifacts were created inside the
   fixture pack.

Success means normal CLI execution uses the approved defaults, tests use isolated
temporary roots, and the canonical fixture directory contains only versioned
assets and harness source.
