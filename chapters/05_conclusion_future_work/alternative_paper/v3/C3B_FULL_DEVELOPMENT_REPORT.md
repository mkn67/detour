# C3b Full Development Policy Report — cap-corrected

**Source run:** `c3b_full_20261130_01` (61 eligible May/June origins; 488 policy-origin rows).  
**Current metrics:** cap-corrected for UAS-Q, UAS-SD, Fixed gain 5, and Fixed gain 10.  
**Scope:** development evidence only; May/June were not holdouts.

## Summary

| Policy | Coverage mean | Mean churn | Mean constrained regret (pp) | Mean negative-switch fraction |
|---|---:|---:|---:|---:|
| Nominal MILP | 14.08013% | 36.197 | 0.372437 | 25.445% |
| Greedy Cap-2 | 14.05879% | 37.082 | 0.393782 | 21.525% |
| Fixed gain 10 | 14.05689% | 33.377 | 0.395680 | 17.676% |
| Fixed gain 5 | 14.06222% | 35.377 | 0.390346 | 19.743% |
| Mean scenario | 14.03978% | 36.508 | 0.412790 | 25.303% |
| UAS-Q | 14.01679% | 28.754 | 0.435781 | 11.618% |
| UAS-SD | 13.99420% | 24.148 | 0.458367 | 5.631% |
| Lookahead | 13.98976% | 29.262 | 0.462810 | 51.604% |

The corrected figures supersede the earlier C3b summaries for the four policies using the shared hourly-addition helper. Nominal MILP, Greedy Cap-2, mean scenario, and lookahead are unchanged. The exact source metrics and per-origin correction record are linked by the manifest in `data/benchmarks/alternative_pickup_hotspots/v3/c3b_hourly_cap_regression_20261130_03/`.

## Matched findings after correction

Nominal MILP minus Greedy Cap-2 remains unchanged: mean coverage difference is +0.021345 percentage points; nominal has higher coverage on 46/61 origins; mean churn is lower by 0.885 additions and mean constrained regret is lower by 0.021345 pp. This remains development-only evidence.

Fixed gain 10 minus Greedy Cap-2 is now −0.001898 pp mean coverage, −3.705 mean churn, and −3.849 pp mean negative-switch fraction. The paired 95% bootstrap interval for coverage spans zero. The old statement that Fixed gain 10 had slightly higher average coverage is superseded.

UAS-Q minus Nominal MILP is −0.063344 pp mean coverage, −7.443 mean churn, +0.063344 pp mean regret, and −13.828 pp mean negative-switch fraction. This is a lower-churn trade-off with lower mean coverage in this development set; it is not a claim of superiority.

UAS-SD is also cap-corrected: relative to Nominal MILP, mean coverage is lower by 0.085930 pp, mean churn lower by 12.049, and negative-switch fraction lower by 19.815 pp. Fixed gain 5's correction is reflected in the cap-corrected matched-ablation CSV.

The matched table was regenerated from corrected metrics at `data/benchmarks/alternative_pickup_hotspots/v3/c3b_ablation_capfix_20261130_03/matched_ablation.csv`. Inference remains exploratory and development-only; no result here constitutes independent validation or operational effectiveness.

## Correction method and limitation

The archived C3b run did not retain policy schedule arrays. The audit replayed legacy policy implementations against the archived inputs, checked the replay against saved per-origin metrics, then reran only affected policy-origin schedules with the fixed hourly cap. Across 244 policy-origin combinations (61 each for UAS-Q, UAS-SD, Fixed gain 5, Fixed gain 10), 242 were affected and 937 legacy hourly transition counts exceeded cap 2. Corrected schedules have no hourly count above two. See `STAGE_D_REGRESSION_REPORT.md` for the policy breakdown, hashes, test results, and exact limitation.
