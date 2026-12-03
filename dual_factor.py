"""
双因子风格轮动规则
==================
因子A（SHIBOR 3M）：本月末值 <= 三月均值 → 成长；> 均值 → 红利
死区：|本月末值 - 三月均值| < 0.05 → 因子A弃权，沿用上一期仓位
因子B（红利-国债利差）：>= 历史70分位 → 红利；<= 30分位 → 成长；中间弃权
合成：两票一致 → 执行；打架 → 维持上一期；单边有票跟单边；双侧弃权维持上一期
"""

from __future__ import annotations

from typing import Any, Literal

Signal = Literal["growth", "dividend"]
Vote = Signal | None

DEAD_ZONE = 0.05


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    return s[int(p * (len(s) - 1))]


def calculate_factor_a(m0: float, m1: float, m2: float) -> dict[str, Any]:
    avg = (m0 + m1 + m2) / 3.0
    diff = m0 - avg
    if abs(diff) < DEAD_ZONE:
        return {
            "avg": avg,
            "diff": diff,
            "vote": None,
            "abstain": True,
            "reason": "死区弃权",
        }
    vote: Signal = "growth" if m0 <= avg else "dividend"
    return {
        "avg": avg,
        "diff": diff,
        "vote": vote,
        "abstain": False,
        "reason": "M0<=AVG" if vote == "growth" else "M0>AVG",
    }


def calculate_factor_b(spread: float, hist_spreads: list[float]) -> dict[str, Any]:
    hist = [float(x) for x in hist_spreads]
    p30 = percentile(hist, 0.3)
    p70 = percentile(hist, 0.7)
    if len(hist) < 3:
        return {
            "vote": None,
            "abstain": True,
            "p30": p30,
            "p70": p70,
            "reason": "历史利差不足3点",
            "spread": spread,
        }
    vote: Vote = None
    reason = "中间带弃权"
    if spread >= p70:
        vote = "dividend"
        reason = f"利差>=P70({p70:.4f})"
    elif spread <= p30:
        vote = "growth"
        reason = f"利差<=P30({p30:.4f})"
    return {
        "vote": vote,
        "abstain": vote is None,
        "p30": p30,
        "p70": p70,
        "reason": reason,
        "spread": spread,
    }


def combine_votes(
    vote_a: Vote, vote_b: Vote, prev_signal: Signal | None
) -> dict[str, Any]:
    """因子A弃权时，有效票沿用上一期仓位。"""
    effective_a: Vote = prev_signal if vote_a is None else vote_a
    a, b = effective_a, vote_b

    if a and b:
        if a == b:
            return {
                "signal": a,
                "held": False,
                "mode": "agree",
                "detail": "两票一致 → 执行",
                "effective_a": effective_a,
            }
        return {
            "signal": prev_signal or a,
            "held": True,
            "mode": "conflict",
            "detail": "两票打架 → 维持上一期仓位",
            "effective_a": effective_a,
        }
    if a and not b:
        return {
            "signal": a,
            "held": vote_a is None,
            "mode": "a_only",
            "detail": (
                "因子A死区，沿用上一期；因子B弃权"
                if vote_a is None
                else "仅因子A有票"
            ),
            "effective_a": effective_a,
        }
    if not a and b:
        return {
            "signal": b,
            "held": False,
            "mode": "b_only",
            "detail": "仅因子B有票",
            "effective_a": effective_a,
        }
    return {
        "signal": prev_signal or "growth",
        "held": True,
        "mode": "both_abstain",
        "detail": "双侧弃权 → 维持上一期仓位",
        "effective_a": effective_a,
    }


def calculate_dual_signal(
    m0: float,
    m1: float,
    m2: float,
    spread: float,
    hist_spreads: list[float],
    prev_signal: Signal | None = "growth",
) -> dict[str, Any]:
    fa = calculate_factor_a(m0, m1, m2)
    fb = calculate_factor_b(spread, hist_spreads)
    comb = combine_votes(fa["vote"], fb["vote"], prev_signal)
    return {
        "avg": fa["avg"],
        "diff": fa["diff"],
        "factor_a": fa,
        "factor_b": fb,
        **comb,
    }
