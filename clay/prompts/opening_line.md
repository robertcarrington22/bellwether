# Use AI column: opening_line

Run condition: `{{tier}} == "A" || {{tier}} == "B"`

The model writes ONE sentence. Everything else in the email is the hand-written template in
`clay/templates/`. A bad generation produces one awkward sentence inside a sound email instead of
four paragraphs of invented enthusiasm.

## Prompt

Write one sentence, 25 words or fewer, to open an email to {{contact_name}}, {{contact_title}} at {{account}}.

Use exactly one of these, in this order of preference:
1. If research_quote is not empty, refer to what it says: "{{research_quote}}"
2. Otherwise refer to this event: {{signal_label}} (source: {{signal_url}})

Rules:
- Use only facts present above. Do not add numbers, names, or claims.
- Do not compliment the program.
- Never use: "I came across", "I hope this finds you well", "loved what you're doing",
  "reaching out because", "quick question", "circle back".
- If neither input is present, return an empty string.

## After generation

`qa_flag` (clay/formulas/qa_flag.js) checks length, banned phrases, and grounding. A failed line is
regenerated once, then the row drops a rung. The ladder never ends in a generic compliment: with no
quote and no trigger there is no email.
