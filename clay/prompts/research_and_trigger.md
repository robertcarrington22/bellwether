# Use AI column: research_and_trigger

Use case: **Web research**. One prompt, several named output fields, billed as one Action per row
(three separate columns would cost three).

Run condition: none (this is the column that decides whether anything else runs).

## Prompt

You are researching {{account}} ({{domain}}), a graduate program in counseling, clinical psychology,
social work, or marriage and family therapy.

Answer two questions using only pages on {{domain}} and its job postings.

1. Trigger. Has this program, in the last 12 months, done any of the following?
   - posted a job for a clinical placement, field education, or practicum coordinator
   - launched a new online or hybrid track
   - named a new director of clinical training or field education
   - started an accreditation self-study or scheduled a site visit
   If yes, return which one, the date it was published, and the URL.

2. Evidence. Does the program say anything about simulation, telehealth training, or a shortage of
   placement sites? If yes, return ONE sentence copied verbatim from the page and the page URL.

Rules:
- Copy the quote exactly. Do not paraphrase, summarize, or combine sentences.
- If you cannot find something, return an empty string for that field. Empty is a correct answer.
- Never infer a trigger from general knowledge about the school.

## Output fields

| Field | Type | Notes |
|---|---|---|
| signal_type | text | placement_coordinator_req, new_online_track, new_training_director, accreditation_cycle, or "" |
| signal_date | date | publication date of the trigger page |
| signal_url | url | the receipt for the trigger |
| has_online_track | text | yes / no |
| research_quote | text | verbatim sentence or "" |
| research_url | url | page the quote came from |

## Verification

Every quote is checked against the cited page before it can be used (see `bellwether/research.py`,
`verify_citation`). A quote that is not on the page is blanked and the row drops to the trigger rung
of the copy ladder. Spot-check `research_url` by hand on the first 20 rows; it is the fastest way to
catch a prompt that fabricates.
