"""python -m bellwether --icp clinical_programs [--outcomes data/outcomes.csv]"""
import argparse
from pathlib import Path

from .pipeline import run


def main() -> None:
    ap = argparse.ArgumentParser(description="Run the Bellwether outbound engine for one ICP.")
    ap.add_argument("--icp", required=True, help="config/icp/<name>.json")
    ap.add_argument("--data", type=Path, help="input folder (default data/<icp>)")
    ap.add_argument("--out", type=Path, help="output folder (default out/<icp>)")
    ap.add_argument("--outcomes", type=Path, help="CSV of results: domain, sent, replied, meeting")
    a = ap.parse_args()
    res = run(a.icp, a.data, a.out, a.outcomes)
    print(res["report"])
    print(f"Wrote {res['out_dir']}/accounts.csv, worklist.csv, ledger.json, report.md")


if __name__ == "__main__":
    main()
