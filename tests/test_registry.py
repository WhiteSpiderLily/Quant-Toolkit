from __future__ import annotations

import importlib

from ai_quant_toolkit._registry import REGISTRY, primitives_as_dicts


def test_registry_exposes_all_documented_research_primitives() -> None:
    entries = {(entry.module, entry.name) for entry in REGISTRY}
    assert {
        ("ai_quant_toolkit.statistics.returns", "simple_returns"),
        ("ai_quant_toolkit.statistics.returns", "forward_returns"),
        ("ai_quant_toolkit.statistics.returns", "cumulative_returns"),
        ("ai_quant_toolkit.statistics.drawdown", "drawdown_series"),
    } <= entries


def test_every_registry_entry_importable_callable_and_documented() -> None:
    assert REGISTRY
    for entry in REGISTRY:
        module = importlib.import_module(entry.module)
        function = getattr(module, entry.name)
        assert callable(function)
        assert function.__doc__


def test_primitives_as_dicts_has_minimal_schema() -> None:
    rows = primitives_as_dicts()
    assert rows
    assert {"name", "module", "description"} <= set(rows[0])
