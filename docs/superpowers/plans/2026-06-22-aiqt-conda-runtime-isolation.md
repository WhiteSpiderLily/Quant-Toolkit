# AIQT Conda Runtime Isolation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create a modern isolated Conda runtime for AIQT, restore the Conda base scientific stack to NumPy 1.26 compatibility, switch AIQT runtime discovery atomically, and remove implicit Anaconda Python selection from the shell.

**Architecture:** Repository files define a portable loose Conda environment, an exact platform lock, pinned pip-only providers, generated scientific-stack constraints, and a reviewed PyPI ownership allowlist. A bounded Python bootstrapper configures only an already-created `aiqt` environment; base repair remains an explicit checkpointed machine operation with local recovery wheels and Conda revision rollback.

**Tech Stack:** Conda/libmamba, conda-forge, Python 3.12, NumPy 2.x in `aiqt`, NumPy 1.26.4 in base, pandas 3.x in `aiqt`, pandas 2.3.3 in base, pip constraints, PyYAML, pytest, zsh.

---

## File Map

**Create:**

- `environment.yml` — portable human-maintained Conda declaration for the `aiqt` environment.
- `environment.lock-osx-arm64.yml` — exact generated lock for this macOS ARM64 machine.
- `requirements-aiqt-pinned.txt` — exact top-level pip-only provider versions.
- `constraints-aiqt.txt` — generated NumPy/pandas/pyarrow constraints derived from the lock.
- `pip-allowlist.txt` — normalized names permitted to have pip ownership in `aiqt`.
- `scripts/sync-aiqt-constraints.py` — deterministic lock-to-constraints generator.
- `scripts/bootstrap-aiqt-env.py` — bounded bootstrap and hard-gate 1–4 verifier.
- `tests/scripts/test_sync_aiqt_constraints.py` — unit and CLI tests for lock parsing and deterministic output.
- `tests/scripts/test_bootstrap_aiqt_env.py` — unit tests for prefix checks, commands, ownership audit, and runtime smoke orchestration.

**Modify outside the repository:**

- `~/.aiqt/python_path` — atomically switch from base to the verified `aiqt` interpreter.
- `~/.zshrc` — remove manual Anaconda PATH entries while preserving the managed `conda init` block.
- `/opt/anaconda3` — uninstall five pip-owned packages, then reinstall the approved base scientific stack through Conda.

**Do not modify:**

- Existing dirty repository files unless a Stage 5 failure proves a specific AIQT/test compatibility fix is required.
- `~/.condarc`.
- Generated bundle resources.

## Execution Rules

- Run repository code work with explicit-path staging and commits. Never use `git add -A`.
- Before every environment mutation, write the stage checkpoint.
- Stop on every hard-gate failure. Do not continue into the next stage.
- Do not repair a partially configured `aiqt` environment in place; remove and recreate it.
- Run base Stage 6 continuously in one terminal session.
- During the no-NumPy base window, do not run base Python, AIQT, or IDE tasks.
- If an uncovered boundary appears, return to design review instead of deciding ad hoc.

---

### Task 1: Add Static Environment Policy Files

**Files:**

- Create: `environment.yml`
- Create: `requirements-aiqt-pinned.txt`
- Create: `pip-allowlist.txt`

- [ ] **Step 1: Create the portable Conda declaration**

Create `environment.yml` with exactly:

```yaml
name: aiqt
channels:
  - conda-forge
dependencies:
  - python=3.12
  - numpy>=2,<3
  - pandas>=3,<4
  - pyarrow>=15
  - pytest>=8
  - pyyaml>=6
  - pip
  - setuptools
  - wheel
```

Do not add `akshare`, `tushare`, an editable repository entry, OpenCV, SciPy,
scikit-learn, or other research packages not required by AIQT's declared
core/test/data dependencies.

- [ ] **Step 2: Pin pip-only top-level providers**

Create `requirements-aiqt-pinned.txt`:

```text
akshare==1.18.64
tushare==1.4.29
```

- [ ] **Step 3: Add the reviewed pip ownership allowlist**

Create `pip-allowlist.txt` with one normalized name per line:

```text
ai-quant-toolkit
akshare
beautifulsoup4
bs4
certifi
cffi
charset-normalizer
curl-cffi
decorator
et-xmlfile
html5lib
idna
jsonpath
lxml
markdown-it-py
mdurl
mini-racer
openpyxl
pycparser
pygments
python-dateutil
requests
rich
simplejson
six
soupsieve
tabulate
tqdm
tushare
typing-extensions
urllib3
webencodings
websocket-client
xlrd
```

The implementation must compare normalized package names. The list is
version-free because version locking belongs to requirements and constraints.

- [ ] **Step 4: Validate static file syntax**

Run:

```bash
/opt/anaconda3/bin/python - <<'PY'
from pathlib import Path
import yaml

root = Path("/Users/Stoney/Desktop/dev/quant/Quant-Toolkit")
data = yaml.safe_load((root / "environment.yml").read_text())
assert data["name"] == "aiqt"
assert data["channels"] == ["conda-forge"]
assert "python=3.12" in data["dependencies"]
assert "numpy>=2,<3" in data["dependencies"]
assert "pandas>=3,<4" in data["dependencies"]

requirements = (root / "requirements-aiqt-pinned.txt").read_text().splitlines()
assert requirements == ["akshare==1.18.64", "tushare==1.4.29"]

allowlist = [
    line for line in (root / "pip-allowlist.txt").read_text().splitlines()
    if line
]
assert allowlist == sorted(allowlist)
assert len(allowlist) == len(set(allowlist))
assert "ai-quant-toolkit" in allowlist
print("static environment policy files valid")
PY
```

Expected: `static environment policy files valid`.

Do not commit yet. These files commit together with their validating scripts
and tests in Task 4.

---

### Task 2: Implement Lock-to-Constraints Synchronization

**Files:**

- Create: `scripts/sync-aiqt-constraints.py`
- Create: `tests/scripts/test_sync_aiqt_constraints.py`

- [ ] **Step 1: Write failing unit tests**

Create `tests/scripts/test_sync_aiqt_constraints.py`:

```python
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "sync-aiqt-constraints.py"


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("sync_aiqt_constraints", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def write_lock(path: Path, dependencies: list[str]) -> None:
    path.write_text(
        "\n".join(
            [
                "name: aiqt",
                "channels:",
                "  - conda-forge",
                "dependencies:",
                *(f"  - {dependency}" for dependency in dependencies),
                "",
            ]
        ),
        encoding="utf-8",
    )


def test_extract_constraints_uses_exact_locked_versions(tmp_path: Path) -> None:
    module = load_script()
    lock = tmp_path / "environment.lock-osx-arm64.yml"
    write_lock(
        lock,
        [
            "numpy=2.4.1=py312h123_0",
            "pandas=3.0.1=py312h456_0",
            "pyarrow=23.0.0=py312h789_0",
            "pytest=9.0.2=pyhd8ed1ab_0",
        ],
    )

    assert module.extract_constraints(lock) == {
        "numpy": "2.4.1",
        "pandas": "3.0.1",
        "pyarrow": "23.0.0",
    }


def test_extract_constraints_requires_only_conda_forge_channel(
    tmp_path: Path,
) -> None:
    module = load_script()
    lock = tmp_path / "environment.lock-osx-arm64.yml"
    lock.write_text(
        "\n".join(
            [
                "name: aiqt",
                "channels:",
                "  - defaults",
                "dependencies:",
                "  - numpy=2.4.1=build_0",
                "  - pandas=3.0.1=build_0",
                "  - pyarrow=23.0.0=build_0",
                "",
            ]
        ),
        encoding="utf-8",
    )

    with pytest.raises(module.ConstraintSyncError, match="conda-forge"):
        module.extract_constraints(lock)


@pytest.mark.parametrize("missing", ["numpy", "pandas", "pyarrow"])
def test_extract_constraints_rejects_missing_package(
    tmp_path: Path,
    missing: str,
) -> None:
    module = load_script()
    versions = {
        "numpy": "2.4.1",
        "pandas": "3.0.1",
        "pyarrow": "23.0.0",
    }
    lock = tmp_path / "environment.lock-osx-arm64.yml"
    write_lock(
        lock,
        [
            f"{name}={version}=build_0"
            for name, version in versions.items()
            if name != missing
        ],
    )

    with pytest.raises(module.ConstraintSyncError, match=missing):
        module.extract_constraints(lock)


def test_write_constraints_is_sorted_and_atomic(tmp_path: Path) -> None:
    module = load_script()
    output = tmp_path / "constraints-aiqt.txt"

    module.write_constraints(
        output,
        {"pyarrow": "23.0.0", "numpy": "2.4.1", "pandas": "3.0.1"},
    )

    assert output.read_text(encoding="utf-8") == (
        "numpy==2.4.1\n"
        "pandas==3.0.1\n"
        "pyarrow==23.0.0\n"
    )
    assert not output.with_name(".constraints-aiqt.txt.tmp").exists()


def test_cli_writes_constraints(tmp_path: Path) -> None:
    lock = tmp_path / "environment.lock-osx-arm64.yml"
    output = tmp_path / "constraints-aiqt.txt"
    write_lock(
        lock,
        [
            "numpy=2.4.1=py312h123_0",
            "pandas=3.0.1=py312h456_0",
            "pyarrow=23.0.0=py312h789_0",
        ],
    )

    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--lock",
            str(lock),
            "--output",
            str(output),
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert output.read_text(encoding="utf-8").splitlines() == [
        "numpy==2.4.1",
        "pandas==3.0.1",
        "pyarrow==23.0.0",
    ]
```

- [ ] **Step 2: Run tests and verify failure**

Run:

```bash
/opt/anaconda3/bin/python -m pytest \
  tests/scripts/test_sync_aiqt_constraints.py -q
```

Expected: FAIL because `scripts/sync-aiqt-constraints.py` does not exist.

- [ ] **Step 3: Implement the minimal synchronization script**

Create `scripts/sync-aiqt-constraints.py`:

```python
#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

import yaml


REQUIRED_PACKAGES = ("numpy", "pandas", "pyarrow")


class ConstraintSyncError(ValueError):
    pass


def extract_constraints(lock_path: Path) -> dict[str, str]:
    data = yaml.safe_load(lock_path.read_text(encoding="utf-8"))
    channels = data.get("channels") if isinstance(data, dict) else None
    if channels != ["conda-forge"]:
        raise ConstraintSyncError(
            "lock channels must contain only conda-forge"
        )
    dependencies = data.get("dependencies") if isinstance(data, dict) else None
    if not isinstance(dependencies, list):
        raise ConstraintSyncError("lock dependencies must be a list")

    found: dict[str, str] = {}
    for dependency in dependencies:
        if not isinstance(dependency, str):
            continue
        parts = dependency.split("=")
        if len(parts) < 2:
            continue
        name, version = parts[0], parts[1]
        if name not in REQUIRED_PACKAGES:
            continue
        if name in found:
            raise ConstraintSyncError(f"duplicate locked package: {name}")
        if not version:
            raise ConstraintSyncError(f"missing locked version: {name}")
        found[name] = version

    missing = [name for name in REQUIRED_PACKAGES if name not in found]
    if missing:
        raise ConstraintSyncError(
            "missing locked package(s): " + ", ".join(missing)
        )
    return found


def write_constraints(path: Path, constraints: dict[str, str]) -> None:
    text = "".join(
        f"{name}=={constraints[name]}\n"
        for name in REQUIRED_PACKAGES
    )
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--lock",
        type=Path,
        default=Path("environment.lock-osx-arm64.yml"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("constraints-aiqt.txt"),
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    constraints = extract_constraints(args.lock)
    write_constraints(args.output, constraints)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run tests and verify pass**

Run:

```bash
/opt/anaconda3/bin/python -m pytest \
  tests/scripts/test_sync_aiqt_constraints.py -q
```

Expected: all tests PASS.

- [ ] **Step 5: Run style and syntax checks**

Run:

```bash
/opt/anaconda3/bin/python -m py_compile scripts/sync-aiqt-constraints.py
git diff --check -- \
  scripts/sync-aiqt-constraints.py \
  tests/scripts/test_sync_aiqt_constraints.py
```

Expected: exit 0.

Do not commit yet; Task 4 creates the static implementation commit.

---

### Task 3: Implement the Bounded AIQT Bootstrapper

**Files:**

- Create: `scripts/bootstrap-aiqt-env.py`
- Create: `tests/scripts/test_bootstrap_aiqt_env.py`

- [ ] **Step 1: Write failing tests for prefix and name normalization**

Create `tests/scripts/test_bootstrap_aiqt_env.py` with:

```python
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "bootstrap-aiqt-env.py"
EXPECTED_PREFIX = Path("/opt/anaconda3/envs/aiqt")


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("bootstrap_aiqt_env", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def completed(
    command: Sequence[str],
    returncode: int = 0,
    *,
    stdout: str = "",
    stderr: str = "",
) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(
        list(command),
        returncode,
        stdout=stdout,
        stderr=stderr,
    )


def test_normalize_name_uses_pep_503_rules() -> None:
    module = load_script()

    assert module.normalize_name("AI_Quant.Toolkit") == "ai-quant-toolkit"
    assert module.normalize_name("typing_extensions") == "typing-extensions"


def test_require_prefix_rejects_wrong_environment() -> None:
    module = load_script()

    with pytest.raises(module.BootstrapError, match="CONDA_PREFIX"):
        module.require_prefix("/opt/anaconda3")


def test_read_allowlist_ignores_blank_lines(tmp_path: Path) -> None:
    module = load_script()
    path = tmp_path / "pip-allowlist.txt"
    path.write_text("akshare\n\nAI_Quant.Toolkit\n", encoding="utf-8")

    assert module.read_allowlist(path) == {
        "akshare",
        "ai-quant-toolkit",
    }


def test_read_declared_conda_packages_handles_version_specs(
    tmp_path: Path,
) -> None:
    module = load_script()
    path = tmp_path / "environment.yml"
    path.write_text(
        "\n".join(
            [
                "name: aiqt",
                "channels:",
                "  - conda-forge",
                "dependencies:",
                "  - python=3.12",
                "  - numpy>=2,<3",
                "  - pandas>=3,<4",
                "",
            ]
        ),
        encoding="utf-8",
    )

    assert module.read_declared_conda_packages(path) == {
        "python",
        "numpy",
        "pandas",
    }
```

- [ ] **Step 2: Add failing tests for ownership audit and command order**

Append:

```python
def test_audit_pip_ownership_rejects_unapproved_package() -> None:
    module = load_script()
    conda_rows = [
        {"name": "numpy", "channel": "conda-forge"},
        {"name": "akshare", "channel": "pypi"},
        {"name": "surprise-package", "channel": "pypi"},
    ]

    with pytest.raises(module.BootstrapError, match="surprise-package"):
        module.audit_pip_ownership(conda_rows, {"akshare"})


def test_audit_conda_ownership_requires_conda_forge() -> None:
    module = load_script()
    conda_rows = [
        {"name": "numpy", "channel": "pypi"},
        {"name": "pandas", "channel": "conda-forge"},
    ]

    with pytest.raises(module.BootstrapError, match="numpy"):
        module.audit_conda_ownership(conda_rows, {"numpy", "pandas"})


def test_audit_constraints_requires_exact_versions() -> None:
    module = load_script()
    conda_rows = [
        {"name": "numpy", "version": "2.4.1", "channel": "conda-forge"},
        {"name": "pandas", "version": "3.0.1", "channel": "conda-forge"},
        {"name": "pyarrow", "version": "23.0.0", "channel": "conda-forge"},
    ]

    module.audit_constraints(
        conda_rows,
        {
            "numpy": "2.4.1",
            "pandas": "3.0.1",
            "pyarrow": "23.0.0",
        },
    )

    with pytest.raises(module.BootstrapError, match="numpy"):
        module.audit_constraints(
            conda_rows,
            {
                "numpy": "2.4.2",
                "pandas": "3.0.1",
                "pyarrow": "23.0.0",
            },
        )


def test_bootstrap_runs_expected_commands(tmp_path: Path) -> None:
    module = load_script()
    evidence = tmp_path / "evidence"
    root = tmp_path / "repo"
    root.mkdir()
    (root / "environment.yml").write_text(
        "\n".join(
            [
                "name: aiqt",
                "channels:",
                "  - conda-forge",
                "dependencies:",
                "  - python=3.12",
                "  - numpy>=2,<3",
                "  - pandas>=3,<4",
                "  - pyarrow>=15",
                "  - pytest>=8",
                "  - pyyaml>=6",
                "  - pip",
                "  - setuptools",
                "  - wheel",
                "",
            ]
        ),
        encoding="utf-8",
    )
    (root / "requirements-aiqt-pinned.txt").write_text(
        "akshare==1.18.64\ntushare==1.4.29\n",
        encoding="utf-8",
    )
    (root / "constraints-aiqt.txt").write_text(
        "numpy==2.4.1\npandas==3.0.1\npyarrow==23.0.0\n",
        encoding="utf-8",
    )
    (root / "pip-allowlist.txt").write_text(
        "ai-quant-toolkit\nakshare\ntushare\n",
        encoding="utf-8",
    )
    calls: list[tuple[str, ...]] = []

    def runner(
        command: Sequence[str],
        cwd: Path,
    ) -> subprocess.CompletedProcess[str]:
        frozen = tuple(command)
        calls.append(frozen)
        if frozen[1:] == ("list", "-n", "aiqt", "--json"):
            return completed(
                frozen,
                stdout=json.dumps(
                    [
                        {"name": "python", "channel": "conda-forge"},
                        {
                            "name": "numpy",
                            "version": "2.4.1",
                            "channel": "conda-forge",
                        },
                        {
                            "name": "pandas",
                            "version": "3.0.1",
                            "channel": "conda-forge",
                        },
                        {
                            "name": "pyarrow",
                            "version": "23.0.0",
                            "channel": "conda-forge",
                        },
                        {"name": "pytest", "channel": "conda-forge"},
                        {"name": "pyyaml", "channel": "conda-forge"},
                        {"name": "pip", "channel": "conda-forge"},
                        {"name": "setuptools", "channel": "conda-forge"},
                        {"name": "wheel", "channel": "conda-forge"},
                        {"name": "akshare", "channel": "pypi"},
                        {"name": "tushare", "channel": "pypi"},
                        {"name": "ai-quant-toolkit", "channel": "pypi"},
                    ]
                ),
            )
        return completed(frozen, stdout="ok\n")

    module.bootstrap(
        root=root,
        prefix=EXPECTED_PREFIX,
        evidence_dir=evidence,
        runner=runner,
        python=EXPECTED_PREFIX / "bin/python",
    )

    assert calls[0] == (
        str(EXPECTED_PREFIX / "bin/python"),
        "-m",
        "pip",
        "install",
        "-r",
        str(root / "requirements-aiqt-pinned.txt"),
        "-c",
        str(root / "constraints-aiqt.txt"),
    )
    assert (
        str(EXPECTED_PREFIX / "bin/python"),
        "-m",
        "pip",
        "install",
        "--no-deps",
        "-e",
        str(root),
    ) in calls
    assert (
        str(EXPECTED_PREFIX / "bin/python"),
        "-m",
        "ai_quant_toolkit",
        "primitives",
        "list",
        "--json",
    ) in calls
    assert (evidence / "commands.json").exists()
```

- [ ] **Step 3: Run tests and verify failure**

Run:

```bash
/opt/anaconda3/bin/python -m pytest \
  tests/scripts/test_bootstrap_aiqt_env.py -q
```

Expected: FAIL because `scripts/bootstrap-aiqt-env.py` does not exist.

- [ ] **Step 4: Implement the bootstrapper**

Create `scripts/bootstrap-aiqt-env.py` with these public units:

```python
#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
EXPECTED_PREFIX = Path("/opt/anaconda3/envs/aiqt")
CONDA_CHANNEL = "conda-forge"
PACKAGE_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+")
CommandRunner = Callable[
    [Sequence[str], Path],
    subprocess.CompletedProcess[str],
]


class BootstrapError(RuntimeError):
    pass


def normalize_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def require_prefix(raw_prefix: str | None) -> Path:
    if not raw_prefix:
        raise BootstrapError("CONDA_PREFIX is not set")
    prefix = Path(raw_prefix).resolve()
    if prefix != EXPECTED_PREFIX:
        raise BootstrapError(
            f"CONDA_PREFIX must be {EXPECTED_PREFIX}, got {prefix}"
        )
    return prefix


def read_allowlist(path: Path) -> set[str]:
    return {
        normalize_name(line.strip())
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }


def read_declared_conda_packages(path: Path) -> set[str]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    dependencies = data["dependencies"]
    names: set[str] = set()
    for dependency in dependencies:
        if not isinstance(dependency, str):
            continue
        match = PACKAGE_NAME_RE.match(dependency)
        if match is not None:
            names.add(normalize_name(match.group(0)))
    return names


def audit_pip_ownership(
    rows: list[dict[str, object]],
    allowlist: set[str],
) -> None:
    pip_owned = {
        normalize_name(str(row["name"]))
        for row in rows
        if str(row.get("channel", "")).lower() in {"pypi", "pypi_0"}
    }
    unexpected = sorted(pip_owned - allowlist)
    if unexpected:
        raise BootstrapError(
            "unapproved pip-owned package(s): " + ", ".join(unexpected)
        )


def audit_conda_ownership(
    rows: list[dict[str, object]],
    declared: set[str],
) -> None:
    channels = {
        normalize_name(str(row["name"])): str(row.get("channel", ""))
        for row in rows
    }
    invalid = sorted(
        name
        for name in declared
        if channels.get(name) != CONDA_CHANNEL
    )
    if invalid:
        raise BootstrapError(
            "declared package(s) not owned by conda-forge: "
            + ", ".join(invalid)
        )


def read_constraints(path: Path) -> dict[str, str]:
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        name, version = line.split("==", 1)
        rows[normalize_name(name)] = version
    return rows


def audit_constraints(
    rows: list[dict[str, object]],
    constraints: dict[str, str],
) -> None:
    versions = {
        normalize_name(str(row["name"])): str(row.get("version", ""))
        for row in rows
    }
    mismatches = sorted(
        name
        for name, expected in constraints.items()
        if versions.get(name) != expected
    )
    if mismatches:
        raise BootstrapError(
            "constraint mismatch for: " + ", ".join(mismatches)
        )


def run_command(
    command: Sequence[str],
    cwd: Path,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(command),
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
    )
```

Add these command recording helpers:

```python
def write_records(
    evidence_dir: Path,
    records: list[dict[str, object]],
) -> None:
    temporary = evidence_dir / ".commands.json.tmp"
    temporary.write_text(
        json.dumps(records, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    temporary.replace(evidence_dir / "commands.json")


def run_recorded(
    command: Sequence[str],
    *,
    cwd: Path,
    evidence_dir: Path,
    records: list[dict[str, object]],
    runner: CommandRunner,
) -> subprocess.CompletedProcess[str]:
    result = runner(command, cwd)
    records.append(
        {
            "command": list(command),
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }
    )
    write_records(evidence_dir, records)
    if result.returncode != 0:
        raise BootstrapError(
            f"command failed ({result.returncode}): {' '.join(command)}"
        )
    return result
```

Implement `bootstrap()`:

```python
def bootstrap(
    *,
    root: Path,
    prefix: Path,
    evidence_dir: Path,
    runner: CommandRunner = run_command,
    python: Path | None = None,
) -> None:
    root = root.resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    interpreter = python or prefix / "bin/python"
    conda = Path("/opt/anaconda3/bin/conda")
    records: list[dict[str, object]] = []

    requirements = root / "requirements-aiqt-pinned.txt"
    constraints_path = root / "constraints-aiqt.txt"
    allowlist_path = root / "pip-allowlist.txt"
    environment_path = root / "environment.yml"

    run_recorded(
        [
            str(interpreter),
            "-m",
            "pip",
            "install",
            "-r",
            str(requirements),
            "-c",
            str(constraints_path),
        ],
        cwd=root,
        evidence_dir=evidence_dir,
        records=records,
        runner=runner,
    )
    run_recorded(
        [
            str(interpreter),
            "-m",
            "pip",
            "install",
            "--no-deps",
            "-e",
            str(root),
        ],
        cwd=root,
        evidence_dir=evidence_dir,
        records=records,
        runner=runner,
    )

    conda_result = run_recorded(
        [str(conda), "list", "-n", "aiqt", "--json"],
        cwd=root,
        evidence_dir=evidence_dir,
        records=records,
        runner=runner,
    )
    conda_rows = json.loads(conda_result.stdout)
    audit_conda_ownership(
        conda_rows,
        read_declared_conda_packages(environment_path),
    )
    audit_constraints(
        conda_rows,
        read_constraints(constraints_path),
    )
    audit_pip_ownership(conda_rows, read_allowlist(allowlist_path))

    commands = [
        [
            str(interpreter),
            "-c",
            (
                "import ai_quant_toolkit,akshare,numpy,pandas,pyarrow,tushare;"
                "print('imports ok')"
            ),
        ],
        [str(interpreter), "-m", "pip", "check"],
        [
            str(interpreter),
            "-m",
            "ai_quant_toolkit",
            "doctor",
            "--json",
        ],
        [
            str(interpreter),
            "-m",
            "ai_quant_toolkit",
            "primitives",
            "list",
            "--json",
        ],
        [
            str(interpreter),
            "-c",
            (
                "import numpy as np;"
                "import pandas as pd;"
                "from ai_quant_toolkit.statistics.returns "
                "import simple_returns;"
                "r=simple_returns(pd.Series([1,2,3,4,5]));"
                "assert not r.empty;"
                "assert np.allclose("
                "r.to_numpy(),[0.0,1.0,0.5,1/3,0.25]"
                ");print(r.to_list())"
            ),
        ],
    ]
    for command in commands:
        run_recorded(
            command,
            cwd=root,
            evidence_dir=evidence_dir,
            records=records,
            runner=runner,
        )
```

Implement the CLI:

```python
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        prefix = require_prefix(os.environ.get("CONDA_PREFIX"))
        bootstrap(
            root=args.root,
            prefix=prefix,
            evidence_dir=args.evidence_dir,
        )
    except BootstrapError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

The orchestration must perform these checks:

1. create `evidence_dir`;
2. run constrained provider installation;
3. run editable AIQT installation with `--no-deps`;
4. run `conda list --json` through `/opt/anaconda3/bin/conda`;
5. audit all `environment.yml` dependency ownership;
6. audit actual NumPy, pandas, and pyarrow versions against
   `constraints-aiqt.txt`;
7. audit all pip ownership;
8. run an import command for NumPy, pandas, pyarrow, AkShare, Tushare, and
   AIQT;
9. run `python -m pip check`;
10. run `python -m ai_quant_toolkit doctor --json`;
11. run `python -m ai_quant_toolkit primitives list --json`;
12. run a `simple_returns` smoke command;
13. save every command, return code, stdout, and stderr to `commands.json`;
14. raise `BootstrapError` immediately after recording any nonzero command.

Use this smoke expression:

```python
from ai_quant_toolkit.statistics.returns import simple_returns
import pandas as pd

result = simple_returns(pd.Series([1, 2, 3, 4, 5]))
assert not result.empty
assert np.allclose(result.to_numpy(), [0.0, 1.0, 0.5, 1 / 3, 0.25])
```

Implement CLI arguments:

```text
--root          default repository root
--evidence-dir  required
```

The CLI calls `require_prefix(os.environ.get("CONDA_PREFIX"))`, uses
`prefix/bin/python`, and exits nonzero with the `BootstrapError` message on
stderr.

- [ ] **Step 5: Run focused tests**

Run:

```bash
/opt/anaconda3/bin/python -m pytest \
  tests/scripts/test_bootstrap_aiqt_env.py -q
```

Expected: all tests PASS.

- [ ] **Step 6: Run both script test files**

Run:

```bash
/opt/anaconda3/bin/python -m pytest \
  tests/scripts/test_sync_aiqt_constraints.py \
  tests/scripts/test_bootstrap_aiqt_env.py \
  -q
```

Expected: all tests PASS.

- [ ] **Step 7: Check script syntax and diff hygiene**

Run:

```bash
/opt/anaconda3/bin/python -m py_compile \
  scripts/sync-aiqt-constraints.py \
  scripts/bootstrap-aiqt-env.py

git diff --check -- \
  environment.yml \
  requirements-aiqt-pinned.txt \
  pip-allowlist.txt \
  scripts/sync-aiqt-constraints.py \
  scripts/bootstrap-aiqt-env.py \
  tests/scripts/test_sync_aiqt_constraints.py \
  tests/scripts/test_bootstrap_aiqt_env.py
```

Expected: exit 0.

---

### Task 4: Commit Static Environment Implementation

**Files:**

- Create: `environment.yml`
- Create: `requirements-aiqt-pinned.txt`
- Create: `pip-allowlist.txt`
- Create: `scripts/sync-aiqt-constraints.py`
- Create: `scripts/bootstrap-aiqt-env.py`
- Create: `tests/scripts/test_sync_aiqt_constraints.py`
- Create: `tests/scripts/test_bootstrap_aiqt_env.py`

- [ ] **Step 1: Verify only approved files are staged**

Run:

```bash
git add -- \
  environment.yml \
  requirements-aiqt-pinned.txt \
  pip-allowlist.txt \
  scripts/sync-aiqt-constraints.py \
  scripts/bootstrap-aiqt-env.py \
  tests/scripts/test_sync_aiqt_constraints.py \
  tests/scripts/test_bootstrap_aiqt_env.py

git diff --cached --name-only
```

Expected: exactly the seven paths above. Existing dirty files must not appear.

- [ ] **Step 2: Run staged diff checks**

Run:

```bash
git diff --cached --check
/opt/anaconda3/bin/python -m pytest \
  tests/scripts/test_sync_aiqt_constraints.py \
  tests/scripts/test_bootstrap_aiqt_env.py \
  -q
```

Expected: exit 0 and all tests PASS.

- [ ] **Step 3: Commit**

Run:

```bash
git commit -m "build: define isolated AIQT conda environment" -- \
  environment.yml \
  requirements-aiqt-pinned.txt \
  pip-allowlist.txt \
  scripts/sync-aiqt-constraints.py \
  scripts/bootstrap-aiqt-env.py \
  tests/scripts/test_sync_aiqt_constraints.py \
  tests/scripts/test_bootstrap_aiqt_env.py
```

Expected: one commit containing only the approved static files.

---

### Task 5: Capture Stage 1 Baseline and Backups

**Files outside repository:**

- Create directory: `~/base-env-backup/checkpoints/stage-1`

- [ ] **Step 1: Create checkpoint directories**

Run:

```bash
checkpoint="$HOME/base-env-backup/checkpoints/stage-1"
mkdir -p "$checkpoint/verification"
```

- [ ] **Step 2: Export base state**

Run:

```bash
/opt/anaconda3/bin/conda list -n base --explicit \
  > "$checkpoint/base-conda-explicit.txt"
/opt/anaconda3/bin/conda env export -n base \
  > "$checkpoint/base-environment.yml"
/opt/anaconda3/bin/python -m pip freeze \
  > "$checkpoint/base-pip-freeze.txt"
/opt/anaconda3/bin/conda config --show-sources \
  > "$checkpoint/conda-config.txt"
```

- [ ] **Step 3: Capture revision deterministically**

Run:

```bash
/opt/anaconda3/bin/conda list -n base --revisions 2>/dev/null |
  awk '/^[0-9]+ \(.*\)/{n=$1} END{print n}' \
  > "$checkpoint/base-conda-revision.txt"

revision="$(cat "$checkpoint/base-conda-revision.txt")"
case "$revision" in
  ''|*[!0-9]*) echo "invalid base revision: $revision" >&2; exit 1 ;;
esac
```

Expected: numeric revision.

- [ ] **Step 4: Back up runtime and shell files**

Run:

```bash
cp "$HOME/.aiqt/python_path" "$checkpoint/python_path.bak"
cp "$HOME/.zshrc" "$checkpoint/zshrc.bak"
```

- [ ] **Step 5: Capture baseline imports and ownership**

Run the existing subprocess import probe for:

```text
numpy pandas numexpr bottleneck scipy sklearn skimage statsmodels tables h5py
matplotlib contourpy pyarrow numba xgboost cv2 xarray seaborn ai_quant_toolkit
```

Write results to:

```text
$checkpoint/verification/imports.txt
$checkpoint/verification/pip-check.txt
$checkpoint/verification/conda-ownership.txt
```

Use:

```bash
/opt/anaconda3/bin/python -m pip check \
  > "$checkpoint/verification/pip-check.txt" 2>&1 || true
/opt/anaconda3/bin/conda list --show-channel-urls \
  > "$checkpoint/verification/conda-ownership.txt"
```

- [ ] **Step 6: Verify backup completeness**

Run:

```bash
test -s "$checkpoint/base-conda-explicit.txt"
test -s "$checkpoint/base-environment.yml"
test -s "$checkpoint/base-pip-freeze.txt"
test -s "$checkpoint/base-conda-revision.txt"
test -s "$checkpoint/python_path.bak"
test -s "$checkpoint/zshrc.bak"
echo "stage-1 checkpoint complete"
```

Expected: `stage-1 checkpoint complete`.

---

### Task 6: Create the Modern AIQT Environment

**Files outside repository:**

- Create Conda environment: `/opt/anaconda3/envs/aiqt`
- Create checkpoint: `~/base-env-backup/checkpoints/stage-4`

- [ ] **Step 1: Confirm no existing `aiqt` environment**

Run:

```bash
/opt/anaconda3/bin/conda env list
```

If `aiqt` exists, stop and inspect it. Do not overwrite an unknown environment.

- [ ] **Step 2: Dry-run the explicit create command**

Run:

```bash
cd /Users/Stoney/Desktop/dev/quant/Quant-Toolkit
/opt/anaconda3/bin/conda create \
  --dry-run \
  -n aiqt \
  -c conda-forge \
  --override-channels \
  python=3.12 \
  'numpy>=2,<3' \
  'pandas>=3,<4' \
  'pyarrow>=15' \
  'pytest>=8' \
  'pyyaml>=6' \
  pip \
  setuptools \
  wheel \
  --json \
  > /tmp/aiqt-create-dryrun.json
```

Review:

- Python is 3.12;
- NumPy is 2.x;
- pandas is 3.x;
- all requested packages use conda-forge;
- no OpenCV or unrelated research stack appears.

Any violation is a hard stop.

- [ ] **Step 3: Create the environment**

Run:

```bash
/opt/anaconda3/bin/conda create -y \
  -n aiqt \
  -c conda-forge \
  --override-channels \
  python=3.12 \
  'numpy>=2,<3' \
  'pandas>=3,<4' \
  'pyarrow>=15' \
  'pytest>=8' \
  'pyyaml>=6' \
  pip \
  setuptools \
  wheel
```

Expected: environment created at `/opt/anaconda3/envs/aiqt`.

The package arguments must remain identical to `environment.yml`. The
explicit command is used because `conda env create` does not accept `-c`;
`environment.yml` remains the portable declaration and review surface.

- [ ] **Step 4: Verify immediate ownership**

Run:

```bash
/opt/anaconda3/bin/conda list -n aiqt --show-channel-urls |
  grep -E '^(python|numpy|pandas|pyarrow|pytest|pyyaml|pip|setuptools|wheel) '
```

Expected: every line uses conda-forge and versions satisfy `environment.yml`.

- [ ] **Step 5: Write Stage 4 checkpoint**

Run:

```bash
checkpoint="$HOME/base-env-backup/checkpoints/stage-4"
mkdir -p "$checkpoint/verification"
/opt/anaconda3/bin/conda env export -n aiqt \
  > "$checkpoint/aiqt-environment.yml"
/opt/anaconda3/envs/aiqt/bin/python -m pip freeze \
  > "$checkpoint/aiqt-pip-freeze.txt"
/opt/anaconda3/bin/conda list -n aiqt --show-channel-urls \
  > "$checkpoint/verification/conda-ownership.txt"
```

- [ ] **Step 6: Define half-created environment rollback**

If any prior step fails:

```bash
/opt/anaconda3/bin/conda env remove -n aiqt -y
if /opt/anaconda3/bin/conda env list | grep -qE '(^|[[:space:]])aiqt([[:space:]]|$)'; then
  echo "aiqt still registered; stop for manual inspection" >&2
  exit 1
fi
```

Only if Conda no longer registers the environment but a residual prefix remains:

```bash
test ! -e /opt/anaconda3/envs/aiqt/conda-meta/history
rm -rf /opt/anaconda3/envs/aiqt
```

Then restart Task 6 from Step 1.

---

### Task 7: Generate the Platform Lock and Constraints

**Files:**

- Create: `environment.lock-osx-arm64.yml`
- Create: `constraints-aiqt.txt`

- [ ] **Step 1: Export an exact no-build-loss lock**

Run:

```bash
cd /Users/Stoney/Desktop/dev/quant/Quant-Toolkit
/opt/anaconda3/bin/conda env export -n aiqt \
  > environment.lock-osx-arm64.yml
```

Remove the machine-local `prefix:` field without changing dependency builds:

```bash
/opt/anaconda3/bin/python - <<'PY'
from pathlib import Path

path = Path("environment.lock-osx-arm64.yml")
lines = [
    line
    for line in path.read_text(encoding="utf-8").splitlines()
    if not line.startswith("prefix:")
]
temporary = path.with_name(f".{path.name}.tmp")
temporary.write_text("\n".join(lines) + "\n", encoding="utf-8")
temporary.replace(path)
PY
```

Verify the output includes exact build strings for Python, NumPy, pandas, and
pyarrow, contains only the `conda-forge` channel, and has no `prefix:` field.

- [ ] **Step 2: Generate constraints from the lock**

Run:

```bash
/opt/anaconda3/bin/python scripts/sync-aiqt-constraints.py
```

Expected: `constraints-aiqt.txt` contains exactly three lines for NumPy,
pandas, and pyarrow.

- [ ] **Step 3: Verify lock and constraints agree**

Run:

```bash
/opt/anaconda3/bin/python - <<'PY'
from pathlib import Path
import importlib.util

root = Path("/Users/Stoney/Desktop/dev/quant/Quant-Toolkit")
spec = importlib.util.spec_from_file_location(
    "sync_aiqt_constraints",
    root / "scripts/sync-aiqt-constraints.py",
)
assert spec is not None and spec.loader is not None
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

expected = module.extract_constraints(
    root / "environment.lock-osx-arm64.yml"
)
actual = dict(
    line.split("==", 1)
    for line in (root / "constraints-aiqt.txt").read_text().splitlines()
)
assert actual == expected
print(expected)
PY
```

Expected: prints the three exact locked versions.

- [ ] **Step 4: Check generated diff**

Run:

```bash
git diff --check -- \
  environment.lock-osx-arm64.yml \
  constraints-aiqt.txt
```

Expected: exit 0.

Do not commit until Task 9 passes all AIQT gates.

---

### Task 8: Bootstrap AIQT and Run Hard Gates 1–4

**Files outside repository:**

- Create checkpoint: `~/base-env-backup/checkpoints/stage-5`

- [ ] **Step 1: Activate the exact environment**

Run in a fresh shell:

```bash
conda activate aiqt
test "$CONDA_PREFIX" = "/opt/anaconda3/envs/aiqt"
```

- [ ] **Step 2: Run bootstrap with evidence output**

Run:

```bash
cd /Users/Stoney/Desktop/dev/quant/Quant-Toolkit
checkpoint="$HOME/base-env-backup/checkpoints/stage-5"
mkdir -p "$checkpoint/verification"

/opt/anaconda3/envs/aiqt/bin/python scripts/bootstrap-aiqt-env.py \
  --root "$PWD" \
  --evidence-dir "$checkpoint/verification/bootstrap"
```

Expected: exit 0.

If bootstrap fails after installing providers, remove and recreate the whole
environment using Task 6 rollback. Do not incrementally repair it.

- [ ] **Step 3: Verify versions and import smoke directly**

Run:

```bash
/opt/anaconda3/envs/aiqt/bin/python - <<'PY'
import ai_quant_toolkit
import akshare
import numpy
import pandas
import pyarrow
import tushare

print("ai_quant_toolkit", ai_quant_toolkit.__version__)
print("akshare", akshare.__version__)
print("numpy", numpy.__version__)
print("pandas", pandas.__version__)
print("pyarrow", pyarrow.__version__)
print("tushare", tushare.__version__)
PY
```

Expected: all imports succeed; NumPy is 2.x and pandas is 3.x.

- [ ] **Step 4: Verify constraints and ownership**

Run:

```bash
/opt/anaconda3/envs/aiqt/bin/python -m pip check \
  > "$checkpoint/verification/pip-check.txt" 2>&1
/opt/anaconda3/bin/conda list -n aiqt --json \
  > "$checkpoint/verification/conda-list.json"
/opt/anaconda3/bin/conda list -n aiqt --show-channel-urls \
  > "$checkpoint/verification/conda-ownership.txt"
```

Expected: `pip check` exits 0 with no output. Any dependency error or metadata
warning is a hard stop; there is no warning baseline or allowlisted
metadata-noise mechanism.

- [ ] **Step 5: Run AIQT ABI-relevant smoke commands**

Run:

```bash
/opt/anaconda3/envs/aiqt/bin/python -m ai_quant_toolkit doctor --json \
  > "$checkpoint/verification/doctor.json"
/opt/anaconda3/envs/aiqt/bin/python -m ai_quant_toolkit primitives list --json \
  > "$checkpoint/verification/primitives.json"
/opt/anaconda3/envs/aiqt/bin/python - <<'PY' \
  > "$checkpoint/verification/simple-returns.txt"
import pandas as pd
import numpy as np
from ai_quant_toolkit.statistics.returns import simple_returns

result = simple_returns(pd.Series([1, 2, 3, 4, 5]))
assert np.allclose(result.to_numpy(), [0.0, 1.0, 0.5, 1 / 3, 0.25])
print(result.to_list())
PY
```

Expected: all commands exit 0.

---

### Task 9: Run Stage 5 Gate 5 and Commit Generated Artifacts

**Files:**

- Create: `environment.lock-osx-arm64.yml`
- Create: `constraints-aiqt.txt`
- Modify only if evidence requires it: specific AIQT source or test files

- [ ] **Step 1: Run the non-integration suite in the AIQT environment**

Run:

```bash
cd /Users/Stoney/Desktop/dev/quant/Quant-Toolkit
/opt/anaconda3/envs/aiqt/bin/python -m pytest -m 'not integration'
```

Expected: PASS.

- [ ] **Step 2: Classify any failure before editing**

Use these mandatory categories:

- Runtime API/ABI incompatibility: write a failing regression test, repair
  product code minimally, rerun focused and full tests.
- Test contract drift: prove product behavior is correct, update the stale test
  only, rerun focused and full tests.
- Pre-existing logic failure: reproduce using the Stage 1 base state or saved
  evidence, record it under Stage 5 verification, and do not modify unrelated
  code.
- Unknown: stop; do not proceed to base repair.

Any source/test compatibility changes require their own explicit-path commit
before generated environment artifacts are committed.

- [ ] **Step 3: Re-run bootstrap and full suite after any correction**

Run:

```bash
/opt/anaconda3/envs/aiqt/bin/python scripts/bootstrap-aiqt-env.py \
  --root "$PWD" \
  --evidence-dir \
  "$HOME/base-env-backup/checkpoints/stage-5/verification/bootstrap-final"

/opt/anaconda3/envs/aiqt/bin/python -m pytest -m 'not integration'
```

Expected: bootstrap gates 1–4 pass and Gate 5 meets the approved threshold.

- [ ] **Step 4: Commit lock and constraints only**

Run:

```bash
git add -- environment.lock-osx-arm64.yml constraints-aiqt.txt
git diff --cached --name-only
git diff --cached --check
git commit -m "build: lock AIQT macOS ARM64 environment" -- \
  environment.lock-osx-arm64.yml \
  constraints-aiqt.txt
```

Expected: commit contains exactly the lock and generated constraints.

- [ ] **Step 5: Save final AIQT checkpoint**

Run:

```bash
checkpoint="$HOME/base-env-backup/checkpoints/stage-5"
/opt/anaconda3/bin/conda env export -n aiqt \
  > "$checkpoint/aiqt-environment.yml"
/opt/anaconda3/envs/aiqt/bin/python -m pip freeze \
  > "$checkpoint/aiqt-pip-freeze.txt"
```

Base repair is now authorized.

---

### Task 10: Prepare the Base Repair Transaction

**Files outside repository:**

- Create checkpoint: `~/base-env-backup/checkpoints/stage-6`
- Create local recovery wheels
- Create and review Conda dry-run JSON

- [ ] **Step 1: Capture the Stage 6 checkpoint**

Run the same exports as Task 5 into:

```text
~/base-env-backup/checkpoints/stage-6/
```

Capture the current revision using the numeric `awk` command. Verify it is
numeric before continuing.

- [ ] **Step 2: Download all five exact recovery wheels**

Run:

```bash
checkpoint="$HOME/base-env-backup/checkpoints/stage-6"
mkdir -p "$checkpoint/recovery-wheels" "$checkpoint/verification"

/opt/anaconda3/bin/python -m pip download \
  --only-binary=:all: \
  --no-deps \
  --dest "$checkpoint/recovery-wheels" \
  numpy==2.4.6 \
  pandas==3.0.3 \
  scipy==1.18.0 \
  opencv-python-headless==4.13.0.92 \
  xgboost==3.2.0
```

Expected: exactly five wheel files. Any download failure aborts Stage 6 before
base is modified.

- [ ] **Step 3: Hash and inspect recovery wheels**

Run:

```bash
find "$checkpoint/recovery-wheels" -type f -name '*.whl' -print |
  sort > "$checkpoint/recovery-wheel-files.txt"
test "$(wc -l < "$checkpoint/recovery-wheel-files.txt" | tr -d ' ')" = "5"
shasum -a 256 "$checkpoint/recovery-wheels"/*.whl \
  > "$checkpoint/recovery-wheels.sha256"
```

Verify tags are compatible with macOS ARM64 and Python 3.12.

- [ ] **Step 4: Produce the exact base repair dry-run**

Run:

```bash
/opt/anaconda3/bin/conda install \
  --dry-run \
  --json \
  -p /opt/anaconda3 \
  -c conda-forge \
  -c defaults \
  python=3.12.4 \
  numpy=1.26.4 \
  pandas=2.3.3 \
  'scipy<1.17' \
  numexpr \
  bottleneck \
  scikit-learn \
  scikit-image \
  pytables \
  h5py \
  matplotlib \
  seaborn \
  xarray \
  xgboost \
  > "$checkpoint/base-repair-dryrun.json"
```

OpenCV is intentionally absent.

- [ ] **Step 5: Enforce dry-run rejection rules**

Parse `base-repair-dryrun.json` and assert:

- success is true;
- linked Python remains `3.12.4`, or Python is not relinked;
- NumPy is `1.26.4`;
- pandas is `2.3.3`;
- no linked package name contains `opencv`;
- no unexpected package removals occur;
- all changed packages are explained by the scientific-stack repair.

Write the reviewed package summary to:

```text
$checkpoint/base-repair-dryrun-summary.txt
```

Any unexplained result is a hard stop.

---

### Task 11: Execute Base Repair as One Transaction

**Files outside repository:**

- Modify base packages in `/opt/anaconda3`

- [ ] **Step 1: Close or detach base consumers**

Before continuing:

- stop IDE executions using `/opt/anaconda3/bin/python`;
- stop notebooks and background Python jobs using base;
- keep the verified `aiqt` environment available for AIQT work;
- remain in one terminal session until Step 6 completes.

- [ ] **Step 2: Uninstall the five pip-owned packages**

Run:

```bash
/opt/anaconda3/bin/python -m pip uninstall -y \
  numpy \
  pandas \
  scipy \
  opencv-python-headless \
  xgboost
```

Do not run Python import commands after this step.

- [ ] **Step 3: Check pip metadata removal without importing Python packages**

Run:

```bash
find /opt/anaconda3/lib/python3.12/site-packages -maxdepth 1 -type d \
  \( -iname 'numpy-*.dist-info' -o -iname 'pandas-*.dist-info' \
     -o -iname 'scipy-*.dist-info' -o -iname 'xgboost-*.dist-info' \
     -o -iname 'opencv_python_headless-*.dist-info' \) \
  -print
```

Expected: no output.

Do not delete Conda-owned package directories or shared objects merely because
they still exist.

- [ ] **Step 4: Execute the already-approved Conda install**

Run the same package list from Task 10 without `--dry-run`:

```bash
/opt/anaconda3/bin/conda install -y \
  -p /opt/anaconda3 \
  -c conda-forge \
  -c defaults \
  python=3.12.4 \
  numpy=1.26.4 \
  pandas=2.3.3 \
  'scipy<1.17' \
  numexpr \
  bottleneck \
  scikit-learn \
  scikit-image \
  pytables \
  h5py \
  matplotlib \
  seaborn \
  xarray \
  xgboost
```

- [ ] **Step 5: Handle install command failure**

If the Conda command exits nonzero, restore wheels immediately:

```bash
/opt/anaconda3/bin/python -m pip install \
  --no-index \
  --no-deps \
  --force-reinstall \
  "$HOME/base-env-backup/checkpoints/stage-6/recovery-wheels/"*.whl
```

Then inspect:

```bash
/opt/anaconda3/bin/conda list |
  grep -E '^(numpy|pandas|scipy|xgboost) '
```

If any shows Conda ownership different from the Stage 6 checkpoint, run the
revision rollback in Step 6.

- [ ] **Step 6: Handle committed-but-invalid transaction**

If Conda committed but later verification fails:

```bash
revision="$(
  cat "$HOME/base-env-backup/checkpoints/stage-6/base-conda-revision.txt"
)"
/opt/anaconda3/bin/conda install --revision "$revision" -y
/opt/anaconda3/bin/python -m pip install \
  --no-index \
  --no-deps \
  --force-reinstall \
  "$HOME/base-env-backup/checkpoints/stage-6/recovery-wheels/"*.whl
```

If revision restoration fails, stop all automated writes to base. Do not
attempt another repair. Continue AIQT work through the verified `aiqt`
environment and reconstruct base manually from the explicit checkpoint.

---

### Task 12: Verify the Repaired Base

**Files outside repository:**

- Create checkpoint: `~/base-env-backup/checkpoints/stage-7`

- [ ] **Step 1: Run base import probe**

Run:

```bash
/opt/anaconda3/bin/python - <<'PY'
import bottleneck
import h5py
import matplotlib
import numexpr
import numpy
import pandas
import scipy
import seaborn
import skimage
import sklearn
import tables
import xarray
import xgboost

print("numpy", numpy.__version__)
print("pandas", pandas.__version__)
print("scipy", scipy.__version__)
print("numexpr", numexpr.__version__)
print("bottleneck", bottleneck.__version__)
print("sklearn", sklearn.__version__)
print("skimage", skimage.__version__)
print("tables", tables.__version__)
print("h5py", h5py.__version__)
print("matplotlib", matplotlib.__version__)
print("seaborn", seaborn.__version__)
print("xarray", xarray.__version__)
print("xgboost", xgboost.__version__)
PY
```

Expected: all imports succeed, NumPy is `1.26.4`, pandas is `2.3.3`.

- [ ] **Step 2: Assert OpenCV is absent**

Run:

```bash
/opt/anaconda3/bin/python - <<'PY'
import importlib.util

assert importlib.util.find_spec("cv2") is None
print("cv2 absent")
PY
```

Expected: `cv2 absent`.

- [ ] **Step 3: Verify package ownership and stale metadata**

Run:

```bash
checkpoint="$HOME/base-env-backup/checkpoints/stage-7"
mkdir -p "$checkpoint/verification"

/opt/anaconda3/bin/conda list --show-channel-urls \
  > "$checkpoint/verification/conda-ownership.txt"
/opt/anaconda3/bin/python -m pip check \
  > "$checkpoint/verification/pip-check.txt" 2>&1

/opt/anaconda3/bin/conda list --json > /tmp/base-conda-list.json
/opt/anaconda3/bin/python - <<'PY'
import json

rows = {
    row["name"].lower(): row
    for row in json.load(open("/tmp/base-conda-list.json", encoding="utf-8"))
}
for name in ("numpy", "pandas", "scipy", "xgboost"):
    channel = str(rows[name].get("channel", "")).lower()
    assert channel not in {"pypi", "pypi_0"}, (name, channel)
assert "opencv-python-headless" not in rows
assert "opencv" not in rows
print("base ownership clean")
PY
```

Expected: `base ownership clean`. Conda packages may legitimately create
`.dist-info` directories, so final stale-package detection is based on Conda
ownership rather than directory-name absence. Review `pip check`; any
repair-induced error triggers Task 11 Step 6 rollback.

- [ ] **Step 4: Save Stage 7 checkpoint**

Export base explicit, environment YAML, pip freeze, revision, imports,
ownership, and pip check into:

```text
~/base-env-backup/checkpoints/stage-7/
```

---

### Task 13: Atomically Cut Over AIQT Runtime

**Files outside repository:**

- Modify: `~/.aiqt/python_path`
- Remove AIQT editable package from base
- Create checkpoint: `~/base-env-backup/checkpoints/stage-8`

- [ ] **Step 1: Save Stage 8 registry checkpoint**

Run:

```bash
checkpoint="$HOME/base-env-backup/checkpoints/stage-8"
mkdir -p "$checkpoint/verification"
cp "$HOME/.aiqt/python_path" "$checkpoint/python_path.bak"
```

- [ ] **Step 2: Atomically replace the registry path**

Run:

```bash
/opt/anaconda3/envs/aiqt/bin/python - <<'PY'
import os
from pathlib import Path

target = Path.home() / ".aiqt" / "python_path"
temporary = target.with_name(".python_path.tmp")
temporary.write_text("/opt/anaconda3/envs/aiqt/bin/python\n", encoding="utf-8")
with temporary.open("r+", encoding="utf-8") as handle:
    handle.flush()
    os.fsync(handle.fileno())
os.replace(temporary, target)
PY
```

- [ ] **Step 3: Verify the newly registered interpreter**

Run:

```bash
runtime="$(cat "$HOME/.aiqt/python_path")"
test "$runtime" = "/opt/anaconda3/envs/aiqt/bin/python"
"$runtime" -c 'import ai_quant_toolkit; print(ai_quant_toolkit.__version__)'
```

Expected: AIQT imports successfully as version `0.1.7`.

If verification fails, atomically restore `python_path.bak` before proceeding.

- [ ] **Step 4: Remove AIQT from base**

Run:

```bash
/opt/anaconda3/bin/python -m pip uninstall -y ai-quant-toolkit
```

- [ ] **Step 5: Verify single runtime ownership**

Run:

```bash
/opt/anaconda3/bin/python - <<'PY'
import importlib.util

assert importlib.util.find_spec("ai_quant_toolkit") is None
print("AIQT absent from base")
PY

/opt/anaconda3/envs/aiqt/bin/python -c \
  'import ai_quant_toolkit; print(ai_quant_toolkit.__file__)'
```

Expected: base reports absence; `aiqt` reports the current repository source.

- [ ] **Step 6: Define full cutover rollback**

If rollback is required after base uninstall:

```bash
cd /Users/Stoney/Desktop/dev/quant/Quant-Toolkit
/opt/anaconda3/bin/python -m pip install --no-deps -e .
```

Then restore the old path atomically using `python_path.bak`. Reinstall base
AIQT before restoring the old registry path.

---

### Task 14: Remove Implicit Anaconda PATH Selection

**Files outside repository:**

- Modify: `~/.zshrc`
- Create checkpoint: `~/base-env-backup/checkpoints/stage-9`

- [ ] **Step 1: Scan repository bare Python consumers**

Run:

```bash
cd /Users/Stoney/Desktop/dev/quant/Quant-Toolkit
rg -n '(^#!.*python$|(^|[^[:alnum:]_])python[[:space:]])' \
  scripts src docs || true
```

Review every match:

- shebangs already using `python3` remain unchanged;
- commands that intentionally mean AIQT runtime must read
  `~/.aiqt/python_path` or use an explicit environment interpreter;
- generic user commands should use `python3`.

Any repository correction is a separate explicit-path commit.

- [ ] **Step 2: Scan user-level consumers without modifying them**

Run:

```bash
rg -n '(^#!.*python$|(^|[^[:alnum:]_])python[[:space:]])' \
  "$HOME/bin" "$HOME/.zshrc" "$HOME/.zprofile" "$HOME/.profile" \
  2>/dev/null || true
```

Report findings. Do not automatically change IDE, cron, or unrelated user
configuration.

- [ ] **Step 3: Back up `.zshrc`**

Run:

```bash
checkpoint="$HOME/base-env-backup/checkpoints/stage-9"
mkdir -p "$checkpoint/verification"
cp "$HOME/.zshrc" "$checkpoint/zshrc.bak"
```

- [ ] **Step 4: Remove only manual Anaconda PATH entries**

Edit the initial `path=(...)` block in `~/.zshrc` so it no longer contains:

```text
/opt/anaconda3/bin
/opt/anaconda3/condabin
```

Keep:

- the generated `conda initialize` block unchanged;
- `auto_activate_base: false`;
- Homebrew initialization;
- unrelated PATH entries.

- [ ] **Step 5: Verify from a new login shell**

Run:

```bash
zsh -lic '
  test -z "$CONDA_DEFAULT_ENV"
  test -z "$CONDA_PREFIX"
  test "$(command -v python3)" = "/opt/homebrew/bin/python3"
  if command -v python >/dev/null 2>&1; then
    test "$(command -v python)" != "/opt/anaconda3/bin/python"
  fi
  command -v conda
'
```

Expected: exit 0.

If verification fails:

```bash
cp "$checkpoint/zshrc.bak" "$HOME/.zshrc"
exec zsh -l
```

Restart other terminals and IDE sessions after the final cutover.

---

### Task 15: Run Final Cross-Environment Verification

**Files outside repository:**

- Create checkpoint: `~/base-env-backup/checkpoints/stage-10`

- [ ] **Step 1: Verify shell default state**

Run from a fresh login shell:

```bash
zsh -lic '
  printf "CONDA_DEFAULT_ENV=%s\n" "$CONDA_DEFAULT_ENV"
  printf "python3=%s\n" "$(command -v python3)"
  printf "python=%s\n" "$(command -v python 2>/dev/null || true)"
  printf "conda=%s\n" "$(command -v conda)"
'
```

Expected:

- no active Conda environment;
- `python3=/opt/homebrew/bin/python3`;
- `python` is absent or not Anaconda;
- `conda` is available.

- [ ] **Step 2: Verify AIQT environment from activation**

Run:

```bash
zsh -lic '
  conda activate aiqt
  test "$CONDA_PREFIX" = "/opt/anaconda3/envs/aiqt"
  python -c "import numpy,pandas,pyarrow,akshare,tushare,ai_quant_toolkit; print(\"aiqt imports ok\")"
  python -m pip check
  python -m ai_quant_toolkit primitives list --json >/dev/null
'
```

Expected: exit 0.

- [ ] **Step 3: Verify base from activation**

Run:

```bash
zsh -lic '
  conda activate base
  test "$CONDA_PREFIX" = "/opt/anaconda3"
  python -c "import numpy,pandas,scipy,numexpr,bottleneck,sklearn,skimage,tables,h5py,matplotlib,seaborn,xarray,xgboost; print(\"base imports ok\")"
  python -c "import importlib.util; assert importlib.util.find_spec(\"cv2\") is None"
  python -c "import importlib.util; assert importlib.util.find_spec(\"ai_quant_toolkit\") is None"
'
```

Expected: exit 0.

- [ ] **Step 4: Verify runtime registry**

Run:

```bash
test "$(cat "$HOME/.aiqt/python_path")" = \
  "/opt/anaconda3/envs/aiqt/bin/python"
"$(cat "$HOME/.aiqt/python_path")" -m ai_quant_toolkit doctor --json
```

Expected: doctor reports the `aiqt` interpreter and valid registry.

- [ ] **Step 5: Run final AIQT test suite**

Run:

```bash
cd /Users/Stoney/Desktop/dev/quant/Quant-Toolkit
/opt/anaconda3/envs/aiqt/bin/python -m pytest -m 'not integration'
```

Expected: meets the approved Stage 5 Gate 5 threshold.

- [ ] **Step 6: Capture Stage 10 evidence**

Write final:

- shell command resolution;
- both environment exports;
- both pip freezes;
- both ownership listings;
- imports;
- pip checks;
- AIQT doctor;
- primitives smoke;
- pytest output;

under:

```text
~/base-env-backup/checkpoints/stage-10/
```

- [ ] **Step 7: Verify repository commit isolation**

Run:

```bash
git log --oneline -8
git status --short
```

Confirm:

- design commits contain only the design document;
- static environment commit contains only Task 4 paths;
- generated lock commit contains only lock and constraints;
- any compatibility fix has its own focused commit;
- original dirty working-tree changes remain uncommitted and untouched.

---

## Deferred Follow-Up

After the migration is complete, separately update
`docs/architecture-map/runtime-distribution.md` to document:

- the dedicated AIQT Conda runtime;
- `~/.aiqt/python_path` ownership;
- import/primitive-based ABI verification;
- `doctor` remaining ABI-neutral.

This follow-up is not part of the environment migration gate.
