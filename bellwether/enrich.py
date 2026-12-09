"""Stage 2: enrich on a budget.

Contact search, then a provider waterfall that stops on the first verified hit. Every
metered step sits behind a run condition, the same "Only run if" expression a Clay column
takes, so spend lands only on rows that already passed upstream qualification.
"""
from __future__ import annotations

from .core import Ledger


def find_contact(domain: str, people: list[dict], titles: list[str]) -> dict | None:
    """Best buyer at the account, ordered by the ICP's title priority."""
    rank = {t.lower(): i for i, t in enumerate(titles)}
    found = [p for p in people if p["domain"] == domain and p["title"].lower() in rank]
    found.sort(key=lambda p: rank[p["title"].lower()])
    return found[0] if found else None


def waterfall(person_key: str, providers: list[dict], provider_data: dict, ledger: Ledger) -> dict:
    """Try providers in order. Each attempt costs an Action; credits only on a hit.

    Only a 'verified' address stops the waterfall. A catch-all or invalid result keeps
    going, and if nothing verifies the row is suppressed later by the rubric.
    """
    last = {"email": "", "email_status": "not_found", "email_provider": ""}
    for p in providers:
        hit = provider_data.get(p["provider"], {}).get(person_key)
        credits = p["data_credits_on_hit"] if hit else 0
        if not ledger.can_run(credits):
            ledger.blocked_by_budget += 1
            break
        ledger.charge(f"email_waterfall:{p['provider']}", credits)
        if hit:
            last = {"email": hit["email"], "email_status": hit["status"], "email_provider": p["provider"]}
            if hit["status"] == "verified":
                return last
    return last


def run_condition_contact(row: dict, screen: dict) -> bool:
    """{{size}} >= min_size && {{signal_type}} != ''  (the Clay 'Only run if' on contact search)"""
    try:
        size_ok = float(row.get("size") or 0) >= screen["min_size"]
    except ValueError:
        size_ok = False
    sig_ok = bool(row.get("signal_type")) or not screen.get("require_signal", True)
    return size_ok and sig_ok and not row.get("crm_match")


def run_condition_email(row: dict) -> bool:
    """{{contact_name}} != '' && {{email}} == ''"""
    return bool(row.get("contact_name")) and not row.get("email")
