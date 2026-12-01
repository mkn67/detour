# C3B — Ablation Report

| Effect to isolate | Evidence available | Conclusion |
|---|---|---|
| Scenario generation | Independent vs joint boundary CRPS and aggregate coverage | Joint is not better at boundary CRPS; aggregate coverage differs greatly. |
| Mean objective | Nominal and mean-scenario exploratory schedules | Both are development-only; no full-period paired regret. |
| Risk objective | Coverage-CVaR vs mean scenario on two origins | Mixed/near differences; no selection evidence. |
| Scale normalization | Raw28 vs scale21 results | Scale changes width/coverage and should remain a sensitivity, not a calibration claim. |
| Forecast | F2-R8 fixed across scenario/policy runs | Separates forecast config but not model uncertainty; no forecast ablation in this remediation run. |
| Solver/gap | Saved certificates and one-origin gap failure | Technical evidence is strong enough to fail closed, not enough to rank policies. |

No common-factor generator is added because the boundary diagnosis does not
support an advantage. UAS-Q and Regret-CVaR remain deferred. The controlled
policy expansion is not expanded to 61 origins because C3a remains PARTIAL
and the predeclared adequacy threshold is not available.
