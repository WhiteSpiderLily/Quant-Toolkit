from __future__ import annotations

from ai_quant_toolkit.data.symbols import is_a_share, is_etf_like, normalize_symbol


def test_normalize_symbol_uppercases_suffix() -> None:
    assert normalize_symbol("510300.sh") == "510300.SH"
    assert normalize_symbol("000001.sz") == "000001.SZ"


def test_market_detection() -> None:
    assert is_a_share("000001.SZ")
    assert is_a_share("600000.SH")
    assert is_etf_like("510300.SH")
    assert is_etf_like("159915.SZ")
    assert not is_etf_like("600000.SH")
