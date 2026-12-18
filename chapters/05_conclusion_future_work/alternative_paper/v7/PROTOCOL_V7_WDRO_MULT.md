# Protocol V7 — Exact W1-DRO Reformulation & Multiplicative Shock Ablation

**Protocol ID:** `V7-WDRO-MULT-20261218`  
**Expected Git Tag:** `v7-wdro-mult-frozen`  
**Scientific status:** **POST-HOC ABLATION**. Yellow Taxi (2026-07 to 2026-09) and HVFHV D2 were opened in V5/V6. Only the base `e_add` point \((\lambda,\beta,M)=(0.5,0.25,28)\) retains the V5 `PRE-LOCKED ZERO-SHOT` label. All `M1/M2` rows are labelled `post-hoc ablation`.

**Source freeze:** `v5-detour-wp-d2-protocol-frozen`, `v5-wp-a2-a3-protocol-frozen`, `v5-dataset2-confirmatory-frozen`, `v6-frontier-mechanism-frozen`.

---

## 1. Residual variants (zero new hyperparameters)

For origin day \(D\), trailing \(R8\)-eligible days satisfy \(s+8\le D\). The forecast at day \(s\) is
\[
\hat y_{z,t}^{(s)}=\frac{1}{4}\sum_{L\in\{14,21,28,35\}}y_{z,t}^{(s-L)} .
\]
The anomaly scale is the scalar
\[
\hat m_t^{(s)}=\frac{\sum_z y_{z,t}^{(s)}}{\max\{\sum_z \hat y_{z,t}^{(s)},10^{-9}\}} .
\]

1. `e_add` (additive baseline, V5/V6):
   \[
   e_{z,t}^{(s)}=y_{z,t}^{(s)}-\hat y_{z,t}^{(s)}.
   \]
2. `e_mult_m1` (realized-scale residual):
   \[
   \tilde e_{z,t}^{(s)}=y_{z,t}^{(s)}-\hat m_t^{(s)}\hat y_{z,t}^{(s)}.
   \]
3. `e_mult_m2` (forecast-scale residual):
   \[
   \bar e_{z,t}^{(s)}=\frac{y_{z,t}^{(s)}}{\max\{\hat m_t^{(s)},0.1\}}-\hat y_{z,t}^{(s)}.
   \]

All use \(M=28\) trailing days, full \(263\) zones, \(K=10\), \(c=2\), and the shared hour-00 initialization. Before solving, print the `min / p01 / p50 / p99 / max` of \(\hat m_t^{(s)}\) on both datasets and record whether the `0.1` clamp is ever active.

---

## 2. W1-DRO reformulation (Theorem 1 scope)

At transition hour \(t\), let \(d_{z,t}=x_{z,t}-x_{z,t-1}\) and
\[
\hat\sigma_{z,t}=\frac1M\sum_s |e_{z,t}^{(s)}|,\qquad
L_t(x)=\sum_z \hat\sigma_{z,t}|d_{z,t}|.
\]
Let \(P_M=\frac1M\sum_s\delta_{e^{(s)}_{:,t}}\) and use the normalized metric
\[
c_t(e,e')=\max_{z:\hat\sigma_{z,t}>0}\frac{|e_z-e'_z|}{\hat\sigma_{z,t}},
\]
with zero coordinates excluded from the max. For the swap loss \(\ell_t(e)=\max(0,-\sum_z e_zd_{z,t})\), its Lipschitz constant under \(c_t\) is \(L_t(x)\). Hence the Kantorovich dual of the radius-\(\rho\) W1 ball gives the upper bound
\[
\sup_{Q:W_{c_t}(Q,P_M)\le\rho}\mathbb E_Q[\ell_t]
\le \frac1M\sum_s u_t^{(s)}+\rho L_t(x),
\qquad u_t^{(s)}=\max(0,-\textstyle\sum_z e_{z,t}^{(s)}d_{z,t}).
\]
The right-hand side is the exact dual value; it is a **conservative outer bound** for the primal hinge loss when the empirical hinge is inactive on part of the support. It is also a per-hour independent ball: no cross-hour transport is allowed.

The V5 shrinkage penalty is exactly the reparameterized dual bound:
\[
P_t(x;\beta)=(1-\beta)\left[\frac1M\sum_s u_t^{(s)}+\rho L_t(x)\right],
\qquad
\tilde\lambda=\lambda(1-\beta),\quad \rho=\frac{\beta}{1-\beta}.
\]
Thus `Pure SAA` is \(\rho=0\), `Swap-Risk` is \(\rho=1/3\), and `Pure Diag L1` is the \(\rho\to\infty\) limit with \(\tilde\lambda\rho\) fixed. Under uniform demand rescaling \((y,\hat y)\mapsto\alpha(y,\hat y)\), \(\hat\sigma\mapsto\alpha\hat\sigma\), so the penalty and optimizer are scale invariant.

**Claim discipline:** the paper must call the primal W1 inequality conservative where relevant, and must not claim that the hinge robust optimum equals the dual bound on supports where the hinge is inactive.

---

## 3. Evaluation

### 3.1 Same locked parameters
\((\lambda,\beta,M)=(0.5,0.25,28)\), equivalently \((\tilde\lambda,\rho)=(0.375,1/3)\), for `e_add`, `e_mult_m1`, and `e_mult_m2`.

### 3.2 Matched churn (\(\approx28\)/day)
For `M1/M2`, sweep
\[
\lambda\in\{0.25,0.50,0.65,0.80,1.00,1.25\},\quad \beta=0.25,\quad M=28,
\]
select the closest daily churn to the anchors `28.15` (HVFHV D2) and `28.80` (Yellow Taxi), and report a linear interpolation check between adjacent grid points.

### 3.3 Comparator schedules
Use the frozen V6 schedule archive for `Nominal_MILP`, `Greedy_Cap2`, `ConstCost_g15`, `ConstCost_g10`, `PureDiagL1_lam0.5`, `SwapRisk_lam0.5`, and hysteresis anchors. Add the unscaled `PureDiagL1` \((\lambda=0.25,\beta=1)\) by a V7 replay/solve. `e_add` at the locked point must reproduce the V5/V6 anchors:
- HVFHV D2: `14.0657%` coverage, `28.15` churn, `19.42%` neg-gain all-23.
- Yellow Taxi: `37.7940%` coverage, `28.80` churn, `17.96%` neg-gain all-23.
- `92/92` certified on both datasets.

### 3.4 Metrics
For every grid row:
1. `pooled_cov_pp`, `mean_churn`, `n_certified/92`.
2. `neg_gain_all23_pct` (denominator \(92\times23\)) and `neg_gain_cond_pct` (denominator swap hours).
3. `exp_gain_per_swap`, `real_gain_per_swap`, `shortfall_pct`.
4. `R_real_raw` from `e_real=y-w` and `R_real_rel` from the variant's realized residual (`e_add`, `M1`, or `M2`).
5. `Loss_real = sum max(0,-y_t^T d_t)` over all transitions.
6. `CalRatio_rel = R_pred/R_real_rel` and `CalRatio_raw = R_pred/R_real_raw`, where `R_pred = compute_ex_ante_penalty`.
7. Daily series needed for paired inference.

### 3.5 Paired inference
13 contiguous weekly blocks (`make_contiguous_blocks(92, d2_mode=True)`), MBB-7d with \(R=10{,}000\), seed `20261219`, and exact two-sided 13-block sign-flip tests. Contrast `M1/M2` against `e_add`, `ConstCost` (\(\gamma=15\) HVFHV, \(\gamma=10\) Yellow), unscaled `PureDiagL1` \(\lambda=0.25\), rescaled `PureDiagL1` \(\lambda=0.5\), and `Greedy_Cap2`. Report raw and Holm-adjusted \(p\) for coverage, neg-gain all-23, conditional neg-gain, and `Loss_real`; report MBB intervals for coverage, neg-gain, and realized gain per swap.

At both \(\lambda=0.5\) and the matched-churn point. Include every win, tie, and loss in `FINAL_RESULTS_LEDGER.csv`.

---

## 4. Decision gate after Phase 2a

| Phase 2a outcome | Required action |
| --- | --- |
| **Branch 1 — clear M1/M2 improvement.** At matched churn, conditional neg-gain is clearly below `Greedy Cap-2`, or the Yellow `ConstCost gamma=10` contrast has Holm \(p<0.05\), while coverage is unchanged and `CalRatio_rel in [1.0,1.5]`. | Put `M1/M2` into the main text as an additive-vs-multiplicative shock ablation. Optionally run Phase 2b (\(w_s\), \(M=56\), \(M_eff=1/\sum w_s^2\ge24\)) only on Yellow. |
| **Branch 2 — only slight improvement / tie.** Coverage, conditional neg-gain, and `Loss_real` differ by \(\le0.5\) pp or are non-significant after Holm. | Stop before Phase 2b. Keep `e_add` as the primary model and report a short negative/diagnostic result: multiplicative shock cancellation does not materially improve because errors near rank 10 are mostly zone-local idiosyncratic noise. |
| **Branch 3 — M1/M2 worse than e_add or materially more timeouts.** | Stop immediately; report the loss honestly in Discussion/Ablation and focus the paper on the W1-DRO dual reformulation. |

No new zero-shot dataset may be introduced in this protocol. Any future zero-shot extension must use Chicago TNP or NYC Q4 2026 out-of-time, never NYC Green Taxi.

---

## 5. Mandatory verification

```bash
.venv/bin/python -m unittest scripts/chapter_05/alternative_paper/v7/test_v7_wdro_and_mult.py -v
.venv/bin/python scripts/chapter_05/alternative_paper/v5/regen_manuscript_tables.py --check
.venv/bin/python scripts/verify_all.py
```

Required outputs:
- `test_v7_wdro_and_mult.py`: 4/4 PASS.
- `v7_mult_shock_grid.csv`: all `e_add`, `M1`, `M2` rows with the seven metric groups above.
- `v7_mult_shock_contrasts.csv`: raw and Holm-adjusted \(p\) at both evaluation points.
- `scripts/verify_all.py`: `FINAL REPOSITORY VERIFICATION: ALL PASSED`.
