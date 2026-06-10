from __future__ import annotations

from pathlib import Path

import pytest

from ai_quant_toolkit import _pol_cli


def test_fixture_root_resolves_from_editable_source_tree() -> None:
    root = _pol_cli.fixture_root()
    assert (root / "cases.json").is_file()
    assert (root / "harness/cli.py").is_file()


def test_main_fails_clearly_when_fixture_root_missing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(_pol_cli, "fixture_root", lambda: tmp_path)
    assert _pol_cli.main(["setup"]) == 2
    assert "editable" in capsys.readouterr().err
