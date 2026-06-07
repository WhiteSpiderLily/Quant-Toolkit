from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path


def aiqt_home() -> Path:
    return Path(os.environ.get("AIQT_HOME", Path.home() / ".aiqt")).expanduser()


def credentials_path() -> Path:
    return aiqt_home() / "credentials.json"


def _read_credentials() -> dict[str, object]:
    path = credentials_path()
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _write_credentials(data: dict[str, object]) -> None:
    path = credentials_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".partial.json")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(path)
    os.chmod(path, 0o600)


def write_tushare_token(token: str) -> None:
    data = _read_credentials()
    data["tushare"] = {
        "token": token.strip(),
        "configured_at": datetime.now(timezone.utc).isoformat(),
    }
    _write_credentials(data)


def read_tushare_token(one_shot_token: str | None = None) -> str | None:
    if one_shot_token:
        return one_shot_token.strip()
    data = _read_credentials()
    saved = data.get("tushare")
    if isinstance(saved, dict):
        token = str(saved.get("token", "")).strip()
        if token:
            return token
    env_token = os.environ.get("TUSHARE_TOKEN", "").strip()
    return env_token or None


def clear_tushare_token() -> None:
    data = _read_credentials()
    data.pop("tushare", None)
    _write_credentials(data)


def credential_status() -> dict[str, dict[str, bool]]:
    return {"tushare": {"configured": read_tushare_token() is not None}}
