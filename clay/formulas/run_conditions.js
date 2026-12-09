// Clay column Run Settings -> "Only run if". The column executes only when the expression is true.
// Gate every metered column so Actions are spent only on rows that already qualified upstream.

// Contact search (Find People): skip customers, small programs, and rows with no trigger
{{crm_match}} == "" && {{size}} >= 50 && {{signal_type}} != ""

// Email waterfall: only where a contact was found and no email is filled yet
{{contact_name}} != "" && {{Work Email}} == ""

// Opening line (Use AI): only for tiers we intend to contact
{{tier}} == "A" || {{tier}} == "B"

// Note: formula columns and run conditions reference columns as {{Column Name}}.
// HTTP API columns use /Column Name instead. Mixing the two is the classic build bug.
