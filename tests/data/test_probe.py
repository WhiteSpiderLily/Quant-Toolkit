from __future__ import annotations

import json
import stat
from datetime import datetime, timedelta, timezone

from ai_quant_toolkit.data._probe import data_doctor_status, provider_cache_path, read_probe_cache, run_probe, write_probe_cache


def test_data_doctor_default_is_local_only(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AIQT_HOME", str(tmp_path / "aiqt"))

    status = data_doctor_status(probe=False)

    assert status["data_providers"]["akshare"]["working"] is None
    assert status["data_providers"]["tushare"]["configured"] is False
    assert provider_cache_path().parent == tmp_path / "aiqt" / "cache"


def test_probe_cache_stale_keeps_last_working_values(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AIQT_HOME", str(tmp_path / "aiqt"))
    old = datetime.now(timezone.utc) - timedelta(hours=2)
    cache = {
        "created_at": old.isoformat(),
        "ttl_seconds": 3600,
        "providers": {"akshare": {"working": {"stock_zh_a_hist": False}}},
    }
    write_probe_cache(cache)

    status = data_doctor_status(probe=False)

    assert status["probe_cache_stale"] is True
    assert status["data_providers"]["akshare"]["working"] == {"stock_zh_a_hist": False}
    assert read_probe_cache()["providers"]["akshare"]["working"]["stock_zh_a_hist"] is False


def test_probe_cache_is_written_with_owner_only_permissions(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AIQT_HOME", str(tmp_path / "aiqt"))
    write_probe_cache(
        {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "ttl_seconds": 3600,
            "providers": {},
        }
    )

    assert stat.S_IMODE(provider_cache_path().stat().st_mode) == 0o600


def test_run_probe_records_partial_failures(monkeypatch) -> None:
    def ok():
        return None

    def fail():
        raise RuntimeError("blocked")

    monkeypatch.setattr(
        "ai_quant_toolkit.data._probe.PROBE_ENDPOINTS",
        {
            "akshare": {
                "fund_etf_hist_sina": ok,
                "stock_zh_a_hist": fail,
            }
        },
    )

    cache = run_probe()

    akshare = cache["providers"]["akshare"]
    assert akshare["working"] == {"fund_etf_hist_sina": True, "stock_zh_a_hist": False}
    assert "RuntimeError: blocked" in akshare["probe_errors"]["stock_zh_a_hist"]
