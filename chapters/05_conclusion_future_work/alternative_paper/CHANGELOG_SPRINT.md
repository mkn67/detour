# Changelog — Final Research Sprint

## 29/11/2026 — bản review nội bộ

- Tìm và đối chiếu Cohen, Cormode, Duffield và Lund với stable top-K. Bản arXiv v1 mục 5.1 trang 16–17 có cả giải pháp offline với ngân sách tổng số lần thay. Điều chỉnh related work và hạ claim về novelty của phương pháp.
- Kiểm tra chuỗi freeze → forecast → schedule của May/June và hash code. Tái tính coverage/churn từ schedule, aggregate pooled và bootstrap cho May F2, June F2, June F4.
- Phát hiện schedule O2 gốc không lưu. Tái giải 91 ngày trong phiên audit mới, sau đó kiểm tra độc lập init, cap, budget và covered count. Không thay số gốc; lưu lịch replay riêng và nêu giới hạn so sánh.
- Chạy lại forecast June theo cấu hình khóa; hash model và forecast khớp. Tính lại MAE/WAPE/coverage bằng pandas.
- Sửa tham chiếu ablation trong paper, bổ sung forest plot coverage và churn, frontier thực nghiệm và protocol history. Cập nhật tóm tắt 5.4.4 theo paper, ghi chronology June và khoảng CI.
- Tạo tài liệu tái lập và package review. Raw TLC/Silver không nằm trong package.

## Trạng thái tại snapshot review ban đầu ngày 29/11/2026

Ghi nhận trước Final Research Sprint review: literature và novelty còn mở; claim matrix và paper cần rà tiếp; package khi đó chỉ phục vụ review nội bộ.

## 29/11/2026 — Final Research Sprint review

- Thay tiến độ cũ “4/8” bằng trạng thái theo từng workstream sau khi đối chiếu artifact. Ghi rõ đây là bounded scoping review, không gọi là systematic review.
- Tra cứu và đọc nguồn chính: Cohen et al. arXiv v1 §§3, 5.1, 6 và metadata ACM/Crossref; xác nhận stable top-K và offline tổng budget đã có tiền lệ. Đọc Gupta et al. §§1–3, Huang et al. accepted manuscript §3/Algorithms 1–2/§§4.1–4.4, và Elmachtoub–Grigas §§1–5. Hạ research gap xuống đóng góp thực nghiệm theo ngữ cảnh, không nhận novelty hay superiority.
- Mở rộng `CLAIM_EVIDENCE.md` tới abstract, related work, methods, kết quả, thảo luận, hạn chế và kết luận; ghi riêng loại bằng chứng mô tả, bootstrap, solver, oracle và các mục unavailable.
- Viết lại Related Work, thêm explicit Experimental Setup, Discussion, Limitations, Conclusion và chuẩn hóa references trong paper. Đồng bộ duy nhất nội dung liên quan tại mục 5.4.4 Chương 5.
- Tái chạy kiểm tra sau sửa: 8 unit tests PASS; `check_decision.py`, `check_features.py` PASS; 54 giá trị trong bảng kết quả khớp artifact đến 4 chữ số tại `final_sprint_audit_20261129_03/`; link Markdown nội bộ và cấu trúc paper PASS.
- Tạo `FINAL_REVIEW.md`; package review mới v10 được tạo sau sửa, checksum và kiểm tra từ bản giải nén PASS. Không đóng băng bản nộp: search chưa exhaustive, upstream completeness/availability và provider timezone không xác minh được; raw TLC/Silver không nằm trong package.

## Blocker ảnh hưởng diễn giải

June được chọn sau khi đã xem May và sửa availability, nên không phải holdout độc lập đăng ký trước. Cohen et al. có prior art trực tiếp cho stable top-K và tổng switching budget. Chênh lệch F2 P4−P2 trong June có khoảng bootstrap chứa 0. Không có evidence về tác động điều xe, unmet demand, causal policy effect hoặc feed availability ở origin.

## 2026-11-29 — Stage A sau hợp nhất

Bảo toàn package v10; bổ sung kiểm tra hash manifest, unit tests, decision/feature, bảng và links; cập nhật literature ledger, hướng dẫn tái lập và `STAGE_A_REVIEW.md`. Bản v11 được đặt tên riêng cho review V2 kết hợp đề xuất V3; không có thực nghiệm V3 mới.

## 2026-11-29 — Stage B exploratory, V3

Bổ sung ledger/matrix prior art, residual F2 May/June và kiểm tra cutoff/unique keys, characterization và switching gain trong namespace V3 riêng. Feed receipt chưa có evidence; không xác nhận residual có thể dùng cho calibration tại origin. Các ước lượng là hồi cứu; chưa huấn luyện hoặc chạy optimizer V3.

## 2026-11-29 — Stage B stability / availability follow-up

Bổ sung protocol R8 giả định, inventory và kiểm tra độc lập, temporal/spatial bootstrap và negative controls; phân biệt mô phỏng với thời gian nhận feed thực tế. Ghi cảnh báo bootstrap và literature chưa full-text; không có training, scenario generation hay optimization.

## 2026-11-29 — B rolling-origin và bootstrap diagnosis

Ghi protocol trước chạy; thêm so sánh bootstrap tái center/fixed-center trên F2 và mô phỏng AR(1), rolling marginal intervals R8, 3 unit tests và kiểm lịch sử độc lập. Các phép này là retrospective; không thay V2, không train hoặc chạy V3 optimizer.

## 2026-11-29 — Chặng C formulation, prototype và scenario quality

- Khóa formulation C1 trong `v3/C1_FORMULATION.md`; chỉ giữ Coverage-CVaR làm ứng viên prototype. Regret-CVaR là comparator synthetic, UAS-SD/UAS-Q chưa được chọn. Ghi rõ C1 PARTIAL do chưa review toán độc lập/novelty.
- Bổ sung kiểm thử scenario quality/no-lookahead; toàn bộ 24 V3 tests pass. Pilot solver synthetic nhỏ giữ manifest riêng; không ngoại suy sang NYC.
- Chạy protocol exploratory `SCENARIO_QUALITY_PROTOCOL_20261129_02.md` thành run `scenario_quality_audit_20261129_01/`, rồi replay độc lập 8 interval metrics cho seed đầu: 624/624 so sánh khớp.
- Joint-day có daily coverage 20–21/26 nhưng khoảng rất rộng; negative controls yếu hơn ở aggregate, còn energy/dependence metrics không đồng thuận. Không xác nhận calibration; không chạy policy V3 trên NYC.
- Thêm `CHANG_C_SCENARIO_QUALITY_REPORT.md`, cập nhật `GAP_DECISION.md`, `CLAIM_EVIDENCE.md`, `SPRINT_STATUS.md`, paper §4.6 và duy nhất mục 5.4.4 trong Chương 5. C3 diagnostic PARTIAL, policy validation NO-GO; không freeze holdout.

## 2026-11-29 — C review và scenario correlation correction

- Hoàn tất review formulation/solver cùng agent; không gọi là review toán độc lập. Rà sign/normalization, weighted discrete CVaR, feasible set/oracle, failure gates, ties và 48 fixture comparisons; C1 vẫn PARTIAL.
- Sửa nhãn tie còn dư để không khẳng định HiGHS được pin hoặc lịch là canonical; giữ nguyên các pilot cũ, tạo synthetic pilot `_04` riêng với code/input hashes và solver diagnostics.
- Phát hiện run scenario `_01` loại 5.592/5.616 giờ khi tính cross-group correlation. Protocol follow-up `_03` được khóa trước khi sửa/chạy; run `_02` thay metric cũ. Interval replay độc lập: 624/624 khớp; correlation/energy metrics không được replay độc lập.
- Cập nhật C3 report, gap, claims, sprint status, paper §4.6, notebook và riêng mục 5.4.4 Chương 5. C3 diagnostic PARTIAL; policy validation NO-GO. Không sửa artifact `_01`, không mở holdout.

## 2026-11-29 — Cross-check chặng C trước policy gate

- Rà lại mục 10 của plan, trạng thái, claims, paper, formulation, solver code/tests và run `_02`; xác nhận literature matrix ở thư mục cha, ledger risk/CVaR ở `v3/`.
- Chạy lại 25 tests, `py_compile`, manifest/output hash checks, 624/624 interval replay provenance và kiểm tra R8 history: 26 origin đủ 28 ngày hợp lệ, 35 cold-start.
- Cập nhật prior-art pointers: Cohen stable top-K ở matrix; Mandi CVaR regret trong ledger/reference. Ghi rõ đây là self-review, chưa phải review toán độc lập.
- Chốt **NO-GO policy pilot** trên May/June dưới R8 do scenario adequacy chưa có tiêu chí chấp nhận định trước, sample đã xem, aggregate metrics phân kỳ và receipt chưa xác minh. Không chạy policy; giữ C1 PARTIAL, C2 PASS synthetic, C3 PARTIAL/NO-GO.
- Tạo `v3/C_STAGE_REVIEW_20261129_01.md`; không đổi `PAPER_DRAFT.md` vì không phát hiện kết quả/claim hiện hành cần sửa.
- Sửa mô tả gate C2 cũ trong `CHANG_C_PROTOTYPE.md` và trỏ prior-art CVaR sang ledger/reference phù hợp; làm rõ NO-GO bao gồm cả policy pilot exploratory dựa trên scenario tại NYC.

## 2026-11-29 — dọn plan alternative paper 5.4

Đã gỡ plan V1 `docs/refactor/20_subpaper_chapter54_plan.md` và plan sprint cũ `PLAN_HOAN_THIEN_PAPER.md`; nội dung thực hiện và gate hiện hành tập trung trong `PLAN_TONG_HOP_V2_V3.md`, trạng thái và bằng chứng được giữ tại `SPRINT_STATUS.md`, `FINAL_REVIEW.md`, `CLAIM_EVIDENCE.md` và artifacts. Plan V3 chi tiết và plan demo Chương 5 được giữ vì có phạm vi/chi tiết khác. Các package review là snapshot lịch sử.

## 2026-11-29 — tiếp thu nhận xét paper thống nhất

Bổ sung câu hỏi V3 dự kiến, quantile gain UAS, regret-CVaR và phạm vi/tính tương đương risk-neutral; bổ sung gate calibration, oracle và test/ablation. Bỏ lặp mô tả bootstrap §3.4–3.5. Không sửa kết quả, không chạy benchmark hoặc khẳng định novelty; các ý tưởng là giả thuyết.

## 2026-11-29 — khóa bốn ứng viên và thăm dò gain

Sửa miền thời gian/biến churn và diễn giải mỗi kỳ trong paper; cố định bốn nhãn ứng viên và thêm chi phí oracle theo scenario trong plan. Tạo phân tích hậu kiểm P2 theo gain dự báo, không tuning threshold và không chạy UAS/DETOUR-R.

## 2026-11-29 — đóng nội bộ chặng C

- Tạo `v3/C_STAGE_CLOSURE_20261129_01.md` và `v3/SCENARIO_GATE_DECISION.md`. Chốt C1 PARTIAL, C2 PASS trong phạm vi synthetic, C3a PARTIAL, C3b NO-GO và Stage D NO-GO; không gọi đây là hoàn tất calibration/policy validation.
- Rà C1 lần hai bằng một AI agent khác trong context riêng; không phát hiện defect cụ thể trong phạm vi source/code/test. Ghi rõ đây không phải review toán chuyên môn bên ngoài; giữ C1 PARTIAL.
- Thêm regression test cho alpha nhỏ (10⁻⁴, 10⁻⁶) trên coverage/regret với weighted scenarios; suite hiện tại 26/26 pass. `py_compile`, pilot `_04` source hashes, run `_02` provenance, 624 interval replay và R8 history cutoff được kiểm tra.
- Bổ sung Mandi et al. vào `LITERATURE_COMPARISON.csv` với giới hạn đọc §§3.4–3.7; không claim novelty. Notebook navigator trỏ tới closure và gate decision.
- Không chạy policy/NYC/holdout hoặc scenario run mới; không ghi đè manifest, không sửa `PAPER_DRAFT.md` vì không có kết quả mới đã audit.

## 2026-11-29 — R8 development pipeline và C-stage follow-up

- Tạo protocol R8 thống nhất và run `r8_development_20261129_01`: F2-R8 dùng D−14/21/28/35, 142 forecast origins, 61 scenario origins, residual/scenario diagnostics và 21-fit/7-calibration scale sensitivity. Đây là May/June development đã xem, không phải holdout/feed receipt.
- Independent audit replay 896.304 forecast rows (4 sources mỗi row, max error 0), 8 policy smoke schedules tại 15/05, constraints và actual/scenario metrics. Smoke hoàn tất 45,98 giây; regret `NA` do không chạy hindsight oracle.
- Replay 9.120/9.120 interval comparisons trong tolerance. Scenario calibration chưa được xác nhận; scale candidate giảm cell coverage và proper score xấu hơn trong sample sensitivity.
- Dừng policy expansion tại 01/05: MIP gap `7.6487e-7` > configured `1e-8`, dù solver status báo Optimal; fail-closed, không nới tolerance hay chạy lại. Không có pilot nhiều origin.
- Chạy lại V3 tests: 30/30 PASS; `py_compile` PASS. Không suy synthetic tests sang NYC.
- Tạo `v3/C_STAGE_CLOSURE_20261129_02.md`, đồng bộ status/gap/claim/plan/changelog, cập nhật paper §4.6 với giới hạn smoke và cập nhật notebook làm navigator cho run hiện hành. Giữ closure `_01` và các artifacts cũ nguyên vẹn.
- C1 PARTIAL; C2 PASS synthetic; C3a PARTIAL; C3b NO-GO cho pilot mở rộng; Stage D NO-GO. Chặng C chỉ đóng nội bộ về evidence đã kiểm tra và quyết định dừng.

- 2026-11-29: diagnostic origin 01/05 theo hai cấu hình; bổ sung ghi bound/abs gap, objective recompute và thử nhân objective; replay 02 hoàn tất một origin nhưng chưa đủ gate mở rộng do thiếu certificate từng stage và nominal/oracle chưa fail closed trước tie-break. Kết quả, audit clipping và trạng thái được ghi tại `v3/C_STAGE_CLOSURE_20261129_02.md`.
- 2026-11-29: thêm optimizer certificate riêng V3, kiểm primary trước tie-break; replay 03 và hai origin exploratory hoàn tất. 33 test synthetic, 42 stage có certificate và 21 lịch constrained qua audit; C3b PARTIAL, chưa validation.
- 2026-11-30: bổ sung protocol scenario DRAFT, retrospective hindsight oracle có certificate cho lịch 11/05 và 21/05; tính 14 constrained regrets và đối chiếu audit coverage. Không mở holdout hoặc đổi artifacts cũ.
- 2026-11-30: rà paper V2/V3 với CRPS, hindsight oracle và claim matrix; chuẩn bị gói reviewer, inventory kỳ theo metadata và protocol D draft. Không mở holdout. Review độc lập đang chờ.
- 2026-11-30: Stage C remediation run `c_stage_remediation_20261130_01` added C1 mathematical/prior-art reports, C3a root-cause/calibration reports, 3 NYC integration tests (36/36 total pass), C3b ablation/validation reports, method selection, holdout eligibility audit and freeze draft. No holdout labels were read and external expert review remains missing.
- 2026-11-30: C3 focused sprint added UAS-Q residual-difference analysis, 39/39 tests, 61-origin full development policy run (488 policy-origin rows), paired C3a uncertainty/interval-score replay and matched C3b ablation. Joint-day remains unsupported for the primary scenario method; nominal MILP is development-primary and UAS-Q is a comparator.


## 2026-11-30 — đồng bộ trạng thái Alternative Paper V2–V3

- Đặt `v3/GAP_DECISION.md` làm điểm đọc duy nhất cho claim, trạng thái C1/C2/C3a/C3b và quyết định D; tổng hợp lại boundary scenario 61 ngày và hindsight oracle hai ngày từ các artifact đã lưu.
- Đồng bộ phần đầu `SPRINT_STATUS.md`, bảng gate/checklist trong plan, claim–evidence matrix và diễn giải V3 trong paper. Các test totals/cổng C3b cũ được đánh dấu là snapshot lịch sử; không dùng làm trạng thái hiện hành.
- Giữ nguyên các run/artifact cũ và `SCENARIO_GATE_DECISION.md` đã dùng làm protocol snapshot đầu vào cho hindsight oracle; không mở nhãn holdout, không chạy policy/benchmark mới.
- Trạng thái tại thời điểm ghi chú cũ (superseded): C1 PARTIAL; C2 PASS synthetic only; C3a PARTIAL; C3b PARTIAL exploratory; D NO-GO.

## 2026-11-30 — đồng bộ sau sprint C3 focused

- Cập nhật `v3/GAP_DECISION.md` làm trạng thái hiện hành: C1 PARTIAL; C2 39/39 PASS trong phạm vi synthetic/development integration; C3a NO-GO cho joint-day làm primary và PARTIAL tổng thể; C3b CONDITIONAL development validation; Stage D NO-GO.
- Đồng bộ C3b full development result vào `PAPER_DRAFT.md`, `ALT_PAPER_REPORT_FOR_REVIEW.md`, `CLAIM_EVIDENCE.md`, `SPRINT_STATUS.md`, `PLAN_TONG_HOP_V2_V3.md`, scenario gate banner và reviewer README. Historical snapshots và run cũ được giữ nguyên, nhưng không dùng làm trạng thái hiện hành.
- Tạo lại riêng `ALT_PAPER_REPORT_FOR_REVIEW.docx` từ report Markdown bằng `scripts/chapter_05/alternative_paper/build_alt_paper_report_docx.py`; render toàn bộ 7 trang để kiểm tra layout. Không sửa DOCX đồ án chính.
- C3b: 61 origin May/June đã xem, 488 policy-origin rows, 183 solver-certificate rows. Nominal MILP là primary trong development; UAS-Q comparator giảm churn/negative-gain nhưng coverage thấp hơn. Không claim holdout, calibration, novelty hoặc policy superiority ngoài mẫu.
