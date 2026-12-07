# D2 post-hoc diagnostics protocol — 2026-12-07

## Scope and safeguards

This is a post-hoc robustness analysis of the already-scored, frozen D2 period
(2026-07-01 through 2026-09-30). It does not change D1/D2, reopen a holdout,
select a policy, or support confirmatory inference. The original D2 panel,
schedule commitment, schedules, result JSON, and manifests are read-only inputs.
All derived outputs use a new run directory:
`data/benchmarks/alternative_pickup_hotspots/v4/d2_diagnostics_20261207_01/`.

The analysis verifies the frozen panel, result, schedule, and commitment hashes,
then recomputes daily covered and total pickup counts from the committed
schedules and D2 panel. Any mismatch stops the run.

## Fixed temporal aggregation

Sort the 92 calendar dates in ascending order. Form 13 consecutive blocks:
blocks 1–12 contain seven dates each (July 1–September 22); block 13 contains
the remaining eight dates (September 23–30). No dates are omitted.

For each block compare:

1. Nominal MILP minus Greedy Cap-2 (primary contrast).
2. UAS-Q minus Greedy Cap-2.
3. Fixed gain10 minus Greedy Cap-2.

Outcomes are paired pooled coverage difference in percentage points, mean
daily churn difference, negative-gain transition fraction difference, and mean
constrained-regret difference in percentage points. Coverage uses covered
pickup counts divided by the common total pickup count; the other outcomes use
all eligible dates/transitions in each block. Report all 13 block estimates.

Enumerate all `2^13 = 8,192` sign assignments for two-sided sign-flip
diagnostics, using block-size/pickup-denominator weights as appropriate. Apply
Holm adjustment across the 12 outcome-by-contrast calculations. These are
diagnostic sensitivity calculations, not confirmatory tests: 13 serial blocks
do not establish exchangeability or independence.

Compute circular moving-block bootstrap intervals with 10,000 replicates and
seed `20261207`; use moving lengths 2 and 3 adjacent weekly blocks as a
predeclared sensitivity pair. For each length, report percentile 95% intervals
and max-|t| simultaneous 95% intervals across all 12 contrasts. These intervals
are exploratory and conditional on this one locked period.

## Calendar sensitivity

Report descriptive paired policy differences for the full period, each
predeclared holiday date (Independence Day `2026-07-04`, Labor Day
`2026-09-07`), the surrounding three-day windows (`2026-07-03`–`2026-07-05`
and `2026-09-05`–`2026-09-07`), and the full period with those windows removed.
Also report month and weekday/weekend partitions. Do not treat the small event
subsets as independent evidence or run significance tests on them.

For the descriptive Oracle-gap closure, compute `(Nominal covered pickups −
Greedy covered pickups) / (certified constrained-oracle pickups − Greedy
covered pickups)` on pooled counts. Recompute the ratio in the same
moving-block bootstrap draws; report the denominator and valid-draw fraction so
an undefined draw cannot be hidden. This is a descriptive ratio, not the share
of operationally achievable benefit.

## Core zones and marginal slots

Define a core zone using only the already-committed Greedy Cap-2 schedule:
selected in at least 90% of all 2,208 D2 zone-hour slots. All other selected
zone-hour slots are called marginal slots for this analysis; this is not a
forecast-rank 8–13 definition. Using the frozen D2 target panel, report demand,
covered pickups, coverage, selected-slot counts, and each policy's
Nominal-minus-Greedy covered-pickup difference for core and non-core zones.
This is a post-hoc decomposition, not a policy-selection criterion.
Plot all 13 weekly Nominal-minus-Greedy pooled coverage differences, retaining
the observed full-period estimate as a reference line.

## Reproducibility

Record SHA-256 for the protocol, analysis script, D2 canonical results,
result manifest, schedule commitment, panel manifest, and panel Parquet. Save
block, inferential-diagnostic, calendar, core-frequency, and core/marginal
tables separately. Never overwrite D2 source artifacts.
