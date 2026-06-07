from __future__ import annotations

from pathlib import Path


def write_text_artifact(root: Path | str, relative_path: str, content: str) -> dict[str, str]:
    root_path = Path(root)
    target = root_path / relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return {"type": "generated", "path": str(target), "name": target.name}
