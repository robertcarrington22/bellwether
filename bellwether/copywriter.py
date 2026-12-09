"""Stage 5: generate copy without generating nonsense.

The model (or here, the template) writes exactly one variable: the opening line. The rest
of the email is a fixed, hand-written template. Every row resolves down a fallback ladder:

  1. cited quote present  -> reference the quote
  2. trigger present      -> reference the trigger
  3. neither              -> no email (the ladder never ends in a generic compliment)

Then three checks run on the line, and a failure drops it to the next rung:
length cap, banned phrases, and grounding (the line must contain a fact from the row).
"""
from __future__ import annotations

import re


def qa(line: str, row: dict, qa_cfg: dict) -> str:
    """Return '' if the line passes, else the reason it failed."""
    if not line:
        return "empty"
    if len(line.split()) > qa_cfg["max_words"]:
        return "too long"
    low = line.lower()
    for b in qa_cfg["banned_phrases"]:
        if b in low:
            return f"banned phrase: {b}"
    facts = [row.get("quote_topic", ""), row.get("signal_label", ""), row.get("account", "")]
    if not any(f and f.lower() in low for f in facts):
        return "not grounded in the row"
    return ""


def opening_line(row: dict, icp: dict, qa_cfg: dict) -> dict:
    tried = []
    if row.get("research_quote") and row.get("quote_topic"):
        line = icp["copy"]["quote_line"].format(quote_topic=row["quote_topic"], account=row.get("account", ""))
        why = qa(line, row, qa_cfg)
        if not why:
            return {"opening_line": line, "copy_rung": "quote", "qa_flag": ""}
        tried.append(f"quote rung failed ({why})")
    if row.get("signal_type"):
        line = icp["copy"]["signal_line"].format(signal_label=row["signal_label"], account=row.get("account", ""))
        why = qa(line, row, qa_cfg)
        if not why:
            return {"opening_line": line, "copy_rung": "signal", "qa_flag": "; ".join(tried)}
        tried.append(f"signal rung failed ({why})")
    return {"opening_line": "", "copy_rung": "none", "qa_flag": "; ".join(tried) or "no quote and no trigger"}


def email_body(row: dict, icp: dict, sender: str) -> str:
    first = re.split(r"\s+", row.get("contact_name", "").strip())[0] if row.get("contact_name") else "there"
    return icp["copy"]["body"].format(first_name=first, opening_line=row["opening_line"], sender=sender)
