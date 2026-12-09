# Bellwether

A signal-triggered outbound engine. It contacts an account only when the account just did something
that creates the need, spends enrichment only on rows that already qualified, refuses to use any
claim it cannot cite, and scores accounts with a transparent rubric that can be tested against
replies.

Designed for Clay. This repo holds the full specification, the Clay formulas and prompts, and a
Python reference implementation of the same engine so it can be run and tested without a Clay
account.

## What it does

| Stage | What happens | Where |
|---|---|---|
| 1. Source from a signal | Derive the trigger from the account's own pages and job posts, with the date and URL as a receipt | `bellwether/signals.py` |
| 2. Enrich on a budget | Screen, then buyer search, then a provider waterfall that stops on the first *verified* email; every paid step behind a run condition | `bellwether/enrich.py` |
| 3. Research with citations | One prompt returns verdict, verbatim quote, and URL; a quote not found on the cited page is rejected | `bellwether/research.py` |
| 4. Score transparently | Additive rubric over discrete fields, suppression guard first, A/B/C tiers, every point traceable | `bellwether/score.py` |
| 5. Route and generate | AI writes one variable inside a hand-written template; fallback ladder and QA checks | `bellwether/copywriter.py` |
| Briefs | One page per Tier A and B account: why now with the source link, the verified quote, who, why it scored what it scored, the suggested opening, and a "Don't say" list of what research could not confirm | `bellwether/briefs.py` |
| 6. Measure | Reply rate by tier with 95% intervals, lift per rubric component, cost per reply | `bellwether/measure.py` |

Full spec: [docs/SPEC.md](docs/SPEC.md).

## Run it

Python 3.10+, no dependencies.

```bash
python -m bellwether --icp clinical_programs     # graduate clinical training programs
python -m bellwether --icp seed_ai_startups      # same engine, second ICP, no code changes
python -m unittest discover tests                # 27 tests
```

Outputs land in `out/<icp>/`: `accounts.csv` (every column for every row), `worklist.csv` (Tier A
and B with contact, receipts, and the drafted email), `ledger.json` (Actions and Data Credits by
column), `report.md`, and `briefs/` (one prospect brief per Tier A and B account, plus `index.md`).

After sending, pass results back in to test the score:

```bash
python -m bellwether --icp clinical_programs --outcomes data/outcomes.csv   # domain, sent, replied, meeting
```

## Sample run (synthetic data)

15 fictional programs on `.example` domains, each built to exercise one path:

```
Accounts sourced: 15 (1 duplicate merged on normalized domain)
Trigger found: 12
Passed screen and got a contact search: 10
Verified buyer email: 7
Tier A: 3 | Tier B: 4 | Suppressed: 7
Citations verified: 6 | rejected (quote not on the cited page): 1 | empty: 7
Actions: 44 of 500 | Data Credits: 14 of 100
Skipped by run conditions: contact_search 4, email_waterfall 5, opening_line 7
```

The rejected citation is a deliberate test: the research export for one account quotes a sentence
that is not on the page it cites. The engine blanks it, logs it, and falls back to the trigger for
that account's opening line.

## Prospect briefs

Tier A gets a hand-written first touch, so the person writing it gets the account on one page.
Each brief is built only from fields the engine already collected and verified, with no new
research or AI calls:

- **Why now:** the trigger, its date, and the page it came from
- **In their words:** the verified quote and its URL, or a plain "nothing citable"
- **Who:** contact, title, verified email, and which provider found it
- **Why this score:** each point earned, why it counts, and what was not earned
- **Suggested angle:** the opening line and which rung of the ladder produced it
- **Don't say:** what the research could not confirm (a rejected quote, a stale trigger, no online
  track, size below the mark), so the hand-written email does not claim it
- **Draft:** the templated email, as a starting point

## Design decisions

- **Derived triggers over bought signals.** A bought signal is a row in a feed every competitor
  also has. A derived one is defined, cited, and defensible, and it keeps the build on Clay's free
  tier.
- **No quote, no claim.** The research step must return a verbatim sentence and its URL or return
  nothing. Empty is a correct answer; a fabricated one is caught by `verify_citation`.
- **Rubric, not vibes.** A formula column with points per field instead of an AI fit rating. It can
  be explained, tuned, and proven wrong. Formula columns are also free in Clay.
- **AI writes one sentence.** The rest is a fixed template, so a bad generation costs one awkward
  sentence, not a bad email. The ladder never ends in a generic compliment.
- **Small and honest on sending.** Verified addresses only, a separate warmed domain, low daily
  volume. The goal is to test whether the score predicts replies, not to push mail.

## Layout

```
bellwether/        engine: signals, research, enrich, score, copywriter, measure, pipeline
config/engine.json budget caps, waterfall order, QA rules
config/icp/        one JSON per ICP: triggers, screen, research question, rubric, tiers, copy
clay/formulas/     fit_score, tier, run conditions, qa_flag as Clay formula expressions
clay/prompts/      the two Use AI prompts with their output fields
clay/templates/    sequence copy by tier
data/              synthetic sample inputs (scripts/make_sample_data.py rebuilds them)
docs/SPEC.md       full specification
tests/             27 unit and end-to-end tests
```

## Status

Spec, Clay formulas and prompts, and the reference engine are complete and tested. All sample data
is synthetic and no live campaign has been sent from this repo, so there are no reply results yet;
the measurement step is tested on fixtures. Rubric weights are a starting hypothesis until outcome
data exists.
