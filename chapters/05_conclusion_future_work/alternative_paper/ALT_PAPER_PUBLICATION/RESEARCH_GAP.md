# WP1 — Research Gap & Contribution Statement

**Gate Status:** Ready for Gate 1 check (`2026-12-07`).

---

## 1. Precise Research Gap Statement

Across prior work, two literatures rarely meet under controlled operational constraints:

1. **Algorithmic Stability–Fit & Temporal Top-$K$ Literature:**  
   Cohen et al. (2016/2017) formalize stability–fit tradeoffs and total swap budgets for Top-$K$ selection under known or exponentially smoothed weights, while Gao et al. (2018) answer retrospective *durable Top-$K$* queries over historical intervals. However, these works do not empirically quantify how **hourly addition caps combined with matched daily switching budgets** behave when driven by **delayed day-ahead urban mobility demand forecasts** under real temporal non-stationarity and misspecification.
2. **Urban Mobility Hotspot & Dispatch Literature:**  
   Hotspot recommendation systems (Huang et al., 2022) and robust vehicle dispatch models (Miao et al., 2019) focus either on individual driver next-zone suggestions without inter-hour list-stability budgets, or on full fleet vehicle routing requiring supply/compliance simulation. They do not isolate **how much pickup coverage is gained or sacrificed purely by combinatorial scheduling (MILP) versus fast greedy heuristics when both share the exact same switching budget and forecast scores**.

**Gap:** There is a lack of **leakage-audited, matched-budget empirical benchmarks** on large-scale urban pickup logs quantifying (i) the coverage–churn trade-off curve across `(K, Cap)` regimes, (ii) the marginal gain of exact MILP optimization over matched-budget greedy heuristics relative to hindsight oracle headroom, and (iii) how optimization benefit scales as forecast error decreases from naive seasonal lags to smoothed/ML forecasts.

---

## 2. Publication Contribution Statement (Ready for Abstract & Section 1)

> We make **three empirical and methodological evaluation contributions** — without claiming a new Top-$K$ stability algorithm or real-world dispatch causality:
>
> 1. **Matched-Budget Stability Evaluation Framework:** We formulate hourly pickup hotspot watchlist selection ($K \in \{5,10,15\}$, hourly addition cap $c \in \{1,2,3\}$) with an explicit **Greedy-matched daily switching budget** and an $R8$ ($\ge 8$-day operational lag) point-in-time evaluation protocol, separating list stability improvements due solely to tighter churn budgets from genuine combinatorial lookahead gains by an MILP solver.
> 2. **Large-Scale Empirical Sufficiency & Headroom Decomposition on NYC HVFHV (`59.4M` pickups):** Across a pre-locked 92-day evaluation period (July–September 2026, `92/92` certified hindsight-oracle benchmarks) supplemented by post-hoc 13-week block diagnostics and a full $K \times c$ sensitivity grid, we show that Nominal MILP consistently outperforms Greedy Cap-2 in coverage (`13/13` weekly blocks, `+0.02241 pp`, `+13,314` observed pickups), yet closes only `5.03%` of the constrained Greedy-to-Oracle gap and increases negative-gain hourly transitions (`25.61%` vs `23.02%` under `F2-R8`).
> 3. **Forecast-Quality × Solver Interaction Findings (`F1/F2/F4`):** Under fixed-budget sensitivity (`828/828` certified solver runs), exact lookahead optimization yields appreciable gains under noisier single-lag forecasts (`F1-R8-lag14`, WAPE `17.15%`, `+0.1232 pp`), whereas under smoother seasonal-mean or Poisson GBDT forecasts (`F2-R8` / `F4-R8`, WAPE `14.73%–14.78%`), the MILP advantage contracts by more than $5\times$ (`+0.0219 pp`) — establishing that forecast quality, not integer solver optimality, is the dominant bottleneck for stable hotspot coverage.

---

## 3. Forbidden Claims Guardrail (Internal Reviewer Check)

- ❌ Do **not** state *"first paper to introduce stable Top-K or switching budgets"* (violates Cohen et al., 2016; Gupta et al., 2014).
- ❌ Do **not** state *"first NYC taxi hotspot recommendation"* (violates Huang et al., 2022).
- ❌ Do **not** call our pipeline *"Decision-Focused Learning (DFL)"* (training uses predictive MSE/Poisson loss, unlike Elmachtoub & Grigas 2022 or Mandi et al. 2026).
- ❌ Do **not** claim *"13,314 additional served rides / fleet profit"* (observed HVFHV pickups are not unmet demand, and list churn is not vehicle dispatch cost).
- ❌ Do **not** merge **fixed-budget** (`3B` with `F2` budget) and **policy-specific budget** results as identical estimands.
