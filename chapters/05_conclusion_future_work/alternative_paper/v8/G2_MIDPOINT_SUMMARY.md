# G2 Midpoint Summary — V8 FCDS

**Evidence status:** Every OpLoss-DRO result on HVFHV and Yellow Benchmark (2026-07-01–2026-09-30) below is **Exploratory / Post-hoc**, not independently confirmatory. Frozen protocol SHA-256: f26b9dd91ce36cb8bb3c994ef01f51439f3e1f83daafc9633f0ea60d210e427f; tag v8-protocol-frozen points to commit 2e4625e. The runner verified both before reloading checkpoints. No threshold was changed.

## Completeness and solver status

- g2_master_results.csv: 22 rows = 8 HVFHV matched + 8 Yellow matched + 6 Yellow zero-shot.
- g2_holm8_contrasts.csv: 8 rows, one global Holm-8 family. The sigma-Hysteresis contrast uses IUT max(p_Cov-sup, p_D-NI).
- g2_outer_bound_audit.csv: 8,464 hour-days = 4 policies × 2 services × 92 days × 23 transition hours. g2_ni_headroom_and_meta.json records protocol hash/tag and NI summary.
- The three remaining zero-shot policies completed 92/92 days: Error-DRO (median/max T_comp 11.92/52.40 s, max g_opt 1.00e-15), sigma-Hysteresis (0.0077/0.0160 s, gap 0), OpLoss-DRO (12.75/42.00 s, max gap 7.13e-16); each had zero timeout/fallback days. All results carry Exploratory / Post-hoc.
- Units: B_sw and target are swaps/day; mean swaps/day is s-bar; symmetric_difference_churn = 2 s-bar; T_comp is seconds; g_opt is solver gap. These quantities are distinct.

## Per-service matched-churn results

| Service | Policy | Mean swaps/day | Symmetric difference/day | Coverage (%) | Mean D_d | Certified / timed out | Matched to target and pair? |
|---|---|---:|---:|---:|---:|---:|---|
| HVFHV | OpLoss-DRO | 25.935 | 51.870 | 14.0595 | 8.5860 | 92 / 0 | No (28±1 target; drift −2.065) |
| HVFHV | Error-DRO | 25.935 | 51.870 | 14.0626 | 10.0449 | 92 / 0 | No (target drift; pair difference 0) |
| HVFHV | MCF-ConstCost | 26.239 | 52.478 | 14.0649 | 12.1300 | 92 / 0 | No (target drift) |
| HVFHV | MCF-PureDiagL1 | 25.870 | 51.739 | 14.0642 | 10.8842 | 92 / 0 | No (target drift) |
| HVFHV | sigma-Hysteresis | 24.217 | 48.435 | 13.9804 | 5.0945 | 92 / 0 | No (target drift) |
| Yellow | OpLoss-DRO | 28.163 | 56.326 | 37.7860 | 5.8979 | 92 / 0 | Yes |
| Yellow | Error-DRO | 28.804 | 57.609 | 37.7940 | 6.7533 | 92 / 0 | Yes |
| Yellow | MCF-ConstCost | 28.348 | 56.696 | 37.8039 | 7.6791 | 92 / 0 | Yes |
| Yellow | MCF-PureDiagL1 | 28.424 | 56.848 | 37.7959 | 7.1942 | 92 / 0 | Yes |
| Yellow | sigma-Hysteresis | 28.022 | 56.043 | 37.5549 | 4.0789 | 92 / 0 | Yes |

OpLoss-b0 is not a solver-certified full-sample comparison: HVFHV 14/92 and Yellow 19/92 certified, with 78 and 73 timeouts; no fallback activated. Max gaps were 0.01595 and 0.01126, above 1e-8; max T_comp was 123.42 s and 120.27 s. Keep these as incomplete/uncertified diagnostics.

## Holm-8 family and sensitivity

All mean differences are D_OpLoss − D_opponent; negative favors OpLoss-DRO. Primary one-sided MBB-7 p-values use days 1..91 (13×7 + day 92 separate). p_holm4_descriptive_only has no decision role.

| Service | Rival | Mean ΔD | tau_srv (5%) | Practical | p_Holm,8 | b=5 | b=10 | b=14 | 1..92 | 2..92 | Sign-flip 13w | p_holm4 descriptive | Matched? |
|---|---|---:|---:|:---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| HVFHV | Error-DRO | −1.4916 | 0.5761 | Yes | 0.0009 | 0.0001 | 0.0001 | 0.0002 | 0.0005 | 0.0002 | 0.004150 | 0.0006 | No |
| HVFHV | MCF-ConstCost | −3.5456 | 0.5761 | Yes | 0.0008 | 0.0001 | 0.0001 | 0.0001 | 0.0001 | 0.0001 | 0.000732 | 0.0004 | No |
| HVFHV | MCF-PureDiagL1 | −2.3531 | 0.5761 | Yes | 0.0008 | 0.0001 | 0.0001 | 0.0001 | 0.0001 | 0.0001 | 0.000488 | 0.0004 | No |
| HVFHV | sigma-Hysteresis (IUT) | +3.4998 | 0.5761 | No | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.000244 | 1.0000 | No |
| Yellow | Error-DRO | −0.8404 | 0.2729 | Yes | 0.0008 | 0.0001 | 0.0001 | 0.0001 | 0.0001 | 0.0001 | 0.000977 | 0.0004 | Yes |
| Yellow | MCF-ConstCost | −1.7587 | 0.2729 | Yes | 0.0008 | 0.0001 | 0.0001 | 0.0001 | 0.0001 | 0.0001 | 0.000244 | 0.0004 | Yes |
| Yellow | MCF-PureDiagL1 | −1.3168 | 0.2729 | Yes | 0.0008 | 0.0001 | 0.0001 | 0.0001 | 0.0001 | 0.0001 | 0.000244 | 0.0004 | Yes |
| Yellow | sigma-Hysteresis (IUT) | +1.7793 | 0.2729 | No | 1.0000 | 0.9998 | 0.9999 | 1.0000 | 0.9998 | 0.9999 | 0.003174 | 0.9991 | Yes |

### Door decisions

- **Door 1 — three full-horizon rivals:** **FAIL for HVFHV**. Each rival meets Holm-8 and the 5% practical reduction, but all matched-churn flags are 0 and 20% coverage NI vs Nominal fails. **PASS for Yellow matched service**: each rival has p_Holm,8=0.0008, meets the practical threshold, has matched_confirmatory=1, and 20% NI vs Nominal passes.
- NI vs Nominal: HVFHV H_srv_tuning=0.021343 pp, H_srv_bench=0.022929 pp, 20% margin delta=0.004269 pp; lower one-sided bound −0.006461 pp, p_NI=0.1303, fail. Yellow H_srv_tuning=0.168098 pp, H_srv_bench=0.157952 pp, delta=0.033620 pp; lower bound −0.022579 pp, p_NI=0.00230, pass.
- **Door 2 — sigma-Hysteresis IUT:** **FAIL for both services**. Holm-8 IUT p-values are 1.0000 for both. Coverage superiority p-values are 0.0001, but downside NI p-values are 1.0000 HVFHV and 0.9991 Yellow, so the IUT fails.

## Zero-shot transfer: HVFHV Tuning parameters → Yellow Benchmark

Exploratory/post-hoc transfer results; parameters were transferred unchanged. No zero-shot inference family replaces the matched Holm-8 family.

| Policy | Mean swaps/day | Symmetric difference/day | Coverage (%) | Mean D_d | Certified / timed out | Median / max T_comp (s) | Max g_opt |
|---|---:|---:|---:|---:|---:|---:|---:|
| MCF-ConstCost | 25.217 | 50.435 | 37.7920 | 6.4660 | 92 / 0 | 0.926 / 1.360 | 0 |
| MCF-PureDiagL1 | 26.293 | 52.587 | 37.7800 | 6.1380 | 92 / 0 | 1.312 / 1.641 | 0 |
| Error-DRO | 26.674 | 53.348 | 37.7700 | 6.1942 | 92 / 0 | 11.924 / 52.398 | 1.00e-15 |
| OpLoss-b0 | 29.859 | 59.717 | 37.6433 | 3.0695 | 19 / 73 | 120.163 / 120.273 | 0.01126 |
| sigma-Hysteresis | 25.370 | 50.739 | 37.4581 | 2.6437 | 92 / 0 | 0.0077 / 0.0160 | 0 |
| OpLoss-DRO | 26.620 | 53.239 | 37.7676 | 5.4031 | 92 / 0 | 12.746 / 41.998 | 7.13e-16 |

## Outer-bound audit: y≥0 vs R^Z

Each policy/service has 2,116 hour-days (92×23). Infeasible means rho<rho_min; count these separately and exclude them from the gap mean. gap_unrest_minus_rest_lb is averaged only for feasible rows and remains a lower-bound gap, not an exact restricted DRO value.

| Service | Policy | rho | Infeasible rho<rho_min | Feasible | Mean gap among feasible only | Feasible label |
|---|---|---:|---:|---:|---:|---|
| HVFHV | OpLoss-b0 | 0 | 2,116 | 0 | n/a | none |
| HVFHV | OpLoss-DRO | 1/3 | 2,113 | 3 | 31.7079 (n=3) | feasible_lower_bound |
| Yellow | OpLoss-b0 | 0 | 2,116 | 0 | n/a | none |
| Yellow | OpLoss-DRO | 1/3 | 2,116 | 0 | n/a | none |

No infeasible row is folded into the means. The projection-bound label is a lower bound, not an exact restricted-vs-unrestricted gap. OpLoss-b0 at rho=0 is infeasible on all hour-days and its schedule churn is about 29.84 swaps/day, so it does not hit frozen s_target=28 and is not a valid matched-churn operating point.

## Non-NYC gate and G3 recommendation

**NON_NYC_GATE = PASS (London Santander Cycles)**: the supplied gate audit found 24 public 2025 CSV files with HTTP 200/206. Any later ETL must deduplicate boundary rows by the Number column and handle BST/GMT transitions. The gate is data availability only; no London policy experiment has been run.

**G3 recommendation:** retain the paper’s default spine as **C1+C2**. Keep C3/OpLoss-DRO explicitly exploratory/post-hoc: Door 1 passes only on Yellow, HVFHV fails matched-churn and NI, and Door 2 fails on both services. If C3 remains a central contribution, require a separately designed, independently frozen confirmatory study on non-NYC data; London data availability alone is not that evidence.
