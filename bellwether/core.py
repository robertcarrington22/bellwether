"""Shared pieces: domain normalization, rubric tests, and the spend ledger."""
from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass, field
from pathlib import Path


def normalize_domain(raw: str) -> str:
    """Join key for every table. 'https://www.Foo.edu/' and 'foo.edu' must match."""
    d = (raw or "").strip().lower()
    d = re.sub(r"^[a-z]+://", "", d)
    d = d.split("/")[0]
    if d.startswith("www."):
        d = d[4:]
    return d


def load_json(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict], cols: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = cols or (list(rows[0].keys()) if rows else [])
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def passes(row: dict, rule: dict) -> bool:
    """One rubric or suppression test against one row. Mirrors the Clay formula column."""
    v = row.get(rule["field"])
    t = rule["test"]
    if t == "nonempty":
        return v not in (None, "", [])
    if t == "eq":
        return str(v) == str(rule["value"])
    if t == "ne":
        return str(v) != str(rule["value"])
    n, target = _num(v), _num(rule.get("value"))
    if n is None or target is None:
        return False
    return {"lt": n < target, "lte": n <= target, "gt": n > target, "gte": n >= target}[t]


@dataclass
class Ledger:
    """Counts Clay Actions and Data Credits the way Clay bills them.

    An Action is charged every time a metered column runs on a row, hit or miss.
    Data Credits are charged only when a provider returns data.
    Formula columns (scoring, tiering, QA) are free and never touch the ledger.
    """
    action_cap: int
    credit_cap: int
    actions: int = 0
    credits: int = 0
    by_column: dict = field(default_factory=dict)
    skipped_by_condition: dict = field(default_factory=dict)
    blocked_by_budget: int = 0

    def can_run(self, credits_needed: int = 0) -> bool:
        return self.actions + 1 <= self.action_cap and self.credits + credits_needed <= self.credit_cap

    def charge(self, column: str, credits: int = 0) -> None:
        self.actions += 1
        self.credits += credits
        c = self.by_column.setdefault(column, {"actions": 0, "credits": 0})
        c["actions"] += 1
        c["credits"] += credits

    def skip(self, column: str) -> None:
        self.skipped_by_condition[column] = self.skipped_by_condition.get(column, 0) + 1

    def as_dict(self) -> dict:
        return {
            "actions_used": self.actions, "action_cap": self.action_cap,
            "credits_used": self.credits, "credit_cap": self.credit_cap,
            "by_column": self.by_column,
            "skipped_by_run_condition": self.skipped_by_condition,
            "blocked_by_budget": self.blocked_by_budget,
        }
