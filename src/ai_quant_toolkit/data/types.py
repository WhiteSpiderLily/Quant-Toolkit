from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd


@dataclass(frozen=True)
class DataResult:
    data: pd.DataFrame
    metadata: dict[str, Any]


@dataclass(frozen=True)
class DataProviderError(Exception):
    provider: str
    operation: str
    error_type: str
    message: str
    fallback_options: list[str]

    def __post_init__(self) -> None:
        Exception.__init__(self, str(self))

    def __str__(self) -> str:
        return f"{self.provider} {self.operation} failed: {self.error_type}: {self.message}"

    def to_dict(self) -> dict[str, object]:
        return {
            "provider": self.provider,
            "operation": self.operation,
            "error_type": self.error_type,
            "message": self.message,
            "fallback_options": self.fallback_options,
        }
