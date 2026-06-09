from __future__ import annotations

import sys
from pathlib import Path


def fixture_root() -> Path:
    return (
        Path(__file__).resolve().parents[2]
        / "docs/product-management/validation/fixtures/aiqt-pol-v0.1"
    )


def main(argv: list[str] | None = None) -> int:
    root = fixture_root()
    if not (root / "cases.json").is_file():
        print(
            "ERROR: aiqt-pol requires an editable Quant-Toolkit repository "
            "with the validation fixture pack.",
            file=sys.stderr,
        )
        return 2
    sys.path.insert(0, str(root))
    from harness.cli import main as harness_main
    return harness_main(argv, fixture_root=root)
