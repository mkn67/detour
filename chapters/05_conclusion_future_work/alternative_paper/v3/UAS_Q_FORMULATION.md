# UAS-Q Formulation and Prototype

For an exact pair `(i,j)` at hour `t`, UAS-Q uses:

`G(i,j,t)=F2(j,t)-F2(i,t)+Q_alpha(e[j,t]-e[i,t])`.

The prototype uses the lower-tail quantile `alpha=0.20` from 28 R8-eligible
PIT residual origins for the exact hour and exact zone pair. It performs a
switch only if `G>0`, with fixed initial set, `K=10`, hourly cap 2 and the
matched P2 daily budget.

## Specification

- Conditioning: exact hour plus exact add/remove zone pair for this prototype.
- Quantile estimator: empirical linear quantile over 28 PIT differences.
- Pooling: not used cross-pair; no shrinkage claim.
- Minimum sample: 28 residual origins.
- Candidate selection: greedy pairs by descending forecast margin.
- Multiple swaps: up to cap and remaining budget.
- Tie-breaking: zone ID ascending for the pair tie.
- Fallback: if the exact-pair sample is below 28 or nonfinite, no switch.
- PIT: residual history may contain only residual origins with
  `d+8 <= forecast_origin`.

## Comparators

- Fixed gain threshold 5 and 10.
- UAS-SD: predicted margin divided by pair residual SD, floor 1.
- Greedy Cap-2 and lookahead.
- Nominal MILP and mean-scenario MILP.

The prototype has no novelty claim. Cross-pair pooling and calibration remain
unverified.
