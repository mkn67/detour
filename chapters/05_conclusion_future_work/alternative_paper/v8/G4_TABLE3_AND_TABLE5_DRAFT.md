# G4 Table 3 and Table 5 Draft — NYC Q3/2025 Transfer and C2 Regimes

**Status:** partial execution draft. This file reports the completed F2-R8 / no-`B_sw` analyses and marks unrun G4 components explicitly. It is not a confirmatory claim and does not combine NYC with a non-NYC dataset.

## Freeze and data provenance

- Frozen protocol SHA-256: `f26b9dd91ce36cb8bb3c994ef01f51439f3e1f83daafc9633f0ea60d210e427f`.
- Holdout boundary tag: `v8-holdout-q3-2025-frozen` at commit `cf7bb94d73f40624543900ea6802b2ba0c0fca9f`.
- The runner was subsequently optimized without changing the frozen protocol or thresholds; final runner commits are `f1efba1` (TU-LP exact-integrality check) and `00508d6` (DuckDB ETL cache).
- NYC TLC raw inputs: 18 Parquet files, Jan–Sep 2025; checksums are recorded in `data/raw_tlc_2025/download_manifest.json`. Q3 contains 92 complete daily panels for each service.
- `cbd_congestion_fee` is present in Yellow and HVFHV September 2025 schemas. The hourly panel uses pickup timestamp and `PULocationID`; it counts trips and does not use the fee column. The counts remain vendor-reported TLC records.
- Forecast and residual information in the executed results is F2-R8 only: forecast lags 14, 21, 28, 35 days; residual bank has 28 historical whole-day vectors with the R8 cutoff `s + 8 <= d`. Each scenario retains the same-hour cross-sectional dependence across the 263 TLC zones.

## Table 3 draft — descriptive temporal transfer

Means are over all 92 Q3 days. The 2026 column is the corresponding matched-per-service row from G2 and is included as descriptive context only. V8 G2 OpLoss-DRO results remain `Exploratory / Post-hoc`.

| Service | Policy | Q3/2025 coverage % | Q3/2025 `D_d` | Q3/2025 swaps/day | 2026 coverage % | 2026 `D_d` | 2026 swaps/day |
|---|---|---:|---:|---:|---:|---:|---:|
| HVFHV | Greedy Cap-2 | 14.7365 | 12.9986 | 35.935 | 14.0363 | 14.7112 | 36.467 |
| HVFHV | 24h Full-Horizon | 14.7577 | 15.0052 | 35.880 | 14.0592 | 16.0345 | 35.783 |
| HVFHV | MCF-ConstCost | 14.7592 | 10.8563 | 26.293 | 14.0649 | 12.1300 | 26.239 |
| HVFHV | MCF-PureDiagL1 | 14.7603 | 10.2363 | 26.261 | 14.0642 | 10.8842 | 25.870 |
| Yellow | Greedy Cap-2 | 37.7286 | 7.5813 | 35.859 | 37.6384 | 8.5477 | 37.043 |
| Yellow | 24h Full-Horizon | 37.8411 | 8.8039 | 35.652 | 37.7964 | 9.6087 | 36.413 |
| Yellow | MCF-ConstCost | 37.8467 | 6.6233 | 27.848 | 37.8039 | 7.6790 | 28.348 |
| Yellow | MCF-PureDiagL1 | 37.8556 | 5.8932 | 27.815 | 37.7960 | 7.1940 | 28.424 |

Across these four C1+C2 policies, the broad coverage ordering and the lower churn of fixed/diagonal switching-cost policies are directionally consistent between 2025 and 2026. The absolute service levels differ by year. This is descriptive; this run did not execute the locked F1/F2/F4 Estimand-1-versus-2 analysis or a Holm family for Q3 transfer.

## Table 5 draft — ceteris-paribus lookahead regimes

Primary slice `K=10, c=2`, `B_sw = infinity`, 1..91 days, paired daily MBB with `b=7` (`metrics_v8.py`, 10,000 resamples, seed 20261221). Contrast is 24h full-horizon MCF minus 1h myopic. Positive `D_d` means worse downside; positive coverage means better coverage.

| Service | Δ coverage (pp) | MBB 95% CI | one-sided `p_gt0` | Δ `D_d` | MBB 95% CI | one-sided `p_lt0` |
|---|---:|---:|---:|---:|---:|---:|
| HVFHV | +0.0217 | [0.0153, 0.0276] | 0.0001 | +2.0024 | [1.2508, 2.8357] | 1.0000 |
| Yellow | +0.1135 | [0.0912, 0.1336] | 0.0001 | +1.2384 | [0.9016, 1.6140] | 1.0000 |

For this slice, full-horizon optimization raises coverage and also raises `D_d`; it does not dominate myopic selection on both outcomes. The `1..92` and `2..92` sensitivities retain the same signs. MBB block-length sensitivities `b ∈ {5,10,14}` and supplementary 13-week sign-flip results are in `g4_c2_mbb_sensitivity.csv` and `g4_c2_signflip_13w.csv`. These exploratory C2 contrasts are not Holm-adjusted.

The complete `K ∈ {5,10,15} × c ∈ {1,2,3}` results contain 3,312 policy-day rows (2 services × 92 days × 9 configurations × 2 policies) in `g4_c2_regimes_recomputed.csv`. The realized daily `B_sw` is reported in swaps/day; `symmetric_difference_churn` is separately reported as `2 × B_sw` for these daily schedules. In this grid `B_sw` is unbounded as a constraint; this is not the same thing as a zero realized swap count.

## Solver and scaling notes

- Exact no-`B_sw` schedules are obtained from the network-flow LP relaxation and rounded only after verifying maximum integrality distance `≤ 1e-7`; this relies on the G0 TU guarantee. This is a numerical LP implementation of the exact integral subclass, not a claim of exact arithmetic.
- In the 92-day Q3 outputs, `g_opt` is not applicable to the LP rows and is left blank; LP optimal status and the TU integrality check are reported separately. `T_comp_s` is recorded separately. For K=10,c=2, full-horizon median/P95/max runtime is 0.132/0.141/0.178 s on HVFHV and 0.135/0.164/0.197 s on Yellow. Greedy median is about 0.004 s/day.
- Controlled scale checks were run on 8 evenly spaced Q3 dates per service at `s ∈ {0.05,0.2,1,5}`, scaling `(y, y_hat, e_add, sigma_hat)` together. PureDiagL1 schedules matched the scale-1 schedule in all 64 comparisons. Zero-fee full-horizon schedules matched in 62/64 comparisons; the two differences are degenerate LP tie selections, so schedule identity is not used as an invariance proof. With fixed `gamma` held unchanged, ConstCost schedules changed in 48/64 comparisons, as expected for a fixed fee outside the common scale.

## G4 items not executed in this draft

- F1/F4 forecast/scenario generation and the requested F1/F2/F4 Estimand 1 vs. 2 analysis on finite `B_sw` (including `T_comp`/`g_opt` for both estimands).
- Full 1D `(lambda,beta,M)` slices and their regime map.
- London Santander Cycles H3 res-7/res-8 stress test. The data-availability gate is `PASS`, but this draft does not claim an ETL, DST-normalized panel, or cross-domain result.

Therefore these files are interim evidence, not completion of G4: `g4_slices_1d.csv` is empty, and the scale check is a sampled numerical audit. No C3 result from NYC is promoted to a main-paper claim.
