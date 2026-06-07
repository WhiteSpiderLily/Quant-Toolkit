from __future__ import annotations

import json
import os
import subprocess
import sys

import pandas as pd


def run_cli(env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "ai_quant_toolkit", *args],
        text=True,
        capture_output=True,
        check=False,
        env=env,
    )


def test_data_doctor_json_is_local_only(tmp_path) -> None:
    env = os.environ.copy()
    env["AIQT_HOME"] = str(tmp_path / "aiqt")

    result = run_cli(env, "data", "doctor", "--json")

    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["data_providers"]["local-file"]["installed"] is True
    assert data["data_providers"]["akshare"]["working"] is None


def test_data_fetch_ohlcv_local_file_writes_csv_and_metadata(tmp_path) -> None:
    env = os.environ.copy()
    env["AIQT_HOME"] = str(tmp_path / "aiqt")
    input_path = tmp_path / "prices.csv"
    output_path = tmp_path / "artifacts" / "prices.csv"
    pd.DataFrame(
        {
            "date": ["2024-01-02"],
            "symbol": ["510300.SH"],
            "open": [4.1],
            "high": [4.2],
            "low": [4.0],
            "close": [4.15],
            "volume": [100],
            "amount": [415],
        }
    ).to_csv(input_path, index=False)

    result = run_cli(
        env,
        "data", "fetch", "ohlcv",
        "--provider", "local-file",
        "--input", str(input_path),
        "--symbol", "510300.SH",
        "--start", "2024-01-01",
        "--end", "2024-01-31",
        "--output", str(output_path),
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    assert payload["rows"] == 1
    assert output_path.exists()
    assert output_path.with_suffix(".csv.metadata.json").exists()


def test_data_fetch_refuses_existing_output_without_overwrite(tmp_path) -> None:
    env = os.environ.copy()
    env["AIQT_HOME"] = str(tmp_path / "aiqt")
    input_path = tmp_path / "prices.csv"
    output_path = tmp_path / "prices_out.csv"
    input_path.write_text("date,symbol,open,high,low,close\n2024-01-02,510300.SH,1,1,1,1\n", encoding="utf-8")
    output_path.write_text("existing\n", encoding="utf-8")

    result = run_cli(
        env,
        "data", "fetch", "ohlcv",
        "--provider", "local-file",
        "--input", str(input_path),
        "--symbol", "510300.SH",
        "--start", "2024-01-01",
        "--end", "2024-01-31",
        "--output", str(output_path),
    )

    assert result.returncode == 1
    payload = json.loads(result.stdout)
    assert payload["ok"] is False
    assert payload["error"]["error_type"] == "OutputExists"
