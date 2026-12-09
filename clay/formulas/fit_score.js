// Clay formula column: fit_score  (set the column data type to "number")
// Formula columns cost no Actions and no Data Credits, so all scoring lives here.
// Suppression rules sit in the leading guard: a suppressed account scores 0 instead of
// collecting points it will never use. Mirrors config/icp/clinical_programs.json.
({{crm_match}} != "" || {{email_status}} != "verified") ? 0 :
    ({{signal_type}} != ""                                    ? 40 : 0) +
    (moment().diff(moment({{signal_date}}), 'days') < 60      ? 15 : 0) +
    ({{has_online_track}} == "yes"                            ? 15 : 0) +
    ({{size}} >= 100                                          ? 10 : 0) +
    ({{email_status}} == "verified"                           ? 10 : 0) +
    ({{research_quote}} != ""                                 ? 10 : 0)
