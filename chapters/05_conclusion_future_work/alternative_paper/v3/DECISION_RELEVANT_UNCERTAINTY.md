# Decision-Relevant Uncertainty

**Run:** `c3_decision_20261130_01`  
**Scope:** P2 candidate add/remove pairs on 61 viewed May/June origins.

## Evidence

The audit found 4,119 candidate pair-hours, 836 unique add/remove pairs and
28 eligible PIT residuals for every pair. The mean predicted gain was 56.747;
the mean realized gain was 45.489; the mean pair residual difference was
-11.258. Rank inversion/negative switching occurred in 22.70% of pairs.
77.35% of an added zone persisted at the next hour.

## Conditional findings

Residual differences are strongly hour-dependent and heteroscedastic. At some
hours the residual difference mean is positive or negative by tens of pickups,
and standard deviations are often 50–276 pickups. Margin-bin strata show
large negative conditional bias at some forecast margins and high
heteroscedasticity. This is descriptive evidence, not a causal effect.

Unique pair coverage is sparse: 836 pairs across 61 origins. Only 28
PIT residual origins are available for each exact pair/hour sample, so
cross-pair pooling is not declared validated. A simple fixed binning rule
does not currently have enough evidence for calibrated conditional quantiles.

## Decision relevance

The result supports treating residual uncertainty as decision-relevant:
candidate switches have frequent negative realized gains and large errors.
It does not support a stable common-factor model or a cross-pair quantile
pool. UAS-Q should remain a comparator under a PIT 28-day exact-pair
estimate until pooling calibration is demonstrated.
