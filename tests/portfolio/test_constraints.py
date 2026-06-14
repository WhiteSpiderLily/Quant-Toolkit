from __future__ import annotations

import math

import pytest

from ai_quant_toolkit.portfolio.constraints import evaluate_limit


def test_evaluate_limit_higher_is_worse_over_within_and_at_limit() -> None:
    assert evaluate_limit(0.35, 0.30) == {
        "current": 0.35,
        "limit": 0.30,
        "slack": pytest.approx(-0.05),
        "position": "over",
        "violated": True,
    }
    assert evaluate_limit(0.20, 0.30) == {
        "current": 0.20,
        "limit": 0.30,
        "slack": pytest.approx(0.10),
        "position": "within",
        "violated": False,
    }
    assert evaluate_limit(0.30, 0.30) == {
        "current": 0.30,
        "limit": 0.30,
        "slack": 0.0,
        "position": "within",
        "violated": False,
    }


def test_evaluate_limit_lower_is_worse_under_within_and_at_limit() -> None:
    assert evaluate_limit(0.03, 0.05, higher_is_worse=False) == {
        "current": 0.03,
        "limit": 0.05,
        "slack": pytest.approx(-0.02),
        "position": "under",
        "violated": True,
    }
    assert evaluate_limit(0.08, 0.05, higher_is_worse=False) == {
        "current": 0.08,
        "limit": 0.05,
        "slack": pytest.approx(0.03),
        "position": "within",
        "violated": False,
    }
    assert evaluate_limit(0.05, 0.05, higher_is_worse=False)["position"] == "within"


@pytest.mark.parametrize(
    "current, limit, higher_is_worse",
    [(0.35, 0.30, True), (0.20, 0.30, True), (0.03, 0.05, False), (0.08, 0.05, False)],
)
def test_evaluate_limit_slack_sign_matches_violation(current: float, limit: float, higher_is_worse: bool) -> None:
    result = evaluate_limit(current, limit, higher_is_worse=higher_is_worse)

    assert (result["slack"] < 0) is result["violated"]


@pytest.mark.parametrize("bad", [None, math.nan, math.inf, -math.inf])
def test_evaluate_limit_rejects_invalid_current(bad: float | None) -> None:
    with pytest.raises(ValueError, match="current must be finite"):
        evaluate_limit(bad, 0.30)


@pytest.mark.parametrize("bad", [None, math.nan, math.inf, -math.inf])
def test_evaluate_limit_rejects_invalid_limit(bad: float | None) -> None:
    with pytest.raises(ValueError, match="limit must be finite"):
        evaluate_limit(0.30, bad)
