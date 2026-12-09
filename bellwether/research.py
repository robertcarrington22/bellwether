"""Stage 3: research with citations. No quote, no claim.

The research step (a Clay Use AI column in production) must return three fields from one
prompt: a verdict, a verbatim quote, and the URL the quote came from. `verify_citation`
is the guardrail: it rejects any quote that does not appear word for word on the page it
cites, which is how a fabricating prompt gets caught. It runs on every research result,
whether the result came from the local extractor below or from an AI column export.
"""
from __future__ import annotations

import re


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def _squash(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def verify_citation(quote: str, url: str, pages: list[dict]) -> bool:
    """True only if the quote appears verbatim (whitespace and case aside) on the cited page."""
    if not quote or not url:
        return False
    for p in pages:
        if p.get("url") == url and _squash(quote) in _squash(p.get("text", "")):
            return True
    return False


def extract(pages: list[dict], keywords: list[str]) -> dict:
    """Deterministic stand-in for the AI research column: first sentence containing a keyword."""
    for p in pages:
        for s in _sentences(p.get("text", "")):
            low = s.lower()
            for k in keywords:
                if k in low:
                    return {"research_quote": s, "research_url": p.get("url", ""), "quote_topic": k}
    return {"research_quote": "", "research_url": "", "quote_topic": ""}


def has_any(pages: list[dict], keywords: list[str]) -> tuple[str, str]:
    """('yes', url of the first page that says so), ('no', ''), or ('', '') if the ICP does not ask."""
    if not keywords:
        return "", ""
    for p in pages:
        if any(k in p.get("text", "").lower() for k in keywords):
            return "yes", p.get("url", "")
    return "no", ""


def research(pages: list[dict], icp: dict, claimed: dict | None = None) -> dict:
    """Use a claimed result (for example a Clay export) if given, else extract. Then verify.

    An unverifiable claim is blanked, not kept: an empty research field is a valid answer,
    a fabricated one is not.
    """
    r = dict(claimed) if claimed else extract(pages, icp["research"]["keywords"])
    r.setdefault("quote_topic", "")
    ok = verify_citation(r.get("research_quote", ""), r.get("research_url", ""), pages)
    r["citation_status"] = "verified" if ok else ("rejected" if r.get("research_quote") else "empty")
    r["rejected_quote"] = "" if ok else r.get("research_quote", "")
    if not ok:
        r["research_quote"], r["research_url"], r["quote_topic"] = "", "", ""
    r["has_online_track"], r["online_url"] = has_any(pages, icp["research"].get("online_keywords", []))
    return r
