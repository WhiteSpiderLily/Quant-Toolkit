from __future__ import annotations

import os
import stat

from ai_quant_toolkit.data._credentials import clear_tushare_token, credential_status, read_tushare_token, write_tushare_token


def test_tushare_credentials_round_trip_with_0600_permissions(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AIQT_HOME", str(tmp_path / "aiqt"))

    write_tushare_token("abc123")

    assert read_tushare_token() == "abc123"
    path = tmp_path / "aiqt" / "credentials.json"
    mode = stat.S_IMODE(path.stat().st_mode)
    assert mode == 0o600
    assert credential_status()["tushare"]["configured"] is True


def test_tushare_token_priority_arg_file_env(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AIQT_HOME", str(tmp_path / "aiqt"))
    monkeypatch.setenv("TUSHARE_TOKEN", "env-token")
    write_tushare_token("file-token")

    assert read_tushare_token() == "file-token"
    assert read_tushare_token(one_shot_token="arg-token") == "arg-token"


def test_clear_tushare_token(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AIQT_HOME", str(tmp_path / "aiqt"))
    write_tushare_token("abc123")

    clear_tushare_token()

    assert read_tushare_token() is None
    assert credential_status()["tushare"]["configured"] is False
