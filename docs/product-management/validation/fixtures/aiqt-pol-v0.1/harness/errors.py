from __future__ import annotations


class HarnessError(Exception):
    error_type = "HarnessError"

    def __init__(self, message: str, *, details: dict[str, object] | None = None) -> None:
        super().__init__(message)
        self.details = details or {}

    def to_dict(self) -> dict[str, object]:
        return {
            "ok": False,
            "error_type": self.error_type,
            "message": str(self),
            "details": self.details,
        }


class PreflightError(HarnessError):
    error_type = "PreflightError"


class SpecError(HarnessError):
    error_type = "SpecError"


class FixtureError(HarnessError):
    error_type = "FixtureError"


class StateError(HarnessError):
    error_type = "StateError"


class SafetyError(HarnessError):
    error_type = "SafetyError"


class ArchiveError(HarnessError):
    error_type = "ArchiveError"
