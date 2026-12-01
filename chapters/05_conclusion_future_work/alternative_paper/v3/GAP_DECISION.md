# Alternative Paper V2–V3 — điểm đọc hiện hành

**Cập nhật trạng thái:** 30/11/2026
**Phạm vi:** mục 5.4, V2–V3. Tài liệu này là entrypoint duy nhất cho quyết định về research gap và các gate hiện hành. Không dùng các snapshot lịch sử phía dưới trong `SPRINT_STATUS.md`, plan hoặc closure để thay trạng thái tại đây.

## Quyết định hiện tại

- **V2 là phần kết quả thực nghiệm chính của paper.** Các claim V2 vẫn giới hạn theo kỳ, protocol và artifacts được liệt kê trong [PAPER_DRAFT.md](../PAPER_DRAFT.md) và [CLAIM_EVIDENCE.md](../CLAIM_EVIDENCE.md). May là kỳ đánh giá đầu; June được chạy sau khi đã xem May và sửa availability, vì vậy không gọi May/June là hai holdout độc lập.
- **V3 là nghiên cứu phát triển và đánh giá mô tả, chưa phải bằng chứng về novelty hay operational effectiveness.** Sprint C3 focused chạy so sánh trên 61 origin May/June theo R8 mô phỏng. D1 sau đó được freeze ở chế độ descriptive, và D2 chạy July–September sau khi amendment được duyệt. Nominal MILP vẫn là primary policy; các D2 kết quả mô tả trade-off với Greedy Cap-2, UAS-Q và Fixed gain10. Chúng không chứng minh ưu thế thống kê, source-feed availability, hiệu quả vận hành hay novelty.
- **Top-10 scenario result:** trên 61 ngày May/June development đã xem, CRPS chênh nhu cầu trung bình là 35,09 với `joint_day` và 34,95 với `independent_cell`; `joint_day` tốt hơn ở 26/61 ngày. `joint_day` bao phủ tổng nhu cầu ngày thường xuyên hơn nhưng khoảng q10–q90 rộng hơn nhiều. Không suy ra independent-cell calibrated, joint-day tốt hơn, hoặc policy nào có hiệu quả cao hơn.
- **Hindsight oracle:** có certificate số và audit cho hai ngày pilot 11/05 và 21/05; regret của bảy policy constrained mỗi ngày được tính theo cùng feasible set. Đây là hậu kiểm trên hai ngày development đã xem, không phải holdout hay đánh giá hiệu quả policy tổng quát. Hourly Top-K bị loại khỏi regret vì khác feasible set.
- **Không claim novelty hoặc xác nhận độc lập.** Literature search còn bounded; chưa có reviewer toán chuyên môn bên ngoài. Gói reviewer đã chuẩn bị nhưng chưa gửi và chưa có phản hồi.

## Trạng thái gate duy nhất

| Gate | Trạng thái hiện hành | Căn cứ và giới hạn |
|---|---|---|
| C1 — formulation và research gap | **PARTIAL** | Mathematical review and prior-art update are complete only as self-review; bounded prior art remains. External mathematical reviewer is missing. |
| C2 — prototype | **PASS, synthetic and development integration** | 39/39 tests pass after UAS-Q, including future-label perturbation, residual replay and saved NYC schedule K=10 checks. This does not prove NYC production scale or independent solver correctness. |
| C3a — chất lượng scenario | **NO-GO for joint-day primary; PARTIAL overall** | Negative boundary finding: joint-day did not improve CRPS or interval score in 61 viewed origins. Paired/bootstrap/sign tests do not establish benefit. |
| C3b — lịch/policy | **CONDITIONAL development validation — sprint focused complete** | Run `c3b_full_20261130_01`: 61 origin May/June, 488 policy-origin rows; 183 certificate rows for nominal/mean/oracle. Nominal MILP has the highest development coverage and lowest mean regret among listed constrained policies. UAS-Q lowers churn/negative-gain against nominal, with lower coverage and higher regret. This is not independent validation or a holdout result. |
| Chặng D1 — freeze | **FROZEN** | Researcher declaration, period eligibility, protocol, configuration và descriptive mode đã khóa trước target access. Amendment D-EXEC-001 được duyệt sau khi các điều kiện remediation đạt. |
| Chặng D2 — July–September | **COMPLETE, descriptive** | 92/92 ngày, 368 policy-date rows, 0 exclusion; schedule-first commitment; 92/92 hindsight oracle certificates. Nominal−Greedy pooled coverage +0,02241 pp (+13.314 pickup records), không claim statistical superiority. Xem `STAGE_D2_RESULTS.md`. |
| Chặng D3 — synthesis | **COMPLETE** | `STAGE_D3_SYNTHESIS.md`; không thay đổi protocol hay chọn lại policy sau khi xem target. |

## Evidence mới nhất đã kiểm

### Boundary scenario score — `r8_boundary_20261130_01`

Manifest xác nhận scope là May/June development đã xem dưới R8 mô phỏng, nguồn từ `r8_development_20261129_01`, 61/61 origin đã chấm và 732 dòng method × seed × origin. Các output đã đối chiếu SHA-256 với manifest. Kết quả:

| Method | CRPS chênh lệch ↓ | Bao phủ tổng ngày | Độ rộng tổng ngày |
|---|---:|---:|---:|
| Independent-cell | 34,9475 | 8,74% | 4.965 |
| Joint-day | 35,0867 | 69,95% | 79.356 |

Hiệu paired trung bình `joint_day − independent_cell` là **+0,1391 pickup/cặp-giờ**; joint-day thấp hơn ở 26 ngày và cao hơn ở 35 ngày. Vì vậy không có lợi thế theo metric CRPS chính trong mẫu development này. Coverage và width tổng ngày là hai đại lượng riêng; khoảng joint-day rộng hơn khoảng 16 lần. Kết quả mô tả trade-off, không phải kết luận calibration hoặc hiệu quả policy. Xem [SCENARIO_GATE_DECISION.md](SCENARIO_GATE_DECISION.md) và manifest của run.

### Hindsight oracle — `r8_hindsight_oracle_20261130_01`

Run đọc lại lịch policy đã lưu cho **11/05** và **21/05**, không chạy lại policy. Cả primary solve và tie-break có solver status 0, incumbent/bound hữu hạn, absolute/relative gap bằng 0 trong artifact; schedule được kiểm lại theo `K`, initialization, hourly cap và daily budget. Actual pickup được tính lại từ nhãn; 14 policy coverage khớp audit đã lưu. Đây là certificate số theo tolerance của protocol, không phải review toán độc lập.

Regret = `100 × (oracle pickups − policy pickups) / tổng pickups ngày`, đơn vị điểm phần trăm:

| Policy constrained | 11/05 | 21/05 |
|---|---:|---:|
| Greedy Cap-2 | 0,3908 | 0,5683 |
| Lookahead-3 | 0,4246 | 0,5492 |
| Nominal MILP | 0,3691 | 0,5752 |
| Mean-scenario raw28 | 0,2917 | 0,5563 |
| Coverage-CVaR raw28 | 0,2779 | 0,5668 |
| Mean-scenario scale21 | 0,2965 | 0,5410 |
| Coverage-CVaR scale21 | 0,2978 | 0,5518 |

Hourly Top-K không có regret trong bảng vì nó không cùng feasible set. Hai ngày đều đã xem và chỉ dùng làm development/exploratory; không so hạng như kết quả xác nhận. Artifact, output hashes và lệnh replay nằm trong `data/benchmarks/alternative_pickup_hotspots/v3/r8_hindsight_oracle_20261130_01/` và `scripts/chapter_05/alternative_paper/v3/review_saved_oracle.py`.

### Policy development comparison — `c3b_full_20261130_01`

Run đầy đủ trên 61 origin May/June đã xem gồm 488 dòng policy–origin. Đây là kết quả phát triển có điều kiện, không phải đánh giá độc lập hay holdout. Nominal MILP đạt coverage trung bình 14,08013% và regret 0,372437 điểm phần trăm; Greedy Cap-2 đạt lần lượt 14,05879% và 0,393782 điểm. Chênh lệch ghép cặp Nominal−Greedy là +0,021345 điểm coverage, dương ở 46/61 origin; báo cáo ablation ghi khoảng bootstrap ghép cặp dương. Không diễn giải thành lợi thế ngoài mẫu.

UAS-Q đạt coverage 14,04697%, churn 31,148, regret 0,405604 điểm phần trăm và tỷ lệ negative-gain 12,616%; so với Nominal, churn giảm 5,049 lượt thêm và negative-gain giảm 12,830 điểm phần trăm, nhưng coverage thấp hơn 0,033167 điểm và regret cao hơn cùng lượng. Do đó UAS-Q là comparator thận trọng về thay đổi danh sách, không phải phương pháp thắng. Nominal MILP là phương pháp chính trong development; đây là P4/V2 đã có, không phải novelty V3. Chi tiết: [C3B_FULL_DEVELOPMENT_REPORT.md](C3B_FULL_DEVELOPMENT_REPORT.md), [C3B_MATCHED_ABLATION.md](C3B_MATCHED_ABLATION.md), [C3B_ABLATION_REPORT.md](C3B_ABLATION_REPORT.md), [METHOD_SELECTION_FINAL.md](METHOD_SELECTION_FINAL.md) và [UAS_Q_VERIFICATION.md](UAS_Q_VERIFICATION.md).

## Kỳ dữ liệu và điều kiện mở Chặng D — trạng thái đã cập nhật

Inventory hiện có trong repo cho thấy Raw Jan–Sep 2026. Jan–Mar đã được dùng cho development/training; April cho validation/ablation; May là V2 evaluation và V3 development; June được xem sau khi May đã được xem và protocol availability được sửa. Vì vậy không kỳ nào trong sáu tháng Jan–Jun hiện có đủ điều kiện làm holdout mới. Raw July–Sep tồn tại, nhưng việc từng xem dữ liệu ngoài repository **chưa xác minh**; không chọn kỳ chỉ từ tên file hoặc đọc nhãn để quyết định.

Researcher declaration và eligibility audit được lưu trong `HOLDOUT_ELIGIBILITY_AUDIT.md`; D1 manifest được freeze trước khi chấm target. Amendment `D-EXEC-001` chuyển trạng thái APPROVED sau khi audit hourly cap C3b, kiểm tra policy freeze, runner hỗ trợ đúng kỳ July–September, schedule-first safeguards, solver verification và checksum đạt. Sau đó D2 mở target đúng protocol: lịch đã commit trước khi evaluator đọc target. D2 hoàn tất 92 ngày với 0 exclusions; chi tiết provenance và kết quả ở [STAGE_D2_RESULTS.md](STAGE_D2_RESULTS.md) và [STAGE_D2_EXECUTION_MANIFEST.json](STAGE_D2_EXECUTION_MANIFEST.json). External expert review vẫn PENDING.

**Current D result:** Nominal MILP pooled coverage 14,0587%, Greedy Cap-2 14,0363%, chênh +0,02241 điểm phần trăm. Kết quả này là descriptive trên snapshot và simulated R8 assumptions, không chứng minh superiority, feed availability, production effectiveness hoặc causal effect. D3 synthesis complete; không đổi policy sau khi đọc kết quả.

## Phân biệt kết quả lịch sử với trạng thái hiện hành

Các run cũ được giữ nguyên. Đặc biệt, việc expansion dừng tại 01/05 do gap vượt tolerance vẫn là kết quả lịch sử của run trước khi wrapper/certificate V3 được bổ sung. Sprint C3 focused sau đó đã chạy so sánh policy trên 61 origin; vì vậy C3b hiện là **conditional development validation**, thay cho nhãn exploratory-only trước đó. Nhãn mới chỉ áp dụng cho run và phạm vi hiện hành; không biến May/June thành holdout, không nâng C3a, và không mở Stage D. Chi tiết theo thời điểm được giữ trong [closure Chặng C 29/11](C_STAGE_CLOSURE_20261129_02.md), [protocol/gate scenario](SCENARIO_GATE_DECISION.md), [plan tổng hợp](../PLAN_TONG_HOP_V2_V3.md), [sprint status](../SPRINT_STATUS.md) và [claim–evidence matrix](../CLAIM_EVIDENCE.md).

## Cần làm tiếp

1. Giữ paper V2 làm kết quả chính; mọi claim V3/D2 phải trỏ về artifacts và nêu rõ descriptive mode, simulated R8, kỳ dữ liệu cùng giới hạn.
2. Duy trì gói reviewer ở trạng thái **chờ review độc lập**; tác giả tự gửi khi sẵn sàng. Chưa ghi nhận phản hồi reviewer.
3. Không diễn giải D2 thành kiểm định statistical superiority, novelty, causal effect hay operational effectiveness.
4. Giữ protocol và artifacts D2 bất biến; mọi phân tích mới phải được xem là nghiên cứu mới với protocol riêng, không sửa kết quả D2.
