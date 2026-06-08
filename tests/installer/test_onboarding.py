from __future__ import annotations

from ai_quant_toolkit.data._credentials import read_tushare_token, write_tushare_token
from ai_quant_toolkit.installer.onboarding import maybe_onboard_tushare


def test_onboarding_no_input_keeps_existing_token(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AIQT_HOME", str(tmp_path / "aiqt"))
    write_tushare_token("existing")

    maybe_onboard_tushare(no_input=True, token_arg=None)

    assert read_tushare_token() == "existing"


def test_onboarding_token_arg_writes_token(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AIQT_HOME", str(tmp_path / "aiqt"))

    maybe_onboard_tushare(no_input=True, token_arg="new-token")

    assert read_tushare_token() == "new-token"


def test_onboarding_interactive_skip_without_existing_token(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AIQT_HOME", str(tmp_path / "aiqt"))
    monkeypatch.setattr("builtins.input", lambda prompt: "")

    maybe_onboard_tushare(no_input=False, token_arg=None)

    assert read_tushare_token() is None
