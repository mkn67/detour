# G4 Table 3 and Table 5 Draft — NYC Q3/2025 Transfer and C2 Regimes

**Status:** G4 execution complete for the frozen C1+C2 scope. Results are a retrospective structural transfer and one station-level cross-domain stress test; they are not a new confirmatory protocol or evidence for C3.

## Freeze and data provenance

- Frozen protocol SHA-256: `f26b9dd91ce36cb8bb3c994ef01f51439f3e1f83daafc9633f0ea60d210e427f`.
- Holdout boundary tag: `v8-holdout-q3-2025-frozen` at commit `cf7bb94d73f40624543900ea6802b2ba0c0fca9f`.
- The runner was subsequently optimized without changing the frozen protocol or thresholds; final runner commits are `f1efba1` (TU-LP exact-integrality check) and `00508d6` (DuckDB ETL cache).
- NYC TLC raw inputs: 18 Parquet files, Jan–Sep 2025; checksums are recorded in `data/raw_tlc_2025/download_manifest.json`. Q3 contains 92 complete daily panels for each service.
- `cbd_congestion_fee` is present in Yellow and HVFHV September 2025 schemas. The hourly panel uses pickup timestamp and `PULocationID`; it counts trips and does not use the fee column. The counts remain vendor-reported TLC records.
- Forecast and residual information in the executed results is F2-R8 only: forecast lags 14, 21, 28, 35 days; residual bank has 28 historical whole-day vectors with the R8 cutoff `s + 8 <= d`. Each scenario retains the same-hour cross-sectional dependence across the 263 TLC zones.

## Table 3 draft — descriptive temporal transfer

Coverage is the pooled ratio `100 × sum(selected_pickups) / sum(total_pickups)` over all 92 Q3 days, matching the 2026 `pooled_cov_pct` definition. `D_d` and swaps/day are means over those same 92 days. Table 5 inference uses 91 paired days (`1..91`); day 92 is kept for the `1..92` sensitivity, with `2..92` as the shifted sensitivity. The 2026 column is the corresponding matched-per-service row from G2 and is descriptive context only. V8 G2 OpLoss-DRO results remain `Exploratory / Post-hoc`.

| Service | Policy | Q3/2025 coverage % | Q3/2025 `D_d` | Q3/2025 swaps/day | 2026 coverage % | 2026 `D_d` | 2026 swaps/day |
|---|---|---:|---:|---:|---:|---:|---:|
| HVFHV | Greedy Cap-2 | 14.7210 | 12.9986 | 35.935 | 14.0363 | 14.7112 | 36.467 |
| HVFHV | 24h Full-Horizon | 14.7429 | 15.0052 | 35.880 | 14.0592 | 16.0345 | 35.783 |
| HVFHV | MCF-ConstCost | 14.7445 | 10.8563 | 26.293 | 14.0649 | 12.1300 | 26.239 |
| HVFHV | MCF-PureDiagL1 | 14.7453 | 10.2363 | 26.261 | 14.0642 | 10.8842 | 25.870 |
| Yellow | Greedy Cap-2 | 37.6987 | 7.5813 | 35.859 | 37.6384 | 8.5477 | 37.043 |
| Yellow | 24h Full-Horizon | 37.8144 | 8.8039 | 35.652 | 37.7964 | 9.6087 | 36.413 |
| Yellow | MCF-ConstCost | 37.8187 | 6.6233 | 27.848 | 37.8039 | 7.6790 | 28.348 |
| Yellow | MCF-PureDiagL1 | 37.8283 | 5.8932 | 27.815 | 37.7959 | 7.1942 | 28.424 |

Across these four C1+C2 policies, the broad coverage ordering and the lower churn of fixed/diagonal switching-cost policies are directionally consistent between 2025 and 2026. The absolute service levels differ by year. This is descriptive; this run did not execute the locked F1/F2/F4 Estimand-1-versus-2 analysis or a Holm family for Q3 transfer.

## Table 5 draft — ceteris-paribus lookahead regimes

Primary slice `K=10, c=2`, `B_sw = infinity`, 1..91 days, paired daily MBB with `b=7` (`metrics_v8.py`, 10,000 resamples, seed 20261221). Contrast is 24h full-horizon MCF minus 1h myopic. Positive `D_d` means worse downside; positive coverage means better coverage.

| Service | Δ coverage (pp) | MBB 95% CI | one-sided `p_gt0` | Δ `D_d` | MBB 95% CI | one-sided `p_lt0` |
|---|---:|---:|---:|---:|---:|---:|
| HVFHV | +0.0217 | [0.0153, 0.0276] | 0.0001 | +2.0024 | [1.2508, 2.8357] | 1.0000 |
| Yellow | +0.1135 | [0.0912, 0.1336] | 0.0001 | +1.2384 | [0.9016, 1.6140] | 1.0000 |

For this slice, full-horizon optimization raises coverage and also raises `D_d`; it does not dominate myopic selection on both outcomes. The `1..92` and `2..92` sensitivities retain the same signs. MBB block-length sensitivities `b ∈ {5,10,14}` and supplementary 13-week sign-flip results are in `g4_c2_mbb_sensitivity.csv` and `g4_c2_signflip_13w.csv`. These exploratory C2 contrasts are not Holm-adjusted.

The complete `K ∈ {5,10,15} × c ∈ {1,2,3}` results contain 3,312 policy-day rows (2 services × 92 days × 9 configurations × 2 policies) in `g4_c2_regimes_recomputed.csv`. The realized daily `B_sw` is reported in swaps/day; `symmetric_difference_churn` is separately reported as `2 × B_sw` for these daily schedules. In this grid `B_sw` is unbounded as a constraint; this is not the same thing as a zero realized swap count.

## F1/F2/F4 — finite daily `B_sw`, fixed common initial state

For each `(service, day)`, the initial state is the F2-R8 Top-10 set at hour 00 and is held fixed for every forecaster in both estimands. E1 uses the F2 Greedy Cap-2 daily swap budget for F1/F2/F4; E2 changes only the budget to the respective forecaster's Greedy Cap-2 budget computed with that same initial state. Initial-state hashes match for all 552 `(service,day,forecaster)` pairs. `B_sw` is swaps/day and separate from wall-clock `T_comp_s`.

| Service | Forecaster | WAPE % | E1 pooled cov % | E2 pooled cov % | E1 mean `D_d` | E2 mean `D_d` | E1 swaps/day | E2 swaps/day | Certified E1/E2 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| HVFHV | F1 | 17.2116 | 14.5503 | 14.5420 | 27.3502 | 28.8956 | 35.7935 | 40.2283 | 100% / 100% |
| HVFHV | F2 | 14.6239 | 14.7421 | 14.7421 | 14.6843 | 14.6843 | 35.4457 | 35.4457 | 100% / 100% |
| HVFHV | F4 | 14.6701 | 14.7386 | 14.7372 | 15.3029 | 15.5955 | 35.3043 | 36.0217 | 100% / 100% |
| Yellow | F1 | 27.7212 | 37.5215 | 37.4983 | 13.1148 | 14.5142 | 35.7826 | 39.4674 | 100% / 100% |
| Yellow | F2 | 24.5982 | 37.8188 | 37.8188 | 8.5737 | 8.5737 | 35.1957 | 35.1957 | 100% / 100% |
| Yellow | F4 | 25.5834 | 37.8026 | 37.7993 | 8.8483 | 9.1389 | 35.2065 | 36.0217 | 100% / 100% |

For `E2−E1`, paired MBB b=7 on days `1..91` gives (HVFHV F1) `ΔD=+1.5174` (95% CI `[0.6183,2.3273]`) and pooled coverage difference `−0.0081 pp` (CI `[-0.0131,-0.0025]`); (Yellow F1) `ΔD=+1.3655` (CI `[0.8203,1.9460]`) and coverage `−0.0262 pp` (CI `[-0.0441,-0.0080]`). F2 E1 and E2 are identical by construction because their reference and own budgets coincide. F4 contrasts are small and their MBB CIs cross zero for `D_d` and coverage on both services. Full b sensitivity, `1..92`, `2..92`, and 13-week sign-flip results are in `g4_f1_f2_f4_inference.csv`.

Finite-budget LP relaxation yielded fractional solutions on 89/1,104 daily policy rows; those were sent to HiGHS MILP and all certified with zero timeouts. The remaining 1,015 rows had integral LP optima, which certify their integer optimum by equality to the LP bound. MIP gaps are reported only for MILP rows; LP rows have `g_opt` blank.

## One-dimensional slices

`g4_slices_1d.csv` has 40 aggregate rows, each over 92 days: eight `gamma` values for ConstCost; eight `lambda_diag` values for PureDiagL1 with M=28; and M∈{7,14,28,42} at each service's frozen PureDiagL1 lambda. All use K=10,c=2 and `B_sw_constraint=infinity`. Pooled coverage, mean `D_d`, swaps/day, symmetric-difference churn, mean runtime, solver, and TU integrality flag are included. The beta hinge slice is omitted because this is the C1+C2 branch and would reintroduce C3.

## Leave-one-zone-out (`B_sw=infinity`)

Contribution zones were selected before deletion using the absolute Q3 sum of zone-level selected-pickup differences between 24h Full-Horizon and Greedy at K=10,c=2. Top-five lists are HVFHV `{170,129,231,68,61}` and Yellow `{142,48,239,170,263}`; Zone 231 and Zone 61 are included in both services even when outside the Yellow top five. For each deletion, F2-R8 is rebuilt from the reduced panel and both policies use the same new F2 initial state. `g4_leave_one_zone_out.csv` contains 24 service-zone-cap rows and MBB b=7 / b sensitivities in its paired inference field.

| Service | Removed zone | c | Δ pooled coverage (pp), FH−Greedy | Δ mean `D_d` |
|---|---:|---:|---:|---:|
| HVFHV | 231 | 1 | +0.1572 | +4.7491 |
| HVFHV | 231 | 2 | +0.0161 | +2.2160 |
| Yellow | 231 | 1 | +0.8741 | +4.9905 |
| Yellow | 231 | 2 | +0.1189 | +1.1616 |
| HVFHV | 61 | 1 | +0.1561 | +5.3133 |
| HVFHV | 61 | 2 | +0.0265 | +2.8374 |
| Yellow | 61 | 1 | +0.8693 | +4.9390 |
| Yellow | 61 | 2 | +0.1194 | +1.0685 |

Zone 231 removal reduces the Full-Horizon coverage advantage from +0.1572 to +0.0161 pp at HVFHV c=1→2; at Yellow it is +0.8741→+0.1189 pp. The corresponding `D_d` difference also falls as c increases. These are paired outcomes, not a claim that lookahead improves both endpoints.

## Ceteris-paribus lookahead with finite `B_sw`

Each date uses the same F2-R8, K, c, and F2-derived initial state for Greedy and Full-Horizon. The daily finite budget is exactly the reference Greedy Cap-c `B_sw`, so the comparison measures the combined horizon-plus-budget-allocation effect; it does not isolate c alone. Finite-budget LP rows are marked as integral-bound certificates when integral; 21 fractional LP rows went to MILP, all 368 Full-Horizon days certified, no timeouts, and MIP `g_opt≤1e-8`.

| Service | c | Mean reference `B_sw` | Δ pooled coverage (pp), FH−myopic | Δ mean `D_d` | MBB b=7 CI for daily Δcoverage (pp) | MBB b=7 CI for daily Δ`D_d` |
|---|---:|---:|---:|---:|---:|---:|
| HVFHV | 1 | 22.00 | +0.1556 | +5.0147 | [0.1368,0.1684] | [3.7812,6.3063] |
| HVFHV | 2 | 35.93 | +0.0210 | +1.6857 | [0.0148,0.0270] | [0.8963,2.5543] |
| Yellow | 1 | 22.17 | +0.8627 | +4.9518 | [0.7642,0.9551] | [3.7735,6.4621] |
| Yellow | 2 | 35.86 | +0.1201 | +0.9924 | [0.0974,0.1368] | [0.6808,1.3603] |

The complete daily output and inference rows (MBB b=7 on `1..91`, b∈{5,10,14}, windows `1..92` and `2..92`, and supplementary 13-week sign-flip) are in `g4_c2_finite_bsw_lookahead.csv`.

## Solver and scaling notes

- Exact no-`B_sw` schedules are obtained from the network-flow LP relaxation and rounded only after verifying maximum integrality distance `≤ 1e-7`; this relies on the G0 TU guarantee. This is a numerical LP implementation of the exact integral subclass, not a claim of exact arithmetic.
- In the 92-day Q3 outputs, `g_opt` is not applicable to the LP rows and is left blank; LP optimal status and the TU integrality check are reported separately. `T_comp_s` is recorded separately. For K=10,c=2, full-horizon median/P95/max runtime is 0.132/0.141/0.178 s on HVFHV and 0.135/0.164/0.197 s on Yellow. Greedy median is about 0.004 s/day.
- Controlled scale checks were run on 8 evenly spaced Q3 dates per service at `s ∈ {0.05,0.2,1,5}`, scaling `(y, y_hat, e_add, sigma_hat)` together. PureDiagL1 schedules matched the scale-1 schedule in all 64 comparisons. Zero-fee full-horizon schedules matched in 62/64 comparisons; the two differences are degenerate LP tie selections, so schedule identity is not used as an invariance proof. With fixed `gamma` held unchanged, ConstCost schedules changed in 48/64 comparisons, as expected for a fixed fee outside the common scale.

## London Santander Cycles status

The separate tag `v8-holdout-london-2025-frozen` at `1cc5ee6` was created before downloading/reading the London Q3 holdout. The 12 source files (417–428, Apr–Sep) were downloaded from the TfL usage-stats bucket. The CSVs contain 5,049,438 rows and the same number of unique `Number` keys, so the required global dedup pass removed 0 rows; this explicitly checked the 419/420 and 421/422 boundary pairs. Source timestamps were treated as Europe/London local wall time. The input begins 1 April and ends 30 September, so the March and October DST change dates are outside the ETL; all 92 Q3 dates were expanded to 24 wall-clock hours. No H3 coordinates were needed: `Start station number` provides the spatial units.

The station universe is frozen from stations with positive pickup activity before 1 July (810 IDs), avoiding use of the future station roster. A preliminary ETL pass accidentally treated zero-filled Q3 station rows as evidence that those stations were historically known; that pass was discarded and the holdout run repeated using only positive pre-Q3 activity. Q3 trips at the two IDs first observed during Q3 account for 0.1092% of full Q3 trips and are excluded from modeled coverage; all policy metrics use the same historical station universe. With zero-filled 24×810 daily panels, the station-level Q3 stress test gives:

| Policy | pooled coverage % | mean `D_d` | swaps/day | symmetric-difference churn/day | WAPE % |
|---|---:|---:|---:|---:|---:|
| Greedy Cap-2 | 6.0086 | 0.7604 | 45.9239 | 91.8478 | 71.8914 |
| 24h Full-Horizon | 6.5264 | 1.2845 | 45.9674 | 91.9348 | 71.8914 |
| MCF-PureDiagL1 (`lambda_diag=0.3`, zero-shot HVFHV) | 6.5326 | 1.1607 | 44.1413 | 88.2826 | 71.8914 |

The full-horizon objective raises coverage and `D_d` versus Greedy, while the zero-shot diagonal switching-cost policy raises pooled coverage and reduces churn slightly. This is a station-aggregation stress test, not an H3 res-7/res-8 analysis. Files are `data/benchmarks/alternative_pickup_hotspots/v8/g4_london_stress/london_2025_results.csv`, `london_2025_summary.json`, and `etl_audit.json`; attribution is `Powered by TfL Open Data`.

The scale check remains a sampled numerical audit. No C3 result from NYC is promoted to a main-paper claim.

