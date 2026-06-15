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


def test_install_accepts_no_input_and_tushare_token(monkeypatch, tmp_path) -> None:
    import ai_quant_toolkit._cli as cli

    calls: list[tuple[bool, str | None]] = []

    def fake_onboard(*, no_input: bool, token_arg: str | None) -> None:
        calls.append((no_input, token_arg))

    def fake_install(bundle, scope, dry_run=False):
        return 0

    monkeypatch.setenv("AIQT_HOME", str(tmp_path / "aiqt"))
    monkeypatch.setattr("ai_quant_toolkit.installer.onboarding.maybe_onboard_tushare", fake_onboard)
    monkeypatch.setattr("ai_quant_toolkit.installer.codex.install", fake_install)

    result = cli.main(
        [
            "install",
            "--platform", "codex",
            "--bundle", "signal-research",
            "--no-input",
            "--tushare-token", "abc123",
        ]
    )

    assert result == 0
    assert calls == [(True, "abc123")]


def test_data_source_is_accepted_install_bundle(tmp_path, monkeypatch) -> None:
    import ai_quant_toolkit._cli as cli

    monkeypatch.setenv("AIQT_HOME", str(tmp_path / "aiqt"))
    monkeypatch.setattr("ai_quant_toolkit.installer.onboarding.maybe_onboard_tushare", lambda **kw: None)
    monkeypatch.setattr("ai_quant_toolkit.installer.codex.install", lambda *a, **kw: 0)

    result = cli.main(["install", "--platform", "codex", "--bundle", "data-source", "--dry-run", "--no-input"])
    assert result == 0


def test_portfolio_bundles_are_accepted_install_bundles(tmp_path, monkeypatch) -> None:
    import ai_quant_toolkit._cli as cli

    monkeypatch.setenv("AIQT_HOME", str(tmp_path / "aiqt"))
    monkeypatch.setattr("ai_quant_toolkit.installer.onboarding.maybe_onboard_tushare", lambda **kw: None)
    monkeypatch.setattr("ai_quant_toolkit.installer.codex.install", lambda *a, **kw: 0)

    manager = cli.main(
        [
            "install",
            "--platform",
            "codex",
            "--bundle",
            "portfolio-manager",
            "--dry-run",
            "--no-input",
        ]
    )
    management = cli.main(
        [
            "install",
            "--platform",
            "codex",
            "--bundle",
            "portfolio-management",
            "--dry-run",
            "--no-input",
        ]
    )

    assert manager == 0
    assert management == 0


def test_artifact_command_is_registered() -> None:
    result = run_cli("artifact", "--help")
    assert result.returncode == 0
    assert "run" in result.stdout
