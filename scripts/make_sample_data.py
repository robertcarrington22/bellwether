"""Writes the synthetic sample data in data/. Every account is fictional and lives on a
.example domain. Each one is built to exercise a specific path through the engine; the
comment on each row says which.

    python scripts/make_sample_data.py
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def page(url, date, text):
    return {"url": url, "date": date, "text": text}


def build(name, accounts, crm, people, prov_a, prov_b, pages, export=None):
    base = ROOT / "data" / name
    write(base / "accounts.csv", [{"account": a, "domain": d, "size": s} for a, d, s, _ in accounts])
    write(base / "crm.csv", [{"domain": d} for d in crm] or [{"domain": ""}])
    write(base / "people.csv", [{"domain": d, "name": n, "title": t} for d, n, t in people])
    write(base / "provider_a.csv", [{"domain": d, "name": n, "email": e, "status": s} for d, n, e, s in prov_a])
    write(base / "provider_b.csv", [{"domain": d, "name": n, "email": e, "status": s} for d, n, e, s in prov_b])
    if export:
        write(base / "research_export.csv", export)
    for d, ps in pages.items():
        p = base / "pages" / f"{d}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(ps, indent=2), encoding="utf-8")


# ---------------------------------------------------------------- ICP 1
clinical_accounts = [
    ("Northfield State University", "northfield-state.example", 220, "full marks: fresh trigger, online, cited quote, verified on provider A"),
    ("Harbor College", "harbor-college.example", 140, "verified only on provider B after a catch-all on A"),
    ("Ridgeview University", "ridgeview-u.example", 80, "stale trigger, still B on the rest"),
    ("Lakeshore University", "lakeshore-u.example", 300, "existing customer: hard suppress, no enrichment spent"),
    ("Pinecrest University", "pinecrest.example", 120, "no trigger: fails screen, no enrichment spent"),
    ("Ashford University", "https://www.Ashford-U.example/", 90, "duplicate below, merged on normalized domain"),
    ("Ashford University (dup)", "ashford-u.example", 90, "duplicate"),
    ("Coastal Tech", "coastal-tech.example", 60, "trigger older than 60 days, no online track"),
    ("Meridian University", "meridian-u.example", 40, "too small: fails screen"),
    ("Valley State University", "valley-state.example", 150, "no email anywhere: suppressed"),
    ("Granite University", "granite-u.example", 110, "AI export cites a quote that is not on the page: rejected"),
    ("Summit College", "summit-college.example", 70, "no buyer title found: no contact"),
    ("Bayside University", "bayside-u.example", 100, "catch-all on both providers: suppressed"),
    ("Oakmont College", "oakmont.example", 55, "fresh accreditation trigger, B"),
    ("Crestwood University", "crestwood.example", 130, "relevant quote but no trigger: fails screen"),
]
clinical_pages = {
    "northfield-state.example": [
        page("https://northfield-state.example/jobs/4412", "2026-11-18", "Northfield State is hiring a Clinical Placement Coordinator for the Counseling program. The coordinator will expand our network of practicum sites."),
        page("https://northfield-state.example/counseling", "2026-09-01", "Our CACREP counseling program is now offered online. Students build skills in a simulated client lab before their first practicum."),
    ],
    "harbor-college.example": [
        page("https://harbor-college.example/news/online-msw", "2026-11-08", "Harbor College is launching an online MSW track next fall, with a hybrid cohort option."),
    ],
    "ridgeview-u.example": [
        page("https://ridgeview-u.example/accreditation", "2026-05-01", "The Clinical Psychology program begins its self-study this spring."),
        page("https://ridgeview-u.example/training", "2026-03-10", "Students complete telehealth training in the second year."),
    ],
    "lakeshore-u.example": [
        page("https://lakeshore-u.example/jobs/88", "2026-11-28", "Lakeshore seeks a Field Education Coordinator."),
    ],
    "pinecrest.example": [
        page("https://pinecrest.example/about", "2026-01-15", "Pinecrest offers a residential MFT program with a strong alumni network."),
    ],
    "ashford-u.example": [
        page("https://ashford-u.example/news/dct", "2026-10-24", "Ashford welcomes new Director of Clinical Training Dr. Lena Ortiz."),
        page("https://ashford-u.example/program", "2026-08-01", "Our hybrid cohort completes 600 supervised hours across two years."),
    ],
    "coastal-tech.example": [
        page("https://coastal-tech.example/careers/12", "2026-09-20", "Coastal Tech is hiring a Practicum Coordinator for Social Work."),
    ],
    "meridian-u.example": [
        page("https://meridian-u.example/jobs/3", "2026-11-30", "Meridian is hiring a Placement Coordinator."),
    ],
    "valley-state.example": [
        page("https://valley-state.example/jobs/77", "2026-11-23", "Valley State seeks a Clinical Placement Specialist to grow placement sites."),
    ],
    "granite-u.example": [
        page("https://granite-u.example/accreditation", "2026-08-10", "Granite's counseling program has a reaccreditation site visit scheduled for March."),
    ],
    "summit-college.example": [
        page("https://summit-college.example/news", "2026-10-19", "Summit College: MFT now offered online. Simulation is part of every course."),
    ],
    "bayside-u.example": [
        page("https://bayside-u.example/jobs/9", "2026-12-03", "Bayside is hiring a Field Education Coordinator for its online MSW."),
    ],
    "oakmont.example": [
        page("https://oakmont.example/self-study", "2026-11-08", "Oakmont's counseling department has begun its self-study."),
    ],
    "crestwood.example": [
        page("https://crestwood.example/program", "2026-06-01", "We are short on practicum sites in the region."),
    ],
}
clinical_people = [
    ("northfield-state.example", "Dana Whitaker", "Director of Clinical Training"),
    ("northfield-state.example", "Sam Lee", "Department Chair"),
    ("harbor-college.example", "Priya Nair", "Director of Field Education"),
    ("ridgeview-u.example", "Marcus Hale", "Program Director"),
    ("lakeshore-u.example", "Jo Kim", "Program Director"),
    ("ashford-u.example", "Lena Ortiz", "Director of Clinical Training"),
    ("coastal-tech.example", "Ray Bishop", "Director of Field Education"),
    ("valley-state.example", "Nina Cole", "Program Director"),
    ("granite-u.example", "Owen Price", "Department Chair"),
    ("summit-college.example", "Tess Grant", "Admissions Counselor"),
    ("bayside-u.example", "Ali Ramos", "Director of Field Education"),
    ("oakmont.example", "Ivy Chen", "Program Director"),
]
clinical_a = [
    ("northfield-state.example", "Dana Whitaker", "dwhitaker@northfield-state.example", "verified"),
    ("harbor-college.example", "Priya Nair", "pnair@harbor-college.example", "catch_all"),
    ("ridgeview-u.example", "Marcus Hale", "mhale@ridgeview-u.example", "verified"),
    ("ashford-u.example", "Lena Ortiz", "lortiz@ashford-u.example", "invalid"),
    ("coastal-tech.example", "Ray Bishop", "rbishop@coastal-tech.example", "verified"),
    ("granite-u.example", "Owen Price", "oprice@granite-u.example", "verified"),
    ("bayside-u.example", "Ali Ramos", "aramos@bayside-u.example", "catch_all"),
    ("oakmont.example", "Ivy Chen", "ichen@oakmont.example", "verified"),
]
clinical_b = [
    ("harbor-college.example", "Priya Nair", "priya.nair@harbor-college.example", "verified"),
    ("ashford-u.example", "Lena Ortiz", "lena.ortiz@ashford-u.example", "verified"),
    ("bayside-u.example", "Ali Ramos", "ali@bayside-u.example", "catch_all"),
]
clinical_export = [{
    "domain": "granite-u.example",
    "research_quote": "Granite is piloting a simulation lab to replace scarce practicum sites.",
    "research_url": "https://granite-u.example/accreditation",
    "quote_topic": "simulation",
}]

# ---------------------------------------------------------------- ICP 2
startup_accounts = [
    ("Lumen Ledger", "lumenledger.example", 18, "raised 30 days ago, founder writes about pipeline"),
    ("Parcel AI", "parcel-ai.example", 40, "first GTM req, no research quote"),
    ("Quiet Signal", "quietsignal.example", 120, "too big for the small-team points, older raise"),
    ("Northwind Labs", "northwind-labs.example", 12, "no trigger: fails screen"),
    ("Tessellate", "tessellate.example", 25, "already in conversation: suppressed"),
]
startup_pages = {
    "lumenledger.example": [
        page("https://lumenledger.example/blog/seed", "2026-11-10", "Lumen Ledger raised a $6M seed round led by Example Ventures."),
        page("https://lumenledger.example/blog/gtm", "2026-11-20", "Most of our pipeline today comes from design partners and referrals."),
    ],
    "parcel-ai.example": [
        page("https://parcel-ai.example/careers/1", "2026-11-25", "Parcel AI is hiring a Founding Account Executive in New York."),
    ],
    "quietsignal.example": [
        page("https://quietsignal.example/news", "2026-07-15", "Quiet Signal raised a Series B to expand into Europe."),
    ],
    "northwind-labs.example": [
        page("https://northwind-labs.example/about", "2026-02-01", "Northwind Labs builds evaluation tools for model teams."),
    ],
    "tessellate.example": [
        page("https://tessellate.example/careers", "2026-11-29", "Tessellate is hiring a Head of Growth."),
    ],
}
startup_people = [
    ("lumenledger.example", "Ava Brooks", "CEO"),
    ("parcel-ai.example", "Jonah Weiss", "Co-Founder"),
    ("quietsignal.example", "Mara Singh", "COO"),
    ("tessellate.example", "Leo Park", "CEO"),
]
startup_a = [
    ("lumenledger.example", "Ava Brooks", "ava@lumenledger.example", "verified"),
    ("parcel-ai.example", "Jonah Weiss", "jonah@parcel-ai.example", "verified"),
    ("quietsignal.example", "Mara Singh", "mara@quietsignal.example", "verified"),
    ("tessellate.example", "Leo Park", "leo@tessellate.example", "verified"),
]

if __name__ == "__main__":
    build("clinical_programs", clinical_accounts, ["lakeshore-u.example"], clinical_people,
          clinical_a, clinical_b, clinical_pages, clinical_export)
    build("seed_ai_startups", startup_accounts, ["tessellate.example"], startup_people,
          startup_a, [("", "", "", "")], startup_pages)
    print("sample data written to data/")
