# Method Selection Final

**Date:** 30/11/2026

## Gate classification

| Method | Status | Reason |
|---|---|---|
| Nominal MILP | **CONDITIONAL GO in development** | Coverage +0.0213 percentage points vs greedy, regret lower; paired sign significant. It is already a V2 P4 method, not a V3 novelty. |
| Fixed gain10 | **CONDITIONAL GO comparator** | Coverage +0.0113 points vs greedy and lower negative-gain frequency; paired coverage CI includes zero. |
| UAS-Q | **CONDITIONAL GO comparator** | Lower churn and negative-gain frequency, but coverage is -0.0332 points vs nominal and regret is higher. |
| UAS-SD | **NO-GO primary** | Very low churn but coverage -0.0392 points vs greedy and -0.0606 vs nominal. |
| Mean-scenario MILP | **NO-GO primary** | Does not beat nominal in coverage or regret. |
| Lookahead | **NO-GO** | Lower coverage and higher negative-switch frequency. |
| Joint-day scenario | **NO-GO for method primary** | Boundary CRPS and interval score are worse than independent-cell. |
| Coverage-CVaR | **NO-GO full development at this gate** | Scenario adequacy and full development validation are incomplete. |

## Final choice

- **Primary development method:** Nominal MILP/P4.
- **Primary comparator:** UAS-Q, because it directly reduces negative switching
  and churn, while explicitly trading against coverage and regret.
- Fixed gain10 remains a simple sensitivity comparator.

No new method is selected as a winning V3 algorithm. V2 is retained as the
empirical contribution. UAS-Q is not selected for holdout or novelty claim.
