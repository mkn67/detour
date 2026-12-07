# V4 Full-Grid Results — 07/12/2026

## Status and scope

This report records the full V4 3A/3B execution against the protocol frozen at
[`ROBUSTNESS_PROTOCOL_20261207_01.md`](ROBUSTNESS_PROTOCOL_20261207_01.md).
It does not modify V2 results, the V3 protocol, or the Stage D freeze.

- **3A:** `K ∈ {5, 10, 15} × cap ∈ {1, 2, 3}`, F2-R8, May–June development and July–September post-hoc D2.
- **3B:** F1-R8-lag14, F2-R8 and F4-R8, matched K=10/cap=2/init/budget, on the same 61 development and 92 D2 origins.
- May–June has already been viewed during development. July–September labels were also opened before these V4 runs. D2 is therefore post-hoc robustness, not a new holdout or confirmatory evaluation.
- V4 run IDs are kept separate: 3A at `robustness_20261207_02`, 3B at `robustness_20261207_03`. The latter separation preserves the 3A forecast-commitment hashes when F4 forecasts are added.

## Execution and integrity checks

| Experiment | Schedule/forecast coverage | Solver evidence | Scoring evidence |
|---|---:|---|---|
| 3A development | 9/9 cells × 61 origins | 549/549 nominal MILPs certified | 1,281/1,281 metric rows `OK`; zero target exclusions |
| 3A D2 | 9/9 cells × 92 origins | 828/828 nominal MILPs certified | 1,932/1,932 metric rows `OK`; zero target exclusions |
| 3B development | 61/61 origins; all 3 forecast models committed | 61/61 hindsight oracles certified; all per-origin model schedules committed | 366/366 metric rows `OK`; zero target exclusions |
| 3B D2 | 92/92 origins; all 3 forecast models committed | 92/92 hindsight oracles certified; all per-origin model schedules committed | 552/552 metric rows `OK`; zero target exclusions |

F4 is walk-forward and the committed forecast manifest records its R8 cutoff:
training labels are limited to `D−8` inclusive (latest source timestamp precedes
the cutoff), with no future-label use. F1 is explicitly `F1-R8-lag14`, not the
legacy D−7 version. Forecast, schedule, input and code hashes are stored in the
run manifests. The scoring commands verify committed schedule hashes before
scoring and fail closed on unavailable or uncertified policy/oracle outputs.

## 3A — K × cap results

The table gives paired **Nominal MILP minus matching Greedy Cap-c** realized
coverage in percentage points. Ranges are the observed per-origin min–max, not
confidence intervals. “Positive” counts origins where Nominal was higher.

| Period | K | Cap | Mean Δ pp | Median Δ pp | Min–max Δ pp | Positive / negative / tie |
|---|---:|---:|---:|---:|---:|---:|
| Dev | 5 | 1 | +0.0502 | +0.0382 | [−0.0616, +0.1953] | 53 / 8 / 0 of 61 |
| Dev | 5 | 2 | −0.0017 | 0.0000 | [−0.0608, +0.0275] | 15 / 15 / 31 of 61 |
| Dev | 5 | 3 | +0.0002 | 0.0000 | [−0.0177, +0.0405] | 6 / 5 / 50 of 61 |
| Dev | 10 | 1 | +0.2060 | +0.2028 | [−0.1144, +0.4555] | 60 / 1 / 0 of 61 |
| Dev | 10 | 2 | +0.0213 | +0.0201 | [−0.1131, +0.1427] | 46 / 14 / 1 of 61 |
| Dev | 10 | 3 | +0.0046 | +0.0023 | [−0.0566, +0.0436] | 38 / 9 / 14 of 61 |
| Dev | 15 | 1 | +0.3172 | +0.3196 | [−0.0983, +0.8664] | 60 / 1 / 0 of 61 |
| Dev | 15 | 2 | +0.0695 | +0.0804 | [−0.3799, +0.2252] | 55 / 6 / 0 of 61 |
| Dev | 15 | 3 | +0.0067 | +0.0064 | [−0.0642, +0.0687] | 35 / 23 / 3 of 61 |
| D2 post-hoc | 5 | 1 | +0.0510 | +0.0522 | [−0.1102, +0.2096] | 79 / 13 / 0 of 92 |
| D2 post-hoc | 5 | 2 | +0.0028 | 0.0000 | [−0.0257, +0.0338] | 31 / 18 / 43 of 92 |
| D2 post-hoc | 5 | 3 | +0.0005 | 0.0000 | [−0.0072, +0.0314] | 6 / 5 / 81 of 92 |
| D2 post-hoc | 10 | 1 | +0.1767 | +0.1652 | [−0.1522, +0.4365] | 89 / 3 / 0 of 92 |
| D2 post-hoc | 10 | 2 | +0.0219 | +0.0191 | [−0.0570, +0.1105] | 71 / 21 / 0 of 92 |
| D2 post-hoc | 10 | 3 | +0.0046 | 0.0000 | [−0.0197, +0.0510] | 38 / 27 / 27 of 92 |
| D2 post-hoc | 15 | 1 | +0.2842 | +0.2430 | [−0.0384, +1.0159] | 89 / 3 / 0 of 92 |
| D2 post-hoc | 15 | 2 | +0.0611 | +0.0533 | [−0.0603, +0.2429] | 78 / 14 / 0 of 92 |
| D2 post-hoc | 15 | 3 | +0.0112 | +0.0081 | [−0.0613, +0.0776] | 57 / 33 / 2 of 92 |

The descriptive pattern is consistent across the two periods: Nominal’s
coverage advantage is largest at cap 1, smaller at cap 2, and close to zero at
cap 3. This does not select a new K/cap setting; the design is descriptive,
has no multiplicity-adjusted inference, and D2 is post-hoc.

### UAS-Q against the Greedy cap curve

At K=10, UAS-Q’s average churn is lower than matching Greedy at all three caps,
but its mean coverage is also lower:

| Period | Cap | Greedy mean churn | UAS-Q mean churn | UAS-Q − Greedy mean coverage |
|---|---:|---:|---:|---:|
| Dev | 1 | 22.15 | 20.08 | −0.0336 pp |
| Dev | 2 | 37.08 | 28.75 | −0.0420 pp |
| Dev | 3 | 42.66 | 30.70 | −0.0347 pp |
| D2 post-hoc | 1 | 21.95 | 19.61 | −0.0606 pp |
| D2 post-hoc | 2 | 36.47 | 27.15 | −0.0882 pp |
| D2 post-hoc | 3 | 41.52 | 28.60 | −0.0851 pp |

An exact per-origin churn match is sparse: among all 9 UAS-Q-cap versus
Greedy-cap pairings, only 7/549 development comparisons and 11/828 D2
comparisons have exactly equal churn; none of the cap-2 or cap-3 same-cap
comparisons match. These discrete samples do not establish that UAS-Q lies
outside the Greedy Cap 1–3 curve at equivalent churn. No interpolation or
post-hoc churn tolerance was introduced.

## 3B — forecast error and matched-budget policy results

Forecast WAPE is reported as mean (median; min–max) across common origins.
Boundary WAPE uses F2’s hourly forecast ranks 8–13 and the same mask for all
three forecast models.

| Period | Forecast | Global WAPE | Boundary-rank 8–13 WAPE |
|---|---|---:|---:|
| Dev, n=61 | F1-R8-lag14 | 16.50% (15.81%; 10.81–38.29%) | 16.11% (15.08%; 8.51–49.41%) |
| Dev, n=61 | F2-R8 | 13.72% (12.93%; 10.03–37.30%) | 13.33% (12.19%; 7.95–45.50%) |
| Dev, n=61 | F4-R8 | 14.02% (13.03%; 10.28–36.32%) | 13.38% (12.33%; 8.38–42.07%) |
| D2 post-hoc, n=92 | F1-R8-lag14 | 17.15% (16.13%; 12.04–33.97%) | 16.31% (15.26%; 9.70–35.83%) |
| D2 post-hoc, n=92 | F2-R8 | 14.73% (13.86%; 9.83–33.50%) | 14.20% (13.23%; 7.19–35.73%) |
| D2 post-hoc, n=92 | F4-R8 | 14.78% (13.91%; 10.24–32.76%) | 14.06% (13.17%; 7.51–33.76%) |

F2 has the lowest mean global and boundary WAPE in development. On D2,
F2 has slightly lower global WAPE, while F4 has slightly lower boundary WAPE.
The paired mean F4−F2 differences are +0.302 pp global / +0.050 pp boundary
in development and +0.051 pp global / −0.143 pp boundary on D2. F4 is therefore
near F2 and not consistently better; no model ranking is claimed beyond these
descriptive means.

Nominal-minus-Greedy coverage, mean (median; min–max), and matched-origin sign
counts:

| Period | Forecast | Coverage Δ pp | Positive / negative / tie |
|---|---|---:|---:|
| Dev | F1-R8-lag14 | +0.0876 (+0.0664; −0.1556–+0.8340) | 49 / 12 / 0 of 61 |
| Dev | F2-R8 | +0.0213 (+0.0201; −0.1131–+0.1427) | 46 / 14 / 1 of 61 |
| Dev | F4-R8 | +0.0270 (+0.0293; −0.1065–+0.1665) | 44 / 16 / 1 of 61 |
| D2 post-hoc | F1-R8-lag14 | +0.1232 (+0.1022; −0.1841–+0.7735) | 74 / 18 / 0 of 92 |
| D2 post-hoc | F2-R8 | +0.0219 (+0.0191; −0.0570–+0.1105) | 71 / 21 / 0 of 92 |
| D2 post-hoc | F4-R8 | +0.0219 (+0.0190; −0.1049–+0.2034) | 66 / 25 / 1 of 92 |

The mean constrained regret (percentage points) is lower for Nominal than
Greedy under each forecast: F2 is 0.3724 vs 0.3938 in development and 0.4250
vs 0.4470 on D2; F4 is 0.3887 vs 0.4157 and 0.4305 vs 0.4525. The reduction
is small for F2/F4. Nominal also has a higher mean share of negative-gain
hourly transitions than Greedy under F2/F4 (development: 25.45% vs 21.53% for
F2 and 26.44% vs 21.31% for F4; D2: 25.61% vs 23.02% and 25.66% vs 22.97%).
Thus mean coverage/regret does not imply uniformly safer switching. Daily
coverage lower tails, regret p90/max, negative-gain magnitudes, and solver
runtime are in the derived tables and per-origin metrics.

## Interpretation and gates

- **3A gate:** execution and data-integrity checks pass. The result supports
  describing a K×cap sensitivity pattern, not a statistically established
  effect or a new algorithm.
- **3B gate:** execution, R8 availability, matched-origin and solver checks
  pass. F2 remains the practical reference among these three on global WAPE;
  the F4 boundary exception on D2 is descriptive and post-hoc.
- **UAS-Q:** do not select as a primary method. Lower churn is accompanied by
  lower mean coverage, and the exact-churn support is too sparse to claim an
  advantage at equal churn. Retain only as an exploratory comparator if useful.
- **Method choice:** retain the existing Nominal MILP/P4 as the policy under
  evaluation and Greedy Cap-2 as the primary comparator. V2 remains the empirical
  contribution; these runs do not establish method novelty.
- **Statistical status:** no confidence intervals, confirmatory tests, or
  practical-significance threshold were added after seeing results. Per-origin
  ranges are not uncertainty intervals. May–June is development; D2 is
  post-hoc, not an independent holdout.
- **Operational boundary:** pickup coverage is based on observed records, not
  unmet demand. Churn resets daily and omits the 23:00→00:00 transition.

## Reproducibility artifacts

- 3A manifests, schedules, per-cell metrics, summaries and solver diagnostics:
  `data/benchmarks/alternative_pickup_hotspots/v4/robustness_20261207_02/`
- 3B forecast manifests, schedules, forecast errors, per-origin metrics,
  summaries and solver diagnostics:
  `data/benchmarks/alternative_pickup_hotspots/v4/robustness_20261207_03/`
- Derived tables and input/output SHA-256 manifest:
  `data/benchmarks/alternative_pickup_hotspots/v4/robustness_20261207_03/analysis/`
- Summary code:
  `scripts/chapter_05/alternative_paper/v4/summarize_v4_robustness.py`
- Experiment runner and forecast implementation:
  `scripts/chapter_05/alternative_paper/v4/run_v4_robustness.py`,
  `scripts/chapter_05/alternative_paper/v4/r8_forecast_grid.py`

