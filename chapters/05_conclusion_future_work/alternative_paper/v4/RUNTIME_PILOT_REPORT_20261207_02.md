# Runtime Pilot Report — `runtime_pilot_20261207_02`

## Gate outcome

**Conditional pass to the full 3A grid.** The pilot exercised July 1–7, 2026 on inputs previously opened in D2; all D2 pilot findings below are post-hoc robustness evidence, not holdout validation.

- Forecasts: F1-R8-lag14, F2-R8, and F4-R8 were available on **7/7** dates. The F4 training cutoff and no-future-label tests passed.
- 3A: **7/7** schedule origins committed; nominal MILP was certified on **7/7**; UAS-Q had eligible PIT residual history on **7/7**.
- 3B: all three forecast models were available on **7/7**; nominal MILP was certified for each model/origin (**21/21**); actual-label constrained oracle was certified on **7/7**.
- Target labels were accessed only by the separate score command, after forecast and schedule commitments passed hash verification.
- Forecast build: **26.93 s**. 3A schedule generation: **16.40 s**. 3B schedule generation: **22.15 s**. Nominal MILP median runtime by forecast model was 0.93–1.09 s per origin; greedy median runtime was about 0.0024 s. These are pilot timings, not a production-scale performance claim.
- Pilot output and per-origin metrics: [`runtime_pilot_20261207_02`](../../../../data/benchmarks/alternative_pickup_hotspots/v4/runtime_pilot_20261207_02/). Commitments are under `forecast_cache/d2/forecast_commitment.json`, `3a/k10_cap2/schedule_commitment.json`, and `3b/schedule_commitment.json`.

The initial run `runtime_pilot_20261207_01` stopped before schedule commitment because the code-hash inventory pointed to the wrong shared `decision.py` path. It is retained as a failed, **unscored** attempt with [`FAILED_ATTEMPT.json`](../../../../data/benchmarks/alternative_pickup_hotspots/v4/runtime_pilot_20261207_01/FAILED_ATTEMPT.json); its partial forecasts are not eligible for scoring.

The first full-grid attempt, `robustness_20261207_01`, also stopped before any schedules were committed. The initial implementation tried to replay F2 from the sparse scored-residual file, which does not contain every historical feature date. The R8 manifest-verified raw Jan–May and June panels were then used instead; all **61/61** May–June F2-R8 forecasts replayed exactly (maximum absolute difference `0.0`). The failed attempt and its two partial, unscored forecast files remain documented in [`FAILED_ATTEMPT.json`](../../../../data/benchmarks/alternative_pickup_hotspots/v4/robustness_20261207_01/FAILED_ATTEMPT.json).

## Pilot observations

The seven-day pilot is descriptive and too small to establish a stable policy ranking.

| Forecast | Global WAPE mean | Boundary-rank 8–13 WAPE mean |
|---|---:|---:|
| F1-R8-lag14 | 0.2070 | 0.2201 |
| F2-R8 | 0.1985 | 0.2162 |
| F4-R8 | 0.1985 | 0.2083 |

Under 3B's common K=10, cap=2, F2-initialization, and matched daily budget, the mean nominal-minus-greedy coverage difference was +0.143 percentage points for F1, +0.034 pp for F2, and +0.029 pp for F4. The per-origin minima were respectively −0.0005, −0.0273, and −0.0204 pp; therefore the pilot does not show uniform daily gains.

In the K=10/Cap=2 3A cell, mean observed coverage was 13.49% for Greedy, 13.53% for nominal MILP, and 13.46% for UAS-Q. Mean realized churn was 35.14, 34.29, and 26.14 additions respectively. UAS-Q used less churn in these pilot days; it is **not** an equal-churn comparison and is not evidence of calibration or superiority.

## Decision

Proceed with the frozen full 3A grid because the pilot established usable inputs, schedule feasibility, and solver certification, with sub-second median nominal solves on this sample. Preserve all valid slow/uncertified outcomes in the full run and report them as `NA` where no certified schedule exists. No numerical threshold has been changed in response to the pilot.
