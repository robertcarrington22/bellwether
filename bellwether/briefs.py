"""Prospect briefs: one readable page per account the engine intends to contact.

Tier A is hand-written after a person reviews the account, so that person needs the account on
one page: why now, what the account said in its own words, who to write to, why it scored
what it scored, the suggested opening, and what NOT to say because the research could not
confirm it. Every brief is built only from fields the engine already collected and verified;
no new research and no new AI calls.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from .copywriter import email_body
from .core import passes


def _earned(row: dict, icp: dict) -> tuple[list[dict], list[dict]]:
    got, missed = [], []
    for comp in icp["rubric"]:
        (got if passes(row, comp) else missed).append(comp)
    return got, missed


def cautions(row: dict, icp: dict) -> list[str]:
    """What the hand-written email must not claim, derived from what the research did not confirm."""
    out = []
    if row.get("rejected_quote"):
        out.append(f'A research claim was rejected because it is not on the page it cites: "{row["rejected_quote"]}" '
                   "Do not use it or anything like it.")
    if not row.get("research_quote"):
        topics = ", ".join(icp["research"]["keywords"][:3])
        out.append(f"Nothing citable about {topics}. Do not say they mentioned it.")
    _, missed = _earned(row, icp)
    for comp in missed:
        f = comp["field"]
        if f == "signal_age_days" and row.get("signal_age_days") != "":
            out.append(f"The trigger is {row['signal_age_days']} days old. Do not call it new or recent.")
        elif f == "has_online_track":
            out.append("No online or hybrid track confirmed on their pages. Do not assume one.")
        elif f == "size":
            op = {"gte": "at least", "lte": "at most", "gt": "over", "lt": "under"}.get(comp["test"], comp["test"])
            out.append(f"Size on file is {row.get('size') or 'unknown'}, not {op} {comp['value']}. "
                       "Do not lean on scale.")
    out.append("Do not state any fact that is not linked in this brief.")
    return out


def render(row: dict, icp: dict, eng: dict, rank: int) -> str:
    got, missed = _earned(row, icp)
    L = [f"# {row['account']}", "",
         f"Tier **{row['tier']}** · fit score **{row['fit_score']}** · rank {rank} · {row['domain']}", "",
         f"Next step: {row['treatment']}.", "",
         "## Why now", ""]
    if row.get("signal_type"):
        age = f", {row['signal_age_days']} days ago" if row.get("signal_age_days") != "" else ""
        L.append(f"- **{row['signal_label'].capitalize()}** (published {row['signal_date'] or 'date unknown'}{age})")
        L.append(f"- Source: {row['signal_url']}")
    else:
        L.append("- No trigger on file.")
    L += ["", "## In their words", ""]
    if row.get("research_quote"):
        L += [f"> {row['research_quote']}", "", f"Source: {row['research_url']} (verified: the quote is on this page)"]
    else:
        L.append("Nothing citable. The research step returned empty, which is a valid answer.")
    if row.get("has_online_track") == "yes":
        L += ["", f"Online or hybrid track: confirmed at {row['online_url']}"]
    L += ["", "## Who", "",
          f"- {row['contact_name']}, {row['contact_title']}",
          f"- {row['email']} ({row['email_status']} via {row['email_provider']})", "",
          "## Why this score", "",
          "| Component | Points | Why it counts |", "|---|---|---|"]
    L += [f"| {c['name']} | +{c['points']} | {c.get('why', '')} |" for c in got]
    if missed:
        L.append(f"| *not earned:* {', '.join(c['name'] for c in missed)} | 0 | |")
    L += [f"| **Total** | **{row['fit_score']}** | Tier A at {icp['tiers']['A']}+, B at {icp['tiers']['B']}+ |", "",
          "## Suggested angle", "",
          f"> {row['opening_line']}", "",
          f"Built from the **{row['copy_rung']}** rung of the fallback ladder"
          + (f" (earlier rung failed: {row['qa_flag']})" if row.get("qa_flag") else "") + ".", "",
          "## Don't say", ""]
    L += [f"- {c}" for c in cautions(row, icp)]
    L += ["", "## Draft", "", "```", email_body(row, icp, eng["sender"]), "```", ""]
    return "\n".join(L)


def write_all(rows: list[dict], icp: dict, eng: dict, folder: Path) -> list[Path]:
    """Write one brief per Tier A and B account plus an index. The folder is regenerated each run."""
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    picked = [r for r in rows if r["tier"] in ("A", "B")]
    paths, idx = [], [f"# Prospect briefs: {icp['name']}", "", f"Run date {eng['today']}.", "",
                      "| Rank | Tier | Score | Account | Contact | Why now | Brief |", "|---|---|---|---|---|---|---|"]
    for i, r in enumerate(picked, 1):
        name = f"{i:02d}-{r['domain']}.md"
        (folder / name).write_text(render(r, icp, eng, i), encoding="utf-8")
        paths.append(folder / name)
        idx.append(f"| {i} | {r['tier']} | {r['fit_score']} | {r['account']} | {r['contact_name']}, {r['contact_title']} "
                   f"| {r['signal_label']} | [{name}]({name}) |")
    (folder / "index.md").write_text("\n".join(idx) + "\n", encoding="utf-8")
    return paths
