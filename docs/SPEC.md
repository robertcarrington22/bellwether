# Bellwether specification

Version 1.2. This is the full build spec: what each stage does, every table and column, the run
conditions, the scoring model, the copy rules, the sending policy, the budget math, and how the
score gets tested. A Clay build follows it column for column; the Python package in
`bellwether/` implements the same logic so it can be run, tested, and read without a Clay account.

## 1. Problem

Most outbound lists are built from firmographics: right size, right industry. That says nothing
about whether now is the moment. Bellwether starts from a trigger, something the account just did
that creates the need, and only then spends money on enrichment.

Goals, in order:

1. Contact only accounts with a defensible, citable reason to write.
2. Spend metered enrichment only on rows that already qualified.
3. Never send a claim that cannot be traced to a source.
4. Produce a score that can be explained in one breath and proven right or wrong by outcomes.

Non-goals: volume, open-rate tricks, or an AI rating of "fit" out of ten.

## 2. Architecture

```
  intake (free)          stage 1 + 3 (1 Action)        stage 2 (gated)              stage 4 (free)        stage 5 (gated)       stage 6
  accounts.csv  ──►  research_and_trigger  ──►  contact search ─► email waterfall ──►  fit_score, tier  ──►  opening_line + QA ──►  outcomes
  dedupe on domain    trigger + quote + URL     run condition      stop on verified      formula columns       A and B only          joined back
                      citation verified          screen            Actions per try                              ladder + checks       to the row
```

Two tables joined on normalized domain:

- **Accounts**: one row per organization. Research runs once per account, not once per contact,
  which is where credit waste usually hides.
- **People**: one row per human, pulling tier and research down from Accounts.

## 3. Stages

### Stage 1. Source from a signal

The trigger is derived, not bought. The research column visits the account's own pages and job
postings and answers the ICP's trigger question, returning the trigger type, the date it was
published, and the URL. A trigger without a receipt does not count.

Clinical programs ICP triggers: placement or field education coordinator opening, new online or
hybrid track, new director of clinical training, accreditation self-study.
Seed AI startups ICP triggers: funding round in the last 90 days, open first GTM hire.

### Stage 2. Enrich on a budget

1. **Screen** (run condition on contact search): not a customer, size at or above the ICP minimum,
   trigger present. Rows that fail are suppressed with the reason "did not pass screen" and cost no
   enrichment.
2. **Contact search**: buyer titles from the ICP, ordered by priority; first match wins.
3. **Email waterfall**: providers in order, cheapest and highest-hit-rate first. Only a *verified*
   address stops the waterfall. Catch-all and invalid results fall through. Each attempt costs an
   Action whether it hits or not; Data Credits are charged only on a hit.

### Stage 3. Research with citations

One AI prompt returns verdict, verbatim quote, and URL together (one Action instead of three).
Every quote is checked against the cited page; a quote that is not on that page is blanked and
logged as `rejected`. Empty is a valid answer. Prompt: `clay/prompts/research_and_trigger.md`.

### Stage 4. Score transparently

Additive rubric over discrete fields, defined per ICP in `config/icp/*.json`.

Clinical programs rubric (max 100):

| Component | Field | Test | Points | Why |
|---|---|---|---|---|
| signal_present | signal_type | not empty | 40 | The trigger is the reason to write at all |
| signal_recent | signal_age_days | < 60 | 15 | Signals decay |
| online_track | has_online_track | = yes | 15 | Remote cohorts have the worst placement math |
| large_program | size | >= 100 | 10 | Deal-size proxy |
| verified_buyer | email_status | = verified | 10 | An unreachable account is worth zero |
| cited_interest | research_quote | not empty | 10 | They already said it out loud |

Suppression guard (score 0, checked first): existing customer or open opportunity; no verified email
after the waterfall.

Tiers: A at 70 and above, B at 45 to 69, C below 45. Formulas: `clay/formulas/fit_score.js`,
`clay/formulas/tier.js`. Every row stores `score_parts` (for example
`signal_present+40; signal_recent+15; verified_buyer+10`) so any score can be explained.

### Stage 5. Route and generate

| Tier | Treatment |
|---|---|
| A | Hand-written first touch using the cited quote; a person reviews every message before it sends |
| B | 3-step sequence with one generated variable |
| C | No email; hold for a fresher trigger |
| suppressed | Never contacted |

The model writes one variable, the opening line. Fallback ladder, in order:

1. Cited quote present: reference the quote.
2. Trigger present: reference the trigger.
3. Neither: no email. The ladder never ends in a generic compliment.

QA on every line (`clay/formulas/qa_flag.js`): 25-word cap, banned phrases, and a grounding check
that the line contains a fact from the row (the quote topic, the trigger, or the account name). A
failed line drops a rung. A row whose line fails every rung moves to Tier C.

### Prospect briefs

Every Tier A and B account gets a one-page brief in `out/<icp>/briefs/`, plus `index.md` ranking them.
Sections: why now (trigger, date, source URL), in their words (verified quote and URL), who (contact
and verified email with provider), why this score (points earned with the rubric's reason, points not
earned), suggested angle (opening line and ladder rung), don't say, and the draft email.

"Don't say" is derived, not written: a rejected research quote, an empty research field, a trigger
older than the recency mark, an unconfirmed online track, or size below the rubric threshold each
produce a caution. Every brief ends with the standing rule: do not state any fact that is not linked
in the brief. Briefs use only fields already collected; they cost no Actions.

### Stage 6. Measure and close the loop

Outcomes (sent, bounced, replied, meeting) are joined back to the rows the score lives on. The
report gives:

- reply rate by tier with n and a 95% Wilson interval
- reply-rate lift for each rubric component (with vs without), with n on both sides
- cost per verified contact and cost per reply

At portfolio scale (about 150 contacts) every number is directional and the report says so. The v2
rubric cuts or reweights components that show no separation.

## 4. Columns

### Accounts

| Column | Type | Source | Cost |
|---|---|---|---|
| account, domain, size | text, text, number | intake | free |
| crm_match | lookup | CRM / customer list | free |
| signal_type, signal_label, signal_date, signal_age_days, signal_url | AI fields + formula | research_and_trigger | 1 Action for all research fields |
| has_online_track, research_quote, research_url, quote_topic | AI fields | research_and_trigger | (same Action) |
| citation_status | formula | verifier | free |
| fit_score, tier, score_parts, suppress_reason | formula | rubric | free |

### People

| Column | Type | Run condition | Cost |
|---|---|---|---|
| contact_name, contact_title | Find People | screen passed | 1 Action |
| email, email_status, email_provider | waterfall | contact found, no email yet | 1 Action per provider tried; credits on hit |
| opening_line | Use AI | tier A or B | 1 Action |
| qa_flag | formula | always | free |
| outcome | lookup from sequencer events | always | free |

## 5. Run conditions

See `clay/formulas/run_conditions.js`. In the sample run, run conditions skipped 4 contact searches,
5 waterfalls, and 7 copy generations that would otherwise have been billed.

Build settings: turn auto-update off while building (an upstream edit otherwise silently re-bills
every downstream column), and tune prompts in the builder before any production row.

## 6. Sending policy

- Send from a separate domain, never the one carrying real email. Warm it three to four weeks first.
- SPF, DKIM, and DMARC on the sending domain, From: aligned. `p=none` satisfies the bulk-sender rule.
- A few dozen sends per inbox per day, not hundreds. A platform cap is not a safe cold volume.
- Verified addresses only (enforced by the suppression guard). Keep bounces in the 1 to 2% band.
- One-click unsubscribe plus a visible in-body link. Clay Sequencer auto-stops on reply.
- Spam-complaint rate cannot be reported at this volume (Postmaster Tools does not populate below
  its threshold), so the project does not report one.

## 7. Budget (Clay Free plan)

| Limit | Free |
|---|---|
| Actions | 500 / month |
| Data Credits | 100 / month |
| Rows per table | 200 |

Actions are the binding constraint. A fully processed contact costs about 3 Actions (email, research,
copy), so the realistic ceiling is about 150 contacts a month. Formula columns are free, so scoring,
tiering, and QA all live in formulas. `bellwether/core.py` `Ledger` bills the same way and stops at
the cap (`blocked_by_budget` in the report).

## 8. Repointing to a new ICP

Everything ICP-specific lives in one JSON file: triggers, screen, research question, buyer titles,
rubric, suppression rules, tiers, and copy. `config/icp/seed_ai_startups.json` repoints the same
engine at seed to Series B AI startups hiring a first GTM lead without code changes.

## 9. Acceptance tests

`python -m unittest discover tests` (27 tests) covers: domain normalization, trigger receipts,
citation verification (real quote passes, fabricated quote and wrong URL are rejected), waterfall
stop and fall-through rules, Action and credit billing, budget cap, run conditions, rubric math and
traceability, suppression guard precedence, the copy ladder, each QA check, Wilson intervals,
component lift, both ICPs end to end, and prospect briefs (one per contacted account, receipts present,
"Don't say" flags what research could not confirm).

## 10. Known limits

- Sample data is synthetic. No live sends have been made from this repo, so there are no reply
  results to report yet; the measurement code is tested on fixtures only.
- The local research step is a keyword extractor standing in for the AI column. The citation
  verifier is the part that matters, and it runs on either.
- Rubric weights are a starting hypothesis until outcome data exists.
