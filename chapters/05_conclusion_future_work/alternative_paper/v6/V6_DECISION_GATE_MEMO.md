# V6 Decision Gate Memo (`V6_DECISION_GATE_MEMO.md`)

- **Selected Branch:** **Branch A — Method + Mechanism + Diagnostics**
- **Chicago TNP Decision:** `OPTIONAL_2DAY_CAP`

## Evidence Summary
- Matched-churn region [25, 28, 32] significant wins for SwapRisk: vs ConstCost=True, vs PropConstCost=True, vs PureDiagL1=True (PureDiagL1 beats SwapRisk=True)
- High-sigma tertile neg-gain diff vs ConstCost: HVFHV_D2: SR -4.11pp, DiagL1 -2.27pp, Yellow_Taxi: SR -2.13pp, DiagL1 -3.83pp
- **Prop 1 Spearman (pooled c=1..3, n=276):** rho=0.7767 (p=6.26e-57); within c=1 (n=92): rho=0.6192 (p=4.73e-11); within c=2 (n=92): rho=0.3717 (p=2.64e-04).

## Matched-Churn (~28/day) Paired Contrasts
- **HVFHV_D2 | SwapRisk_lam0.5 - ConstCost_g15** (churn 28.15 vs 27.90): cov +0.0012 pp (MBB95 [-0.0050, +0.0076], p=0.71558); neg-gain -2.36 pp (MBB95 [-3.50, -1.32], p=0.00195); gain/swap -2.11
- **HVFHV_D2 | SwapRisk_lam0.5 - PropCost_k0.05** (churn 28.15 vs 27.77): cov -0.0033 pp (MBB95 [-0.0095, +0.0032], p=0.31763); neg-gain -1.89 pp (MBB95 [-2.88, -0.95], p=0.00781); gain/swap +0.94
- **HVFHV_D2 | SwapRisk_lam0.5 - PureDiagL1_lam0.5** (churn 28.15 vs 28.80): cov +0.0018 pp (MBB95 [-0.0044, +0.0086], p=0.48730); neg-gain -1.89 pp (MBB95 [-2.60, -1.18], p=0.00049); gain/swap -0.56
- **Yellow_Taxi | SwapRisk_lam0.5 - ConstCost_g10** (churn 28.80 vs 28.35): cov -0.0099 pp (MBB95 [-0.0255, +0.0052], p=0.28394); neg-gain -1.37 pp (MBB95 [-2.36, -0.33], p=0.02905); gain/swap -1.44
- **Yellow_Taxi | SwapRisk_lam0.5 - PropCost_k0.08** (churn 28.80 vs 28.35): cov -0.0054 pp (MBB95 [-0.0231, +0.0114], p=0.48462); neg-gain -2.88 pp (MBB95 [-3.83, -1.94], p=0.00049); gain/swap +1.89
- **Yellow_Taxi | SwapRisk_lam0.5 - PureDiagL1_lam0.75** (churn 28.80 vs 27.04): cov +0.0095 pp (MBB95 [-0.0086, +0.0255], p=0.28149); neg-gain +0.38 pp (MBB95 [-0.71, +1.61], p=0.56738); gain/swap -1.12
