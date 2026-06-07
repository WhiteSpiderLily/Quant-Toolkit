from __future__ import annotations

import json
import subprocess
import sys


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "ai_quant_toolkit", *args],
        text=True,
        capture_output=True,
        check=False,
    )


def test_primitives_list_json() -> None:
    result = run_cli("primitives", "list", "--json")
    assert result.returncode == 0, result.stderr
    rows = json.loads(result.stdout)
    assert rows
    assert {"name", "module", "description"} <= set(rows[0])


def test_env_python_falls_back_to_current_python(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("AIQT_HOME", str(tmp_path / "aiqt"))
    result = run_cli("env", "python")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == sys.executable


def test_install_requires_platform_and_bundle() -> None:
    missing_platform = run_cli("install", "--bundle", "signal-researcher")
    assert missing_platform.returncode != 0
    assert "--platform is required" in missing_platform.stderr

    missing_bundle = run_cli("install", "--platform", "claude-code")
    assert missing_bundle.returncode != 0
    assert "--bundle is required" in missing_bundle.stderr


def test_install_reports_importability_failure(monkeypatch) -> None:
    import ai_quant_toolkit._cli as cli

    def fail_importable() -> None:
        raise ModuleNotFoundError("No module named ai_quant_toolkit")

    monkeypatch.setattr(cli, "verify_importable", fail_importable)
    result = cli.main(["install", "--platform", "codex", "--bundle", "signal-research"])
    assert result == 1
