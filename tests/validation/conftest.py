from __future__ import annotations

import sys
from pathlib import Path

import pytest


HARNESS_ROOT = (
    Path(__file__).resolve().parents[2]
    / "docs/product-management/validation/fixtures/aiqt-pol-v0.1"
)

if str(HARNESS_ROOT) not in sys.path:
    sys.path.insert(0, str(HARNESS_ROOT))


@pytest.fixture
def harness_root() -> Path:
    return HARNESS_ROOT
