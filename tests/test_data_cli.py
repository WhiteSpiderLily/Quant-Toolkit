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


def test_symbols_file_ignores_comments_and_blank_lines(tmp_path) -> None:
    from ai_quant_toolkit.data._cli import read_symbols
    import argparse

    symbols_file = tmp_path / "symbols.txt"
    symbols_file.write_text("# comment\n\n510300.SH\n600000.SH\n", encoding="utf-8")
    args = argparse.Namespace(symbol=["000001.SZ"], symbols_file=str(symbols_file))

    assert read_symbols(args) == ["000001.SZ", "510300.SH", "600000.SH"]


def test_data_fetch_akshare_failure_returns_structured_error(monkeypatch, capsys) -> None:
    import argparse
    from ai_quant_toolkit.data import _cli as data_cli
    from ai_quant_toolkit.data.types import DataProviderError

    class FakeAkshareClient:
        def fetch_ohlcv(self, symbol, start_date, end_date, adjust="qfq"):
            raise DataProviderError("akshare", "fetch_ohlcv", "ProxyError", "blocked", ["mootdx", "tushare", "local-file"])

    monkeypatch.setattr("ai_quant_toolkit.data.providers.akshare.AkshareClient", lambda: FakeAkshareClient())
    args = argparse.Namespace(
        provider="akshare",
        symbol=["600000.SH"],
        symbols_file=None,
        start="2024-01-01",
        end="2024-01-31",
        interval="1d",
        adjust="qfq",
        input=None,
        output=None,
        overwrite=False,
        tushare_token=None,
        date_col=None,
        symbol_col=None,
        open_col=None,
        high_col=None,
        low_col=None,
        close_col=None,
        volume_col=None,
        amount_col=None,
    )

    assert data_cli.cmd_fetch_ohlcv(args) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is False
    assert payload["error"]["fallback_options"] == ["mootdx", "tushare", "local-file"]


def test_fetch_partial_success_returns_exit_2(monkeypatch, tmp_path) -> None:
    from ai_quant_toolkit.data import _cli as data_cli
    from ai_quant_toolkit.data.types import DataProviderError, DataResult

    def fake_fetch_one_provider(args, symbol):
        if symbol == "600000.SH":
            raise DataProviderError("local-file", "fetch_ohlcv", "MissingSymbol", symbol, ["tushare"])
        return DataResult(
            data=pd.DataFrame(
                {
                    "date": pd.to_datetime(["2024-01-02"]),
                    "symbol": [symbol],
                    "open": [1.0],
                    "high": [1.0],
                    "low": [1.0],
                    "close": [1.0],
                    "volume": [1.0],
                    "amount": [1.0],
                }
            ),
            metadata={"source": "local-file", "api_name": "local_file", "warnings": []},
        )

    monkeypatch.setattr(data_cli, "fetch_one_provider", fake_fetch_one_provider)
    args = type(
        "Args",
        (),
        {
            "provider": "local-file",
            "symbol": ["510300.SH", "600000.SH"],
            "symbols_file": None,
            "start": "2024-01-01",
            "end": "2024-01-31",
            "interval": "1d",
            "output": str(tmp_path / "partial.csv"),
            "overwrite": False,
            "date_col": None,
            "symbol_col": None,
            "open_col": None,
            "high_col": None,
            "low_col": None,
            "close_col": None,
            "volume_col": None,
            "amount_col": None,
        },
    )()

    assert data_cli.cmd_fetch_ohlcv(args) == 2
    metadata = json.loads((tmp_path / "partial.csv.metadata.json").read_text(encoding="utf-8"))
    assert metadata["partial"] is True
    assert metadata["symbols_ok"] == ["510300.SH"]
    assert metadata["symbols_failed"] == ["600000.SH"]
