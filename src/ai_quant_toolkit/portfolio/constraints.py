from __future__ import annotations

import math


def _finite_number(value: float, name: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be finite") from exc
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def evaluate_limit(current: float, limit: float, *, higher_is_worse: bool = True) -> dict[str, float | str | bool]:
    """Evaluate one numeric threshold and return slack, position, and violation status."""
    current_value = _finite_number(current, "current")
    limit_value = _finite_number(limit, "limit")

    if higher_is_worse:
        slack = limit_value - current_value
        violated = current_value > limit_value
        position = "over" if violated else "within"
    else:
        slack = current_value - limit_value
        violated = current_value < limit_value
        position = "under" if violated else "within"

    return {
        "current": current_value,
        "limit": limit_value,
        "slack": float(slack),
        "position": position,
        "violated": bool(violated),
    }
