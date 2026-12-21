# PROTOCOL V8 — FROZEN (`v8-protocol-frozen`)

**Status:** Frozen from **Tuning only** (`2026-05-01..2026-06-30`, `n = 61` complete 24-hour days per service, pushdown filter `local_timestamp < '2026-07-01'`). `benchmark_or_q3_2025_read = false`.
**Evidence tier for NYC Benchmark (`2026-07-01..2026-09-30`):** **`Exploratory / Post-hoc`** (because `OpLoss-DRO` was designed after inspecting V5–V7 outputs on these NYC Benchmark sets; only an external unseen dataset qualifies as confirmatory).
**Source JSON:** [tuning_freeze_summary.json](file:///home/kedora/SEM5/Bigdata/detour/data/benchmarks/alternative_pickup_hotspots/v8/g2_tuning_freeze/tuning_freeze_summary.json) (grid: `tuning_grid.csv`).
**Metrics implementation:** [metrics_v8.py](file:///home/kedora/SEM5/Bigdata/detour/stable_topk/metrics_v8.py) (unit tests: `test_metrics_v8.py`, 6/6 PASS).

## 1. Locked Endpoints, Units, and Tie/Zero-Swap Rules

- **Cardinality & Constraints:** `K = 10`, hourly swap cap `c = 2`, daily switching budget `B_sw = b_sw(Greedy Cap-2)`, forecast `F2-R8` (lags 14, 21, 28, 35 days; residual bank cutoff `s + 8 <= d`, `M = 28` scenarios, purely additive residual `e_add = y - y_hat`; no M1/M2).
- **Exact transition units:** `s_t = sum_z add_{z,t} = sum_z remove_{z,t}` (`t = 1..23`); daily swaps `B_sw = sum_{t=1}^{23} s_t` (`swaps/day`); diagnostic `symmetric_difference_churn = 2 * s_t` (never mixed with `s_t`). Overnight `23:00_{d-1} -> 00:00_d` excluded; budget resets at `00:00`.
- **Separate solver notation:** `T_comp` = wall-clock solve time (s/day); `g_opt` = certified relative MIP gap (`<= 1e-8` for `certified=1`).
- **Primary endpoint:** `D_{d,srv}(x) = (1/23) * sum_{t=1}^{23} max(0, -y_{d,t}^T (x_{d,t} - x_{d,t-1}))`. Zero-swap hours have `loss = 0`; 0-swap days stay in `D_d`. Exact zero is `0.0` (no epsilon); negative transition iff `loss > 0`.
- **Secondary endpoints:** `D_active` (mean over active hours; `NA` for 0-swap days, count reported); pooled `Total Downside / Total Swaps` (`NA` if total swaps == 0); `Neg.%` (all-23 denominator and conditional active denominator); `CalRatio_err` and `CalRatio_op_vs_loss`.
- **Tie rule:** Ascending `zone_id` (`0..262`) identically across all policies.
- **Outer-bound audit (`y >= 0` vs `R^Z`):** Exact `rho_min` computed per `(service, day, hour t=1..23)` on same `(y_hat_t, res_t, sigma_t, dx_t, rho)` (`rho = 1/3` for `beta = 0.25`, `rho = 0` for `beta = 0`). All hour–days with `rho < rho_min` are counted separately and **excluded** from mean gap; feasible restricted values are labeled explicitly as `feasible_lower_bound` / `lower_bound_projection`.

## 2. Locked Tuning-Only Thresholds & Operating Points (`May–Jun 2026`, `n = 61`/service)

Churn target rule (exogenous to DRO): `s_target,srv = round(0.75 * mean_Tuning_swaps(Greedy Cap-2))`.
Grid screening used `active_top_n = 22, tlim = 12s, rel_gap = 1e-3` with monotone early-stop for hinge policies (`Error-DRO`, `OpLoss-b0`, `OpLoss-DRO`); every selected operating point was re-verified on **full 263 zones** (`active_top_n = None, rel_gap = 0.0, tlim = 90s`).

### 2.1 Service-level thresholds

| Quantity | HVFHV Tuning (`n=61`) | Yellow Tuning (`n=61`) | Rule |
| :--- | ---: | ---: | :--- |
| `Greedy Cap-2` mean swaps / Cov | 37.08 / 14.0588% | 37.23 / 38.2855% | Reference |
| `Nominal MILP` mean swaps / Cov | 36.20 / 14.0801% | 36.05 / 38.4536% | Reference |
| `s_target,srv` (swaps/day) | **28** | **28** | `round(0.75 * Greedy)` |
| `H_srv` (pp) = `Nom - Greedy` | **0.02134 pp** | **0.16810 pp** | Tuning headroom |
| `delta_cov_ni_pp_20pct` (pp) | **0.00427 pp** | **0.03362 pp** | `0.20 * H_srv` |
| `bestFH` competitor on Tuning | **Error-DRO** (`D=11.5225`) | **MCF-PureDiagL1** (`D=5.4576`) | Lowest `D_d` among 3 FH rivals |
| `tau_srv` (5% practical `D_d` cut) | **0.5761** | **0.2729** | `0.05 * D_bestFH` |
| `delta_D_srv` (`σ-Hyst` NI margin) | **0.5761** | **0.2729** | `0.05 * D_bestFH` |

### 2.2 Frozen per-service parameters (full 263-zone Tuning verification)

| Policy | HVFHV param | HVFHV swaps | HVFHV Cov | HVFHV `D_d` | Cert | Yellow param | Yellow swaps | Yellow Cov | Yellow `D_d` | Cert |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- | ---: | ---: | ---: | ---: |
| `MCF-ConstCost` | `gamma = 20.0` | 27.69 | 14.0905% | 13.435 | 100% | `gamma = 10.0` | 28.44 | 38.4697% | 5.565 | 100% |
| `MCF-PureDiagL1` | `lam_diag = 0.3` | 27.08 | 14.0954% | 11.545 | 100% | `lam_diag = 0.2` | 28.84 | 38.4663% | 5.458 | 100% |
| `Error-DRO` (`β=0.25`) | `lam = 0.75` | 27.30 | 14.0935% | 11.522 | 100% | `lam = 0.5` | 28.95 | 38.4495% | 5.499 | 100% |
| `OpLoss-b0` (`β=0.0`) | `lam = 15.0` | 31.18* | 14.0473% | 8.562 | 16.4% | `lam = 15.0` | 29.69* | 38.3173% | 2.241 | 18.0% |
| **`OpLoss-DRO` (`β=0.25`)** | **`lam = 1.0`** | **27.41** | **14.0891%** | **9.768** | **100%** | **`lam = 0.75`** | **28.38** | **38.4563%** | **4.546** | **100%** |
| `σ-Hysteresis` (1-homog.) | `kappa = 0.5` | 26.93† | 14.0253% | 7.249 | 100% | `kappa = 0.35` | 28.54 | 38.2015% | 3.403 | 100% |

*Notes:* `* OpLoss-b0` saturates above `s_target=28` even at `λ=15.0` (thick-margin swaps incur zero empirical hinge loss across all `M=28` scenarios) and certifies `<20%` at `tlim=90s`. `†` HVFHV `σ-Hysteresis` realized `26.93` (`-1.07` vs. `28`), recorded transparently without interpolation.

### 2.3 Pre-registered MDE (8 full weeks of Tuning, `days 0..55`, `Holm-8` `α* = 0.05/8`, 80% power)

| Service | Contrast (`OpLoss-DRO` vs.) | Tuning `mean_diff_D` | `s_q` (8w) | `MDE_8w (Holm-8)` | `MDE_13w` projected |
| :--- | :--- | ---: | ---: | ---: | ---: |
| HVFHV | `Error-DRO` | -1.7541 | 1.2540 | 2.1064 | 1.6524 |
| HVFHV | `MCF-ConstCost` | -3.6664 | 3.5132 | 5.9016 | 4.6296 |
| HVFHV | `MCF-PureDiagL1` | -1.7769 | 2.7537 | 4.6257 | 3.6287 |
| HVFHV | `σ-Hysteresis` | +2.5189 | 2.8982 | 4.8685 | 3.8192 |
| Yellow | `Error-DRO` | -0.9530 | 0.6589 | 1.1068 | 0.8682 |
| Yellow | `MCF-ConstCost` | -1.0192 | 0.6693 | 1.1243 | 0.8820 |
| Yellow | `MCF-PureDiagL1` | -0.9116 | 0.7394 | 1.2420 | 0.9743 |
| Yellow | `σ-Hysteresis` | +1.1426 | 0.7925 | 1.3313 | 1.0444 |

## 3. Global Testing Family, Bootstrap, Day Partition & Matched-Churn Rule

- **Single global `Holm-8` family (`α = 0.05`):** 4 HVFHV + 4 Yellow contrasts (`OpLoss-DRO` vs. `Error-DRO`, `MCF-ConstCost`, `MCF-PureDiagL1`, `σ-Hysteresis`) on **Per-Service Matched-Churn** only. Per-service 4-contrast Holm and Zero-Shot Yellow (`HVFHV` params unchanged on `Yellow`) are strictly descriptive and reported separately.
- **Test directions:**
  - `Error-DRO`, `MCF-ConstCost`, `MCF-PureDiagL1`: one-sided MBB `p_lt0` for `H1: mean(D_OpLoss - D_opp) < 0`.
  - `σ-Hysteresis`: **Intersection-Union Test (IUT)** `p_pair = max(p_Cov-sup, p_D-NI)` where `p_Cov-sup` tests `mean(Cov_OpLoss - Cov_σHyst) > 0` and `p_D-NI` tests `mean(D_OpLoss - D_σHyst) <= delta_D_srv`.
- **Day partition (`13×7+1`):** Primary `days 1..91` (`2026-07-01..2026-09-29`; `day 92 = 2026-09-30` reported separately). Sensitivities: `1..92` (`12×7+8`) and `2..92` (`13×7`).
- **Inference:** Primary Circular Moving Block Bootstrap (`MBB b = 7`, `n_boot = 10,000`, `seed = 20261221`). Sensitivities: `b ∈ {5, 10, 14}`. Supplementary: 13-week paired sign-flip (not labeled default exact).
- **Bidirectional matched-churn gate:** A pair `(A, B)` is `matched_confirmatory = 1` iff simultaneously `|s_A - s_target| <= 1.0`, `|s_B - s_target| <= 1.0`, AND `|s_A - s_B| <= 1.0` swaps/day. No interpolation or holdout retuning.
- **Coverage NI vs. Nominal:** One-sided MBB-7 `mean(Cov_OpLoss - Cov_Nominal) >= -delta_cov_ni_pp_20pct`, printed alongside both Tuning and Benchmark `H_srv`.
- **Door 1 & Door 2 pass criteria (Exploratory / Post-hoc on NYC Benchmark):**
  - **Door 1 (vs. 3 FH rivals):** `OpLoss-DRO` achieves `p_Holm,8 < 0.05` AND `mean(D_opp - D_OpLoss) >= tau_srv` AND passes `NI 20%` vs. `Nominal` (and matched-churn status checked explicitly).
  - **Door 2 (vs. `σ-Hysteresis`):** `p_pair` survives `Holm-8` (`< 0.05`), i.e., simultaneously `Cov_OpLoss > Cov_σHyst` and `D_OpLoss - D_σHyst <= delta_D_srv`.
