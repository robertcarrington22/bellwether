// Clay formula column: qa_flag. Empty string means the opening line passed.
// A non-empty flag routes the row back for regeneration, then down the fallback ladder.
{{opening_line}} == "" ? "empty" :
{{opening_line}}.split(" ").length > 25 ? "too long" :
/i came across|i hope this finds you well|loved what you're doing|reaching out because|quick question|circle back/i.test({{opening_line}}) ? "banned phrase" :
!({{opening_line}}.toLowerCase().includes(({{quote_topic}} || "~").toLowerCase()) ||
  {{opening_line}}.toLowerCase().includes(({{signal_label}} || "~").toLowerCase()) ||
  {{opening_line}}.includes({{account}})) ? "not grounded in the row" : ""
