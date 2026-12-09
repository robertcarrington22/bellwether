"""Runs the six stages end to end for one ICP and writes the worklist, ledger, and report."""
from __future__ import annotations

import json
from collections import Counter
from datetime import date
from pathlib import Path

from . import briefs, copywriter, enrich, measure, research, signals
from .core import Ledger, load_json, normalize_domain, read_csv, write_csv
from .score import TREATMENT, score

ROOT = Path(__file__).resolve().parent.parent

ACCOUNT_COLS = [
    "account", "domain", "size", "crm_match",
    "signal_type", "signal_label", "signal_date", "signal_age_days", "signal_url",
    "has_online_track", "online_url", "research_quote", "research_url", "quote_topic", "citation_status", "rejected_quote",
    "contact_name", "contact_title", "email", "email_status", "email_provider",
    "fit_score", "tier", "score_parts", "suppress_reason", "treatment",
    "opening_line", "copy_rung", "qa_flag",
]


def load_inputs(data_dir: Path) -> dict:
    raw = read_csv(data_dir / "accounts.csv")
    accounts, dupes = {}, 0
    for a in raw:  # dedupe on the normalized join key; first row wins
        d = normalize_domain(a["domain"])
        if d in accounts:
            dupes += 1
            continue
        accounts[d] = {**a, "domain": d}
    crm = {normalize_domain(r["domain"]) for r in read_csv(data_dir / "crm.csv")}
    people = [{**p, "domain": normalize_domain(p["domain"])} for p in read_csv(data_dir / "people.csv")]
    providers = {}
    for f in data_dir.glob("provider_*.csv"):
        providers[f.stem] = {f"{normalize_domain(r['domain'])}|{r['name']}": r for r in read_csv(f)}
    claimed = {normalize_domain(r["domain"]): r for r in read_csv(data_dir / "research_export.csv")}
    pages = {}
    for d in accounts:
        p = data_dir / "pages" / f"{d}.json"
        pages[d] = load_json(p) if p.exists() else []
    return {"accounts": accounts, "dupes": dupes, "crm": crm, "people": people,
            "providers": providers, "claimed": claimed, "pages": pages}


def run(icp_name: str, data_dir: Path | None = None, out_dir: Path | None = None,
        outcomes_path: Path | None = None) -> dict:
    icp = load_json(ROOT / "config" / "icp" / f"{icp_name}.json")
    eng = load_json(ROOT / "config" / "engine.json")
    data_dir = data_dir or ROOT / "data" / icp_name
    out_dir = out_dir or ROOT / "out" / icp_name
    today = date.fromisoformat(eng["today"])
    inp = load_inputs(data_dir)
    ledger = Ledger(eng["budget"]["actions"], eng["budget"]["data_credits"])

    rows = []
    for d, a in inp["accounts"].items():
        row = {k: "" for k in ACCOUNT_COLS}
        row.update({"account": a["account"], "domain": d, "size": a.get("size", ""),
                    "crm_match": "yes" if d in inp["crm"] else ""})
        pages = inp["pages"][d]

        # Stages 1 and 3 are one AI research prompt with several output fields: one Action.
        if ledger.can_run():
            ledger.charge("research_and_trigger")
            row.update(signals.detect(pages, icp, today))
            row.update(research.research(pages, icp, inp["claimed"].get(d)))
        else:
            ledger.blocked_by_budget += 1

        # Stage 2: gated contact search, then gated email waterfall.
        screened_in = enrich.run_condition_contact(row, icp["screen"])
        if screened_in:
            if ledger.can_run():
                ledger.charge("contact_search")
                c = enrich.find_contact(d, inp["people"], icp["buyer_titles"])
                if c:
                    row["contact_name"], row["contact_title"] = c["name"], c["title"]
            else:
                ledger.blocked_by_budget += 1
        else:
            ledger.skip("contact_search")
        if enrich.run_condition_email(row):
            row.update(enrich.waterfall(f"{d}|{row['contact_name']}", eng["waterfall"], inp["providers"], ledger))
        else:
            ledger.skip("email_waterfall")
            row["email_status"] = "no_contact" if screened_in else "not_run"

        # Stage 4: free formula columns.
        if not screened_in and not row["crm_match"]:
            row.update({"fit_score": 0, "tier": "suppressed", "score_parts": "",
                        "suppress_reason": "did not pass screen (no trigger or too small)"})
        else:
            row.update(score(row, icp))
        row["treatment"] = TREATMENT[row["tier"]]

        # Stage 5: copy only for tiers we intend to contact ({{tier}} == "A" || {{tier}} == "B").
        if row["tier"] in ("A", "B"):
            if ledger.can_run():
                ledger.charge("opening_line")
                row.update(copywriter.opening_line(row, icp, eng["qa"]))
                if row["copy_rung"] == "none":
                    row["tier"], row["treatment"] = "C", TREATMENT["C"] + " (no grounded line)"
            else:
                ledger.blocked_by_budget += 1
        else:
            ledger.skip("opening_line")
        rows.append(row)

    rows.sort(key=lambda r: (-int(r["fit_score"]), r["account"]))
    write_csv(out_dir / "accounts.csv", rows, ACCOUNT_COLS)
    work = [dict(r, email_body=copywriter.email_body(r, icp, eng["sender"])) for r in rows if r["tier"] in ("A", "B")]
    write_csv(out_dir / "worklist.csv", work,
              ["tier", "fit_score", "account", "contact_name", "contact_title", "email", "signal_label",
               "signal_url", "research_quote", "research_url", "opening_line", "copy_rung", "treatment", "email_body"])
    brief_paths = briefs.write_all(rows, icp, eng, out_dir / "briefs")
    led = ledger.as_dict()
    (out_dir / "ledger.json").write_text(json.dumps(led, indent=2), encoding="utf-8")

    outcomes = {}
    if outcomes_path and outcomes_path.exists():
        outcomes = {normalize_domain(o["domain"]): o for o in read_csv(outcomes_path)}
    report = build_report(icp, eng, rows, inp, led, outcomes)
    (out_dir / "report.md").write_text(report, encoding="utf-8")
    return {"rows": rows, "ledger": led, "report": report, "out_dir": out_dir, "briefs": brief_paths}


def _pct(x):
    return "n/a" if x is None else f"{x * 100:.0f}%"


def build_report(icp, eng, rows, inp, led, outcomes) -> str:
    tiers = Counter(r["tier"] for r in rows)
    reasons = Counter(r["suppress_reason"] for r in rows if r["suppress_reason"])
    cites = Counter(r["citation_status"] for r in rows)
    verified = sum(1 for r in rows if r["email_status"] == "verified")
    rungs = Counter(r["copy_rung"] for r in rows if r["copy_rung"])
    L = [f"# Bellwether run: {icp['name']}", "",
         f"Run date {eng['today']}. Sample data is synthetic (fictional accounts on .example domains).", "",
         "## Funnel", "",
         f"- Accounts sourced: {len(rows) + inp['dupes']} ({inp['dupes']} duplicates merged on normalized domain)",
         f"- Trigger found: {sum(1 for r in rows if r['signal_type'])}",
         f"- Passed screen and got a contact search: {led['by_column'].get('contact_search', {}).get('actions', 0)}",
         f"- Verified buyer email: {verified}",
         f"- Tier A: {tiers.get('A', 0)} | Tier B: {tiers.get('B', 0)} | Tier C: {tiers.get('C', 0)} | Suppressed: {tiers.get('suppressed', 0)}",
         "", "## Why rows were suppressed", ""]
    L += [f"- {k}: {v}" for k, v in reasons.most_common()] or ["- none"]
    L += ["", "## Research audit", "",
          f"- Citations verified on the cited page: {cites.get('verified', 0)}",
          f"- Claims rejected (quote not found on the cited page): {cites.get('rejected', 0)}",
          f"- Empty (nothing to cite, which is a valid answer): {cites.get('empty', 0)}",
          "", "## Copy", ""]
    L += [f"- Opening lines from the {k} rung: {v}" for k, v in rungs.most_common()] or ["- none"]
    L += ["", "## Spend (Clay billing model)", "",
          f"- Actions: {led['actions_used']} of {led['action_cap']}",
          f"- Data Credits: {led['credits_used']} of {led['credit_cap']}",
          f"- Actions per verified contact: {led['actions_used'] / verified:.1f}" if verified else "- Actions per verified contact: n/a",
          "- Runs skipped by run conditions (Actions not spent): " +
          ", ".join(f"{k} {v}" for k, v in led["skipped_by_run_condition"].items()),
          f"- Rows blocked by budget cap: {led['blocked_by_budget']}",
          "", "## Prospect briefs", "",
          f"- One brief per Tier A and B account in `briefs/` (index: `briefs/index.md`): "
          f"{sum(1 for r in rows if r['tier'] in ('A', 'B'))}",
          "", "## Did the score predict replies?", ""]
    if not outcomes:
        L += ["No outcomes recorded yet. Pass `--outcomes path.csv` (columns: domain, sent, replied, meeting) after sending."]
    else:
        L += ["| Tier | n sent | Replies | Reply rate | 95% interval |", "|---|---|---|---|---|"]
        for t in measure.by_tier(rows, outcomes):
            lo, hi = t["ci95"]
            L.append(f"| {t['tier']} | {t['n']} | {t['replies']} | {_pct(t['rate'])} | {lo * 100:.0f}% to {hi * 100:.0f}% |")
        L += ["", "Component lift (reply rate with the component minus without; directional at this n):", "",
              "| Component | n with | n without | With | Without | Lift (pts) |", "|---|---|---|---|---|---|"]
        for c in measure.component_lift(rows, outcomes, icp["rubric"]):
            lift = "n/a" if c["lift_pts"] is None else f"{c['lift_pts']:+.0f}"
            L.append(f"| {c['component']} | {c['n_with']} | {c['n_without']} | {_pct(c['rate_with'])} | {_pct(c['rate_without'])} | {lift} |")
        replies = sum(1 for o in outcomes.values() if str(o.get("replied", "")).lower() in ("1", "true", "yes"))
        cpr = measure.cost_per_reply(led, eng["budget"], replies)
        L += ["", f"Cost per reply: {'n/a (set usd_per_action and usd_per_data_credit in config/engine.json)' if not cpr else f'${cpr:.2f}'}"]
    return "\n".join(L) + "\n"
