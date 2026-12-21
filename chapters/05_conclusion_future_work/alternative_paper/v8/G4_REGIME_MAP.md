# G4 Regime Map — C1+C2 with C3 as an exploratory negative result

This map summarizes the completed G1, G2, and G4 evidence under the frozen V8 protocol. G4 Q3/2025 results are retrospective structural transfer, not prospective deployment evidence. London is a separate station-level cross-domain stress test and is not pooled into NYC inference.

| Operating regime / requirement | Recommended method | Evidence and boundary |
|---|---|---|
| Very short decision latency; decisions must be made one hour at a time; no daily lookahead budget management | Greedy Cap-c | It is the myopic reference and has low runtime. Q3 finite-budget ablation shows that a 24-hour horizon changes coverage and `D_d` together; it does not establish universal dominance. |
| Finite-horizon objective with separable per-zone rewards and directional add/remove costs; no aggregate `B_sw` and no risk hinge | DAG-MCF / LP-TU | G0 proves exact integrality for this sufficient subclass. Use the LP-TU route when the assumptions hold; report `tu_integrality_ok`, leave `g_opt` blank, and report `T_comp_s` separately. |
| No `B_sw`, but an operational fixed fee per swap is substantively justified | MCF-ConstCost | The fixed fee can express a direct switching penalty. It is not scale invariant when outcome and forecast scales change but the fee is held fixed. Treat fee choice as an operational input, not a scale-free robustness result. |
| No `B_sw`; switching aversion should scale with the magnitude of forecast error | MCF-PureDiagL1 | This homogeneous diagonal penalty passed the sampled G4 controlled-scale schedule checks (64/64 comparisons) and retains the TU LP structure for the no-`B_sw` subclass. |
| Risk-sensitive objective where distributional robustness is required | DRO only after a formulation and feasibility audit; current OpLoss-DRO is not a primary recommendation | G2 Door 1 failed overall (Yellow passed, HVFHV failed matched-churn and NI); Door 2 failed for both services against σ-Hysteresis. At ρ=1/3, 4,229/4,232 hour-days (99.93%) had ρ<ρ_min; OpLoss-b0 had 4,232/4,232 infeasible. The reported outer bound therefore does not establish tightness for the restricted `y≥0` problem. Keep OpLoss-DRO labeled exploratory/post-hoc and report infeasible hour-days separately. |
| Transfer beyond NYC | London station-level stress test as a bounded diagnostic | G4 includes 92 Q3 days and 810 stations in the pre-Q3 universe. It is a stress test, not a confirmatory generalization claim, and is not evidence that rescues C3. |

## Interpretation of C2 ablations

The no-`B_sw` Q3 comparison and the finite-`B_sw` ablation answer different questions. Under `B_sw=∞`, the comparison isolates the finite-horizon schedule against hourly Greedy subject to the same K, hourly cap, initial state and objective. Under finite `B_sw`, both policies receive the same daily swap budget derived from Greedy Cap-c, so the estimate combines horizon lookahead and cross-hour budget management. `B_sw` is measured in swaps/day; symmetric-difference churn is `2 × swaps`. Do not attribute the finite-budget contrast to the hourly cap alone.

LOZO results for Zone 231 show positive pooled-coverage differences for Full-Horizon at both caps in both services, with larger deltas at c=1 than c=2. These deletion checks are descriptive robustness analyses on the specified Q3 panel, not an additional confirmatory family. All significance and interval calculations use `stable_topk/metrics_v8.py` and the frozen MBB/sign-flip settings.
