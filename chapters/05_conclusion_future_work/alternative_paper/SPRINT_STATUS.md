# Final Research Sprint — review status

## Current state — synchronized 30/11/2026

The current gate decision is [`v3/GAP_DECISION.md`](v3/GAP_DECISION.md). Older dated sections below are retained as history and do not override that file. Latest artifacts checked: `r8_boundary_20261130_01`, `r8_hindsight_oracle_20261130_01`, and `c3b_full_20261130_01`.

| Sub-gate | Current status | Evidence and boundary |
|---|---|---|
| C1 — formulation/research gap | **PARTIAL** | Internal code/formulation reviews exist; no external mathematical reviewer and prior-art search is bounded. No novelty claim. |
| C2 — prototype | **PASS, synthetic and development integration** | 39/39 tests pass after UAS-Q; three NYC integration checks and residual/future-label checks pass. No inference to production scale or external solver review. |
| C3a — scenario | **NO-GO joint-day primary; PARTIAL overall** | 61 viewed origins: joint CRPS 35.09 vs independent 34.95; paired bootstrap/sign tests inconclusive and joint interval score worse. |
| C3b — policy | **CONDITIONAL development validation** | 61 origins, 488 policy-origin rows, nominal/mean/oracle certificates pass. Nominal MILP leads coverage/regret; UAS-Q lowers churn/negative-gain. |
| Stage D — unseen period | **NO-GO** | No period verified both eligible and unseen; protocol remains DRAFT, no freeze manifest and no labels opened. |

The earlier solver-gap stop at 01/05 remains an unchanged historical run. The completed C3 focused sprint adds a 61-origin development policy comparison and promotes C3b from exploratory-only to **conditional development validation**. This does not mean independent/holdout validation. The 30/11 oracle and full policy run do not change the C3a or Stage D gates. See [`GAP_DECISION.md`](v3/GAP_DECISION.md), [`C3B_FULL_DEVELOPMENT_REPORT.md`](v3/C3B_FULL_DEVELOPMENT_REPORT.md), [`SCENARIO_GATE_DECISION.md`](v3/SCENARIO_GATE_DECISION.md), and [`CLAIM_EVIDENCE.md`](CLAIM_EVIDENCE.md).

Earlier Stage C remediation snapshot 30/11: formulation and prior-art reports, joint boundary root-cause
and calibration reports, a 36-test integration suite, C3b ablation/method selection,
holdout eligibility audit and freeze draft were added under
`c_stage_remediation_20261130_01`. The later focused sprint suite is 39/39; use the
current gate table above for the active count and C3b state. Neither test count nor
development comparison replaces external expert review or holdout validation.

### Historical workstream snapshot — 29/11/2026 (superseded for current gate state)

Updated 2026-11-29 after artifact cross-check and literature-source review. The previous “4/8 complete” statement is superseded; this status records outcomes by workstream rather than carrying forward that unverified count. For current gates, use the synchronized status at the top and `v3/GAP_DECISION.md`.

| Workstream | Status | Outcome and remaining blocker |
|---|---|---|
| Literature review | **NEEDS CORRECTION for a systematic-review claim** | A bounded, single-reviewer scoping search and primary-source comparison are recorded in `SEARCH_LEDGER.md`, `LITERATURE_MATRIX.md`, and `LITERATURE_COMPARISON.csv`. Cohen et al. already provide stable top-K and an offline total-switching-budget formulation. No novelty/“first” claim is supported. Search coverage is not exhaustive. |
| Claim–evidence matrix | **PASS for current manuscript claims** | `CLAIM_EVIDENCE.md` maps claims across the paper to artifacts, calculations, type, state, and interpretation limits. Availability, timezone provenance, completeness and novelty remain explicitly unavailable/qualified, not silently assumed. Main table values are re-audited after editing. |
| Protocol and evidence audit | **PASS within stored artifacts** | `PROTOCOL_HISTORY.md` and `EVIDENCE_AUDIT.md` preserve May/June chronology, hash chains, schedule checks, solver diagnostics, bootstrap replay and oracle replay. June follows a protocol change after May was observed; original O2 schedules are unavailable. |
| Academic writing | **PASS as internal review draft** | `PAPER_DRAFT.md` has Abstract, Introduction, Related Work, Methodology, Experimental Setup, Results, Discussion, Limitations, Conclusion and normalized references. Claims are bounded to the observed snapshots; no venue-specific formatting is asserted. |
| Figures | **PASS for internal consistency** | Coverage/churn, paired effects, and spatial artifacts are linked to their source sessions. Spatial selection frequency is not described as density or causal evidence. Venue requirements remain unknown. |
| Reproducibility and package | **PASS for review-package integrity; PARTIAL for end-to-end rerun** | Package v10 was built after the final edits; ZIP integrity, embedded checksums, and documented checks passed from a fresh extraction. Raw TLC/Silver inputs are excluded, so ingestion cannot be rerun from package alone. Runtime feed availability is unverified. |
| Final review | **PASS as an internal review with a non-freeze outcome** | `FINAL_REVIEW.md` records checklist statuses and blockers. Do **not** call the paper submission-ready or freeze it: systematic-search coverage/novelty, upstream completeness and feed availability remain unresolved. |

## Decision

The four requested workstreams have been carried through to an auditable internal-review state, but this is not a final submission freeze. The literature work is accurately described as bounded scoping, not systematic review. June is a post-correction evaluation after May was examined, not an untouched preregistered holdout. The claims and manuscript are revised accordingly.

The paper remains a descriptive methodological case study on historical pickup snapshots. Any venue submission, public-data completeness claim, real-time operational claim, broad novelty statement, or causal interpretation requires evidence outside the current artifacts.

## Hợp nhất bản thảo V2–V3

`PAPER_DRAFT.md` đã được mở rộng với mục 3.6 đề xuất V3; nội dung này chưa triển khai hay kiểm chứng. Package v10 là snapshot V2 được tạo trước thay đổi, không bao gồm bản thảo hợp nhất hiện tại. Các kết quả V2 và claim matrix giữ giới hạn cũ. Cần review toán học, literature, links, số liệu và tạo package mới trước khi gọi bản hợp nhất là bản review đã kiểm tra.

## Stage A — sau hợp nhất V2–V3, 29/11/2026

Đã thực hiện lại unit tests, decision/feature checks, kiểm 54 giá trị bảng, hash 75 mục manifest và link nội bộ; chi tiết trong `STAGE_A_REVIEW.md` và `stage_a_review_20261129_01/`. Bản v11 là package review hợp nhất mới; v10 vẫn là snapshot V2 trước thay đổi. Stage A đạt mức review nội bộ, không đồng nghĩa bài sẵn nộp: chưa có venue, còn giới hạn nguồn và novelty; V3 chưa triển khai hoặc review toán học độc lập.

## Stage B — V3 characterization 29/11/2026

B1 bounded scoping và gap decision, B2 audit join F2 May/June, B3 characterization retrospective đã tạo riêng ở `v3/`. Gate production-PIT: NO-GO vì không có verified label receipt timestamp; gate covariance ổn định/calibration: NO-GO vì chỉ có 30/31 ngày mỗi tháng và chưa có validation/null test. V3 chưa train hay chạy optimizer. Xem `v3/GAP_DECISION.md` và `v3/CHARACTERIZATION.md`.

## Stage B — bổ sung kiểm tra 29/11/2026

Đã tạo negative controls và block bootstrap exploratory cùng inventory giả định R8; 1.431 cặp history/forecast không vi phạm cutoff theo giả định. Null tests không kiểm soát mọi confounder; bootstrap temporal June có dấu hiệu lệch, không dùng làm CI xác nhận. Feed receipt thực tế và nguồn full text Li/Zhou vẫn chưa có, nên production-PIT và dependence-stability vẫn NO-GO. Xem `v3/STABILITY_AVAILABILITY_REPORT.md`.

## Stage B — bootstrap và rolling-origin follow-up

Đã kiểm tra bootstrap temporal bằng mô phỏng AR(1) và fixed-center; cả hai percentile CI under-cover trong fixture, giữ NO-GO suy luận temporal. Rolling residual interval F2 theo R8 qua ba fixture cutoff/no-future/cold-start; coverage hậu kiểm dưới danh nghĩa, chưa phải joint scenario hay holdout. Xem `v3/ROLLING_BOOTSTRAP_REPORT.md`; actual receipt và novelty vẫn chưa xác minh.

## Paper thống nhất sau chặng B

`PAPER_DRAFT.md` là bản thảo chính hiện hành: kết quả V2, characterization/rolling V3 ở §4.6, và UAS/DETOUR-R là đề xuất §3.6. Bảng số V2 đã được kiểm lại 54 giá trị; claim V3 được nối nguồn trong `CLAIM_EVIDENCE.md`. Package v11 là snapshot trước bổ sung kết quả B, chưa chứa bản hiện hành. Cần review độc lập và package mới trước phát hành.

## Điều chỉnh theo nhận xét V2–V3

Paper và plan đã bổ sung ứng viên UAS quantile và upper-tail regret-CVaR, giả thuyết về risk-neutral equivalence và các test/ablation dự kiến. Các công thức chưa được đánh dấu là kết quả; chưa có method novelty hay joint calibration. Kiểm tra 54 giá trị bảng V2 và links đã qua; package v11 là snapshot cũ, chưa bao gồm chỉnh sửa này.

## Khóa ứng viên và phân tầng gain

Khóa nhãn UAS-SD, UAS-Q, DETOUR-RC, DETOUR-RR; tối đa hai ứng viên tiếp tục sau gate. Đã phân tích thăm dò gain P2 theo ba nhóm mỗi tháng, xem `v3/SWITCH_GAIN_STRATA_REPORT.md`. Các ngưỡng chọn hậu kiểm không phải threshold xác nhận. Joint calibration và feed receipt chưa xác minh; v11 là snapshot trước các cập nhật.

## Khởi động chặng C

Đã thêm reference vét cạn và kiểm thử synthetic nhỏ cho coverage/regret CVaR; 8 test V3 PASS. Đây không phải MILP scenario, không có kết quả V3 trên NYC. Gate calibration, availability, review độc lập và novelty vẫn mở; xem `v3/CHANG_C_KHOI_DONG.md`.

## Chặng C — scenario MILP prototype

Coverage/regret CVaR scenario MILP so với vét cạn trên 48 fixture/parameter cases; 25 unit tests V3 pass. Pilot `_04` ghi input/code hashes, status/gap, oracle/main time và resource note. Review formulation/solver cùng agent, không phải toán độc lập. C3 chưa đạt: chưa có calibrated joint scenarios, feed receipt hoặc holdout. Xem `v3/CHANG_C_PROTOTYPE.md` và `v3/FORMULATION_SOLVER_REVIEW_20261129_01.md`.

## Chặng C — diagnostic joint scenario

Đã so joint-day và independent trên 26 origin F2 dưới giả định R8; 14 tests V3 pass, timeout main/oracle fail closed. Đây là hậu kiểm; không xác nhận joint calibration/feed hay hiệu năng MILP trên NYC. Xem `v3/JOINT_SCENARIO_REPORT.md`.

## Chặng C — hoàn thiện formulation, prototype và scenario diagnostic (29/11/2026)

| Sub-gate | Trạng thái | Kết quả |
|---|---|---|
| C1 — formulation/candidate | **PARTIAL** | `C1_FORMULATION.md` đặc tả information set theo R8, feasible set, constraints, objective, ties, missing/cold-start và oracle. Một AI agent khác đã rà source/code/test trong context riêng, không thấy defect cụ thể; đây không phải review chuyên gia toán độc lập bên ngoài. Prior-art search còn bounded; không claim novelty. |
| C2 — prototype/tests | **PASS (synthetic only)** | **30/30 tests PASS** khi rerun sau R8 pipeline; compile PASS. Bổ sung regression F2-R8/cutoff/missing và scale fit/calibration; pilot `_04` vẫn synthetic. Không cho phép claim runtime hay hiệu quả trên NYC. |
| C3a — scenario gate | **PARTIAL** | Protocol follow-up `_03`, run `_02`; 26 origin đủ history, 35 cold starts, 234 origin-method-seed records; 624/624 interval metric comparisons replay độc lập khớp. Không có practical acceptance threshold có căn cứ được khóa trước; calibration chưa xác lập. |
| C3b — policy pilot | **NO-GO** | Không chạy policy pilot: C3a chưa GO; May/June đã xem, R8 không phải receipt được xác minh và không có kỳ chưa xem. |

Đóng C ở mức nội bộ về kiểm tra/quyết định dừng tại `v3/C_STAGE_CLOSURE_20261129_01.md`; scenario gate riêng tại `v3/SCENARIO_GATE_DECISION.md`. Đây không phải hoàn tất evidence cho claim phương pháp hoặc policy. Điều kiện trước chặng D: review toán chuyên môn bên ngoài, scenario criteria có căn cứ, kỳ chưa xem đủ điều kiện, receipt/availability evidence cho claim vận hành, và protocol/input/method/config/metric/seed được khóa trước khi đọc nhãn.

### Cập nhật diagnostic gap 29/11 (sau R8 closure)
Replay 01 xác định policy `coverage_cvar_scale21`, primary absolute gap 1,00170738e−7; solver status 0 không đủ gate. Replay 02 objective scale 1000 hoàn tất một origin với 8 schedule, nhưng thiếu full bound log ở stage thành công và nominal/oracle vẫn gọi optimizer V2 có tie-break trước kiểm gap của caller. C3b vẫn NO-GO mở rộng; xem `v3/C_STAGE_CLOSURE_20261129_02.md`. C1 PARTIAL, C2 31/31 synthetic PASS, C3a PARTIAL, D NO-GO.

**Trạng thái mới hơn:** replay 03 và hai origin exploratory 11/05, 21/05 hoàn tất; mỗi origin 8 schedules, 14 stage có certificate; 21/21 constrained schedules khả thi theo audit. C3b **PARTIAL exploratory**, không phải validation; regret NA, R8 simulated và C3a chưa calibrated. C2: 33/33 synthetic tests PASS. Xem cập nhật cuối `v3/C_STAGE_CLOSURE_20261129_02.md`.

## Snapshot 30/11 trước C3 focused — Chấm scenario tại ranh giới Top-K

Trên 61 ngày development dưới R8 mô phỏng, joint-day có CRPS chênh lệch zone 35,09 vs 34,95 của independent-cell và tốt hơn ở 26/61 ngày; độ bao phủ tổng ngày cao hơn nhưng khoảng rộng hơn. Không có bằng chứng mô tả để ưu tiên joint-day theo điểm chính này. C3a vẫn PARTIAL. C3b/D trong snapshot này đã được cập nhật sau đó; dùng bảng Current state ở đầu file. Protocol và bảng: [SCENARIO_GATE_DECISION.md](v3/SCENARIO_GATE_DECISION.md).

## Snapshot 30/11 trước full C3b — protocol scenario DRAFT và hindsight oracle

Đã khóa định nghĩa candidate/baseline, CRPS theo ngày, coverage/width phụ, xử lý missing và yêu cầu freeze trước nhãn; chưa có căn cứ practical threshold hoặc width limits, nên protocol còn DRAFT. Hindsight oracle hai origin 11/05 và 21/05 có certificate gap 0; 14 policy coverage khớp audit hiện có, regret lưu theo điểm phần trăm. Đây là retrospective exploratory, không lựa chọn policy. C3a vẫn PARTIAL; C3b và D trong snapshot này đã được cập nhật sau đó. Xem bảng Current state đầu file, `v3/SCENARIO_GATE_DECISION.md` và `r8_hindsight_oracle_20261130_01/`.

## 30/11 — paper scope, reviewer và D draft

Đã cập nhật `PAPER_DRAFT.md`: V2 là kết quả chính, V3 prototype/61 ngày scenario/hai ngày oracle được trình bày exploratory. `CLAIM_EVIDENCE.md` gắn nguồn và giới hạn. Gói tại `reviewer/` chuẩn bị để tác giả tự gửi; **chưa có review độc lập**. Inventory theo metadata ở canonical plan §12: Jan–June đã dùng; Raw trong repo chỉ thấy Jan–June, kỳ sau June và lịch sử ngoài repo chưa xác minh. Protocol D DRAFT vì thiếu kỳ chưa xem được xác nhận, threshold/width có căn cứ, uncertainty được kiểm và review; **D NO-GO**, chưa tạo freeze manifest hay đọc nhãn kỳ mới.

Reviewer package `release/DETOUR_V3_REVIEW_TOAN_20261130.zip`, SHA-256 `ee3a6caac1908113a8af7b7fed7178aaba4406b42efc66308fd37479c2a1fdd0`: đã giải nén thư mục tạm, xác nhận 68/68 content hashes, 33/33 synthetic tests và replay schedule oracle 14 policy khớp bằng môi trường `.venv` hiện tại. Chưa kiểm cài dependencies từ mạng sạch; không bao gồm Raw/Silver, full rerun pipeline hoặc kết luận expert. Chưa gửi reviewer.
