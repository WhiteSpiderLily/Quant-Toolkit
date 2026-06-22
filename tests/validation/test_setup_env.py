from __future__ import annotations

from pathlib import Path

import pytest

from harness.errors import PreflightError
from harness.setup_env import setup_test_environment


def _plugins(*, forbidden: bool = False) -> dict[str, dict[str, object]]:
    plugins = {
        "aiqt-signal-researcher": {
            "version": "0.1.7",
            "scope": "user",
            "enabled": True,
        },
        "aiqt-strategy-builder": {
            "version": "0.1.7",
            "scope": "user",
            "enabled": True,
        },
        "aiqt-portfolio-manager": {
            "version": "0.1.7",
            "scope": "user",
            "enabled": True,
        },
    }
    if forbidden:
        plugins["aiqt-portfolio-management"] = {
            "version": "0.1.7",
            "scope": "user",
            "enabled": False,
        }
    return plugins


def test_setup_rejects_forbidden_bundle_even_when_disabled(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    calls: list[str] = []
    monkeypatch.setattr(
        "harness.setup_env.read_installed_plugins",
        lambda: _plugins(forbidden=True),
    )
    monkeypatch.setattr(
        "harness.setup_env.install_bundle",
        lambda bundle: calls.append(bundle) or 0,
    )

    with pytest.raises(PreflightError, match="forbidden bundle"):
        setup_test_environment(cache_root=tmp_path)

    assert calls == []


def test_setup_installs_required_bundles_in_fixed_order(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    calls: list[str] = []
    plugin_reads = iter([{}, _plugins()])
    monkeypatch.setattr(
        "harness.setup_env.read_installed_plugins",
        lambda: next(plugin_reads),
    )
    monkeypatch.setattr(
        "harness.setup_env.install_bundle",
        lambda bundle: calls.append(bundle) or 0,
    )
    monkeypatch.setattr(
        "harness.setup_env.verify_installed_resources",
        lambda plugins, cache_root: None,
    )

    result = setup_test_environment(cache_root=tmp_path)

    assert calls == ["signal-researcher", "strategy-builder", "portfolio-manager"]
    assert result["installed"] == calls


def test_setup_reports_partial_install_without_rollback(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    calls: list[str] = []
    monkeypatch.setattr(
        "harness.setup_env.read_installed_plugins",
        lambda: {},
    )

    def fake_install(bundle: str) -> int:
        calls.append(bundle)
        return 0 if bundle == "signal-researcher" else 7

    monkeypatch.setattr("harness.setup_env.install_bundle", fake_install)

    with pytest.raises(PreflightError) as exc:
        setup_test_environment(cache_root=tmp_path)

    assert exc.value.details["installed_before_failure"] == [
        "signal-researcher"
    ]
    assert calls == ["signal-researcher", "strategy-builder"]


def test_resource_check_rejects_stale_cached_bundle(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    from harness.setup_env import verify_installed_resources

    cache = tmp_path / "aiqt-signal-researcher" / "0.1.7"
    cache.mkdir(parents=True)
    (cache / "bundle.json").write_text('{"stale": true}\n')

    with pytest.raises(PreflightError, match="stale"):
        verify_installed_resources(_plugins(), tmp_path)
