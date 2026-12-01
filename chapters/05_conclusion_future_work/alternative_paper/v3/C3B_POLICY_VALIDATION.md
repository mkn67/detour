# C3b — Policy Validation Status

> **Historical snapshot:** This file records the two-day oracle review before the C3 focused full-development run. The current C3b gate is **CONDITIONAL development validation** for `c3b_full_20261130_01` (61 viewed origins, 488 policy-origin rows), not holdout validation. Use [`C3B_FULL_DEVELOPMENT_REPORT.md`](C3B_FULL_DEVELOPMENT_REPORT.md), [`METHOD_SELECTION_FINAL.md`](METHOD_SELECTION_FINAL.md), and [`GAP_DECISION.md`](GAP_DECISION.md) for current state.

**Gate at this snapshot:** **PARTIAL, exploratory**.

The retained development evidence covers greedy Cap-2, lookahead, nominal
MILP, mean-scenario and Coverage-CVaR on 11/05 and 21/05, plus feasible
schedules on 01/05 and two exploratory origins. It does not cover the full
development period in a policy-comparison experiment.

## Results

The hindsight oracle calculates constrained regret for 11/05 and 21/05:

- Greedy Cap-2: 0.3908 / 0.5683 points.
- Lookahead-3: 0.4246 / 0.5492 points.
- Nominal MILP: 0.3691 / 0.5752 points.
- Mean scenario raw28: 0.2917 / 0.5563 points.
- Coverage-CVaR raw28: 0.2779 / 0.5668 points.
- Mean scenario scale21: 0.2965 / 0.5410 points.
- Coverage-CVaR scale21: 0.2978 / 0.5518 points.

Hourly Top-K is not in the constrained regret table because it has a different
feasible set.

## Interpretation

No policy can be selected or rejected as a holdout result from two viewed
days. Solver certificates cover only the saved retrospective schedules.
Coverage-CVaR, mean-scenario and nominal policies are not tested across
all eligible development origins. Tail metrics and negative switching gain
must be evaluated separately on a frozen future protocol.

**C3b:** remains **PARTIAL**, not a validation PASS and not NO-GO for only
the historical expansion failure. It is exploratory evidence under R8.
