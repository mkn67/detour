# Claim–evidence matrix — Alternative Paper 5.4

Updated 2026-12-07. Historical C-stage snapshots below are superseded by the final current-state section. “Verified” refers to the listed artifact and calculation, not upstream completeness, operational availability, external validity, or causal identification. Numeric intervals are paired block-bootstrap intervals, not a formal hypothesis test unless explicitly stated.

Artifact paths below are relative to the repository root.

> **Current gate state:** use ../v7/V7_DECISION_GATE_MEMO.md (`../v7/V7_DECISION_GATE_MEMO.md`) for V3 and [`v4/V4_FULL_GRID_RESULTS_20261207_01.md`](../v4/V4_FULL_GRID_RESULTS_20261207_01.md) for the V4 extension. Historical C-stage rows and dated snapshots below are retained for provenance. C3b is **CONDITIONAL development validation** on 61 viewed May/June origins; it is not independent validation. C3a is NO-GO for joint-day as primary. D1 is FROZEN and D2 is COMPLETE as a July–September descriptive evaluation; all V4 uses of D2 are post-hoc robustness, not a new holdout or statistical-superiority/operational-effectiveness claim.

| ID | Paper location and claim | Claim type | Evidence and check | Status and interpretation limit |
|---|---|---|---|---|
| C1 | Abstract; Results §4.2: May F2 P1 coverage is 14.1399%; P2 is 14.1101%, with churn 1,381 and 1,164. | Descriptive | `data/benchmarks/alternative_pickup_hotspots/may_backtest_20261129_01/{metrics.csv,daily_metrics.csv,schedules.parquet}`; `final_sprint_audit_20261129_01/audit.json`; `bootstrap_recomputed.json`. Recomputed coverage from covered/total and churn from schedules. | Verified for the stored May F2 protocol. May preceded the availability correction and was observed before June protocol selection; do not call it an untouched holdout. |
| C2 | Abstract; Results §4.2: May P2 reduced churn by 15.71% versus P1 and P2−P1 coverage was −0.0298 percentage points. | Descriptive + uncertainty interval | May metrics and paired 7-day bootstrap in `may_backtest_20261129_01/bootstrap_ci.json`, independently recalculated in `final_sprint_audit_20261129_01/bootstrap_recomputed.json`. | Verified calculation. Does not meet the post-pilot 20% practical target; not a formal non-inferiority test and not an operational cost estimate. |
| C3 | Abstract; Results §4.2: May P4−P2 coverage is +0.0270 percentage points, 95% interval [0.0171, 0.0394]. | Descriptive + uncertainty interval | May daily metrics, P4 schedules and paired block bootstrap; independent recomputation in final sprint audit. | Verified for this snapshot and policy set. The interval is conditional on the observed 31 days and chosen protocol. |
| C4 | Abstract; Results §4.4: June F2 P2 churn reduction is 17.53%; P2−P1 coverage is −0.0083 percentage points. | Descriptive + uncertainty interval | `june_evaluation_20261129_01/{metrics.csv,daily_metrics.csv,bootstrap_ci.json,schedules.parquet}`; `final_sprint_audit_20261129_01/{audit.json,bootstrap_recomputed.json}`. | Verified for 30 June dates. Churn target 20% not met; coverage interval includes 0; no inference to other months/cities. |
| C5 | Abstract; Results §4.4: June F2 P4−P2 coverage +0.0124 percentage points, 95% interval [−0.0020, 0.0230]. | Descriptive + uncertainty interval | June evaluation metrics and paired block bootstrap; independently recalculated. | Verified. Interval contains zero, so this is not evidence of a realized-coverage improvement under a conventional two-sided interpretation. |
| C6 | Results §4.4: June F4 secondary P4−P2 is +0.0250 percentage points, interval [0.0142, 0.0321]. | Secondary descriptive + uncertainty interval | `june_f4_forecast_20261129_01/manifest.json`, `june_f4_evaluation_20261129_01/{metrics.csv,bootstrap_ci.json}`, final audit. | Verified as a secondary analysis with F4-to-evaluator column mapping recorded. No multiplicity adjustment; do not promote to primary evidence. |
| C7 | Results §§4.1, 4.4: reported forecast MAE, WAPE and P1 coverage values. | Descriptive | `may_forecast_scores_20261129_02/forecast_metrics.csv`, `june_scores_20261129_01/forecast_metrics.csv`; `final_sprint_audit_20261129_01/{june_forecast_scores_recomputed.json,june_scores_script_recomputed.json}`; `audit_manuscript_tables.py`. | Main table values are checked to four-decimal rounding. No confidence intervals are reported for model-to-model forecast differences; do not infer statistical superiority from rank/order. |
| C8 | Results §4.4 and Abstract: F4 June WAPE (13.6994%) is lower than F2 (13.8124%), but F4 P1 coverage (14.0078%) is lower than F2 (14.0273%). | Descriptive comparison | June score artifact and independent score recomputation from the 189,360 zone-hour panel. | Verified point estimates only. No formal test or claim of general forecast superiority. |
| C9 | Introduction and Methodology: the filtered HVFHV snapshot counts observed pickups, not unmet demand or completed service opportunities. | Measurement definition | `DATA_CONTRACT.md`, panel manifests, `june_panel_20261129_01/manifest.json`. | Supported by the recorded target/filter. Upstream completeness is not established. |
| C10 | Methodology §3.1: local-naive timestamps are interpreted as America/New_York; 81 spring-DST non-existent-hour rows were quarantined. | Data-handling description | `panel_audit_20261129_03/manifest.json`, `quarantine_dst_20260308_02.parquet`, data contract and panel audit. | Verified as implemented. Source timestamps have no offset; the timezone interpretation is an analysis assumption, not provider-verified metadata. |
| C11 | Methodology and Limitations: a feature is usable at origin only if the underlying trip is complete by then; system receipt before origin remains assumed. | Availability condition / limitation | `completion_audit_20261129_01/manifest.json`, `june_completion_audit_20261129_01/manifest.json`, `features_available.py`, availability unit tests; TLC public-data page. | Completion-time checks are verified for the stored snapshot. Actual feed arrival and upstream completeness are unavailable; public monthly release does not establish a real-time internal feed. |
| C12 | Results §4.1: May F0/F3/F4 original D−1 results are not valid as day-ahead availability evidence. | Corrected interpretation | `completion_audit_20261129_01/manifest.json`, `may_forecast_scores_20261129_02/forecast_metrics.csv`, `PROTOCOL_HISTORY.md`. | Leakage is documented; values remain historical/descriptive only and are excluded from day-ahead comparative claims. F2 uses weekly lags under the completion-time audit. |
| C13 | Protocol/Results: June is a post-correction temporal evaluation, not an untouched preregistered holdout. | Protocol history | `freeze_june_20261129_01.json`, forecast and schedule manifests, `PROTOCOL_HISTORY.md`; hash comparisons in `EVIDENCE_AUDIT.md`. | Verified workflow and hash links. May had already been seen when the correction and June protocol were chosen; file timestamps are mutable metadata, not independent proof of blinding. |
| C14 | Methodology §3.3: P4 optimizes forecasted total pickup weight subject to K=10, fixed initialization, per-hour add cap 2 and a daily add budget matched to P2. | Mathematical/algorithmic description | `decision.py`, May/June schedule manifests, `policy_audit_20261129_01/`, `policy_audit_20261129_02/`, final audit feasibility checks. | Verified for audited schedules. The P2 budget is forecast-dependent and matched within each evaluated day; not a measured operating budget. |
| C15 | Results §§4.2, 4.4: P4's solver status is optimal on audited dates; P4 is not worse than feasible P2 on the predicted objective within tolerance. | Solver result / mathematical implication | May and June `solver_diagnostics.json`; 182 P4/O2 stage records in final audit; independent schedule constraint checks. | Solver reported optimal and audited constraints passed. The dominance statement concerns the forecast objective to tolerance 1e-7, not realized coverage. It is not a claim that realized performance is globally optimal. |
| C16 | Results §4.2 and Limitations: O2 is a hindsight constrained reference; May O2−P4 coverage is 0.3518 percentage points. | Oracle-based retrospective comparison | `oracle_replay_audit_20261129_01/{manifest.json,oracle_schedules.parquet,oracle_replay.csv}`, May metrics, `final_sprint_audit_20261129_01/oracle_independent_checks.json`. | Re-solved and checked for 91 days. Original O2 schedules were not retained, so comparison is to a post-hoc replay, not an original schedule hash. Oracle uses realized labels and is unavailable at forecast origin. |
| C17 | Methodology §3.4: intervals use 10,000 paired moving-block bootstrap draws, 7-day blocks, seed 20261129. | Statistical procedure | `may_backtest_20261129_01/bootstrap_ci.json`, June F2/F4 bootstrap files, `final_sprint_audit_20261129_01/bootstrap_recomputed.json`; block-length sensitivity artifacts. | Computation was independently reproduced for three sessions. This is uncertainty under the chosen resampling scheme, not a formal confirmatory design; only one month per evaluation and block sensitivity changes some interval conclusions. |
| C18 | Results §4.5: April A+B+C ablation does not improve WAPE over A+B (12.5133% vs 12.5027%). | Exploratory descriptive result | `context_ablation_20261129_01/{config.json,metrics.csv}`. | Values supported. Run occurred after June was viewed; one validation period, not a fresh holdout or evidence against feature groups generally. |
| C19 | Results §4.3: selection-frequency maps are not trip density, fairness, or a Manhattan-policy effect. | Figure definition / interpretation limit | `june_spatial_20261129_01/manifest.json`, `selection_frequency.csv`, figure-generation script; analogous May spatial artifact. | Supported by the map construction. No density-per-area or causal effect is estimated in the alternative paper. |
| C20 | Related Work: stable top-K and offline aggregate switching budgets predate this study. | Literature claim | Cohen et al., arXiv v1 §§3, 5.1, 6; published metadata in ACM/Crossref; `LITERATURE_MATRIX.md`, `LITERATURE_COMPARISON.csv`. | Verified from primary text. Do not claim a new stable top-K algorithm or superiority over prior work. Broader novelty remains unverified because search coverage is bounded. |
| C21 | Conclusion: results do not demonstrate real fleet dispatch, waiting-time, revenue, or policy impact. | Scope limitation | Target definition, policy metrics, no dispatch/supply/response data; Methods and Limitations. | Supported by study design. These outcomes were not measured; no causal or deployment-effect claim is permitted. |
| C22 | Tables §§4.1, 4.2 and 4.4 match source CSVs to four-decimal rounding. | Artifact consistency | `final_sprint_audit_20261129_01/manuscript_tables_check.json`, generated by `audit_manuscript_tables.py`. | Prior run: 54 values matched. Re-run after the current manuscript edits is required; this checks table numbers, not every prose statement or caption. |
| C23 | Output provenance: June forecast replay hash matches the frozen forecast; May/June freeze-to-forecast-to-schedule chains match recorded hashes. | Reproducibility / provenance | `june_forecast_replay_sprint_20261129_01/manifest.json`, `PROTOCOL_HISTORY.md`, freeze and run manifests. | Verified for recorded files and hashes. Hashes establish byte identity, not when labels were first accessed or source feed availability. |

## Cập nhật hợp nhất V2–V3

Các nội dung trong mục 3.6 của `PAPER_DRAFT.md` vẫn là **đề xuất chưa kiểm chứng**, không phải claim về kết quả xác nhận. Run R8 development mới tạo residual point-in-time nhất quán **theo giả định mô phỏng R8**, scenario diagnostics và một policy engineering smoke; không xác minh feed receipt, không xác nhận scenario calibration/policy efficacy, không chứng minh novelty và không phải holdout V3. Công thức lower-tail CVaR chưa được reviewer toán chuyên môn độc lập xác nhận. Các mục C1–C23 tiếp tục áp dụng cho kết quả V2 đã lưu, trong giới hạn đã ghi.

## Kết quả thăm dò V3 đã đưa vào paper, 29/11/2026

| Claim và vị trí | Nguồn | Trạng thái và giới hạn |
|---|---|---|
| §4.6: F2 May 195.672, June 189.360 zone–giờ khớp; cutoff metadata hợp lệ | `v3/characterization_20261129_01/manifest.json`, `independent_check.json` | Kiểm toán hồi cứu; receipt time chưa xác minh, không khẳng định feed sẵn có tại origin. |
| §4.6: 148/672 và 153/645 giờ có realized gain của tập đổi âm | `v3/switch_gain_20261129_01/manifest.json`, `switch_gains.csv` | Mô tả theo giờ P2 đã đổi; không chứng minh UAS hoặc hiệu quả nhân quả. |
| §4.6: interval F2 R8 68,91%, 71,63%, 73,50% trên cùng 26 origin | `v3/rolling_r8_20261129_01/independent_validation.json` | Hậu kiểm marginal, giả định R8 và kỳ đã xem; chưa có CI ghép cặp, không chọn cấu hình/khẳng định scenario calibrated. |
| §4.6: 183 history records, 0 cutoff violations, ba test | `v3/rolling_r8_20261129_01/independent_validation.json`, `test_rolling_r8.py` | Chỉ kiểm logic mô phỏng và fixture; không xác nhận receipt thật. |
| §4.6: mô phỏng AR(1) cho under-coverage của temporal bootstrap | `v3/bootstrap_diagnostic_20261129_01/manifest.json` | 200 dataset tổng hợp và 100 bootstrap; không ngoại suy tỷ lệ sang NYC. |
| §2.3: prior art về bất định taxi, scenario | `v3/PRIOR_ART_MATRIX.csv`, `v3/LITERATURE_LEDGER.md` | Miao đã đọc phần phương pháp; Li/Zhou chỉ abstract. Bounded search, novelty chưa xác minh. |

Các đường dẫn artifact `v3/` trong bảng tương đối với `data/benchmarks/alternative_pickup_hotspots/`; tài liệu và scripts nằm dưới `chapters/05_conclusion_future_work/alternative_paper/v3/` và `scripts/chapter_05/alternative_paper/v3/` tương ứng.

## Chặng C — scenario quality và formulation, 29/11/2026

| Claim và vị trí | Evidence / phép kiểm | Trạng thái và giới hạn |
|---|---|---|
| §3.6 / C1: Coverage-CVaR được chọn làm ứng viên risk-aware duy nhất; Regret-CVaR chỉ là comparator synthetic, UAS-SD/UAS-Q chưa được chọn. | `v3/C1_FORMULATION.md`; `scripts/chapter_05/alternative_paper/v3/test_tiny_scenario.py`; `scripts/chapter_05/alternative_paper/v3/test_scenario_milp.py`; `v3/CHANG_C_SCENARIO_QUALITY_REPORT.md`. | Formulation và counterexample được kiểm tra trên fixture nhỏ. **C1 PARTIAL** vì chưa review toán độc lập; không nhận novelty hoặc superiority. |
| §4.6: dưới R8 có 26 origin đủ residual history và 35 cold starts; 100 scenarios × 3 methods × 3 seeds tạo 234 records. | Run `_02` manifest; residual SHA-256 `6805930d454f1694eb3be8fbdb9fe1ca1638cc58e90480192dcf222ba902ac1b`; protocol follow-up `v3/SCENARIO_QUALITY_PROTOCOL_20261129_03.md`. | Đã kiểm từ panel/artifact. May/June đã xem; R8 là giả định, receipt timestamp chưa xác minh; seeds không phải origins độc lập. |
| §4.6: joint-day daily total nằm trong q10–q90 ở 20, 20, 21/26 theo ba seed; mean interval width 82.988–85.965; independent-cell 0, 1, 0/26 với width 5.250–5.417; zone-shift 1/26 mỗi seed. | `scenario_quality_audit_20261129_02/{summary_by_method_seed.csv,summary.json}`; independent replay `_02/independent_metric_audit_20261129_02/audit.json`: 78 rows, 624 comparisons, 0 mismatch. | Mô tả/thăm dò, q10–q90 nominal 80%; seed ranges không phải confidence intervals. Daily joint interval rất rộng; replay chỉ interval metrics, không xác nhận calibration/usefulness. |
| §4.6: corrected within-hour group correlation là joint 0.6159–0.6271, independent-cell −0.0008–0.0006, zone-shift −0.0458–−0.0410; lịch sử 0.5952. | Run `_02` `summary_by_method_seed.csv`; protocol `_03`; correction code hash trong run manifest. Run `_01` cross-group metric bị superseded vì loại 5.592/5.616 slots. | Diagnostic mô tả, không có test/CI dependence; joint correlation cao hơn history không chứng minh calibrated. Hourly lag-1 gần history hơn controls trong mẫu này; energy score không đồng thuận. |
| C1/C2: normalized scenario-CVaR MILP có test fixture và synthetic pilot, không phải hiệu quả NYC. | `FORMULATION_SOLVER_REVIEW_20261129_01.md`; 25/25 unit tests; pilot `_04` manifest với input/code hashes, SciPy/HiGHS versions, status/gap, oracle/main time. | Review do cùng agent, không độc lập; test 48 fixture/parameter/objective comparisons và synthetic 3/8/16 scenarios. C1 PARTIAL; chưa novelty, runtime scale hoặc policy benefit claim. |
| Chặng C trước R8 follow-up: chưa có policy V3 run trên NYC. | Closure review và manifest trước R8 development. | Trạng thái lịch sử; superseded về việc đã chạy engineering smoke, không phải về kết luận calibration/holdout. |
| Chặng C lịch sử trước exploratory: policy engineering smoke một origin trên NYC; sau đó có hai origin exploratory. | `v3/C_STAGE_CLOSURE_20261129_02.md`; run `r8_development_20261129_01/manifest.json`, `smoke_policy_metrics.csv`, `independent_audit.json`, `policy_expansion_failure.json`. | 8 schedules tại 15/05, audit feasibility/actual/scenario metrics PASS; actual coverage 13,410–13,562% chỉ là một origin; regret NA vì không hindsight oracle. Expansion dừng vì gap `7.6487e-7 > 1e-8`. Không claim policy benefit. |
| Cross-check C lịch sử trước replay: C1 PARTIAL, C2 PASS synthetic, C3a PARTIAL, C3b từng NO-GO cho pilot mở rộng. | Closure `_02`; 30/30 tests; manifest/hash checks; 9.120 interval comparisons replay. | R8 simulated, May/June đã xem. Replay không bao gồm energy score, correlation hay toàn pipeline. |

Seed replication, interval coverage, observed pickup và churn không được diễn giải thành độc lập thống kê, unmet demand hoặc số xe điều động. Chỉ cập nhật những claim thăm dò này; kết quả V2 C1–C23 vẫn theo giới hạn cũ.

## Ứng viên bổ sung sau nhận xét — chưa phải kết quả

- §3.6 UAS quantile sai số chênh: hệ thức gain là đẳng thức đại số từ định nghĩa residual. Quantile, ngưỡng và ứng xử nhiều swap chưa được hiệu chuẩn hoặc thực nghiệm; không suy tỷ lệ swap hỏng từ gain gộp/giờ. Trạng thái hướng nghiên cứu hiện hành nằm tại `v7/V7_DECISION_GATE_MEMO.md`.
- §3.6 expected regret / coverage: tính tương đương khi scenario oracle là hằng số theo quyết định trên cùng feasible set là hệ quả đại số; ví dụ hai scenario đã kiểm tra độc lập chỉ minh họa tail objectives có thể khác, không phải kết quả dữ liệu. CVaR-of-regret đã có prior art; công thức ứng viên chưa chứng minh novelty hoặc hiệu quả.
- Những claim phương pháp mới, calibration, hiệu quả ngoài mẫu và xác minh nguồn feed vẫn **unavailable / chưa thực nghiệm**. RQ4 chính thức, abstract và kết luận chỉ mở rộng sau gate C và evidence tương ứng.

## Status summary

- **Descriptive:** May and June metrics are reported from stored schedules/panels; uncertainty intervals are bootstrap-based and explicitly qualified.
- **Statistical:** no confirmatory hypothesis test or preregistered non-inferiority test is claimed.
- **Corrected:** May F0/F3/F4 D−1 output is retained only as historical evidence; June follows the availability correction but was designed after observing May.
- **Unavailable:** provider-confirmed timezone/DST metadata, complete upstream availability, proof of a real-time feed, original O2 schedule, and broad novelty verification.
- **Required after edits:** rerun the manuscript table checker and internal-link/package checks before treating this matrix as the current review record.

## Final C-stage gate evidence — 29/11/2026 (pre-R8 follow-up; historical)

| Gate | Status | Evidence / reviewer | Permitted interpretation |
|---|---|---|---|
| C1 formulation | **PARTIAL** | `v3/C_STAGE_CLOSURE_20261129_01.md`; source review by current agent plus a separate AI-agent review in a fresh context. `LITERATURE_COMPARISON.csv` now records Mandi et al. and the bounded sections checked. | No concrete defect found in the reviewed scope; this is not an external expert review, complete prior-art search, novelty finding, or proof of correctness for all inputs. |
| C2 prototype | **PASS — synthetic only** | Current V3 test suite 26/26 pass; 48 existing exhaustive comparisons plus four small-alpha coverage/regret comparisons; pilot `_04` source hashes rechecked. | Synthetic implementation/failure-handling checks only. No runtime or policy-effect claim on NYC. |
| C3a scenarios | **PARTIAL** | Protocol `_03`, run `_02`, manifest/hash checks, R8 history check and independent replay `624/624` for eight interval metrics; `v3/SCENARIO_GATE_DECISION.md`. | Retrospective diagnostics on 26 scored origins and 35 cold starts under simulated R8. Seed replicates are not independent days; replay does not validate correlation, energy score, clipping or the full pipeline. Not calibrated. |
| C3b policy pilot | **NO-GO** | No policy run created; C3a has no predeclared, practically justified adequacy gate; May/June already viewed and receipt time unavailable. | No claim about V3 policy performance on NYC. |
| Stage D / holdout | **NO-GO** | No new unseen eligible period with protocol, input, method, config, metric, seed and availability rule frozen before labels. | V2 results and bounded V3 exploratory descriptions only; R8 is not a verified feed receipt. |

Closure `_01` did not update `PAPER_DRAFT.md`; it had no new audited policy evidence. The R8 follow-up below supersedes that status while keeping all interpretations exploratory.

## Historical snapshot — R8 development run, 29/11/2026 (before boundary scoring and hindsight oracle)

| Claim / scope | Evidence | State and limits |
|---|---|---|
| F2-R8 follows a single simulated availability rule; source lags are D−14/21/28/35, not D−7. | Protocol `v3/C_STAGE_C_R8_DEVELOPMENT_PROTOCOL_20261129_01.md`; run manifest input/code hashes; forecast replay in `independent_audit.json`. | 142 origins, 896.304 zone-hours, exactly 4 source labels each, max independent forecast error 0. R8 is an assumption, not verified feed receipt or source completeness. |
| Residual/scenario development used eligible history under that same R8 rule. | `scenario_history_by_origin.csv`, `scenario_quality_by_origin_method_seed.csv`; protocol and R8 tests. | 61 May/June origins, 28 eligible history days, 549 method-seed records. May/June are viewed development; seed repeats are not independent days. |
| Scenario quality diagnostics and scale sensitivity. | `scenario_quality_by_origin_method_seed.csv`, `scale_adjustment_sensitivity.csv`, `independent_scenario_interval_replay.csv`, `independent_audit.json`. | 9.120/9.120 interval comparisons match. Joint-day has wider daily totals; scale21 narrows cell width but lowers coverage and worsens cell CRPS/energy score in the 7-origin sensitivity. Descriptive only; no adequacy threshold/calibration claim; energy/correlation not replayed. |
| NYC policy implementation reached engineering smoke but not an expanded pilot. | `smoke_policy_metrics.csv`, `policy_smoke_schedules.parquet`, `policy_smoke_solver.csv`, `independent_audit.json`, `policy_expansion_failure.json`. | 8 smoke schedules at 2026-05-15; audit replays feasibility and actual/scenario metrics. `constrained_regret=NA` in this run because it preceded the later two-day hindsight oracle. Seven-origin expansion stopped at the first origin in that run by the configured MIP-gap gate. No policy performance claim from this smoke. |
| Gate snapshot at the time of the 29/11 closure. | `v3/C_STAGE_CLOSURE_20261129_02.md`, `SPRINT_STATUS.md`, R8 run manifest. | This row records the state before later exploratory replay and the 30/11 hindsight oracle; it is historical, not the current gate. See the current-state section below and `../v7/V7_DECISION_GATE_MEMO.md`. |

### R8 gap diagnostics 29/11

| Claim | Evidence | Phạm vi / trạng thái |
|---|---|---|
| Policy gây dừng là coverage_cvar_scale21; primary abs gap 1,00170738e−7 | `data/benchmarks/alternative_pickup_hotspots/v3/r8_gap_diagnostic_20261129_01/result.json` | VERIFIED ở replay; cơ chế nội bộ solver chưa xác định. |
| Nhân objective 1000 cho phép một replay hoàn tất | `data/benchmarks/alternative_pickup_hotspots/v3/r8_gap_diagnostic_20261129_02/` | Một origin, chưa lưu đầy đủ certificate tất cả stage; chưa đủ mở rộng policy. |
| Raw/clipped là so sánh mô tả trên cùng sample | `r8_gap_diagnostic_20261129_02/raw_clipped_diagnostic.json` | Một origin, chưa đo spatial dependence hay tác động schedule; không kết luận calibration. |

| Ba origin exploratory/diagnostic có 21/21 constrained schedules khả thi; 42 stage đủ certificate | `data/benchmarks/alternative_pickup_hotspots/v3/r8_gap_diagnostic_20261129_03/`, `r8_exploratory_20261129_01/`, `r8_exploratory_20261129_02/` | VERIFIED trong phạm vi các file audit; 01/05 là diagnostic; 11/05 và 21/05 là exploratory; khi được lập, regret chưa có; hindsight oracle bổ sung sau đó cho riêng 11/05 và 21/05. Không chứng minh calibration hay superiority. |

| Claim | Evidence | Phạm vi / trạng thái |
|---|---|---|
| Joint-day có CRPS chênh lệch quanh forecast Top-10 là 35,09 so với 34,95 của independent-cell; thấp hơn ở 26/61 ngày. | `r8_boundary_20261130_01/paired_boundary_crps.csv`, `summary.csv`, `manifest.json`; [protocol và bảng](../v3/SCENARIO_GATE_DECISION.md). | Mô tả trên 61 ngày May/June đã xem dưới R8. Ba seed được gộp theo ngày. 1.098 so sánh daily replay chỉ xác nhận khớp độ bao phủ/độ rộng cũ, không phải audit độc lập CRPS mới. Chưa suy hiệu quả policy hoặc calibration. |

### Scenario draft và hindsight oracle 30/11

| Claim | Artifact | Giới hạn |
|---|---|---|
| Oracle hindsight 11/05 đạt 88.416/586.257 pickup; 21/05 đạt 96.320/690.424; certificate primary và tie-break gap 0 | `data/benchmarks/alternative_pickup_hotspots/v3/r8_hindsight_oracle_20261130_01/`, `*_result.json`, `oracle_schedules.csv`, `constrained_regret.csv` | Retrospective hai origin đã xem; theo cùng K/init/cap/budget, status và numeric tolerance trong protocol. Không claim optimality ngoài certificate. |
| 14 policy coverage khớp audit đã lưu | `r8_hindsight_oracle_20261130_01/coverage_crosscheck.json` | Sai khác tuyệt đối 0; không phải external audit. Hourly top-K không có regret do feasible set khác. |
| Joint-day chưa được chọn cho holdout theo CRPS development | `v3/SCENARIO_GATE_DECISION.md`, `r8_boundary_20261130_01/` | Protocol DRAFT, thiếu ngưỡng thực hành và giới hạn width; scenario và policy là hai gate khác nhau. |

## Snapshot trước C3 focused — trạng thái sau cập nhật paper, 30/11

Phần này ghi lại bản paper trước khi full C3b development run hoàn tất; dòng gate ở đây đã được supersede. Dùng phần **Current C3b full development result** ngay bên dưới và `../v7/V7_DECISION_GATE_MEMO.md` cho trạng thái hiện hành.

- Abstract/§4.2: May F2 coverage/churn và P4−P2 dùng C1–C3 (31 ngày, protocol gốc); §4.4 June F2 dùng C4–C5 (30 ngày, protocol sửa sau khi xem May). Không gộp thành hai holdout độc lập; F0/F3/F4 May D−1 là hồi cứu.
- Contributions và conclusion: so sánh thực nghiệm theo scope của C1–C5, C9–C11 và `PROTOCOL_HISTORY.md`; không claim novelty, causal, feed hay operational impact.
- §3.6/4.6: V3 coverage/regret CVaR đã có prototype synthetic; policy coverage-CVaR thăm dò theo `C_STAGE_CLOSURE_20261129_02.md`, chưa là review toán độc lập hay policy validation. May/June dưới R8 simulated.
- §4.6 Top-10: output hashes của `r8_boundary_20261130_01` khớp; 61 paired rows, joint−independent mean 0,1391478699, joint tốt hơn 26 ngày. Điều này không chứng nhận independent calibrated; 1.098 replay chỉ kiểm daily coverage/width, không xác minh CRPS.
- §4.6 oracle: output hashes của `r8_hindsight_oracle_20261130_01` khớp; 14 regret rows, 7 mỗi ngày; replay schedule/label bằng `review_saved_oracle.py` khớp. Hai ngày chỉ thăm dò, hindsight chứng chỉ số theo tolerance, không superiority/holdout.
- Gate tại snapshot trước full development: C1 PARTIAL, C2 synthetic PASS, C3a PARTIAL, C3b PARTIAL exploratory, D NO-GO. Trạng thái này đã supersede; xem bảng current C3b phía dưới và `../v7/V7_DECISION_GATE_MEMO.md`.

## C3 focused sprint — 30/11

| Claim | Evidence | State |
|---|---|---|
| P2 candidate switches contain negative realized gains | `c3_decision_20261130_01/candidate_pairs.csv`, `DECISION_RELEVANT_UNCERTAINTY.md` | 22.70% negative; descriptive, not causal |
| UAS-Q passes synthetic and development integration | 39/39 tests; `c3b_full_20261130_01`, `UAS_Q_VERIFICATION.md` | PASS implementation; calibration and holdout not proven |
| Joint-day improves boundary CRPS or interval score | `r8_boundary_replay_20261130_01`, `c3a_paired_20261130_01` | NOT SUPPORTED |
| Nominal MILP improves full-development coverage | `c3b_full_20261130_01`, `c3b_ablation_20261130_01` | Development-only paired evidence |
| UAS-Q is superior | UAS-Q and ablation reports | NOT SUPPORTED; lower churn/negative-gain, lower coverage than nominal |

## Current C3b full development result — 30/11

| Claim | Evidence | State and limit |
|---|---|---|
| Full development policy comparison covers 61 eligible May/June origins and 488 policy-origin rows. | Original run plus cap-corrected metrics in `data/benchmarks/alternative_pickup_hotspots/v3/c3b_hourly_cap_regression_20261130_03/`; [`v3/C3B_FULL_DEVELOPMENT_REPORT.md`](../v3/C3B_FULL_DEVELOPMENT_REPORT.md) | CONDITIONAL development validation. Four switching policies were corrected; May/June were already viewed and use simulated R8 availability. Not holdout or external validation. |
| Nominal MILP has coverage 14.08013%, churn 36.197, mean regret 0.372437 pp; Greedy Cap-2 has 14.05879%, 37.082, 0.393782 pp. | Cap-corrected full metrics and [`v3/C3B_MATCHED_ABLATION.md`](../v3/C3B_MATCHED_ABLATION.md) | Matched development comparison is unchanged: coverage delta +0.021345 pp, positive at 46/61 origins. Nominal remains highest in mean coverage and lowest mean regret among frozen policies after correction. This supports the existing method selection only within development; it does not support out-of-sample superiority. Nominal MILP is existing V2/P4, not a V3 novelty. |
| UAS-Q coverage is 14.01679%, churn 28.754, regret 0.435781 pp, negative-gain fraction 11.618%. | Cap-corrected full metrics; [`v3/C3B_FULL_DEVELOPMENT_REPORT.md`](../v3/C3B_FULL_DEVELOPMENT_REPORT.md); [`v3/C3B_MATCHED_ABLATION.md`](../v3/C3B_MATCHED_ABLATION.md) | Versus Nominal: −0.063344 pp coverage, +0.063344 pp regret, −7.443 churn additions, −13.828 pp negative-gain. Comparator trade-off, not winner or policy efficacy claim. Supersedes the uncorrected C3b summary. |
| The hourly-cap fix restores the frozen maximum of two additions per transition without changing objective, forecast, thresholds, initialization, or budget rule. | `audit_c3b_hourly_cap_regression_20261130_03/`; [`v3/STAGE_D_REGRESSION_REPORT.md`](../v3/STAGE_D_REGRESSION_REPORT.md) | 242/244 affected policy-origin replays corrected; 937 legacy violations; corrected schedules obey cap 2. Original schedule arrays were not retained, so legacy replay was checked against saved metrics. |
| C3b gate was promoted from exploratory-only to conditional development validation. | `../v7/V7_DECISION_GATE_MEMO.md`, `SPRINT_STATUS.md`, full-run manifest and audit | Promotion is limited to the completed 61-origin development run. It does not promote C3a, establish independent validation, or open Stage D. |

## Stage C remediation update — 30/11

This dated remediation section records an earlier artifact snapshot and is retained for provenance. Its “36/36” test count is not the current suite count; the current synchronized C2 result is 39/39 as recorded in `../v7/V7_DECISION_GATE_MEMO.md` and `SPRINT_STATUS.md`.

| Claim | Evidence | State |
|---|---|---|
| 36/36 V3 tests including NYC integration pass | `c_stage_remediation_20261130_01/test_suite.log`, integration report (`v3/C2_INTEGRATION_TEST_REPORT.md`) | PASS synthetic/development integration only |
| Joint-day is not shown to improve boundary CRPS | root-cause report (`v3/C3A_ROOT_CAUSE_ANALYSIS.md`), calibration report (`v3/C3A_CALIBRATION_REPORT.md`), `r8_boundary_20261130_01/` | Negative/inconclusive development finding |
| C1 formulation is mathematically reviewed | mathematical review (`v3/C1_MATHEMATICAL_REVIEW.md`), prior-art update (`v3/C1_PRIOR_ART_UPDATE.md`) | Self-review/PARTIAL; external expert review absent |
| Holdout period is ready | eligibility audit (`v3/HOLDOUT_ELIGIBILITY_AUDIT.md`), freeze draft (`v3/FREEZE_PROTOCOL_DRAFT.md`) | NO-GO; period eligibility and outside viewing unverified |
- Gói reviewer `release/DETOUR_V3_REVIEW_TOAN_20261130.zip`: 68/68 hashes, 33/33 synthetic tests và replay 14 policy khớp khi giải nén và dùng `.venv` hiện tại. Không xác nhận cài đặt từ mạng sạch; chưa có phản hồi reviewer độc lập.

## Current Stage D evidence — 30/11/2026

| Claim / scope | Evidence | State and limit |
|---|---|---|
| D2 July–September locked evaluation completed for 92/92 calendar dates, with schedules committed before target scoring. | `v3/STAGE_D2_RESULTS.md`; `v3/STAGE_D2_EXECUTION_MANIFEST.json`; D2 run result manifest | 368 policy-date results, no date exclusions, 92/92 hindsight-oracle certificates. Descriptive frozen-snapshot evaluation. |
| Primary Nominal MILP−Greedy Cap-2 pooled coverage difference is +0.02241 pp; +13,314 observed pickup records are covered. | D2 daily rows, pooled contrast and `STAGE_D2_RESULT_MANIFEST.json` | Paired daily difference positive 71/92 and negative 21/92; no statistical-superiority or operational-effectiveness claim. |
| Secondary policies trade coverage, churn and negative-gain differently. | D2 report and canonical result JSON | UAS-Q and Fixed gain10 do not dominate every metric; descriptive only. |

The original D1 protocol and freeze remain unchanged. The result manifest preserves raw, code, configuration and panel checksums and links to the pre-score schedule commitment. External expert review remains PENDING.

## V4 D2 post-hoc diagnostics — 07/12/2026

| Claim | Evidence | State and interpretation limit |
|---|---|---|
| All 368 D2 policy-date scores and 92 committed schedule bundles were independently replayed from the frozen panel/schedules. | `data/benchmarks/alternative_pickup_hotspots/v4/d2_diagnostics_20261207_01/recomputed_d2_score_audit.csv`; `analysis_manifest.json`; `D2_DIAGNOSTICS_PROTOCOL_20261207_01.md` | PASS exact pickup counts and actual-label hashes; source files were read-only. This is post-hoc audit of already-opened D2 data. |
| Nominal−Greedy coverage was positive in 13/13 prespecified temporal blocks; exact sign-flip p=0.00024 and Holm-adjusted p=0.00293 over 12 outcome–contrast checks. | `weekly_block_differences.csv`; `sign_flip_holm.csv`; `weekly_coverage_block_differences.png` | Post-hoc robustness diagnostic, not confirmatory inference: D2 protocol was descriptive, blocks are serial, and sign-flip exchangeability is unverified. It does not change the D2 gate or support a statistical-superiority claim. |
| Moving-block bootstrap coverage intervals for Nominal−Greedy are 0.01787–0.02734 pp (length 2) and 0.01790–0.02690 pp (length 3). | `moving_block_bootstrap.csv` | 10,000 circular MBB replicates per length, percentile and max-t simultaneous intervals across 12 contrasts are reported. Exploratory and conditional on one opened period. |
| Holiday/event sensitivity and core/marginal decomposition are recorded from the same D2 data. | `calendar_sensitivity.csv`; `greedy_core_zone_frequency.csv`; `core_marginal_decomposition.csv` | Removing July 3–5 and September 5–7 leaves +0.02151 pp on 86 days. One core zone (ID 61) under the fixed 90% frequency rule. Non-core is not a forecast-rank 8–13 classification. Small holiday windows are descriptive only. |
| Nominal closes 5.03% of the pooled Greedy-to-constrained-oracle pickup gap. | `oracle_gap_closure.csv`; canonical D2 results and 92 certified oracle rows | Ratio is +13,314 / 264,862 pickups, with post-hoc MBB percentile intervals 4.13–5.95% and 4.18–5.94% for lengths 2/3. It is hindsight-only within the frozen feasible set, not achievable operational benefit. |
| D2 churn excludes the midnight transition. | `stage_d_runner.py` daily schedule initialization/budget; `D2_DIAGNOSTICS_PROTOCOL_20261207_01.md` | Runner resets schedule and daily budget for each date; `23:00→00:00` churn is not counted and could be higher for continuous deployment. |

These derived diagnostics do not overwrite or alter `stage_d_d2_20261130_01/`, D1 freeze, or the D2 protocol. Full report and output hashes are in `data/benchmarks/alternative_pickup_hotspots/v4/d2_diagnostics_20261207_01/`.

## V4 full-grid update — 07/12/2026

| Claim / scope | Evidence | State and interpretation limit |
|---|---|---|
| 3A completed all 9 K×cap cells on 61 development and 92 D2 origins; 549/549 and 828/828 nominal MILPs certified; all 3,213 metric rows `OK`. | `data/benchmarks/alternative_pickup_hotspots/v4/robustness_20261207_02/3a/{dev,d2}/`; derived `robustness_20261207_03/analysis/3a_policy_summary.csv`; per-cell `schedule_commitment.json`, `solver_diagnostics.json`, `summary.json`. | Verified by committed origins, solver certificates, score-time hash checks and zero target exclusions. Descriptive only; D2 was already open. |
| In both periods, Nominal−Greedy mean coverage is largest at cap 1 and close to zero at cap 3; K=10/cap=2 mean difference is +0.02134 pp over 61 development origins and +0.02195 pp over 92 D2 origins. | `analysis/3a_nominal_vs_greedy_paired.csv`; per-origin `metrics.csv` for each 3A cell. | Per-origin range is not a confidence interval. No multiplicity-adjusted test or practical-significance threshold. D2 is post-hoc. |
| UAS-Q reduces average churn but has lower mean coverage than matching Greedy caps; exact equal-churn evidence is sparse (7/549 dev and 11/828 D2 cross-cap pairings). | `analysis/3a_policy_summary.csv`; `analysis/3a_uas_q_exact_churn_matches.csv`; K=10 per-cell metrics. | No claim that UAS-Q lies outside the Greedy cap frontier at equivalent churn. No interpolation or post-hoc churn tolerance. |
| Mean global/boundary WAPE for F1-R8-lag14, F2-R8 and F4-R8 is recorded for common origins; F2 has lowest mean global WAPE in both periods, while D2 F4 boundary WAPE is 0.143 pp below F2 and global WAPE 0.051 pp above. | `robustness_20261207_03/3b/{dev,d2}/forecast_error.csv`; `analysis/3b_forecast_error_summary.csv`; `analysis/3b_forecast_paired_deltas.csv`. | Descriptive model comparison, not a general forecast ranking or statistical superiority claim. D2 is post-hoc. Boundary mask is F2 rank 8–13. |
| Nominal−Greedy matched coverage is +0.02134 pp under F2 in development and +0.02195 pp under F2 in D2; mean constrained regret is lower, but negative-gain transition share is higher under Nominal for F2/F4. | `robustness_20261207_03/3b/{dev,d2}/{metrics.csv,summary.json,solver_diagnostics.json}`; `analysis/3b_policy_paired_deltas.csv`; `analysis/3b_policy_summary.csv`. | Oracle certified 61/61 and 92/92; regret is hindsight-only within the feasible set. Coverage differences have both signs and are not inferential. |
| F4 is R8 walk-forward with D−8 inclusive training-label cutoff; all 61 dev and 92 D2 forecast rows for F1/F2/F4 are committed. | `robustness_20261207_03/forecast_cache/{dev,d2}/forecast_commitment.json`; `3b/{dev,d2}/schedule_commitment.json`; `r8_forecast_grid.py` tests. | Verified for stored inputs and code. R8 remains a simulated availability assumption, not proof of actual feed receipt or upstream completeness. |
| Stage D has not been re-run; V4 D2 results do not provide an independent holdout. | `v4/V4_STAGE_D_READINESS_20261207_01.md`; prior eligibility/freeze artifacts under `v3/`. | NO-GO for a new Stage D evaluation until a genuinely unseen period, outside-repository viewing history, protocol and practical criteria are confirmed/frozen. |

Derived tables and their input/output hashes are in `data/benchmarks/alternative_pickup_hotspots/v4/robustness_20261207_03/analysis/analysis_manifest.json`. The full interpretation and limitations are in `v4/V4_FULL_GRID_RESULTS_20261207_01.md`; method decision is in `v4/V4_METHOD_SELECTION_20261207_01.md`.
