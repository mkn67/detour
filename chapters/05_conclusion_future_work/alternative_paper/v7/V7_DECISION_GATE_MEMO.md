# V7 Decision Gate Memo — Exact W1-DRO Reformulation and Multiplicative-Shock Ablation

**Protocol ID:** `V7-WDRO-MULT-20261218`  
**Decision date:** 2026-12-18  
**Gate outcome:** **Branch 2 — no material improvement (tie at matched churn; locked-parameter degradation retained as caveats)**  
**Action:** Stop before Phase 2b. Retain `e_add` as the primary penalty residual. Keep the paper's theoretical contribution (Theorem 1) and report the M1/M2 result as a short post-hoc negative diagnostic.

Scientific labels are unchanged: only the base `e_add` point \((\lambda,\beta,M)=(0.5,0.25,28)\) retains the V5 `PRE-LOCKED ZERO-SHOT` label. All M1/M2 rows are `POST-HOC ABLATION`.

## 1. Diagnostic for the multiplicative anomaly scale

\[
\hat m_t^{(s)}=\frac{\sum_z y_{z,t}^{(s)}}{\max\{\sum_z \hat y_{z,t}^{(s)},10^{-9}\}},\qquad
\text{M1}: y-\hat m\hat y,\qquad
\text{M2}: y/\max\{\hat m,0.1\}-\hat y .
\]

| Dataset | min | p01 | p50 | p99 | max | clamp count |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| HVFHV D2 | 0.1152 | 0.6996 | 0.9995 | 1.4025 | 2.0556 | 0 |
| Yellow Taxi | 0.0846 | 0.5115 | 1.0011 | 1.6747 | 4.0348 | 4 |

The M2 clamp is inactive on HVFHV and occasionally active on Yellow Taxi (4 hours), so M1 and M2 can differ on Yellow but are not structurally distinct at rank \(K{=}10\).

## 2. Phase 2a evidence

All schedules use \(M{=}28\), \(K{=}10\), \(c{=}2\), and \(92\) origins. The anchored `e_add` rows replay V5/V6 schedules and reproduce the frozen anchors at `92/92` certified.

| Dataset | Variant | λ | Certified | Cov (%) | Churn | Neg all-23 (%) | Neg cond. (%) | Loss_real | CalRatio_rel |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| HVFHV | `e_add` | 0.50 | 92/92 | 14.0657 | 28.152 | 19.423 | 24.759 | 23,697 | 1.313 |
| HVFHV | M1 | 0.50 | 90/92 | 14.0665 | 29.033 | 20.558 | 25.633 | 24,619 | 1.178 |
| HVFHV | M2 | 0.50 | 90/92 | 14.0667 | 28.946 | 20.180 | 25.207 | 23,958 | 1.199 |
| HVFHV | M1 (matched) | 0.65 | 80/92 | 14.0565 | 27.783 | 19.234 | 24.939 | 25,711 | 1.172 |
| HVFHV | M2 (matched) | 0.65 | 84/92 | 14.0589 | 27.587 | 19.329 | 25.185 | 23,664 | 1.193 |
| Yellow | `e_add` | 0.50 | 92/92 | 37.7940 | 28.804 | 17.958 | 22.406 | 14,290 | 1.232 |
| Yellow | M1 | 0.50 | 90/92 | 37.7886 | 29.967 | 18.998 | 23.090 | 15,617 | 0.963 |
| Yellow | M2 | 0.50 | 91/92 | 37.7865 | 29.750 | 18.667 | 22.780 | 15,334 | 1.060 |
| Yellow | M1 (matched) | 0.65 | 92/92 | 37.7857 | 28.880 | 17.486 | 21.919 | 14,248 | 0.953 |
| Yellow | M2 (matched) | 0.65 | 92/92 | 37.7839 | 28.533 | 17.391 | 21.983 | 14,278 | 1.041 |

### 2.1 Same locked parameters (`λ=0.5`)

M1/M2 are directionally worse than `e_add` on churn and negative-gain transitions on both datasets, with no coverage gain:

- HVFHV churn increases by `+0.880` (M1) and `+0.793` (M2) swaps/day; Yellow churn increases by `+1.163` and `+0.946`. All four churn contrasts survive Holm (`p_holm = 0.0029` and `0.0037` on HVFHV; `0.0024` both on Yellow).
- HVFHV all-23 Neg.% increases by `+1.134` (M1) and `+0.756` (M2) pp; conditional Neg.% increases by `+0.874` and `+0.448` pp. Yellow all-23 Neg.% increases by `+1.040` and `+0.709` pp; conditional Neg.% increases by `+0.685` and `+0.374` pp. None survives Holm after the 7-metric family correction (`p_holm ≥ 0.156`; all LHS-vs-`e_add` contrasts).
- `Loss_real` increases by `+922` / `+261` pickups on HVFHV and `+1,327` / `+1,044` on Yellow; none is Holm-significant after correction.
- Risk calibration erodes from `1.313` to `1.178/1.199` on HVFHV and from `1.232` to `0.963/1.060` on Yellow; Yellow M1 is optimistic (`CalRatio_rel < 1`) at both `λ=0.5` and the matched point.

### 2.2 Matched churn (`λ=0.65`, selected from the 6-point grid)

Against `e_add` at `λ=0.5`:

- HVFHV M1/M2 coverage deltas are `−0.0092` / `−0.0068` pp (`p_holm = 0.094` / `0.070`); all-23 Neg.% deltas are `−0.189` / `−0.095` pp (`p_holm = 1.0`); conditional Neg.% deltas are `+0.180` / `+0.426` pp (`p_holm = 1.0`); `Loss_real` deltas are `+2,014` / `−33` (`p_holm = 0.979` / `1.0`).
- Yellow M1/M2 coverage deltas are `−0.0082` / `−0.0101` pp (`p_holm = 1.0`); all-23 Neg.% deltas are `−0.473` / `−0.567` pp (`p_holm = 1.0`); conditional Neg.% deltas are `−0.486` / `−0.422` pp (`p_holm = 1.0`); `Loss_real` deltas are `−42` / `−12` (`p_holm = 1.0`).
- Certification declines on HVFHV to `80/92` (M1) and `84/92` (M2), versus `92/92` for `e_add`; Yellow remains `92/92` at this grid point. Interpolation checks between adjacent grid points (`λ=0.65/0.80` for Yellow M1; `0.65/0.50` for the others) are recorded in `v7_mult_shock_summary.json` and preserve the same no-material-gain conclusion.

The matched-churn contrasts satisfy the Branch 2 condition directly: coverage, conditional Neg.%, and `Loss_real` differ by less than 0.5 pp or are non-significant after Holm.

## 3. Decision rationale

- **Branch 1 is rejected.** There is no matched-churn Neg.% reduction relative to `e_add`, no Holm-significant gain over `e_add`, and no uniform `CalRatio_rel ∈ [1.0,1.5]` (Yellow M1 is optimistic). Nothing justifies a Phase 2b weighting extension.
- **Branch 2 is selected.** At matched churn the M1/M2 contrasts against `e_add` are statistically null after Holm on all primary metrics. At the locked parameters, M1/M2 instead worsen churn (Holm-significant) and negative-gain rates (Holm-null) while reducing calibration. This is best reported as "no material improvement / tie after re-tuning," with the fixed-parameter degradation and certification loss stated explicitly; the protocol action is identical to Branch 3.
- **Phase 2b is cancelled.** No \(w_s\), \(M{=}56\), or \(M_{\text{eff}}\) experiment is run. The diagnostic explanation is that rank-\(K\) boundary residuals are dominated by zone-local idiosyncratic errors rather than a common proportional shock.
- **Paper focus.** Keep `e_add` as the primary model; present Theorem 1 (exact normalized \(W_1\)-DRO dual outer bound) as the theoretical contribution, and report M1/M2 as a short post-hoc negative ablation in the results and limitations.

## 4. Artifacts

- `data/benchmarks/alternative_pickup_hotspots/v7/mult_shock_ablation/v7_mult_shock_grid.csv`
- `data/benchmarks/alternative_pickup_hotspots/v7/mult_shock_ablation/v7_mult_shock_contrasts.csv`
- `data/benchmarks/alternative_pickup_hotspots/v7/mult_shock_ablation/v7_mult_shock_summary.json`
- `data/benchmarks/alternative_pickup_hotspots/v7/mult_shock_ablation/v7_decision_gate.json`
- `data/benchmarks/alternative_pickup_hotspots/v7/mult_shock_ablation/schedules_{hvfhv_d2,yellow_taxi}.npz`
- `chapters/05_conclusion_future_work/alternative_paper/v7/PROTOCOL_V7_WDRO_MULT.md`
