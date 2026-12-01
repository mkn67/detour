# Stage D — estimand

## Primary target

For eligible evaluation days with valid schedules from both primary methods, let Y_d be total observed pickups and A_dp be observed pickups covered by policy p on day d.

The primary estimand is the pooled realized coverage difference in percentage points:

Delta_C_pp = 100 × [Σ_d A_d,MILP / Σ_d Y_d − Σ_d A_d,Greedy / Σ_d Y_d]

Equivalently, Delta_C_pp = 100 × Σ_d(A_d,MILP − A_d,Greedy) / Σ_d Y_d. Both methods must use the same frozen dates and target population.

## Keep these summaries separate

- Pooled coverage difference is the primary ratio above and weights days by observed pickups.
- Mean daily coverage difference is mean_d[100 × (A_d,MILP/Y_d − A_d,Greedy/Y_d)] and weights days equally.
- Mean constrained regret is mean_d[100 × (A_d,oracle − A_d,p)/Y_d].
- Pooled constrained regret is 100 × Σ_d(A_d,oracle − A_d,p)/Σ_d Y_d.

The oracle must be certified and share the registered feasible set. A pooled regret is not the mean of daily regrets.

Report total observed pickups, covered pickup counts, pooled coverage, daily paired differences, churn additions, certified regret, schedule and oracle runtime, solver status/gap, and missing/failure counts. Covered pickups are observed pickups in selected zones. They do not measure pickups created by a policy, revenue, wait-time reduction, or dispatch benefit.
