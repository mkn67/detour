# Protocol V6 — Full Pareto Frontier & Mechanism Audit (`PROTOCOL_V6_FRONTIER_FROZEN.md`)

**Protocol ID:** `V6-FRONTIER-MECHANISM-20261217`  
**Expected Git Tag:** `v6-frontier-mechanism-frozen`  
**Scientific Status:** **POST-HOC FRONTIER & MECHANISM AUDIT** (HVFHV D2 and Yellow Taxi Jul–Sep 2026 were previously opened in Stage D2 / V5; only the single V5 operating point `Swap-Risk (lam=0.5, beta=0.25, M=28)` on Yellow Taxi retains the `PRE-LOCKED ZERO-SHOT` label from `v5-dataset2-confirmatory-frozen`).  
**Reporting Commitment:** Report all grid points and contrasts transparently (wins, ties, and losses) into `FINAL_RESULTS_LEDGER.csv` and `v6_frontier_summary.json` without cherry-picking.

---

## 1. Stage 1 — Full 6-Family Pareto Frontier Sweep

Evaluated on both **NYC HVFHV D2** (`2026-07-01` to `2026-09-30`, $n=92$ days, $59.41\text{M}$ pickups) and **NYC Yellow Taxi** (`2026-07-01` to `2026-09-30`, $n=92$ days, $10.72\text{M}$ pickups) under $K=10, c=2$, forecaster `F2-R8`, shared hour-00 initialization $I$, and daily budget $B = \text{Churn}(\text{Greedy Cap-2})$:

1. **`Swap-Risk MILP` ($\beta=0.25, M=28$):** $\lambda \in \{0.0, 0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0\}$.
2. **`Pure Diag L1` ($\beta=1.0, M=28$):** $\lambda_{\text{diag}} = \lambda / (2\sqrt{2})$ for $\lambda \in \{0.0, 0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0\}$ (exact two-sided $L_1$ to one-sided downside scale normalization).
3. **`Pure SAA` ($\beta=0.0, M=28$):** $\lambda \in \{0.0, 0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0\}$.
4. **`ConstCost MILP`:** $\max_{x \in \mathcal{X}} \sum_{t,z} \hat{y}_{z,t} x_{z,t} - \gamma \sum_{t\ge 1, z} a_{z,t}$ for $\gamma \in \{0, 5, 10, 15, 20, 30, 50, 80\}$.
5. **`Proportional ConstCost MILP`:** $\max_{x \in \mathcal{X}} \sum_{t,z} \hat{y}_{z,t} x_{z,t} - \kappa \sum_{t\ge 1, z} \hat{y}_{z,t} a_{z,t}$ for $\kappa \in \{0.01, 0.02, 0.05, 0.08, 0.12, 0.20\}$ (demand-proportional, scale-invariant switching fee without measuring $\hat{\sigma}$).
6. **Simple Baselines:** `Greedy Cap-1`, `Greedy Cap-2`, `Greedy Cap-3`, and `Hysteresis Greedy` with threshold $\tau \in \{0, 5, 10, 15, 20, 30, 50, 80\}$ pickups/swap.

### Metrics & Paired Statistical Inference
- **Primary Axes:** (a) Pooled Coverage (%), (b) Mean Daily Churn (additions/day), (c) Negative-Gain Transition Rate (`all 23` transitions/day + conditional on swap hours), (d) **Net Realized Gain per Swap** ($\sum_{t\ge 1}\sum_z y_{z,t}(a_{z,t}-r_{z,t}) / \text{total\_swaps}$), (e) Swap-Gain Shortfall ($1 - \text{real}/\text{exp}$), and (f) `CalRatio` ($\hat{R}_{\text{pred}}/R_{\text{real}}$), plus solver certification / timeout counts.
- **Matched-Churn Contrasts:** At target churn anchors $\{25, 28, 32\}$ swaps/day (closest grid point per family + linear frontier interpolation check), run **13-block circular MBB-7d ($R=10{,}000$, seed `20261219`)** and **exact two-sided 13-block sign-flip tests** for:
  1. `Swap-Risk vs. ConstCost`
  2. `Swap-Risk vs. Proportional ConstCost`
  3. `Swap-Risk vs. Pure Diag L1`

---

## 2. Stage 2 — Mechanism Dissection

- **2A. Ex-Ante $\hat{\sigma}$ Tertile Stratification (No Selection Bias):** Partition all $2{,}116$ transition hours ($92 \times 23$) into 3 equal tertiles (**Low / Medium / High**) strictly by ex-ante boundary uncertainty $\bar{\sigma}_{\text{bdry}, t} = \text{mean}(\hat{\sigma}_{z,t} : z \in \text{ranks } 8\text{--}13 \text{ of } \hat{y}_{\cdot,t})$. Within each tertile on the common denominator (and on `Nominal MILP`'s swap-hour subset), measure: (i) suppression rate of Nominal's realized losing swaps, (ii) false-suppression rate of Nominal's profitable swaps, (iii) `neg-gain` rate, and (iv) net realized gain.
- **2B. Internal Scale-Break Test (Peak vs. Off-Peak):** Compare **Peak (`17:00–21:00`)** vs. **Off-Peak (`01:00–05:00`)** on both HVFHV and Yellow Taxi at matched daily churn (~28/day) across `ConstCost`, `Proportional ConstCost`, `Pure Diag L1`, and `Swap-Risk`.
- **2C. Proposition 1 vs. Realized Lookahead Correlation:** Compute Spearman rank correlation $\rho$ between daily Proposition 1 bottleneck bound $\text{RHS}_d$ and realized gain $\Delta J_d = J_d(x^M) - J_d(x^G)$ both (i) pooled across $c \in \{1, 2, 3\}$ ($276$ day-instances) and (ii) within $c = 1, 2, 3$ ($n=92$ each).
- **2D. Proposition 2 (Scale-Invariance Structural Remark):** Under uniform positive rescaling $(\hat{y}, y) \mapsto \alpha (\hat{y}, y)$ ($\alpha > 0$), $e^{(s)} \mapsto \alpha e^{(s)}$, $\hat{\sigma} \mapsto \alpha \hat{\sigma}$, and $P_t(x;\beta) \mapsto \alpha P_t(x;\beta)$. Thus the entire objective of `Swap-Risk`, `Pure Diag L1`, and `Proportional ConstCost` multiplies by $\alpha > 0$, preserving $\arg\max_{x \in \mathcal{X}}$ identically, whereas fixed-$\gamma$ `ConstCost` scales its effective penalty to $\gamma/\alpha$, altering the optimal schedule unless $\gamma$ is rescaled proportionally.

---

## 3. Stage 3 — Hard Decision Gate

- **Branch A (`Method + Mechanism + Diagnostics`):** `Swap-Risk` outperforms `ConstCost`, `Proportional`, AND `Pure Diag L1` in churn 25–32 (MBB-7d 95% CI excluding 0 on $\ge 1$ primary axis without losing another) AND shows clear advantage in the High-$\hat{\sigma}$ tertile.
- **Branch B (`Simplified Risk-Adjusted Method + Empirical Lessons`):** `Pure Diag L1` ($\beta=1$) or `Proportional ConstCost` ties/beats `Swap-Risk` on the Pareto frontier, while risk/scale-adaptive penalties still outperform fixed `ConstCost` in High-$\hat{\sigma}$ or Peak/Off-Peak breakdown.
- **Branch C (`Empirical Study & Design Lessons`):** All penalty curves (`Swap-Risk`, `Pure Diag L1`, `Proportional`, `ConstCost`) nearly coincide at matched churn (paired 95% MBB-7d CIs straddling 0 across coverage and neg-gain).
