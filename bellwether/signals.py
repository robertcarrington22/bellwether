"""Stage 1: derive the trigger from what the account published, instead of buying a signal feed.

In Clay this is a Use AI (web research) column that answers the ICP's trigger question.
Here the same question is answered from fetched page fixtures by keyword match, and the
result carries its receipt: the page URL and the date it was published.
"""
from __future__ import annotations

from datetime import date


def detect(pages: list[dict], icp: dict, today: date) -> dict:
    """Return the freshest matching trigger: type, label, date, age in days, and source URL."""
    best = None
    for page in pages:
        text = page.get("text", "").lower()
        for sig_type, sig in icp["signals"].items():
            if any(k in text for k in sig["keywords"]):
                published = date.fromisoformat(page["date"]) if page.get("date") else None
                age = (today - published).days if published else None
                cand = {
                    "signal_type": sig_type,
                    "signal_label": sig["label"],
                    "signal_date": page.get("date", ""),
                    "signal_age_days": age if age is not None else "",
                    "signal_url": page.get("url", ""),
                }
                if best is None or (age is not None and (best["signal_age_days"] == "" or age < best["signal_age_days"])):
                    best = cand
    return best or {"signal_type": "", "signal_label": "", "signal_date": "", "signal_age_days": "", "signal_url": ""}
