# WP3 — Statistical, Estimand & Experimental Integrity Audit (`STATISTICAL_AUDIT.md`)

**Audit Date:** `2026-12-07`  
**Canonical Ledger:** [FINAL_RESULTS_LEDGER.csv](FINAL_RESULTS_LEDGER.csv) (`47` programmatically extracted rows from canonical D2 & V4 artifacts).

---

## 1. Stage D2 Primary Evaluation (Locked Descriptive Protocol)

- **Origin:** `stage_d_d2_20261130_01/stage_d2_results_canonical.json`
- **Window & Sample Size:** `2026-07-01` to `2026-09-30` (`92` origins × `4` policies = `368` rows; zero missing/excluded targets).
- **Common Denominator:** `59,409,097` observed HVFHV pickups (`24h × 263` NYC Taxi Zones/day).
- **Schedule Commitment & Certificates:** Schedules committed and hashed prior to label access (`schedule_commitment.json`); `92/92` constrained hindsight-oracle solves (`O2`) and `92/92` Nominal MILP solves independently certified (`mip_gap <= 1e-8`, `|val - bound| <= 1e-8`).
- **Locked Primary Result:**
  - `Nominal MILP`: **14.0587%** pooled coverage (`8,352,147` pickups)
  - `Greedy Cap-2`: **14.0363%** pooled coverage (`8,338,833` pickups)
  - `UAS-Q`: **13.9469%** pooled coverage
  - `Fixed-Gain 10`: **14.0355%** pooled coverage
  - **Paired Contrast (`Nominal MILP − Greedy Cap-2`):** **`+0.02241 pp`** (`+13,314` observed pickup records over 92 days $\approx +144.7$/day), closing **`5.03%`** of the constrained `Greedy Cap-2 → Oracle O2` coverage gap (`14.4821%` oracle pooled coverage).
- **Interpretation Boundary:** Presented strictly as a **pre-locked descriptive evaluation** (`Stage D2`), not confirmatory statistical superiority.

---

## 2. Post-Hoc V4 Uncertainty, Block Dependence & Estimand Separation

All V4 analyses (`d2_diagnostics_20261207_01`, `3A`, `3B`) run on May–June development (`n=61`) and previously opened July–September D2 dates (`n=92`) and are therefore strictly labeled **Post-hoc Robustness**.

### 2.1. D2 13-Block Diagnostics (`d2_diagnostics_20261207_01`)
- **Partition Rule:** `13` contiguous chronological blocks (`12 × 7` days + final `8`-day block accounting for `92 = 12×7 + 8` days). Treated as **autocorrelated time-series blocks**, never `13` independent replications.
- **Exact Sign-Flip & Holm Family (`12` contrasts = `3` policy pairs × `4` metrics):**
  - `Nominal MILP − Greedy Cap-2`: `13/13` positive coverage blocks (`+0.02241 pp`), exact two-sided sign-flip `p = 0.00024`, Holm-adjusted `p = 0.00293`; `12/13` blocks lower churn (`-0.6848` swaps/day, Holm `p = 0.00293`); `12/13` blocks higher negative-gain hourly transitions (`+2.599 pp`, Holm `p = 0.00293`).
  - Simultaneous `max-|t|` moving-block bootstrap (`L = 2, 3` blocks) recorded in `moving_block_bootstrap.csv` as uncertainty interval rather than confirmatory hypothesis test.

### 2.2. Paired 7-Day Moving-Block Bootstrap Uncertainty on `3A` and `3B`
To account for weekly autocorrelation across chronological origins (`n=61` dev, `n=92` D2), circular moving-block bootstrap (`L = 7` days, `10,000` replicates, seed `20261207`) was evaluated on daily `Nominal MILP − Greedy Cap-c` coverage deltas (pp):
- **3A Key Regimes (`K × Cap`, `1,377/1,377` certified Nominal MILPs):**
  - **Tight Switching (`Cap = 1`):** Strongly positive across all $K$: D2 `K=5` (`+0.0510 pp` daily mean / `+0.0517 pp` pooled, 95% MBB `[+0.0391, +0.0625]`), `K=10` (`+0.1767 pp` daily mean / **`+0.1793 pp` pooled** in `tab:kcap`, `[+0.1540, +0.1972]` daily-weighted MBB), `K=15` (`+0.2842 pp` daily mean / `+0.2836 pp` pooled, `[+0.2433, +0.3240]`).
  - **Moderate Switching (`Cap = 2`):** D2 `K=10` (`+0.0219 pp` daily mean / `+0.02241 pp` pooled, `[+0.0164, +0.0277]`), `K=15` (`+0.0611 pp` daily mean / `+0.0623 pp` pooled, `[+0.0510, +0.0714]`), `K=5` (`+0.0028 pp`, `[+0.0010, +0.0045]`; note Dev `K=5, Cap=2` straddles zero `[-0.0049, +0.0010]`).
  - **Relaxed Switching (`Cap = 3`):** Near zero: D2 `K=5` (`+0.0005 pp`, `[-0.0001, +0.0014]`), `K=10` (`+0.0046 pp`, `[+0.0026, +0.0066]`), `K=15` (`+0.0112 pp`, `[+0.0046, +0.0177]`).
- **3B Fixed-Budget Forecast Regimes (`K=10, Cap=2`, `459/459` certified Nominal MILPs + `153/153` constrained oracles):**
  - `F1-R8-lag14` (D2 WAPE `17.15%`): **`+0.1232 pp`** (`95% MBB-7d [+0.0933, +0.1524]`; Dev `+0.0876 pp`, `[+0.0484, +0.1353]`).
  - `F2-R8` (D2 WAPE `14.73%`): **`+0.0219 pp`** (`95% MBB-7d [+0.0164, +0.0277]`; Dev `+0.0213 pp`, `[+0.0102, +0.0323]`).
  - `F4-R8` (D2 WAPE `14.78%`): **`+0.0219 pp`** (`95% MBB-7d [+0.0132, +0.0306]`; Dev `+0.0270 pp`, `[+0.0165, +0.0375]`).

### 2.3. Mandatory Estimand Separation in `3B` (`WP3-C`)
- **Fixed-Budget Sensitivity (What V4 `3B` Actually Measures):** `run_v4_robustness.py` fixes `initial = Top-10(F2_R8[0])` and `budget = churn(Greedy(F2_R8))` across `F1-R8-lag14`, `F2-R8`, and `F4-R8`. This cleanly isolates how forecast score differences affect scheduling under a **shared feasible region**.
- **Policy-Specific Budget Sensitivity (Out-of-Scope / Future Work):** Allowing `F1` and `F4` to each generate their own `Greedy` initial set and daily budget would measure an entire pipeline's end-to-end operating point (`budget` would vary across forecasts, conflating solver headroom with budget size). **These two estimands are kept strictly separated** in the manuscript (`§4`, `§5.4`, `§7`).

---

## 3. Data, Leakage (`R8`) & Snapshot Integrity Gate (`WP3-D`)

- **Leakage & R8 Tests:** Verified `test_forecasts_use_only_r8_eligible_dates`, `test_future_label_perturbation_does_not_change_forecasts`, `test_generation_schedules_are_invariant_to_same_origin_label_perturbation`, and `test_daily_history_does_not_load_after_cutoff` all **PASS** (`66/66` total).
- **Daily Reset Rule (`00:00`):** Verified in `decision_certified.py` and `stage_d_runner.py` that each calendar day resets $S_0$ to hour-`00` Top-$K$ and resets daily budget $B$; `23:00 → 00:00` swaps are not penalized (`§7 Limitations`).
- **No Fabricated Holdout Decision:** No post-September 2026 uninspected NYC TLC HVFHV files exist inside the snapshot (`01–09/2026`). Consistent with WP3-D, the paper retains **honest snapshot scope** (`May–June` Dev + `July–September` Locked D2 / Post-hoc V4) and creates zero synthetic/pseudo-holdouts.

---

## 4. V6 Post-Hoc 6-Family Frontier & Mechanism Audit (`v6-frontier-mechanism-frozen`)

- **Frozen Protocol & Scope:** [PROTOCOL_V6_FRONTIER_FROZEN.md](../v6/PROTOCOL_V6_FRONTIER_FROZEN.md) (git tag `v6-frontier-mechanism-frozen`) evaluates `45` parameterizations across `6` method families $\times$ `92` days $\times$ `2` NYC datasets (`8,280` policy-days total). All V6 sweeps are labeled **Post-Hoc Frontier & Mechanism Audit**; only the single V5 point (`SwapRisk_lam0.5, beta=0.25, M=28`) on Yellow Taxi preserves the **Pre-Locked Zero-Shot** label (`v5-dataset2-confirmatory-frozen`).
- **Paired Matched-Churn MBB-7d ($L=7, R=10{,}000$) + 13-Block Sign-Flip Contrasts (`~28/day`):**
  - **HVFHV D2 (`SwapRisk_lam0.5`, churn `28.15`):** Coverage parity vs `ConstCost_g15` (`+0.0012 pp`, `p=0.7156`), `PropCost_k0.05` (`-0.0033 pp`, `p=0.3176`), and `PureDiagL1_lam0.5` (`+0.0018 pp`, `p=0.4873`), alongside significant `neg-gain` reductions of **`-2.36 pp`** (`[-3.50, -1.32]`, `p=0.00195`), **`-1.89 pp`** (`[-2.88, -0.95]`, `p=0.00781`), and **`-1.89 pp`** (`[-2.60, -1.18]`, `p=0.00049`), respectively (`gain/swap` `-2.11`, `+0.94`, `-0.56`).
  - **Yellow Taxi (`SwapRisk_lam0.5`, churn `28.80`):** Explains V5's smaller apparent gap vs `ConstCost_g15` (`-0.23 pp` V5 / `-0.14 pp` V6 at unmatched churn `26.64` vs `28.80`). Matched at `~28.5/day`, `SwapRisk_lam0.5` beats `ConstCost_g10` (`-1.37 pp`, `[-2.36, -0.33]`, `p=0.02905`) and `PropCost_k0.08` (`-2.88 pp`, `[-3.83, -1.94]`, `p=0.00049`). Against `Pure Diag L1`, it ties lower-churn `PureDiagL1_lam0.75` (`27.04`, `+0.38 pp`, `p=0.5674`) while significantly beating `PureDiagL1_lam0.5` (`29.10`, `-1.51 pp`, `[-2.65, -0.38]`, `p=0.03125`) and `PureDiagL1_lam0.25` at `~32/day` (`-1.04 pp`, `p=0.0156`).
- **Calibration & Stage 2 Mechanism Metrics:** Across $\lambda \in [0.1, 2.0]$, `Swap-Risk` maintains `CalRatio ∈ [1.058, 1.331]` (`92/92` certified) vs `Pure SAA` `[0.427, 0.768]` (`31–82/92` timeouts at $\lambda \ge 1$) and `Pure Diag L1` `[2.642, 3.086]`. Stage 2A `High_sigma` tertile `neg-gain` drops by `-4.11 pp` (HVFHV) and `-2.13 pp` (Yellow) vs `ConstCost`; Stage 2B shows fixed `ConstCost_g10` Peak−OffPeak retention spread narrows to `-3.3 pp` on Yellow while `PropConstCost` fails Off-Peak (`28.26%` `neg-gain`); Stage 2C measures Spearman $\rho = 0.7767$ ($p = 6.26 \times 10^{-57}$, $n=276$) and $\rho = 0.6192$ ($p = 4.73 \times 10^{-11}$, $c=1, n=92$). See [V6_DECISION_GATE_MEMO.md](../v6/V6_DECISION_GATE_MEMO.md).

---

## 5. V7 Post-Hoc $W_1$-DRO Dual & Multiplicative-Shock Ablation (`V7-WDRO-MULT-20261218`)

- **Frozen Protocol & Scope:** [PROTOCOL_V7_WDRO_MULT.md](../v7/PROTOCOL_V7_WDRO_MULT.md) (`V7-WDRO-MULT-20261218`) tests additive residuals `e_add` versus multiplicative-shock residuals `M1` (realized scale) and `M2` (forecast scale) at $M{=}28, \beta{=}0.25$ on both datasets. Only the exact V6 replay of `e_add_lam0.5` retains pre-locked status; all M1/M2 rows are **post-hoc ablation**.
- **Design & Inference:** Grid over $\lambda\in\{0.25,0.50,0.65,0.80,1.00,1.25\}$ plus matched-churn selection at `~28.15` (HVFHV) and `~28.80` (Yellow). Paired contrasts use 13 contiguous weekly blocks, MBB-7d ($R{=}10{,}000$, seed `20261219`), exact two-sided 13-block sign-flip tests, and Holm correction over 7 metrics. Anchor replay reproduces V5/V6 at `92/92` certified on both datasets.
- **Locked-Parameter Result ($\lambda=0.5$):** M1/M2 worsen churn by `+0.880/+0.793` swaps/day on HVFHV (Holm `p=0.0029/0.0037`) and `+1.163/+0.946` on Yellow (Holm `p=0.0024` both). All-23 Neg.\% rises `+1.134/+0.756` pp HVFHV and `+1.040/+0.709` pp Yellow; conditional Neg.\% rises `+0.874/+0.448` pp HVFHV and `+0.685/+0.374` pp Yellow; `Loss_real` rises `+922/+261` HVFHV and `+1,327/+1,044` Yellow. These non-churn contrasts are Holm-null after 7-metric correction. `CalRatio_rel` falls from `1.313` to `1.178/1.199` HVFHV and from `1.232` to `0.963/1.060` Yellow (Yellow M1 optimistic). HVFHV certification is `90/92` for both M1/M2 vs `92/92` for `e_add`.
- **Matched-Churn Result ($\lambda=0.65$):** Relative to `e_add`, HVFHV M1/M2 coverage deltas are `-0.0092/-0.0068` pp (Holm `0.094/0.070`), conditional Neg.\% `+0.180/+0.426` pp (Holm `1.0`), `Loss_real` `+2,014/-33` (Holm `0.979/1.0`); Yellow coverage deltas are `-0.0082/-0.0101` pp (Holm `1.0`), conditional Neg.\% `-0.486/-0.422` pp (Holm `1.0`), `Loss_real` `-42/-12` (Holm `1.0`). All-23 Neg.\% and `Loss_real` are Holm-null; Yellow M1 `CalRatio_rel=0.953` remains optimistic; HVFHV certification drops to `80/92` (M1) and `84/92` (M2). Linear interpolation between adjacent grid points preserves the conclusion.
- **Decision Gate:** **Branch 2** (no material improvement / tie at matched churn; fixed-$\lambda$ degradation and calibration/certification caveats recorded). Phase 2b is cancelled; `e_add` remains primary. See [V7_DECISION_GATE_MEMO.md](../v7/V7_DECISION_GATE_MEMO.md), [v7_mult_shock_grid.csv](../../../../data/benchmarks/alternative_pickup_hotspots/v7/mult_shock_ablation/v7_mult_shock_grid.csv), and [v7_decision_gate.json](../../../../data/benchmarks/alternative_pickup_hotspots/v7/mult_shock_ablation/v7_decision_gate.json).
