# V4 Robustness Protocol — 2026-12-07

## Status and scope

This protocol freezes the v4 robustness experiments before the runtime pilot is scored. It does not modify the V3 protocol, runner, D2 manifest, D2 schedules, or thesis DOCX.

- May 1–June 30, 2026 is the development period. Results there are development evidence; UAS-Q comparisons are in-sample.
- July 1–September 30, 2026 is the previously opened D2 period. Any newly generated forecasts, policies, or scores there are explicitly **post-hoc robustness**, not a holdout or confirmatory evaluation.
- The study is an empirical matched-budget comparison. It does not claim a new optimization algorithm, calibrated uncertainty, causal effects, unmet demand, operating costs, or independent validation.
- The protocol hash, input hashes, runner hashes, and each committed schedule hash are recorded in the run artifacts. The schedule-generation process does not call the same-origin target accessor; labels are scored only after schedule commitment.

## Forecast definitions and point-in-time rules

All forecasts use the same local-time 24-hour × 263-zone panel and the existing R8 availability rule. A target/history label for date `s` is usable at origin `D` only when `s + 8 calendar days <= D`. In particular, D-7 is not an eligible feature.

1. **F1-R8-lag14**: observed count at the same hour and zone on D-14. This is a new, explicitly named comparator; it is not the legacy D-7 F1.
2. **F2-R8**: arithmetic mean of same-hour, same-zone counts at D-14, D-21, D-28, and D-35. On May–June, replay this forecast from the audited no-label artifact and require exact array equality with a fresh reconstruction from cutoff-filtered source rows.
3. **F4-R8**: the existing HistGradientBoosting Poisson estimator settings (60 iterations, 31 leaves, learning rate 0.1, L2=1, no early stopping, seed 20261129), refit walk-forward at each origin. Features are zone ID, hour and weekday calendar encodings, and the same four R8 lags. Training targets must satisfy `training_date + 8 days <= origin`; at least 28 complete training dates are required. The 28-date minimum is one four-week seasonal cycle, not a result-selected threshold. F4 is `NA` if its inputs or eligible training sample are insufficient.

Future-label poisoning tests perturb all labels from D-7 onward and require unchanged F1-R8, F2-R8, and F4-R8 predictions. A separate unit test asserts the F4 training cutoff and target feature timestamp.

## 3A — K × Cap structure

- Evaluate the full Cartesian grid `K ∈ {5, 10, 15}` × hourly addition cap `c ∈ {1, 2, 3}` using F2-R8 on all eligible May–June origins and all calendar dates in July–September.
- For each origin and grid cell, initialize at the stable Top-K of the F2-R8 forecast at hour 00. The daily additions budget is the realized churn of Greedy with the same K, cap, forecast, and initial set. Compare Greedy and a certified nominal MILP under this common initial state, cap, and budget.
- At K=10 also record UAS-Q (alpha 0.20) under the same cell constraints and PIT residual history. This is an exploratory in-sample comparator, not a calibrated or novel method. Report its realized churn alongside coverage; do not imply equal churn unless it is actually equal.
- A constrained actual-label oracle is not run for every K × Cap cell; the full policy-regret/oracle comparison belongs to 3B. The 3A outcomes are observed coverage, churn, negative-gain switching frequency/magnitude, runtime, and paired Nominal-minus-Greedy differences by origin.
- For decomposition, define reference Core zones from the F2-R8 Greedy K=10, Cap=2 schedule: a zone is Core when selected in at least 90% of the 24 hourly slots. Use this same reference definition for all policies on that origin. Report Core and marginal-zone coverage separately; do not reclassify zones by treatment policy.

## 3B — forecast error and policy regret

- Compare F1-R8-lag14, F2-R8, and F4-R8 on common origins only. The common forecast-error mask is all 263 zones × 24 hours; the boundary mask is F2-R8 forecast ranks 8–13 (inclusive) at each hour, with stable LocationID tie-breaking. Also report WAPE by the reference Core/marginal partition.
- Hold K=10, hourly cap=2, initial set (Top-10 of F2-R8 at hour 00), and total daily additions budget (Greedy F2-R8 churn) fixed across all forecast models. For each model compare Greedy and certified nominal MILP. Compute one actual-label constrained oracle per origin under the same initial set, cap, and budget.
- Regret is the oracle's realized pickup coverage minus the policy's realized coverage, in percentage points. An uncertified oracle yields `NA` regret; an uncertified nominal solve yields an explicit `NA` policy row and is never replaced by an incumbent. The feasible Greedy schedule remains a separately scored baseline.
- Report forecast WAPE (global and ranks 8–13), observed coverage, churn, constrained regret, negative-gain switching frequency and magnitude, runtime, solver status, relative/absolute gap, and paired Nominal-minus-Greedy differences per origin.
- Report all origins and individual values; summaries include median and range as well as mean. No superiority threshold or significance claim is introduced after seeing the results.

## Runtime pilot and execution gates

1. First generate schedules for one week (July 1–7) and the single K=10/Cap=2 cell; record forecast build time, history retrieval, each policy runtime, solver certificates, actuals scored after commitment, and all missing metrics as `NA`.
2. The pilot estimates the full-grid runtime and is not included in development-period estimates. Inspect solver certificates and forecast availability before starting the full grid.
3. Stop and report a technical blocker if input manifests, cutoff checks, two-worker/oracle preconditions from the frozen D2 provider, schedule validation, or solver certification fail. Do not silently substitute schedules or delete slow/failed records.
4. Output directories are run-ID-specific and fail closed when non-empty. Every forecast and schedule is separately checksummed; score commands verify commitments before reading same-origin labels.

## Interpretation limits

- July–September was opened in D2; reruns are post-hoc robustness only.
- May–June is development and includes the period used to develop UAS-Q; no independent validation claim is permitted.
- The daily reset design does not charge the 23:00→00:00 transition. Churn is not dispatch cost, and observed pickups are not unmet demand.
- Results from these dates do not establish causal effects, calibrated probabilities, or long-run operating performance.
- Report actual eligible/scored dates, failed or uncertified solves, and `NA` metrics. Do not remove a slow or unfavorable valid run.
