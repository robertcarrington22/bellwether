"""Stage 4: a transparent additive rubric, not an AI rating out of ten.

Every point traces to one enriched field, so the score can be explained, argued with,
and tested against outcomes. Suppression rules are a guard in front of the sum: a
suppressed account scores zero instead of collecting points it will never use.
"""
from __future__ import annotations

from .core import passes


def score(row: dict, icp: dict) -> dict:
    for rule in icp["suppress"]:
        if passes(row, rule):
            return {"fit_score": 0, "tier": "suppressed", "suppress_reason": rule["reason"], "score_parts": ""}
    parts = [(r["name"], r["points"]) for r in icp["rubric"] if passes(row, r)]
    total = sum(p for _, p in parts)
    t = icp["tiers"]
    tier = "A" if total >= t["A"] else "B" if total >= t["B"] else "C"
    return {
        "fit_score": total,
        "tier": tier,
        "suppress_reason": "",
        "score_parts": "; ".join(f"{n}+{p}" for n, p in parts),
    }


TREATMENT = {
    "A": "hand-written first touch using the cited quote; human reviews before send",
    "B": "3-step sequence with one researched variable",
    "C": "do not email; hold for a fresher trigger",
    "suppressed": "do not email",
}
