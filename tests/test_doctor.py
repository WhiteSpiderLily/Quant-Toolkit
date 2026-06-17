from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def run_cli(env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "ai_quant_toolkit", *args],
        text=True,
        capture_output=True,
        check=False,
        env=env,
    )


def test_doctor_text_output_smoke(tmp_path) -> None:
    env = os.environ.copy()
    env["HOME"] = str(tmp_path / "home")
    env["AIQT_HOME"] = str(tmp_path / "aiqt")

    result = run_cli(env, "doctor")

    assert result.returncode == 0, result.stderr
    assert "AIQT:" in result.stdout
    assert "Python:" in result.stdout
    assert "Runtime registry:" in result.stdout
    assert any(
        line.endswith(": ok") or line.endswith(": missing")
        for line in result.stdout.splitlines()
    )


def test_doctor_json_clean_state(tmp_path) -> None:
    env = os.environ.copy()
    env["HOME"] = str(tmp_path / "home")
    env["AIQT_HOME"] = str(tmp_path / "aiqt")
    result = run_cli(env, "doctor", "--json")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["runtime_registry"]["valid"] is False
    assert data["platforms"]["claude-code"]["detected"] is False
    assert data["platforms"]["codex"]["detected"] is False


def test_doctor_reports_runtime_registry(tmp_path) -> None:
    env = os.environ.copy()
    env["HOME"] = str(tmp_path / "home")
    aiqt_home = tmp_path / "aiqt"
    aiqt_home.mkdir()
    (aiqt_home / "python_path").write_text(sys.executable + "\n", encoding="utf-8")
    env["AIQT_HOME"] = str(aiqt_home)
    result = run_cli(env, "doctor", "--json")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["runtime_registry"]["valid"] is True
    assert data["runtime_registry"]["python"] == sys.executable


def test_doctor_reports_installed_codex_bundle(tmp_path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["AIQT_HOME"] = str(tmp_path / "aiqt")
    install = run_cli(env, "install", "--platform", "codex", "--bundle", "signal-researcher")
    assert install.returncode == 0, install.stderr

    result = run_cli(env, "doctor", "--json")

    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    bundle = data["platforms"]["codex"]["bundles"]["signal-researcher"]
    assert bundle["status"] == "installed"
    assert bundle["installed_version"] == data["python"]["version"]
    assert bundle["scope"] == "user"
    assert bundle["stale"] is False


def test_doctor_reports_installed_claude_bundle(tmp_path) -> None:
    home = tmp_path / "home"
    plugins_dir = home / ".claude" / "plugins"
    plugins_dir.mkdir(parents=True)
    (plugins_dir / "installed_plugins.json").write_text(
        json.dumps({
            "version": 2,
            "plugins": {
                "aiqt-signal-researcher@aiqt": [{
                    "scope": "user",
                    "version": "0.1.0",
                    "installedAt": "2026-06-07T17:00:00+00:00",
                }],
            },
        }),
        encoding="utf-8",
    )
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["AIQT_HOME"] = str(tmp_path / "aiqt")

    result = run_cli(env, "doctor", "--json")

    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    bundle = data["platforms"]["claude-code"]["bundles"]["signal-researcher"]
    assert bundle["status"] == "installed"
    assert bundle["installed_version"] == "0.1.0"
    assert bundle["scope"] == "user"


def test_doctor_reports_data_source_bundle_status(tmp_path) -> None:
    env = os.environ.copy()
    env["HOME"] = str(tmp_path / "home")
    env["AIQT_HOME"] = str(tmp_path / "aiqt")

    result = run_cli(env, "doctor", "--json")

    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert "data-source" in data["platforms"]["claude-code"]["bundles"]
    assert "data-source" in data["platforms"]["codex"]["bundles"]


def test_doctor_reports_portfolio_bundle_statuses(tmp_path) -> None:
    env = os.environ.copy()
    env["HOME"] = str(tmp_path / "home")
    env["AIQT_HOME"] = str(tmp_path / "aiqt")

    result = run_cli(env, "doctor", "--json")

    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert "portfolio-manager" in data["platforms"]["claude-code"]["bundles"]
    assert "portfolio-management" in data["platforms"]["claude-code"]["bundles"]
    assert "portfolio-manager" in data["platforms"]["codex"]["bundles"]
    assert "portfolio-management" in data["platforms"]["codex"]["bundles"]


def test_doctor_reports_optional_data_dependencies(tmp_path) -> None:
    env = os.environ.copy()
    env["HOME"] = str(tmp_path / "home")
    env["AIQT_HOME"] = str(tmp_path / "aiqt")

    result = run_cli(env, "doctor", "--json")

    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert "tushare" in data["dependencies"]
    assert "mootdx" in data["dependencies"]
