# Claim-Evidence Update — cap correction and Stage D runner

**Date:** 30/11/2026

| Claim | Evidence | State |
|---|---|---|
| 4,119 P2 candidate pairs show negative realized gain | `c3_decision_20261130_01/candidate_pairs.csv` | Verified descriptive: 22.70% negative |
| C3b Nominal MILP remains the selected primary method on the frozen development comparison | Cap-corrected 61-origin metrics and `c3b_ablation_capfix_20261130_03/matched_ablation.csv` | Supported within viewed May/June development only: Nominal retains the highest mean coverage and lowest mean regret among frozen policies; no holdout claim |
| UAS-Q is specified with PIT residuals | `UAS_Q_FORMULATION.md`, `uas_q.py` | PASS formulation; calibration and holdout not proven |
| Hourly-cap repair restores the frozen cap without changing the policy objective or tuning | `c3b_hourly_cap_regression_20261130_03/`; `C3B_FULL_DEVELOPMENT_REPORT.md` | 242 affected origins corrected; 937 legacy over-cap transitions; corrected schedules obey cap 2. Legacy replay was verified against stored metrics because original schedule arrays were not archived. |
| Joint-day improves boundary CRPS or interval score | `r8_boundary_replay_20261130_01`, `c3a_paired_20261130_01` | NOT SUPPORTED |
| Stage D implementation passes development/fixture safeguards | `stage_d_runner.py`, `test_stage_d_runner.py`, `STAGE_D_RUNNER_VERIFICATION.md` | PASS on synthetic/development only; no real July–September rows read before D2 approval |
| July–September D2 results | `stage_d_d2_20261130_01/`; current result and synthesis reports below | Updated after D2 completion; descriptive only, no statistical superiority, novelty, causal or production claim |

The correction changes observed C3b policy metrics but not the frozen method ranking: Nominal MILP remains highest in mean coverage and lowest in mean constrained regret among the compared policies. This preserves the existing development-based method selection, not a claim of general superiority.

## Stage D2 locked evaluation and D3 synthesis — 30/11/2026

| Claim | Evidence | State and limit |
|---|---|---|
| D-EXEC-001 conditions passed before D2 target access. | `STAGE_D_EXECUTION_AMENDMENT_001.json`; C3b cap regression artifacts; approved D1 manifest | APPROVED; execution-only amendment, frozen scientific protocol unchanged. |
| Locked July–September evaluation completed schedule-first for 92 calendar dates. | `stage_d_d2_20261130_01/schedule_commitment.json`, pre-score manifest, final result manifest and per-date schedules | 92/92 dates scored, 0 exclusions, 368 schedule-feasibility checks, 92/92 hindsight-oracle certificates. Descriptive only. |
| Nominal MILP vs Greedy Cap-2 pooled realized coverage difference is +0.02241 pp (+13,314 observed pickup records covered). | `STAGE_D2_RESULTS.md`; canonical JSON; daily metrics and pooled contrast | Locked snapshot result; daily difference positive 71/92 and negative 21/92. No statistical-superiority or operational-effectiveness claim. |
| UAS-Q and Fixed gain10 trade churn/negative-gain against coverage. | `STAGE_D2_RESULTS.md`; canonical D2 result JSON | UAS-Q coverage −0.08938 pp vs Greedy with lower median churn; Fixed gain10 coverage −0.00078 pp vs Greedy with median churn 33. No policy dominates every metric. |
| Constrained hindsight oracle is certified on all eligible D2 dates. | `stage_d2_results_canonical.json`, `STAGE_D2_RESULT_MANIFEST.json` | 92/92 primary and tie-break statuses optimal and within frozen tolerance. Retrospective reference, not an actionable forecast. |

Use `v3/STAGE_D2_RESULTS.md` and `v3/STAGE_D3_SYNTHESIS.md` as the current D evidence. External review remains PENDING; the run does not establish novelty, causal effect, generalization beyond the frozen snapshot or production effectiveness.
