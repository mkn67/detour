# Frozen Experimental Protocol — V5 (`WP-A2` Estimand 2 & `WP-A3` Swap-Risk MILP)

- **Protocol ID:** `V5-WP-A2-A3-FROZEN-20261210`
- **Freeze Mechanism:** Committed to Git and locked with annotated tag `v5-wp-a2-a3-protocol-frozen` **before** executing any `WP-A2` or `WP-A3` code.
- **Machine-Readable Spec:** `protocol_wp_a2_a3_frozen.json` (verified by SHA-256 at runtime).

---

## 1. Non-Blind Threshold Disclosure & Temporal Evidence Labels

1. **Non-Blind Threshold Disclosure (`WP-A2`):** The primary effect-size threshold (`+0.050 pp`, `>= 2.0x` ratio) was specified **after** observing `V4 3B` (Estimand 1, fixed `F2` budget), where `F1-R8-lag14` yielded `+0.1232 pp` versus `+0.0219 pp` for `F2-R8` and `F4-R8`. Consequently, `+0.050 pp` is **not a blind ab-initio threshold**. Its rationale is a conservative doubling ($\approx 2\times$) of the pre-locked Stage D2 baseline effect (`+0.02241 pp`). Freezing before running **Estimand 2** (which has never been executed prior to this tag) prevents post-hoc threshold selection on Estimand 2.
2. **Strict Evidence Labeling:**
   - **Dev (`2026-05-01` to `2026-06-30`, $n=61$):** Development/tuning set (previously used to develop `C3b` and `UAS-Q`). Never labeled holdout.
   - **Stage D2 (`2026-07-01` to `2026-09-30`, $n=92$):** Labels were previously opened in Stage D2 / V4. Therefore, **all** new V5 runs (`WP-A2` Estimand 2, `WP-A3` Swap-Risk MILP, `WP-A4` Rolling Horizon) on D2 are explicitly labeled **`post-hoc`**.
   - **Dataset #2 (`WP-A4`, unopened):** Locked under a separate pre-registration tag prior to downloading/reading labels; serves as the **sole confirmatory holdout** for both `WP-A2` regime claims and `WP-A3` `Swap-Risk MILP` Pareto evaluation.

---

## 2. `WP-A2` — Estimand 2 (Policy-Specific End-to-End Budget)

### 2.1. Estimand Separation
Evaluate $m \in \{\text{F1-R8-lag14}, \text{F2-R8}, \text{F4-R8}\}$ at $K=10$, $c \in \{1, 2\}$ (primary claim grid: $K=10, c=2$; secondary diagnostic: $K=10, c=1$):
- **Estimand 1 (Fixed-Budget, `3B`):** All models share $I^{(F2)}$ and $B^{(F2)}$.
- **Estimand 2 (Policy-Specific End-to-End Budget):** Each model $m$ generates its own hour-00 initialization $I^{(m)} = \text{Top-}K(\hat{y}^{(m)}_{\cdot,0})$ and daily budget $B^{(m)} = \text{Churn}(\text{Greedy Cap-}c(\hat{y}^{(m)}))$, and solves two-stage certified `Nominal MILP` and constrained hindsight oracle $O_2^{(m)}$ over $\mathcal{X}(I^{(m)}, K, c, B^{(m)})$.

### 2.2. Strict Comparability Rules
- **Prohibited:** Comparing raw pickups or absolute `Cov(MILP^(F1))` vs. `Cov(MILP^(F2))` across differing feasible sets $\mathcal{X}^{(m)}$.
- **Within-Model Contrasts (on identical $\mathcal{X}^{(m)}$):**
  - Daily paired delta: $\Delta_d^{(m)} = \text{Cov}_d(\text{MILP}^{(m)}) - \text{Cov}_d(\text{Greedy}^{(m)})$ (pp) and period pooled delta $\Delta_{\text{pool}}^{(m)}$ (pp).
  - Pooled oracle closure fraction (computed **only at pooled period level**, never averaging unstable daily ratios):
    $$\rho^{(m)} = \begin{cases} \Delta_{\text{pool}}^{(m)} / \text{Gap}_{\text{pool}}^{(m)}, & \text{if } \text{Gap}_{\text{pool}}^{(m)} = \text{Cov}_{\text{pool}}(O_2^{(m)}) - \text{Cov}_{\text{pool}}(\text{Greedy}^{(m)}) \ge 0.01\text{ pp} \\ \text{N/A (near-zero oracle gap)}, & \text{otherwise.} \end{cases}$$
- **Cross-Model Contrasts:** Paired Difference-in-Differences (DiD) on identical calendar days/blocks: $\delta^{(F1-F2)} = \Delta^{(F1)} - \Delta^{(F2)}$ and $\delta^{(F1-F4)} = \Delta^{(F1)} - \Delta^{(F4)}$.
- **Direct Feasible-Set Mechanism Diagnostics (mandatory):** Report mean/median/IQR of realized $B^{(m)}$, paired $B^{(F1)} - B^{(F2)}$ and $B^{(F1)} - B^{(F4)}$, daily budget binding rate ($\text{Churn}(\text{MILP}^{(m)}) == B^{(m)}$), hourly cap binding rate, and hour-00 overlap $|I^{(F1)} \cap I^{(F2)}|/K$.

### 2.3. Statistical Families & Block Partitioning
- **Primary Holm-Bonferroni Family ($m_{\text{fam}} = 2$):** Exact two-sided block sign-flip tests on `{(F1 - F2), (F1 - F4)}` DiD at $K=10, c=2$. Secondary tests ($c=1$, budget diagnostics) are reported in separate secondary families with explicit family size.
- **Block Partitioning & Remainder-Day Rule:**
  - **D2 (`92` days):** Identical to V4 frozen `13` contiguous blocks (`12 × 7` days + final `8`-day block; day 92 is included in block 13, never dropped).
  - **Dataset #2 (`N` days):** Contiguous 7-day blocks starting from day 1; for remainder $r = N \bmod 7$: merge into final block if $1 \le r \le 3$ (length $7+r$), or form a separate final block of length $r$ if $4 \le r \le 6$. Block deltas $\Delta_b^{(m)}$ are computed from **block-pooled coverage** before taking block DiD $\delta_b$.
- **Bootstrap CI:** 7-day circular/moving-block bootstrap (`MBB-7d`, `10,000` replicates, fixed seed `20261210`) on daily paired DiD $\delta_d$.

### 2.4. Pre-Specified Decision Rule (`K=10, c=2`) & Discordance Downgrade
A *"High-Noise Regime"* requires **ALL** of Conditions 1–3 simultaneously:
1. **Effect Size:** $\Delta_{\text{pool}}^{(F1)} \ge +0.050\text{ pp}$ **AND** $\Delta_{\text{pool}}^{(F1)} \ge 2.0 \times \max(\Delta_{\text{pool}}^{(F2)}, 10^{-6})$ **AND** $\Delta_{\text{pool}}^{(F1)} \ge 2.0 \times \max(\Delta_{\text{pool}}^{(F4)}, 10^{-6})$.
2. **Block DiD Significance:** Exact two-sided block sign-flip $p_{\text{Holm}} < 0.05$ (`m_fam = 2`) for **both** `(F1-F2)` and `(F1-F4)`, **AND** `MBB-7d` 95% CI strictly above `0` for both.
3. **Block Consistency:** $\Delta_b^{(F1)} > \Delta_b^{(F2)}$ and $\Delta_b^{(F1)} > \Delta_b^{(F4)}$ in $\ge 10/13$ blocks on D2 ($\ge 75\%$ of blocks on Dataset #2), AND $\Delta_b^{(F1)} > 0$ in $\ge 10/13$ blocks ($\ge 75\%$ on Dataset #2).
4. **Oracle-Closure Attribution:** Explicitly compare $\rho^{(F1)}$ vs. $\rho^{(F2)}, \rho^{(F4)}$; if (1)–(3) pass while $\rho^{(F1)} \le \rho^{(F2)}$, state explicitly that the larger pp gain reflects a wider oracle gap rather than higher solver closure efficiency.

**Discordance & Deadline Rules:**
- **Pass on D2 AND Pass on Dataset #2:** Confirmed high-noise regime (with non-blind threshold origin disclosed).
- **Pass on D2 BUT Fail on Dataset #2:** Mandatory downgrade to *"non-replicating post-hoc NYC HVFHV observation"*; general "regime" claim prohibited.
- **Fail on D2 (Scenario B):** Reject *"High-Noise Regime"* claim; report Estimand 1 vs. Estimand 2 divergence and measured $B^{(m)}$ mechanism as a methodological finding.
- **Deadline Rule (IEEE MDM `2027-01-25`):** If submitted without Dataset #2, all D2 Estimand 2 findings must use strictly post-hoc exploratory wording.

---

## 3. `WP-A3` — Shrinkage Joint Downside Swap-Risk MILP (`Swap-Risk MILP`)

### 3.1. Formulation (Exact Incoming-Minus-Outgoing Residuals + Shrinkage Floor)
Using the exact binary identity $a_{z,t} - r_{z,t} \equiv x_{z,t} - x_{z,t-1}$ (where $r_{z,t} = a_{z,t} - x_{z,t} + x_{z,t-1} \in \{0,1\}$), for trailing $R8$-eligible historical days $s \in \mathcal{S}_D$ ($|\mathcal{S}_D| \le M$, all satisfying $s + 8 \le D$, using `F2-R8` PIT residuals $e^{(s)}_{z,t} = y^{(s)}_{z,t} - \hat{y}^{(s)}_{z,t}$):
$$\xi_t^{(s)}(x) = \sum_{z=1}^{Z} e_{z,t}^{(s)}(x_{z,t} - x_{z,t-1}), \qquad u_t^{(s)} \ge -\xi_t^{(s)}(x), \quad u_t^{(s)} \ge 0$$
$$P_t(x; \beta) = (1-\beta)\,\frac{1}{|\mathcal{S}_D|}\sum_{s \in \mathcal{S}_D} u_t^{(s)} + \beta \sum_{z=1}^{Z} \hat{\sigma}_{z,t}(a_{z,t} + r_{z,t})$$
where $\hat{\sigma}_{z,t} = \frac{1}{|\mathcal{S}_D|}\sum_{s \in \mathcal{S}_D} |e^{(s)}_{z,t}|$ (L1 residual scale matching the L1 unit of $u_t^{(s)}$ so $\beta \in [0, 1]$ is scale-consistent). Stage 1 solves:
$$\max_{x \in \mathcal{X}(I, K, c, B)} \sum_{t=0}^{T-1}\sum_{z=1}^{Z} \hat{y}_{z,t}\, x_{z,t} - \lambda \sum_{t=1}^{T-1} P_t(x; \beta)$$
followed by certified Stage 2 churn minimization preserving the Stage 1 objective within $\epsilon_{\text{tol}} = 10^{-7}$.

- **Exact Theoretical Scope:** $u_t^{(s)}$ measures single-hour transition downside at swap hour $t$; 24-hour lookahead is inherited from the existing `Nominal MILP` objective $\sum_{t,z}\hat{y}_{z,t} x_{z,t}$. Because $|\text{In}_t| = |\text{Out}_t|$, $\xi_t^{(s)}$ cancels **additive** common citywide shocks ($e_{z,t} = \mu_t + \eta_{z,t}$), **not** multiplicative/proportional shocks. Whether `UAS-Q`'s coverage loss was driven by 1-hour myopia is explicitly treated as a working hypothesis.

### 3.2. Optimizer's Curse Calibration Diagnostic (Mandatory on Dev)
For every candidate $(\lambda, \beta, M)$ on Dev (`May–Jun`, $n=61$, $K=10, c=2$), compute:
- Ex-ante predicted downside penalty of the chosen schedule: $\hat{R}_{\text{pred}} = \sum_{d,t \ge 1} P_t(x^*_d; \beta)$
- Ex-post realized downside swap error: $R_{\text{real}} = \sum_{d,t \ge 1} \max\!\big(0,\; -\sum_{z=1}^Z e^{\text{real}}_{d,z,t}(x^*_{d,z,t} - x^*_{d,z,t-1})\big)$
- **Calibration Ratio:** $\text{CalRatio} = \hat{R}_{\text{pred}} / \max(R_{\text{real}}, 10^{-9})$.

### 3.3. Pre-Specified Dev Selection Rule (`K=10, c=2`, `F2-R8`)
- **Locked Grid:** $\lambda \in \{0.1, 0.25, 0.5, 1.0, 1.5, 2.0\}$, $\beta \in \{0.0, 0.25, 0.5, 1.0\}$, $M \in \{28, 56\}$ (`48` configurations, plus $\lambda=0$ Nominal baseline).
- **Primary Rule (Constrained Coverage Maximization):**
  1. Keep only configurations satisfying ALL three Dev constraints:
     - `dev_neg_gain_rate <= dev_greedy_neg_gain_rate`
     - `dev_mean_churn <= dev_nominal_mean_churn`
     - `0.5 <= calibration_ratio <= 2.0`
  2. Among passing configurations, select the one maximizing **Dev pooled coverage** (deterministic tie-break: lower `dev_neg_gain_rate`, then smaller $\lambda$, then larger $\beta$, then larger $M$).
  3. **Pareto Check & Honest Fallback:** If the winning configuration has `dev_pooled_coverage < dev_greedy_pooled_coverage` (or if NO configuration passes step 1), log explicitly before touching D2 that `Swap-Risk MILP` **failed to Pareto-dominate `Greedy Cap-2` on Dev**. In the fallback case (empty step-1 set), select the configuration maximizing Dev pooled coverage subject to `dev_neg_gain_rate <= dev_nominal_neg_gain_rate - 1.0 pp` and `0.5 <= calibration_ratio <= 2.0` (or unconstrained max coverage with `neg_gain < nominal` if still empty) solely as an exploratory trade-off comparator — without expanding the grid or altering criteria.
