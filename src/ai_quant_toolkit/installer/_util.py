from __future__ import annotations

from importlib.resources.abc import Traversable
from pathlib import Path


def copy_resource_tree(source: Traversable, dest: Path) -> None:
    if source.is_dir():
        dest.mkdir(parents=True, exist_ok=True)
        for child in source.iterdir():
            copy_resource_tree(child, dest / child.name)
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(source.read_bytes())
