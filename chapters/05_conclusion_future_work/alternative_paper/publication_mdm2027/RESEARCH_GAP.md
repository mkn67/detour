# WP1 — Research Gap & Contribution Statement (V5 Upgraded)

**Gate Status:** Upgraded with V5 Pre-Locked Zero-Shot Multi-Dataset + Constructive Method + Theory (`2026-12-10`, frozen under git tags `v5-wp-a2-a3-protocol-frozen` and `v5-dataset2-confirmatory-frozen`).

---

## 1. Precise Research Gap Statement

Across prior work, two literatures rarely intersect under operational point-in-time constraints and matched switching budgets:

1. **Algorithmic Stability–Fit & Temporal Top-$K$ Literature:**  
   Cohen et al. (2016/2017) formalize stability–fit tradeoffs and total swap budgets under known or smoothed weights, while Gao et al. (2018) answer retrospective *durable Top-$K$* queries. Neither characterizes (a) how hourly hard caps plus matched daily switching budgets behave under delayed day-ahead forecasts (`R8`), (b) how cross-model **budget-starvation estimand bias** distorts solver comparisons, nor (c) how to suppress forecast-driven **negative-gain swaps** inside a multi-hour MILP without triggering high-dimensional *optimizer's curse* ($Z \gg M$).
2. **Urban Mobility Hotspot & Dispatch Literature:**  
   Hotspot recommendation systems (Huang et al., 2022) and fleet dispatch models (Miao et al., 2019) optimize individual next-zone suggestions or full vehicle routing without isolating combinatorial watchlist lookahead from switching-budget effects or risk-calibrated multi-hour transition penalties.

**Gap:** There is a lack of **theoretical, methodological, and cross-mode zero-shot validation work** that (i) explains *why* combinatorial lookahead gains are small under moderate caps yet large under tight caps or budget starvation, (ii) eliminates cross-model estimand bias via policy-specific matched budgets, and (iii) achieves simultaneous coverage, churn, and negative-gain Pareto dominance through calibrated swap-risk optimization validated out-of-domain without re-tuning.

---

## 2. Publication Contribution Statement (Abstract & Section 1 — V5)

> Starting transparently from our pre-locked Stage D2 NYC HVFHV benchmark (`92` days, `59.4M` pickups, `K=10, c=2`: `Nominal MILP` beats `Greedy Cap-2` by a small yet consistent **`+0.02241 pp`**, `13/13` weekly blocks positive, `p = 0.00024`, closing `5.03%` of constrained oracle headroom while raising negative-gain swaps from `23.02%` to `25.61%`), we make **four integrated theoretical, methodological, and algorithmic contributions** validated across **two distinct urban mobility modes** (`92`-day NYC HVFHV `59.4M` pickups + pre-locked zero-shot `92`-day NYC Yellow Taxi `10.7M` pickups, `33.5M` 9-month panel):
>
> 1. **Theoretical Bottleneck Characterization (Proposition 1):** We prove a closed-form upper bound on `Nominal MILP − Greedy Cap-c` predicted coverage in terms of per-hour bottleneck deficits $\max(0, d_t - c_t^{\text{rem}})$ (full proof in Appendix A). Verified with `0/368` day-instance violations (`92` days $\times 4$ modes; `4,685` total bottleneck hours) on HVFHV D2 (`56.6%–82.7%` tightness), the bound explains both the `10×` cap-relaxation collapse (`Cap=1 → 2`) and how cross-model budget starvation (`c_t^rem → 0` for `2.63` hrs/day) artificially inflates noisy-forecast solver gains.
> 2. **Estimand 1 vs. Estimand 2 Budget-Starvation Discovery (`v5-wp-a2-a3-protocol-frozen`):** Running pre-locked policy-specific budgets (`Estimand 2`) against fixed reference budgets (`Estimand 1`) rejects the apparent *"high-noise regime"* on **both** datasets (`SCENARIO_B_REJECT_HIGH_NOISE_REGIME`): fixed `F2` budgets inflate noisy `F1` MILP gains by **`3.4×`** on HVFHV (`+0.1278` → `+0.0378 pp`, $B^{(F1)} - B^{(F2)} = +4.85$ swaps/day) and **`2.3×`** on Yellow Taxi (`+0.5140` → `+0.2263 pp`, $+3.70$ swaps/day). Under proper policy-specific budgets, **constraint tightness** (`Cap=1` closing `31%–35%` oracle gap on HVFHV and `48%–50%` on Yellow Taxi vs. `3.8%–13.9%` at `Cap=2`) — not forecast noise — governs lookahead value.
> 3. **Shrinkage Joint Downside Swap-Risk MILP (`Swap-Risk MILP`):** Exploiting the exact identity $a_{z,t} - r_{z,t} \equiv x_{z,t} - x_{z,t-1}$ (zero new binary variables), we penalize expected empirical downside error of the exact incoming-minus-outgoing swap bundle regularized by an L1 diagonal uncertainty floor ($\beta \in [0,1]$) that counters *optimizer's curse* (`Calibration Ratio` rises from `0.465–0.644` at $\beta=0$ to `1.11–1.31` at $\beta=0.25$). Locked solely on HVFHV Dev (`lam=0.5, beta=0.25, M=28`), `Swap-Risk MILP` dominates `Greedy Cap-2`, `Greedy Cap-3`, and `Nominal MILP` on HVFHV D2 (`post-hoc`: `14.0657%` cov, `28.15` churn [`-22.8%`], `19.42%` neg-gain) and achieves zero-shot transfer with protocol locked via git tag on NYC Yellow Taxi, passing **`3/3` locked out-of-domain hypotheses (`H1–H3`)** (`37.7940%` cov [`+0.1556 pp`, `13/13` blocks, `p = 0.00024`], `28.80` churn [`-22.2%`], `17.96%` neg-gain [`-7.42 pp` vs Nominal], `CalRatio = 1.232`).
> 4. **Continuous Multi-Day Rolling Horizon Validation (No `00:00` Reset):** Removing artificial midnight resets reveals `1.63` (HVFHV) and `2.26` (Yellow Taxi) hidden swaps/night in legacy daily-reset protocols and confirms that `Swap-Risk MILP` preserves full 3-axis Pareto dominance under continuous 92-day (`2,208`-hour) deployment (`12/13` HVFHV blocks, `13/13` Yellow Taxi blocks, `p <= 0.00049`).

---

## 3. Forbidden Claims Guardrail (Internal Reviewer Check)

- ❌ Do **not** hide `+0.02241 pp` from the Abstract or Introduction; report it upfront as transparent anti-cherry-picking evidence.
- ❌ Do **not** claim a *"high-noise regime"* — our locked `WP-A2` test **rejected** it (`SCENARIO_B`) on both HVFHV and Yellow Taxi!
- ❌ Do **not** claim additive shock cancellation extends to multiplicative shocks (only exact for additive shocks since $|\text{In}_t|=|\text{Out}_t|$).
- ❌ Do **not** label HVFHV D2 V4/V5 runs as out-of-domain zero-shot holdout (only **Dataset #2 NYC Yellow Taxi**, frozen under `v5-dataset2-confirmatory-frozen` prior to download while underlying TLC files were publicly available, is zero-shot out-of-domain validation).
- ❌ Do **not** equate observed pickups with unmet rider demand or list churn with physical vehicle deadhead cost.
