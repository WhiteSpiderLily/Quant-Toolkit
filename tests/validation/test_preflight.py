"""Tests for campaign preflight: collect_baseline and compare_baseline."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from harness.errors import PreflightError
from harness.preflight import (
    _validate_plugins,
    collect_baseline,
    compare_baseline,
    parse_plugin_list,
)


# ---------------------------------------------------------------------------
# Fake plugin list outputs
# ---------------------------------------------------------------------------

PLUGIN_LIST_GOOD = """\
Installed plugins:

  ❯ aiqt-signal-researcher@aiqt
    Version: 0.1.1
    Scope: user
    Status: ✔ enabled

  ❯ aiqt-strategy-builder@aiqt
    Version: 0.1.1
    Scope: user
    Status: ✔ enabled

  ❯ aiqt-portfolio-manager@aiqt
    Version: 0.1.1
    Scope: user
    Status: ✔ enabled
"""

PLUGIN_LIST_FORBIDDEN_ENABLED = """\
Installed plugins:

  ❯ aiqt-signal-researcher@aiqt
    Version: 0.1.1
    Scope: user
    Status: ✔ enabled

  ❯ aiqt-strategy-builder@aiqt
    Version: 0.1.1
    Scope: user
    Status: ✔ enabled

  ❯ aiqt-portfolio-manager@aiqt
    Version: 0.1.1
    Scope: user
    Status: ✔ enabled

  ❯ aiqt-signal-research@aiqt
    Version: 0.1.0
    Scope: user
    Status: ✔ enabled
"""

PLUGIN_LIST_CACHE_ONLY = """\
Installed plugins:

  ❯ aiqt-signal-researcher@aiqt
    Version: 0.1.1
    Scope: user
    Status: ✔ enabled

  ❯ aiqt-strategy-builder@aiqt
    Version: 0.1.1
    Scope: user
    Status: ✔ enabled

  ❯ aiqt-portfolio-manager@aiqt
    Version: 0.1.1
    Scope: user
    Status: ✔ enabled
"""

PLUGIN_LIST_ONE_DISABLED = """\
Installed plugins:

  ❯ aiqt-signal-researcher@aiqt
    Version: 0.1.1
    Scope: user
    Status: ✔ enabled

  ❯ aiqt-strategy-builder@aiqt
    Version: 0.1.1
    Scope: user
    Status: ✘ disabled

  ❯ aiqt-portfolio-manager@aiqt
    Version: 0.1.1
    Scope: user
    Status: ✔ enabled
"""

PLUGIN_LIST_MALFORMED = """\
Installed plugins:

  ❯ aiqt-signal-researcher@aiqt
    Version: 0.1.1
  some garbage line
"""

PLUGIN_LIST_PORTFOLIO_FORBIDDEN_ENABLED = """\
Installed plugins:

  ❯ aiqt-signal-researcher@aiqt
    Version: 0.1.1
    Scope: user
    Status: ✔ enabled

  ❯ aiqt-strategy-builder@aiqt
    Version: 0.1.1
    Scope: user
    Status: ✔ enabled

  ❯ aiqt-portfolio-manager@aiqt
    Version: 0.1.1
    Scope: user
    Status: ✔ enabled

  ❯ aiqt-portfolio-management@aiqt
    Version: 0.1.1
    Scope: user
    Status: ✔ enabled
"""

CLAUDE_VERSION = "Claude Code 1.0.40"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _collect(**overrides):
    """Call collect_baseline with defaults suitable for testing."""
    defaults = dict(
        python=Path(sys.executable),
        model="sonnet-4",
        home=Path("/tmp/nonexistent-home"),
        fixture_root=Path(__file__).resolve().parents[2]
        / "docs/product-management/validation/fixtures/aiqt-pol-v0.1",
        plugin_list_text=PLUGIN_LIST_GOOD,
        claude_version_text=CLAUDE_VERSION,
    )
    defaults.update(overrides)
    return collect_baseline(**defaults)


# ---------------------------------------------------------------------------
# collect_baseline: success cases
# ---------------------------------------------------------------------------


def test_collect_baseline_returns_structure():
    result = _collect()
    assert isinstance(result, dict)
    assert "python_version" in result
    assert "python_path" in result
    assert "aiqt_version" in result
    assert "aiqt_module_path" in result
    assert "claude_version" in result
    assert "model" in result
    assert "plugins" in result
    assert "fixture_hash" in result
    assert "os_info" in result


def test_collect_baseline_both_enabled_passes():
    result = _collect(plugin_list_text=PLUGIN_LIST_GOOD)
    assert result["plugins"]["aiqt-signal-researcher"]["enabled"] is True
    assert result["plugins"]["aiqt-strategy-builder"]["enabled"] is True
    assert result["plugins"]["aiqt-portfolio-manager"]["enabled"] is True


# ---------------------------------------------------------------------------
# collect_baseline: failure cases
# ---------------------------------------------------------------------------


def test_collect_baseline_forbidden_enabled_fails():
    with pytest.raises(PreflightError, match="forbidden"):
        _collect(plugin_list_text=PLUGIN_LIST_FORBIDDEN_ENABLED)


def test_collect_baseline_portfolio_vertical_forbidden_enabled_fails():
    with pytest.raises(PreflightError, match="forbidden"):
        _collect(plugin_list_text=PLUGIN_LIST_PORTFOLIO_FORBIDDEN_ENABLED)


def test_collect_baseline_required_bundle_disabled_fails():
    with pytest.raises(PreflightError, match="required"):
        _collect(plugin_list_text=PLUGIN_LIST_ONE_DISABLED)


def test_collect_baseline_malformed_output_raises_preflight_error():
    err = pytest.raises(PreflightError, _collect, plugin_list_text=PLUGIN_LIST_MALFORMED)
    assert err.value.details.get("manual_check_required") is True


# ---------------------------------------------------------------------------
# compare_baseline: drift detection
# ---------------------------------------------------------------------------


def test_compare_baseline_no_drift():
    baseline = _collect()
    current = dict(baseline)
    drifts = compare_baseline(baseline, current)
    assert drifts == []


def test_compare_baseline_detects_python_version_drift():
    baseline = _collect()
    current = dict(baseline)
    current["python_version"] = "3.99.0"
    drifts = compare_baseline(baseline, current)
    fields = [d["field"] for d in drifts]
    assert "python_version" in fields


def test_compare_baseline_detects_package_version_drift():
    baseline = _collect()
    current = dict(baseline)
    current["aiqt_version"] = "9.9.9"
    drifts = compare_baseline(baseline, current)
    fields = [d["field"] for d in drifts]
    assert "aiqt_version" in fields


def test_compare_baseline_detects_fixture_hash_drift():
    baseline = _collect()
    current = dict(baseline)
    current["fixture_hash"] = "deadbeef"
    drifts = compare_baseline(baseline, current)
    fields = [d["field"] for d in drifts]
    assert "fixture_hash" in fields


def test_compare_baseline_detects_plugin_version_drift():
    baseline = _collect()
    current = dict(baseline)
    # Mutate a plugin version in the deep dict
    plugins = json.loads(json.dumps(baseline["plugins"]))
    plugins["aiqt-signal-researcher"]["version"] = "0.0.1"
    current["plugins"] = plugins
    drifts = compare_baseline(baseline, current)
    fields = [d["field"] for d in drifts]
    assert "plugins" in fields


def test_compare_baseline_drift_item_format():
    baseline = _collect()
    current = dict(baseline)
    current["model"] = "opus-5"
    drifts = compare_baseline(baseline, current)
    assert len(drifts) >= 1
    drift = drifts[0]
    assert "field" in drift
    assert "was" in drift
    assert "is" in drift


# ---------------------------------------------------------------------------
# parse_plugin_list: marketplace/scope separation
# ---------------------------------------------------------------------------


def test_parse_plugin_list_distinguishes_marketplace_and_scope() -> None:
    plugins = parse_plugin_list(PLUGIN_LIST_GOOD)
    signal = plugins["aiqt-signal-researcher"]
    assert signal["marketplace"] == "aiqt"
    assert signal["scope"] == "user"


def test_parse_plugin_list_accepts_fresh_profile() -> None:
    assert parse_plugin_list("Installed plugins:\n") == {}


def test_validate_plugins_rejects_project_scope() -> None:
    plugins = parse_plugin_list(
        PLUGIN_LIST_GOOD.replace("Scope: user", "Scope: project", 1)
    )
    with pytest.raises(PreflightError, match="user scope"):
        _validate_plugins(plugins)
