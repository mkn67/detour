# C3a — Calibration Report

## Metrics and status

| Metric | Independent-cell | Joint-day | Zone-shift | Scale21 |
|---|---:|---:|---:|---:|
| Boundary CRPS | 34.9475 | 35.0867 | 35.38 | 36.16 |
| Boundary 80% coverage | 80.48% | 70.48% | 79.72% | 65.44% |
| Boundary width | 156.5 | 123.3 | 158.0 | 114.5 |
| Boundary Brier | 0.2179 | 0.2228 | 0.2194 | 0.2327 |
| Daily coverage | 8.74% | 69.95% | 10.38% | 61.75% |
| Daily width | 4.965 | 79.356 | 8.957 | 69.176 |

## Interpretation

Joint-day has higher daily-total coverage and much wider intervals. Independent
cell has near-nominal boundary coverage but poor daily aggregate coverage.
Neither metric establishes calibration of the full joint distribution.
Energy score and variogram score are not independently replayed for CRPS and
dependence claims. The archive records CRPS only for the boundary comparison.

## Adequacy criteria

Before a future evaluation, candidates and practical thresholds must be frozen:

1. Boundary CRPS improvement measured in pickup/cell-hour, with paired origin
   analysis.
2. Boundary coverage tolerance and interval-width tolerance.
3. Daily aggregate coverage and width, reported separately.
4. Brier score for strict zone rank inversion.
5. Energy score or variogram score for a stated joint distribution only if
   replay and enough independent origins support it.
6. Cold-start/missing/clipping/failure rules.
7. A block bootstrap or other day-level uncertainty method validated for
   effective dependence.

No numerical adequacy threshold is invented from the current development
sample. The project does not have a defensible threshold or enough independent
holdout evidence to declare calibration.
