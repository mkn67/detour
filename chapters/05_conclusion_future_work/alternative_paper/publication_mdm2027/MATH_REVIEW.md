# WP2 — Mathematical Formulation, Feasible Set & Solver Audit (`MATH_REVIEW.md`)

**Audit Date:** `2026-12-07`  
**Internal Code & Algebra Audit:** Completed by codebase verification agent (`66/66` automated unit tests executed and passing: `56/56` in `scripts/chapter_05/alternative_paper/v3` + `10/10` in `scripts/chapter_05/alternative_paper/v4`).  
**Independent External OR Reviewer Sign-Off:** **PENDING** (required to close Gate 2).

---

## 1. Distinction of Three Evaluation Concepts (Mandatory Guardrail)

To avoid conflating mathematical optimality with real-world system impact, all formulations and results maintain a strict three-way boundary:

1. **Solver Optimality:** Whether the returned binary schedule $x \in \{0,1\}^{T \times Z}$ achieves proven zero-gap optimality (`status == 0`, `mip_gap <= 1e-8`, `|value - dual_bound| <= 1e-8`) for the stated MILP objective on forecast weights $\hat{y}$ within the feasible set $\mathcal{X}$.
2. **Policy Quality:** Realized observed-pickup coverage $\frac{\sum_{t,z} y_{z,t} x_{z,t}}{\sum_{t,z} y_{z,t}}$, realized churn, constrained regret vs. certified oracle $O_2$, and negative-gain transition share measured on historical NYC HVFHV snapshots.
3. **Operational Effectiveness:** Real-world driver wait time, unmet demand reduction, vehicle idle mileage, dispatch cost, or platform revenue — **explicitly NOT established** by this formulation or dataset.

---

## 2. 7-Point Mathematical & Solver Checklist (Verified Against Implementation)

### Check 1 — Cardinality $K$, Initial Set $S_0$, Hourly Cap $c$, and Daily Budget $B$
- **Verified files:** [decision_certified.py](../../../../scripts/chapter_05/alternative_paper/v3/decision_certified.py#L51-L95), [stage_d_runner.py](../../../../scripts/chapter_05/alternative_paper/v3/stage_d_runner.py#L405-L420), [run_v4_robustness.py](../../../../scripts/chapter_05/alternative_paper/v4/run_v4_robustness.py#L497-L539).
- **Algebraic check:**
  - Variables: $x_{z,t} \in \{0,1\}$ for $t \in \{0,\dots,T-1\}$ ($T=24$), $z \in \{1,\dots,Z\}$ ($Z=263$); $a_{z,t} \in \{0,1\}$ for $t \in \{1,\dots,T-1\}$.
  - Cardinality: $\sum_{z=1}^Z x_{z,t} = K$ enforced with lower = upper = $K$ for all $t \in \{0,\dots,T-1\}$ (`decision_certified.py:75-76`).
  - Fixed hour-0 initial set: lower = upper = $I_z \in \{0,1\}$ for $t=0$ (`decision_certified.py:90-91`), where $I$ is the stable Top-$K$ of forecast `F2-R8` at hour `00` (`np.argsort(-f2[0], kind="stable")[:k]`).
  - Hourly addition cap: $\sum_{z=1}^Z a_{z,t} \le c$ for each $t \ge 1$ (`decision_certified.py:85`).
  - Daily additions budget: $\sum_{t=1}^{T-1}\sum_{z=1}^Z a_{z,t} \le B$ (`decision_certified.py:86`).
- **Midnight reset note:** At $t=0$, $x_{z,0}$ is reset to $I$ without charging $23{:}00_{D-1} \to 00{:}00_D$ swaps (`Limitation #4`).
- **Status:** **PASS (exact match).**

### Check 2 — Linearization of New Additions $a_{z,t}$
- **Verified lines:** `decision_certified.py:77-84`:
  1. $a_{z,t} - x_{z,t} + x_{z,t-1} \ge 0 \iff a_{z,t} \ge x_{z,t} - x_{z,t-1}$
  2. $a_{z,t} - x_{z,t} \le 0 \iff a_{z,t} \le x_{z,t}$
  3. $a_{z,t} + x_{z,t-1} \le 1 \iff a_{z,t} \le 1 - x_{z,t-1}$
- **Truth-table check across all 4 binary pairs $(x_{z,t-1}, x_{z,t}) \in \{0,1\}^2$:**
  - $(0,0) \implies 0 \le a_{z,t} \le 0 \implies a_{z,t} = 0$
  - $(0,1) \implies 1 \le a_{z,t} \le 1 \implies a_{z,t} = 1$
  - $(1,0) \implies -1 \le a_{z,t} \le 0 \implies a_{z,t} = 0$
  - $(1,1) \implies 0 \le a_{z,t} \le 0 \implies a_{z,t} = 0$
- Note: Since $|S_t| = |S_{t-1}| = K$ for all $t \ge 1$, every addition is paired 1-for-1 with a removal, so $\sum_z a_{z,t} = \frac{1}{2}\sum_z |x_{z,t} - x_{z,t-1}|$.
- **Status:** **PASS (exact boolean identity).**

### Check 3 — Identical Feasible Set Between Greedy and Nominal MILP
- **Verified code:** `run_v4_robustness.py:521-532` and `stage_d_runner.py`.
- For every `(origin, K, cap)`, `Greedy Cap-c` runs first from `initial` and produces realized additions `budget = churn(greedy)` (`churn(S)` sums `S[1:] & ~S[:-1]`).
- `Nominal MILP` is then solved with the exact same `(K, cap, budget, initial)`.
- Because `Greedy Cap-c` only swaps incoming zone `add` and outgoing zone `remove` when `score[add] > score[remove]`, `Greedy` always satisfies $x_0 = I$, $|S_t|=K$, $\sum_z a_{z,t} \le c$, and $\sum_{t \ge 1, z} a_{z,t} = B \le B$. Therefore Greedy's schedule is always a feasible point inside Nominal MILP's feasible polyhedron $\mathcal{X}(I, K, c, B)$.
- **Caveat noted for WP3-C (`3B`):** In `3B`, `F1-R8-lag14` and `F4-R8` reuse `initial` and `budget` derived from **`Greedy(F2-R8)`**, which isolates ranking/forecast differences under a **fixed common feasible set** (`fixed-budget sensitivity`), rather than letting each forecast define its own Greedy budget (`policy-specific budget sensitivity`).
- **Status:** **PASS (exact common feasible set in D2, 3A, and fixed-budget 3B).**

### Check 4 — Two-Stage Solve of Nominal MILP (Primary Objective & Tie-Break)
- **Verified lines:** `decision_certified.py:92-127`, `stage_d_runner.py:48-57`.
- **Stage 1 (Primary):** Minimize $-\sum_{t=0}^{T-1}\sum_{z=1}^Z \hat{y}_{z,t} x_{z,t}$ over $\mathcal{X}(I, K, c, B)$ (`mip_rel_gap = 0.0`). Certified only if `status == 0`, `mip_gap <= tol`, and `|fun - mip_dual_bound| <= tol` (`tol = 1e-8` in `stage_d_runner.py` / `1e-8` in `decision_certified.py`). If primary fails certification, **Stage 2 does not run** and no incumbent is returned.
- **Stage 2 (Secondary Tie-Break):** Subject to $\sum_{t,z} \hat{y}_{z,t} x_{z,t} \ge \text{best} - \epsilon_{\text{obj}}$ (`objective_tolerance = 1e-8` on raw predicted counts in `stage_d_runner.Protocol`, `1e-7` default in standalone `decision_certified.optimize`), minimize total additions $\sum_{t=1}^{T-1}\sum_{z=1}^Z a_{z,t}$. Certified under the same gap/bound criteria.
- **Implication verified in data:** Secondary churn minimization explains why Nominal MILP uses **fewer** swaps than Greedy's budget (`35.78` vs `36.47` mean swaps/day on D2 `F2-R8` in `3B`) whenever an equal-predicted-pickup schedule avoids unnecessary churn!
- **Observation for external OR reviewer:** Since $\hat{y}_{z,t}$ are real-valued forecast weights (not strictly integers), `1e-8` absolute tolerance on raw sum prevents rounding infeasibility of the primary solution while being practically zero compared to daily pickup sums ($\sim 10^5$–$10^6$). Still, confirm whether solver tie-breaking across remaining equal-churn/equal-score optima (documented as solver-dependent rather than canonical) raises any concern.
- **Status:** **PASS (audited).**

### Check 5 — Oracle Feasibility Consistency (`O1` vs `O2`)
- **Verified lines:** `stage_d_runner.py:742-759` and `D2` synthesis.
- **Unconstrained Oracle ($O_1$):** Per-hour exact Top-$K$ on realized pickups $y_{z,t}$ (`cap = K`, unbounded churn; benchmark upper bound without stability limits).
- **Constrained Hindsight Oracle ($O_2$):** Calls `_solve_nominal(actual, initial, budget, protocol)` — i.e., **the exact same `_solve_nominal` / `decision_certified.optimize` solver and exact same `(initial, K, cap, budget)` feasible set $\mathcal{X}(I, K, c, B)$**, replacing forecast weights $\hat{y}$ with realized pickups $y$.
- **Sanity guard (`stage_d_runner.py:755-757`):** Enforces `realized_coverage(policy) <= oracle_coverage` up to floating-point noise, failing hard otherwise.
- **Note:** $O_2$ is computed for D2 (`92/92`) and all `3B` runs (`92/92` D2 + `61/61` dev); `3A` intentionally omits per-cell constrained oracles across the 18 cells per [ROBUSTNESS_PROTOCOL_20261207_01.md](../v4/ROBUSTNESS_PROTOCOL_20261207_01.md#L27).
- **Status:** **PASS (identical feasible set).**

### Check 6 — `UAS-Q` PIT Residual Safety & Scope Boundary
- **Verified lines:** [uas_q.py](../../../../scripts/chapter_05/alternative_paper/v3/uas_q.py#L47-L139), [stage_d_runner.py](../../../../scripts/chapter_05/alternative_paper/v3/stage_d_runner.py#L331-L368), [run_v4_robustness.py](../../../../scripts/chapter_05/alternative_paper/v4/run_v4_robustness.py#L540-L566).
- **Point-in-time cutoff check:** `PointInTimeHistoricalProvider.history(origin)` requires `history_day + 8 calendar days <= origin` (`cutoff = origin - 8 days`) and takes the trailing `28` complete residual days. No same-origin or post-cutoff labels enter `history`.
- **Pairwise computation:** `pooled_delta_quantile` computes `alpha = 0.20` linear quantile of `(residual[d, h, add] - residual[d, h, remove])` over those `28` days for exact pair `(h, add, remove)`. Zero future-label leakage; verified by unit tests (`test_residual_history_excludes_labels_not_yet_available`).
- **Methodological boundary:** `28` observations per exact pair without cross-pair shrinkage is explicitly flagged in docstring and protocol as an *in-sample development exploratory comparator*, not calibrated decision uncertainty; retained solely as a secondary comparator in `3A` (`K=10`) and D2.
- **Status:** **PASS (leakage-free; non-primary exploratory role enforced).**

### Check 7 — Independent Feasibility & Gap Verification of Oracle & Solver Certificates
- **Verified code:** `stage_d_runner.py:662-672`, `run_v4_robustness.py:441-455`, and unit tests (`test_decision_certified.py`, `test_stage_d_runner.py`).
- Every certified MILP (`Nominal` and `Hindsight Oracle`) passes:
  1. Primary & secondary `status == 0`, finite `mip_gap <= 1e-8`, finite `|value - dual_bound| <= 1e-8`.
  2. Integrality check (`max(|x - rint(x)|) <= 1e-5`).
  3. Independent schedule validator (`stage_d.validate_schedule`): exact `schedule[0] == initial`, exact cardinality `K` every hour, hourly additions `<= cap`, total additions `<= budget`.
- Verified counts in data: `92/92` D2 constrained oracle certificates (`stage_d_d2_20261130_01`), `92/92` D2 `Nominal MILP` certificates, `549/549` dev + `828/828` D2 (`1,377/1,377`) certified `Nominal MILP` solves in V4 `3A`, and `183/183` dev + `276/276` D2 (`459/459`) certified `Nominal MILP` solves + `153/153` (`61` dev + `92` D2) certified constrained oracles in V4 `3B`.
- **Status:** **PASS on certificate logic; exact solve counts verified in WP3 `FINAL_RESULTS_LEDGER.csv`.**

---

## 3. Verification Test Execution Log (`2026-12-07`)

| Suite | Command | Result |
| :--- | :--- | :---: |
| V3 Formulation, Solver, Leakage, Runner | `.venv/bin/python -m unittest discover -s scripts/chapter_05/alternative_paper/v3 -p 'test_*.py' -v` | **56 / 56 PASS** (`4.305s`) |
| V4 R8 Grid, Diagnostics, Robustness | `.venv/bin/python -m unittest discover -s scripts/chapter_05/alternative_paper/v4 -p 'test_*.py' -v` | **10 / 10 PASS** (`1.022s`) |

---

## 4. Independent External OR Reviewer Sign-Off Template (For Human Gate 2)

> **Instructions for Independent OR Reviewer:** Please inspect Sections 1–2 above alongside `decision_certified.py` and `stage_d_runner.py` and record sign-off below.
- **Reviewer Name & Affiliation:** `________________________`
- **Date:** `________________________`
- **Checklist Status:** `[ ] All 7 checks confirmed` | `[ ] Revisions requested (see issue list below)`
- **Open Issues Found:** `(None recorded in internal audit; external log goes here)`

---

## 5. V7 $W_1$-DRO Dual Audit (`2026-12-18`)

- **Scope:** Theorem~1 and Corollary~1 in `manuscript_src/main.tex`; implementation in `scripts/chapter_05/alternative_paper/v7/v7_common.py` (`wdro_dual_bound`, `normalized_lipschitz`, `make_residual`).
- **Algebraic checks:**
  1. Normalized metric $c_t(e,e')=\max_{z:\hat{\sigma}_{z,t}>0}|e_z-e'_z|/\hat{\sigma}_{z,t}$ bounds $|\sum_z d_{z,t}(e_z-e'_z)|\le L_t(x)c_t(e,e')$ with $L_t(x)=\sum_z\hat{\sigma}_{z,t}|d_{z,t}|$, so $\ell_t(e)=\max(0,-\sum_z e_z d_{z,t})$ is $L_t$-Lipschitz.
  2. Kantorovich dual of the radius-$\rho$ ball gives the dual upper bound (`eq:w1dual`); the exact V5 penalty reparameterization is $\tilde{\lambda}=\lambda(1-\beta)$, $\rho=\beta/(1-\beta)$, which reduces to `Pure SAA` ($\beta=0$) and `Pure Diag L1` ($\beta\to1$ with $\tilde{\lambda}\rho$ fixed).
  3. Uniform demand scaling $(y,\hat y)\mapsto\alpha(y,\hat y)$ maps $\hat\sigma\mapsto\alpha\hat\sigma$ and leaves the normalized penalty scale invariant (Corollary~1(ii)).
- **Claim discipline:** Exact equality in `eq:w1dual` holds on unbounded $\mathbb{R}^Z$ and serves as a **conservative outer bound** on the physical nonnegative support ($y_{z,t}\ge 0 \Leftrightarrow e_{z,t}\ge -\hat{y}_{z,t}$); it also states the per-hour independent-ball limitation (no cross-hour mass transport).
- **Executed tests:** `.venv/bin/python -m unittest scripts/chapter_05/alternative_paper/v7/test_v7_wdro_and_mult.py -v` — **4/4 PASS** (`test_01_exact_w1_dual_reformulation`, `test_02_exact_multiplicative_shock_cancellation`, `test_03_m2_sign_equivalence`, `test_04_scale_invariance_of_optimizer`).
- **Status:** **PASS (internal algebra + implementation audit; external OR sign-off still pending).**
