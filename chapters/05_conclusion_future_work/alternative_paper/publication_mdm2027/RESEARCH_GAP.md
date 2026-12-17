# WP1 — Research Gap & Contribution Statement (V5 Upgraded)

**Gate Status:** Upgraded with V5 Pre-Locked Zero-Shot Multi-Dataset + Constructive Method + Theory (`2026-12-10`, frozen under git tags `v5-wp-a2-a3-protocol-frozen` and `v5-dataset2-confirmatory-frozen`).

---

## 1. Precise Research Gap Statement

Across prior work, two literatures rarely intersect under operational point-in-time constraints and matched switching budgets:

1. **Algorithmic Stability–Fit & Temporal Top-$K$ Literature:**  
   Cohen et al. (2016/2017) formalize stability–fit tradeoffs and total swap budgets under known or smoothed weights, while Gao et al. (2018) answer retrospective *durable Top-$K$* queries. Neither characterizes (a) how hourly hard caps plus matched daily switching budgets behave under delayed day-ahead forecasts (`R8`), (b) how cross-model **budget-starvation estimand bias** distorts solver comparisons, nor (c) how to suppress forecast-driven **negative-gain swaps** inside a multi-hour MILP without triggering high-dimensional *optimizer's curse* ($Z \gg M$).
2. **Urban Mobility Hotspot & Dispatch Literature:**  
   Hotspot recommendation systems (Huang et al., 2022) and fleet dispatch models (Miao et al., 2019) optimize individual next-zone suggestions or full vehicle routing without isolating combinatorial watchlist lookahead from switching-budget effects or risk-calibrated multi-hour transition penalties.

**Gap:** To our knowledge, there is a lack of **methodology, evaluation-protocol design, and cross-service zero-shot validation work** that (i) explains *why* combinatorial lookahead gains collapse when switching caps relax yet inflate under cross-model budget starvation, (ii) eliminates cross-model estimand bias via policy-specific matched budgets, and (iii) reduces both churn and negative-gain swaps relative to nominal lookahead MILP—without sacrificing coverage or re-tuning hyperparameters—on a same-city, distinct-service taxi network.

---

## 2. Publication Contribution Statement (Abstract & Section 1 — Overhaul Synced)

> Starting transparently from our pre-locked Stage D2 NYC HVFHV benchmark (`92` days, `59.4M` pickups, `K=10, c=2`: `Nominal MILP` beats `Greedy Cap-2` by a small yet consistent **`+0.02241 pp`** pooled, `13/13` weekly blocks positive, closing `5.03%` of constrained oracle headroom while raising negative-gain swaps from `23.02%` to `25.61%`, i.e., `+2.59 pp` above Greedy's noise-induced baseline), we make **three focused contributions** validated across **two NYC taxi services** (`92`-day HVFHV `59.4M` pickups + pre-locked zero-shot `92`-day Yellow Taxi `10.7M` pickups, `33.5M` 9-month panel):
>
> 1. **Pre-Locked Evaluation Protocol & Estimand Bias Lesson (`v5-wp-a2-a3-protocol-frozen`):** Running policy-specific budgets (`Estimand 2`) against fixed reference budgets (`Estimand 1`) shows that fixed `F2` budgets starve `Greedy(F1)` (`2.63` hrs/day at $c_t^{\text{rem}}=0$) and inflate noisy `F1` MILP gains by **`3.4×`** on HVFHV (`+0.1278` → `+0.0378 pp`, `p_Holm=0.1228`, `MBB-7d [-0.0013, +0.0316]`) and **`2.3×`** on Yellow Taxi (`+0.5140` → `+0.2263 pp`). Thus, we **find no statistical evidence for a high-noise lookahead regime under Estimand 2**; constraint tightness (`Cap=1` closing `31%–35%` oracle gap on HVFHV and `48%–50%` on Yellow vs `3.8%–13.9%` at `Cap=2`) governs lookahead value.
> 2. **L1 Shrinkage `Swap-Risk MILP` (`lam=0.5, beta=0.25, M=28`):** Exploiting $a_{z,t} - r_{z,t} \equiv x_{z,t} - x_{z,t-1}$ (zero new binary variables), we penalize expected empirical downside error regularized by an L1 diagonal uncertainty floor ($\beta=0.25$), restoring risk calibration at matched $\lambda=0.5$ (`CalRatio` improves from optimistic `0.725` HVFHV / `0.591` Yellow for `Pure SAA` at $\beta=0, \lambda=0.5$ — and worst-case `0.465` on Dev at $\lambda=2.0$ — to `1.110` Dev / `1.313` HVFHV D2 / `1.232` Yellow). On HVFHV D2 (`post-hoc`) and Yellow Taxi (`pre-locked zero-shot`, `3/3` conjunctive `H1–H3` pass, noting post-hoc that `H3 ∈ [0.5, 2.0]` only filters overly conservative penalties like `Pure Diag L1` and `CalRatio ≥ 1` is the strict anti-optimism bar), `Swap-Risk MILP` matches `Nominal MILP` coverage (`37.7940%` vs `37.7969%`, `p=0.744`, gaining `+0.1556 pp` over `Greedy Cap-2` via lookahead MILP) while reducing churn by **`22.2%–22.8%`** vs `Greedy Cap-2` (`28.15`/`28.80`) and negative-gain swaps by **`6.19–7.42 pp`** vs `Nominal MILP` (`19.42%`/`17.96%` of all transitions). `WP-A6` C2 ablations clarify the exact decomposition of this gain: constant switching cost (`ConstCost MILP`, $\gamma=15$) already carries the coverage-retention and churn-reduction effect on both datasets (`14.0643%`/`27.90` HVFHV; `37.7927%`/`26.64` Yellow without re-tuning $\gamma$), while `Swap-Risk`'s distinct contribution is further cutting `neg-gain` transitions—strongly on HVFHV (`−2.36 pp`: `19.42%` vs `21.79%`) and modestly on Yellow (`−0.23 pp`: `17.96%` vs `18.19%`).
> 3. **Diagnostic Bottleneck Characterization (`Proposition 1`):** We prove a closed-form upper bound on `Nominal MILP − Greedy Cap-c` predicted coverage (Appendix A, `0/368` violations in numerical sanity checks across `4,685` bottleneck hours, `56.6%–82.7%` tightness, algebraically equal to the unconstrained-vs-greedy relaxation gap) as a diagnostic tool explaining both `10×` cap-relaxation collapse (`Cap=1 → 2`) and budget-starvation amplification.

---

## 3. Forbidden Claims Guardrail (Internal Reviewer Check)

- ❌ Do **not** hide `+0.02241 pp` from the Abstract or Introduction; report it upfront as transparent anti-cherry-picking evidence.
- ❌ Do **not** claim *"rejects high-noise regime"* or *"Pareto-dominates across all axes"*; state *"no statistical evidence for a high-noise regime under Estimand 2"* and explicitly disclose the tradeoff against `UAS-Q` and churn-matched `Hysteresis Greedy` (and on the 6-family Pareto frontier, disclose that `ConstCost` matches coverage/churn and edges `gain/swap`).
- ❌ Do **not** attribute Yellow `+0.1556 pp` coverage gain solely to `Swap-Risk MILP` (it matches `Nominal MILP` `+0.1585 pp`; Swap-Risk's distinct gain is `-22.2%` churn and `-7.42 pp` neg-gain at matched coverage).
- ❌ Do **not** equate observed pickups with unmet rider demand, list churn with physical vehicle deadhead cost, or treat `product layer` (`stable_topk`, ROI) as paper claims.
- ❌ Do **not** conflate post-hoc V6 frontier sweeps (`v6-frontier-mechanism-frozen`) with pre-locked confirmatory evidence; only `SwapRisk_lam0.5` (`beta=0.25, M=28`) on Yellow Taxi carries the `pre-locked zero-shot` label (`v5-dataset2-confirmatory-frozen`).

---

## 4. V6 Post-Hoc 6-Family Frontier & Mechanism Audit Summary (`v6-frontier-mechanism-frozen`)

Under frozen protocol [PROTOCOL_V6_FRONTIER_FROZEN.md](../v6/PROTOCOL_V6_FRONTIER_FROZEN.md) (45 configs $\times 92$ days $\times 2$ NYC datasets; **Decision Gate: Branch A — Method + Mechanism + Diagnostics** in [V6_DECISION_GATE_MEMO.md](../v6/V6_DECISION_GATE_MEMO.md); Chicago TNP deferred/omitted under `OPTIONAL_2DAY_CAP`), two reviewer questions are resolved post-hoc:

1. **Full Pareto Frontier (6 Families: `Swap-Risk`, `Pure Diag L1` scaled by $2\sqrt{2}$, `Pure SAA`, `ConstCost`, `Proportional ConstCost`, `Greedy/Hysteresis`):** At matched churn (`~25–32/day`), all four MILP penalties cluster tightly on **Coverage vs. Churn** (`<= 0.036 pp`), with `ConstCost` slightly ahead on `real_gain_per_swap` (`38.85` vs `36.74` HVFHV; `22.24` vs `20.80` Yellow) and `~25/day` coverage. However, on **Neg-Gain vs. Churn** at `~28/day`, `SwapRisk_lam0.5` reduces negative-gain transitions significantly vs. `ConstCost` (`-2.36 pp` HVFHV `p=0.00195`; `-1.37 pp` Yellow vs `ConstCost_g10`, `p=0.02905`) and `PropConstCost` (`-1.89 pp` HVFHV `p=0.00781`; `-2.88 pp` Yellow `p=0.00049`).
2. **Value of Joint Scenarios ($1-\beta$) vs. Diagonal $L_1$ (`Pure Diag L1`, $\beta=1.0$):** After $2\sqrt{2}$ normalization, `Pure Diag L1` avoids scenario slack variables (`use_u=False`) and ties `SwapRisk_lam0.5` against lower-churn `PureDiagL1_lam0.75` on Yellow (`27.04` vs `28.80`, `+0.38 pp`, `p=0.567`), but `Swap-Risk` yields significantly lower `neg-gain` at tight churn on HVFHV (`-1.89 pp` at `28/day`, `p=0.00049`), Yellow `~29/day` (`-1.51 pp`, `p=0.03125`), and Yellow `~32/day` (`-1.04 pp`, `p=0.0156`) while keeping `CalRatio ∈ [1.058, 1.331]` across $\lambda \in [0.1, 2.0]$ (vs. `Pure SAA` `[0.427, 0.768]` with `31–82/92` timeouts at $\lambda \ge 1$, and `Pure Diag L1` `[2.642, 3.086]`).
3. **Three Empirical Mechanisms + Scale-Invariance Remark (`Prop. 2`):** `Swap-Risk` cuts `High-sigma` tertile `neg-gain` by `-4.11 pp` (HVFHV) and `-2.13 pp` (Yellow) vs `ConstCost`; avoids fixed-$\gamma$ Yellow Off-Peak over-pruning (`-3.3 pp` vs `-20.4 pp` Peak−OffPeak spread) and `PropConstCost` Off-Peak failure (`28.26%` `neg-gain` > Nominal `27.17%`); and confirms `Proposition 1` bottleneck deficits correlate strongly with realized `MILP − Greedy` coverage gains ($\rho = 0.7767$ pooled $c \in \{1,2,3\}$, $p = 6.26 \times 10^{-57}$; $\rho = 0.6192$ within $c=1$, $p = 4.73 \times 10^{-11}$).
