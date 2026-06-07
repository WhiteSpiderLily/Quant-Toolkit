from __future__ import annotations

import json
import os
import importlib.util
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from datetime import datetime, timezone
from pathlib import Path

from ai_quant_toolkit.data._credentials import credential_status, read_tushare_token

TTL_SECONDS = 3600
ENDPOINT_TIMEOUT_SECONDS = 5
TOTAL_BUDGET_SECONDS = 15


def aiqt_home() -> Path:
    return Path(os.environ.get("AIQT_HOME", Path.home() / ".aiqt")).expanduser()


def provider_cache_path() -> Path:
    return aiqt_home() / "cache" / "provider_health.json"


def package_installed(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def read_probe_cache() -> dict[str, object] | None:
    path = provider_cache_path()
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def write_probe_cache(data: dict[str, object]) -> None:
    path = provider_cache_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _cache_stale(cache: dict[str, object]) -> bool:
    created = datetime.fromisoformat(str(cache["created_at"]))
    age = datetime.now(timezone.utc) - created
    return age.total_seconds() > int(cache.get("ttl_seconds", TTL_SECONDS))


def _probe_akshare_etf() -> None:
    import akshare as ak

    frame = ak.fund_etf_hist_sina(symbol="sh510300")
    if frame is None or frame.empty:
        raise RuntimeError("fund_etf_hist_sina returned no rows")


def _probe_akshare_stock() -> None:
    import akshare as ak

    frame = ak.stock_zh_a_hist(
        symbol="000001",
        period="daily",
        start_date="20240102",
        end_date="20240105",
        adjust="qfq",
    )
    if frame is None or frame.empty:
        raise RuntimeError("stock_zh_a_hist returned no rows")


def _probe_tushare_trade_cal() -> None:
    token = read_tushare_token()
    if not token:
        raise RuntimeError("Tushare token is not configured")
    import tushare as ts

    api = ts.pro_api(token)
    frame = api.trade_cal(exchange="SSE", start_date="20240102", end_date="20240105")
    if frame is None or frame.empty:
        raise RuntimeError("trade_cal returned no rows")


def _probe_mootdx_get_k_data() -> None:
    from mootdx.quotes import Quotes

    client = Quotes.factory(market="std")
    frame = client.get_k_data(code="000001", start_date="2024-01-02", end_date="2024-01-05")
    if frame is None or frame.empty:
        raise RuntimeError("get_k_data returned no rows")


PROBE_ENDPOINTS = {
    "akshare": {
        "fund_etf_hist_sina": _probe_akshare_etf,
        "stock_zh_a_hist": _probe_akshare_stock,
    },
    "tushare": {
        "trade_cal": _probe_tushare_trade_cal,
    },
    "mootdx": {
        "get_k_data": _probe_mootdx_get_k_data,
    },
}


def _run_endpoint(fn) -> tuple[bool, str | None]:
    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(fn)
    try:
        future.result(timeout=ENDPOINT_TIMEOUT_SECONDS)
        return True, None
    except FutureTimeoutError:
        return False, f"TimeoutError: exceeded {ENDPOINT_TIMEOUT_SECONDS}s"
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"
    finally:
        executor.shutdown(wait=False, cancel_futures=True)


def data_doctor_status(*, probe: bool = False) -> dict[str, object]:
    if probe:
        cache = run_probe()
        write_probe_cache(cache)
    else:
        cache = read_probe_cache()

    providers = {
        "local-file": {"installed": True, "configured": True, "working": None, "last_probe": None},
        "akshare": {"installed": package_installed("akshare"), "configured": True, "working": None, "last_probe": None},
        "tushare": {
            "installed": package_installed("tushare"),
            "configured": credential_status()["tushare"]["configured"],
            "working": None,
            "last_probe": None,
        },
        "mootdx": {"installed": package_installed("mootdx"), "configured": True, "working": None, "last_probe": None},
    }
    stale = False
    if cache:
        stale = _cache_stale(cache)
        created_at = str(cache.get("created_at"))
        for name, cached in dict(cache.get("providers", {})).items():
            if name in providers and isinstance(cached, dict):
                providers[name]["working"] = cached.get("working")
                providers[name]["last_probe"] = created_at
                if "probe_errors" in cached:
                    providers[name]["probe_errors"] = cached["probe_errors"]
    result: dict[str, object] = {"data_providers": providers}
    if stale:
        result["probe_cache_stale"] = True
    return result


def run_probe() -> dict[str, object]:
    providers: dict[str, object] = {}
    started = datetime.now(timezone.utc)
    for provider, endpoints in PROBE_ENDPOINTS.items():
        working: dict[str, bool] = {}
        errors: dict[str, str] = {}
        for endpoint, fn in endpoints.items():
            if (datetime.now(timezone.utc) - started).total_seconds() > TOTAL_BUDGET_SECONDS:
                working[endpoint] = False
                errors[endpoint] = f"TimeoutError: exceeded {TOTAL_BUDGET_SECONDS}s total budget"
                continue
            ok, error = _run_endpoint(fn)
            working[endpoint] = ok
            if error:
                errors[endpoint] = error
        row: dict[str, object] = {"working": working}
        if errors:
            row["probe_errors"] = errors
        providers[provider] = row
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "ttl_seconds": TTL_SECONDS,
        "providers": providers,
    }
