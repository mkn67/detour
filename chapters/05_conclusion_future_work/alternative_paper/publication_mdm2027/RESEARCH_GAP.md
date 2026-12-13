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

> Starting transparently from our pre-locked Stage D2 NYC HVFHV benchmark (`92` days, `59.4M` pickups, `K=10, c=2`: `Nominal MILP` beats `Greedy Cap-2` by a small yet consistent **`+0.02241 pp`** pooled, `13/13` weekly blocks positive, closing `5.03%` of constrained oracle headroom while raising negative-gain swaps from `23.02%` to `25.61%`), we make **three focused contributions** validated across **two NYC taxi services** (`92`-day HVFHV `59.4M` pickups + pre-locked zero-shot `92`-day Yellow Taxi `10.7M` pickups, `33.5M` 9-month panel):
>
> 1. **Pre-Locked Evaluation Protocol & Estimand Bias Lesson (`v5-wp-a2-a3-protocol-frozen`):** Running policy-specific budgets (`Estimand 2`) against fixed reference budgets (`Estimand 1`) shows that fixed `F2` budgets starve `Greedy(F1)` (`2.63` hrs/day at $c_t^{\text{rem}}=0$) and inflate noisy `F1` MILP gains by **`3.4×`** on HVFHV (`+0.1278` → `+0.0378 pp`, `p_Holm=0.1228`, `MBB-7d [-0.0013, +0.0316]`) and **`2.3×`** on Yellow Taxi (`+0.5140` → `+0.2263 pp`). Thus, we **find no statistical evidence for a high-noise lookahead regime under Estimand 2**; constraint tightness (`Cap=1` closing `31%–35%` oracle gap on HVFHV and `48%–50%` on Yellow vs `3.8%–13.9%` at `Cap=2`) governs lookahead value.
> 2. **L1 Shrinkage `Swap-Risk MILP` (`lam=0.5, beta=0.25, M=28`):** Exploiting $a_{z,t} - r_{z,t} \equiv x_{z,t} - x_{z,t-1}$ (zero new binary variables), we penalize expected empirical downside error regularized by an L1 diagonal uncertainty floor ($\beta=0.25$), reducing optimizer's curse (`CalRatio` improves from `0.631–0.725` at $\beta=0$ to `1.11` Dev / `1.313` HVFHV D2 / `1.232` Yellow). On HVFHV D2 (`post-hoc`) and Yellow Taxi (`pre-locked zero-shot`, `3/3` conjunctive `H1–H3` pass), `Swap-Risk MILP` matches `Nominal MILP` coverage (`37.7940%` vs `37.7969%`, `p=0.744`, gaining `+0.1556 pp` over `Greedy Cap-2` via lookahead MILP) while reducing churn by **`22.2%–22.8%`** (`28.15`/`28.80`) and negative-gain swaps by **`6.19–7.42 pp`** vs Nominal (`19.42%`/`17.96%` of all transitions), exhibiting transparent tradeoffs against `UAS-Q` and churn-matched `Hysteresis Greedy` and outperforming `Pure SAA` and `ConstCost MILP` in C2 ablations.
> 3. **Diagnostic Bottleneck Characterization (`Proposition 1`):** We prove a closed-form upper bound on `Nominal MILP − Greedy Cap-c` predicted coverage (Appendix A, `0/368` day-instance violations across `4,685` bottleneck hours, `56.6%–82.7%` tightness, algebraically equal to the unconstrained-vs-greedy relaxation gap) as a diagnostic tool explaining both `10×` cap-relaxation collapse (`Cap=1 → 2`) and budget-starvation amplification.

---

## 3. Forbidden Claims Guardrail (Internal Reviewer Check)

- ❌ Do **not** hide `+0.02241 pp` from the Abstract or Introduction; report it upfront as transparent anti-cherry-picking evidence.
- ❌ Do **not** claim *"rejects high-noise regime"* or *"Pareto-dominates across all axes"*; state *"no statistical evidence for a high-noise regime under Estimand 2"* and explicitly disclose the tradeoff against `UAS-Q` and churn-matched `Hysteresis Greedy`.
- ❌ Do **not** attribute Yellow `+0.1556 pp` coverage gain solely to `Swap-Risk MILP` (it matches `Nominal MILP` `+0.1585 pp`; Swap-Risk's distinct gain is `-22.2%` churn and `-7.42 pp` neg-gain at matched coverage).
- ❌ Do **not** equate observed pickups with unmet rider demand, list churn with physical vehicle deadhead cost, or treat `product layer` (`stable_topk`, ROI) as paper claims.
