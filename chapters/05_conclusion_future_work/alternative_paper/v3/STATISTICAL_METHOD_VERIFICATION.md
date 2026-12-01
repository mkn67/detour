# Stage D — statistical method verification

**Decision:** no confirmatory interval method is currently verified for the pooled ratio estimand. Use a frozen descriptive evaluation unless a candidate method passes the checks below before holdout access.

The prior temporal bootstrap audit found under-coverage in recentered and fixed-center percentile intervals on AR(1) fixtures and rejected them as confirmatory evidence. This does not prove every paired block bootstrap invalid. A new method needs empirical verification.

The independent unit is the day. Seeds, zone-hours, and within-day pairs are not independent replicates. The pooled effect is a ratio of summed daily numerators and denominators. Averaging daily percentages estimates a different quantity.

Before inferential mode:

1. Freeze the estimand, date rules, missingness handling, interval level, and multiplicity family.
2. Simulate paired daily series with known effects, temporal dependence, weekly structure, unequal denominators, missing days, and null alternatives.
3. Compare candidate paired methods, including whole-day block resampling. Resample paired daily numerator and denominator records together, then recompute the pooled ratio.
4. Evaluate empirical coverage, Type I error where applicable, bias, effective sample size, and block-length sensitivity. Report simulation seeds and Monte Carlo precision.
5. Check paired resampling against a hand-calculated fixture. Freeze method and code hash before labels are read.
6. Keep one primary contrast. Describe secondary contrasts or use the predeclared multiplicity correction.

A synthetic pass supports implementation under the tested scenarios. It does not prove the actual time series follows them. If no method performs adequately, retain descriptive mode and make no statistical-superiority claim.
