# Stage D implementation amendment and regression record

> **Pre-D2 implementation snapshot.** This record documents the implementation and C3b regression checks completed before real July–September evaluation. Its statements that no real targets had yet been opened describe the state at that time; D2 was later executed under the approved amendment. Current run results are in `STAGE_D2_RESULTS.md`.

**Record:** D-EXEC-001  
**Updated:** 30 November 2026  
**Scientific protocol:** unchanged; see [`STAGE_D_PROTOCOL.md`](STAGE_D_PROTOCOL.md)  
**July–September target access at this snapshot:** not yet performed; the later approved execution is recorded in `STAGE_D2_RESULT_MANIFEST.json`.

## Implementation completed

The schedule-first runner is implemented in `scripts/chapter_05/alternative_paper/v3/stage_d_runner.py`. It separates point-in-time forecast/history access, schedule generation and commitment, realized-label evaluation, constrained hindsight oracle, and chronological origin iteration. Development inputs are bounded to January–June. A separate synthetic-fixture mode permits exercising July–September date logic using fabricated panel data only; it requires an explicitly synthetic fixture manifest and cannot be enabled by the normal CLI. No actual July–September source was opened.

Each origin's schedules are saved before scoring, with schedule and source identities committed in a checksum manifest. The evaluator verifies the commitment before reading labels. Forecast feature timestamps and residual availability cutoff are checked against the frozen eight-day availability lag. Daily missing or incomplete history is skipped under the frozen rule and recorded; an incomplete target day is not silently treated as zero. The test suite covers schedule/evaluator separation, tamper rejection, chronological and point-in-time bounds, missing history, feasibility, pooled coverage, and solver certification.

## Hourly-cap regression audit of C3b

The C3b source run (`c3b_full_20261130_01`) stores metrics and solver diagnostics but **does not contain the original policy schedule arrays**. Therefore, the audit deterministically replayed the legacy and corrected policy implementations against the archived May–June development inputs and verified the legacy replay against stored metrics before rebuilding only affected policy-origin outputs. This limitation is retained in the record; the replay is not misrepresented as byte-for-byte comparison with archived original schedules.

| Policy | Replayed origins | Affected origins | Legacy over-cap transitions | Corrected max additions/hour |
|---|---:|---:|---:|---:|
| UAS-Q (q=.20) | 61 | 61 | included in 937 total | 2 |
| UAS-SD | 61 | 59 | included in 937 total | 2 |
| Fixed gain 5 | 61 | 61 | included in 937 total | 2 |
| Fixed gain 10 | 61 | 61 | included in 937 total | 2 |
| **Total** | **244** | **242** | **937** | **2** |

The cap correction applies at each hourly transition, so it also changes Fixed gain 5 and UAS-SD; these were audited rather than assuming the defect affected only the two policies initially reported. The corrected per-origin schedules and metrics are in `data/benchmarks/alternative_pickup_hotspots/v3/c3b_hourly_cap_regression_20261130_03/`.

Corrected May–June development summaries (61 origins each; descriptive only):

| Policy | Coverage mean (%) | Churn mean | Constrained regret mean (pp) | Negative-switch fraction mean (%) |
|---|---:|---:|---:|---:|
| Fixed gain 10 | 14.0569 | 33.377 | 0.3957 | 17.676 |
| Fixed gain 5 | 14.0622 | 35.377 | 0.3903 | 19.743 |
| UAS-Q | 14.0168 | 28.754 | 0.4358 | 11.618 |
| UAS-SD | 13.9942 | 24.148 | 0.4584 | 5.631 |

Relative to the archived C3b summaries, Fixed gain 10 changes from 14.0701% coverage / 36.328 churn / 0.3825 pp regret / 19.102% negative-switch fraction; Fixed gain 5 from 14.0138% / 37.049 / 0.4388 pp / 20.670%; UAS-Q from 14.0470% / 31.148 / 0.4056 pp / 12.616%; and UAS-SD from 14.0196% / 25.180 / 0.4330 pp / 5.488%. Corrected metrics replace those four policy series in the cap-fixed matched-ablation artifact; the nominal MILP and Greedy Cap-2 series are unchanged. These are development results and do not establish superiority.

## Stage D development cross-check

A single development origin (30 June 2026) was generated and scored with the Stage D runner, then compared with the C3 reference implementation and the cap-corrected C3 metrics. The F2-R8 forecast matrix, eligible residual-history dates and values, and evaluation target matrix were verified identical to the C3 inputs. All four schedules were equivalent to deterministic C3 replay and feasible under the frozen common constraints. The daily budget was 39 additions; all hourly counts were at or below two. The nominal MILP forecast objective was 82,380, and its primary and secondary solver certificates had zero reported relative and absolute gap. The C3 reference comparison passed for all four policies.

| Policy | Realized coverage | Additions / daily budget | Hourly cap | Constrained regret (pp) | Reference schedule match |
|---|---:|---:|---:|---:|---|
| Nominal MILP | 12.6487% | 39 / 39 | Pass | 0.3980 | Yes |
| Greedy Cap-2 | 12.6073% | 39 / 39 | Pass | 0.4394 | Yes |
| UAS-Q | 12.4035% | 24 / 39 | Pass | 0.6431 | Yes |
| Fixed gain 10 | 12.6222% | 35 / 39 | Pass | 0.4245 | Yes |

The hindsight oracle was certified for this one development date. The schedule-first commitment, actual-label digest, objective, feasibility, and pooled estimand were recomputed by the evaluator. One origin is an implementation check, not a temporal performance result.

## Solver tolerance finding

The legacy scenario-MILP path emits SciPy's warning that `mip_abs_gap` is unrecognized by SciPy and is passed through to HiGHS. That warning alone does not prove SciPy enforced the requested absolute tolerance. Stage D does not pass `mip_abs_gap`: it requests `mip_rel_gap=0`, then independently checks solver status, finite primal/dual values, and both absolute and relative gaps against the frozen `1e-8` tolerance for the primary and secondary optimization stages. The June 30 nominal solve and constrained oracle returned optimal status with zero measured gaps. A deliberately non-optimal mocked certificate is rejected by regression test. The legacy warning is documented; it is not used as Stage D optimality evidence.

## Regression commands and results

```bash
python scripts/chapter_05/alternative_paper/v3/test_stage_d_runner.py
python scripts/chapter_05/alternative_paper/v3/test_uas_q.py
python -m py_compile scripts/chapter_05/alternative_paper/v3/stage_d_runner.py scripts/chapter_05/alternative_paper/v3/uas_q.py scripts/chapter_05/alternative_paper/v3/audit_c3b_hourly_cap_regression.py scripts/chapter_05/alternative_paper/v3/compare_stage_d_c3_reference.py scripts/chapter_05/alternative_paper/v3/c3b_matched_ablation.py
```

Results after D2 holdout-mode wiring: Stage D runner **14/14 PASS**, UAS/cap regression **4/4 PASS**, panel-builder safeguards **2/2 PASS**, compilation **PASS**. Tests use fabricated fixtures or January–June development inputs only. The synthetic temporal-panel fixture exercises a July–September-shaped rolling window, zero-target exclusion, and the approval gate without reading real holdout files. No broad C3 rerun was represented as Stage D evidence.

## Artifacts and scope

- C3b audit, corrected schedules, metrics and manifest: `data/benchmarks/alternative_pickup_hotspots/v3/c3b_hourly_cap_regression_20261130_03/`
- Corrected matched ablation: `data/benchmarks/alternative_pickup_hotspots/v3/c3b_ablation_capfix_20261130_03/`
- Stage D June 30 development dry run: `data/benchmarks/alternative_pickup_hotspots/v3/stage_d_capfix_dev_20261130_01/`
- C3 comparison record: `stage_d_c3_reference_comparison.json` in the C3b audit folder.
- Code, protocol, and output SHA-256 values: `manifest.json` in the C3b audit folder; amendment summary and freeze-manifest identity: `STAGE_D_EXECUTION_AMENDMENT_001.json`.

**Decision:** D2 implementation and development regression checks pass. The frozen real holdout remains unopened and execution remains locked until the researcher approves this execution-only amendment. No changes were made to the estimand, policy set, forecast, constraints, evaluation mode, or Stage D protocol.
