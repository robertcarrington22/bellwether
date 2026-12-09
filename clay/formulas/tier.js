// Clay formula column: tier
// Order thresholds high to low, or every row matches the first branch.
{{fit_score}} == 0  ? "suppressed" :
{{fit_score}} >= 70 ? "A" :
{{fit_score}} >= 45 ? "B" : "C"
