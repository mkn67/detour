# C3b Matched Ablation — cap-corrected

**Data:** 61 paired May/June development origins.  
**Metrics:** corrected for UAS-Q, UAS-SD, Fixed gain 5, and Fixed gain 10.  
**Artifact:** `data/benchmarks/alternative_pickup_hotspots/v3/c3b_ablation_capfix_20261130_03/matched_ablation.csv`.

Nominal MILP minus Greedy Cap-2 remains a mean coverage difference of +0.021345 percentage points (46/61 origins positive), with mean churn lower by 0.885 and regret lower by 0.021345 pp. The confidence interval and paired statistics in the regenerated CSV are descriptive development analysis, not independent validation.

After hourly-cap correction, Fixed gain 10 minus Greedy has mean coverage −0.001898 pp and mean churn −3.705; its paired 95% coverage interval includes zero. This supersedes the prior statement that Fixed gain 10 had slightly higher coverage. UAS-Q minus Nominal has mean coverage −0.063344 pp, churn −7.443, regret +0.063344 pp, and negative-switch fraction −13.828 pp. It therefore shows a churn/coverage trade-off in this development set, not a performance win. UAS-SD shows a larger reduction in churn and negative-switch fraction alongside lower coverage.

All corrected comparisons remain development-only. May/June are not holdouts and these results do not establish out-of-sample effectiveness. The C3b correction audit could not compare with archived schedule arrays because they were not retained; it validated deterministic legacy replay against stored metrics and recomputed affected policy-origin results. See `STAGE_D_REGRESSION_REPORT.md` for audit scope and hashes.

Coverage-CVaR was not run as a full 61-origin policy comparison: C3a does not establish scenario adequacy, and the joint-day scenario result is negative for the primary comparison. It remains outside the corrected ablation.
