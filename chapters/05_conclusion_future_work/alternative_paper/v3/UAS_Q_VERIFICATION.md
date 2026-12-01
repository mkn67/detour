# UAS-Q Verification

## Synthetic tests

Three UAS-Q tests pass:

1. Fixed gain threshold switches only above the threshold.
2. Tail quantiles consume finite PIT history.
3. A negative quantile can reject a switch.

## NYC development integration

The 61-origin run used:

- 61 May/June origins.
- 488 policy-origin schedules.
- Greedy, lookahead, nominal MILP, mean scenario, fixed gain 5/10, UAS-SD,
  UAS-Q, and hindsight oracle.
- 183 solver-policy certificate rows for nominal, mean and oracle; no
  certificate failure was reported.

## UAS-Q result

Coverage mean: 14.046965%.
Churn mean: 31.148.
Constrained regret mean: 0.405604 percentage points.
Negative-switch fraction mean: 12.616%.
Negative-switch magnitude mean: -212.016 pickups.

Versus greedy:

- Coverage delta mean: -0.0118 percentage points.
- Coverage sign/paired result not significant.
- Churn delta mean: -5.934 additions.
- Negative-switch fraction delta mean: -8.909 percentage points.
- Regret delta mean: +0.011822 percentage points.

This supports UAS-Q as a conservative switching comparator, not a policy
winner.
