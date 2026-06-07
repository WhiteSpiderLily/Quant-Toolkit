from __future__ import annotations

import importlib

from ai_quant_toolkit._registry import REGISTRY, primitives_as_dicts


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
