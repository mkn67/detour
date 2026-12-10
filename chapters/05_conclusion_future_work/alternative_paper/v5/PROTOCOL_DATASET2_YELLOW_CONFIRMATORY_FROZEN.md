# Frozen Confirmatory Holdout Protocol — Dataset #2 (NYC Yellow Taxi 2026)

- **Protocol ID:** `V5-DATASET2-YELLOW-CONFIRMATORY-20261210`
- **Git Tag:** `v5-dataset2-confirmatory-frozen` — committed and tagged **before** downloading or reading a single byte of `yellow_tripdata_2026-01..09.parquet`.
- **Role:** **Sole confirmatory cross-mode holdout** (zero hyperparameter tuning on Yellow Taxi; all parameters transferred frozen from HVFHV Dev `May–Jun 2026`).

---

## 1. Dataset Specification & Leakage Rules
- **Source:** Official NYC TLC Yellow Taxi Trip Records (`yellow_tripdata_2026-01.parquet` through `yellow_tripdata_2026-09.parquet`, host `d37ci6vzurychx.cloudfront.net`).
- **Spatial & Temporal Panel:** Exact same 263 official NYC Taxi Zones (`PULocationID in 1..263`), pickup timestamp (`tpep_pickup_datetime`) mapped to local `America/New_York` hourly grid `(date, hour, zone_id)`. Incomplete dates (e.g., DST 23-hour day) skipped identically to `RollingDailyHistory`.
- **Operational Lag (`R8`):** At origin $D$, only historical days $s$ with $s + 8 \le D$ are visible for `F1-R8-lag14`, `F2-R8`, `F4-R8`, and `Swap-Risk MILP` residuals.
- **Confirmatory Evaluation Window:** `2026-07-01` to `2026-09-30` (`92` days; exact `13`-block partition `12 × 7 + 8` days).

---

## 2. Locked Confirmatory Hypotheses & Zero-Shot Transferred Parameters

1. **`WP-A2` Cross-Mode Estimand 1 vs. Estimand 2 Test (`K=10, c in {1, 2}`, `F1/F2/F4`):**
   - Apply the exact 4 locked Scenario A conditions from `v5-wp-a2-a3-protocol-frozen` (`delta_F1 >= +0.050 pp`, ratio `>= 2.0x` vs `F2` & `F4`, Holm `m=2` sign-flip `p < 0.05` & `MBB-7d > 0`, `>= 10/13` blocks, pooled `rho` guard `Gap >= 0.01 pp`).
   - Directly test replication of the HVFHV **Scenario B / Budget-Starvation** finding: does Estimand 1 inflate `F1`'s MILP gain over Estimand 2 via $B^{(F1)} > B^{(F2)}$, and does `Cap = 1` vs. `Cap = 2` constraint tightness dominate forecast noise?
2. **`WP-A3` Zero-Shot Confirmatory Transfer of `Swap-Risk MILP` (`K=10, c=2`, `F2-R8`):**
   - Locked parameters transferred **without re-tuning** from HVFHV Dev (`May–Jun`): **`lam = 0.5, beta = 0.25, M = 28`**.
   - Confirmatory success criteria on Yellow Taxi (`Jul–Sep`, `92` days, full `263` zones):
     - **H1 (Coverage vs. Greedy Cap-2):** Pooled `Swap-Risk − Greedy Cap-2 > 0`, `MBB-7d 95% CI > 0`, exact 13-block sign-flip `p < 0.05`.
     - **H2 (Simultaneous Churn & Negative-Gain Reduction):** `mean_churn < Greedy Cap-2` AND `neg_gain_pct < Greedy Cap-2` AND `neg_gain_pct < Nominal MILP`.
     - **H3 (Out-of-Domain Risk Calibration):** `Calibration Ratio` $\hat{R}_{\text{pred}} / R_{\text{real}} \in [0.5, 2.0]$.
     - Report honestly if any of H1–H3 fails to replicate on Yellow Taxi.
3. **`WP-A4` Continuous Multi-Day Rolling Horizon (`K=10, c=2`, `F2-R8`):**
   - Run 92-day continuous trajectory without `00:00` reset (`24` transitions/day for days `1..91`) comparing `Greedy Cap-2`, `Nominal MILP`, and frozen `Swap-Risk MILP (0.5, 0.25, 28)`.
