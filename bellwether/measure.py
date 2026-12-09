"""Stage 6: close the loop. Did the score predict replies?

Outcomes (sent, bounced, replied, meeting) are joined back to the same rows the score
lives on. The report gives reply rate by tier with a 95% Wilson interval and the sample
size, the reply-rate difference with and without each rubric component, and cost per
reply. At portfolio scale (about 150 contacts) every number here is directional, and the
report says so next to each one.
"""
from __future__ import annotations

import math


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def _replied(o: dict) -> bool:
    return str(o.get("replied", "")).lower() in ("1", "true", "yes")


def by_tier(rows: list[dict], outcomes: dict) -> list[dict]:
    out = []
    for tier in ("A", "B", "C"):
        sent = [r for r in rows if r["tier"] == tier and r["domain"] in outcomes]
        k = sum(_replied(outcomes[r["domain"]]) for r in sent)
        lo, hi = wilson(k, len(sent))
        out.append({"tier": tier, "n": len(sent), "replies": k,
                    "rate": (k / len(sent)) if sent else None, "ci95": (lo, hi)})
    return out


def component_lift(rows: list[dict], outcomes: dict, rubric: list[dict]) -> list[dict]:
    """Reply rate with vs without each component. Small n: read as direction, not proof."""
    sent = [r for r in rows if r["domain"] in outcomes]
    res = []
    for comp in rubric:
        name = comp["name"]
        has = [r for r in sent if f"{name}+" in r.get("score_parts", "")]
        not_ = [r for r in sent if f"{name}+" not in r.get("score_parts", "")]
        rate = lambda g: (sum(_replied(outcomes[r["domain"]]) for r in g) / len(g)) if g else None
        a, b = rate(has), rate(not_)
        res.append({"component": name, "n_with": len(has), "n_without": len(not_),
                    "rate_with": a, "rate_without": b,
                    "lift_pts": (a - b) * 100 if a is not None and b is not None else None})
    return res


def cost_per_reply(ledger: dict, budget: dict, replies: int) -> float | None:
    usd = ledger["actions_used"] * budget["usd_per_action"] + ledger["credits_used"] * budget["usd_per_data_credit"]
    return usd / replies if replies else None
