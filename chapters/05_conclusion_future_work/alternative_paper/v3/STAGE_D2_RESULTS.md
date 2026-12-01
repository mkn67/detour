# Stage D2 — kết quả đánh giá mô tả đã khóa

**Run:** `stage_d_d2_20261130_01`  
**Kỳ:** 01/07/2026–30/09/2026. Đây là đánh giá mô tả theo protocol đã freeze; không tuning, không đổi policy/cấu hình và không kiểm định ưu thế thống kê.

## Mức độ hoàn tất và truy vết

- 92/92 ngày lịch được tạo lịch và commit trước khi evaluator đọc target; sau đó cả 92 ngày đều được chấm. Tháng 7: 31/31, tháng 8: 31/31, tháng 9: 30/30.
- 368 dòng policy–ngày (4 policy × 92 ngày), cùng mẫu số **59.409.097 lượt pickup** cho mọi phương án. Không có ngày bị loại ở bước tạo lịch hoặc chấm target.
- 92/92 constrained hindsight oracle có trạng thái tối ưu và đạt cổng certificate. Mỗi oracle dùng cùng K, khởi tạo, hourly cap và daily budget theo ngày.
- Kiểm toán độc lập: schedule commitment và 92 checksum lịch hợp lệ; **368/368** lịch khả thi; hourly additions tối đa **2**; không vi phạm daily budget.
- Ba checksum Raw tháng 7–9 khớp D1; panel, panel manifest, protocol, configuration, amendment và code hash khớp manifest run. Amendment `D-EXEC-001` giữ trạng thái APPROVED.

## Kết quả gộp

| Phương án | Covered / tổng pickup | Coverage pooled | Churn TB / trung vị (zone additions/ngày) | Negative-gain giờ | Regret trung vị (điểm %) | Runtime trung vị/ngày* |
|---|---:|---:|---:|---:|---:|---:|
| Nominal MILP | 8.352.147 / 59.409.097 | 14,0587% | 35,78 / 37 | 542/2.116 (25,61%) | 0,3743 | 0,904 s |
| Greedy Cap-2 | 8.338.833 / 59.409.097 | 14,0363% | 36,47 / 38 | 487/2.116 (23,02%) | 0,3833 | 0,002 s |
| UAS-Q | 8.285.735 / 59.409.097 | 13,9469% | 27,15 / 27 | 243/2.116 (11,48%) | 0,4563 | 0,860 s |
| Fixed gain10 | 8.338.370 / 59.409.097 | 14,0355% | 32,60 / 33 | 398/2.116 (18,81%) | 0,3832 | 0,009 s |

\* Runtime là thời gian sinh lịch theo policy trên môi trường chạy này; không phải SLA hay dự báo runtime production. Regret được tính so với oracle hậu kiểm có cùng tập ràng buộc và chỉ báo cáo khi oracle được chứng nhận.

Primary estimand Nominal MILP − Greedy Cap-2: **+0,02241 điểm phần trăm** pooled coverage, tương ứng **+13.314 lượt pickup quan sát nằm trong các zone được chọn**, trên tổng 59.409.097 lượt. Chênh lệch paired theo ngày có trung bình +0,02195 pp, trung vị +0,01911 pp, khoảng quan sát [−0,05699; +0,11053] pp; Nominal cao hơn ở 71 ngày và thấp hơn ở 21 ngày. Đây là mô tả trên kỳ đã khóa, không phải bằng chứng statistical superiority hoặc hiệu quả vận hành.

UAS-Q giảm churn (trung vị 27 so với 38 của Greedy) và negative-gain giờ (243/2.116 so với 487/2.116), nhưng pooled coverage thấp hơn Greedy **0,08938 pp**. Fixed gain10 có pooled coverage thấp hơn Greedy **0,00078 pp** (463 lượt trong mẫu), đồng thời churn trung vị thấp hơn (33 so với 38). Không có một phương án dẫn đầu mọi metric.

## Theo tháng

| Tháng | Ngày | Nominal MILP coverage | Greedy Cap-2 coverage | Nominal − Greedy |
|---|---:|---:|---:|---:|
| 2026-07 | 31 | 13,9619% | 13,9343% | +0,02761 pp |
| 2026-08 | 31 | 14,0717% | 14,0551% | +0,01656 pp |
| 2026-09 | 30 | 14,1426% | 14,1197% | +0,02295 pp |

Đây là phân rã mô tả của cùng một kỳ D2, không phải ba holdout độc lập và không dùng để chọn lại phương pháp.

## Solver, hindsight oracle và ràng buộc

- Nominal MILP có 92/92 solve được certificate ở bước tạo lịch; primary và tie-break status đều optimal, absolute gaps đã lưu không vượt tolerance `1e-8`.
- Hindsight oracle: 92/92 certificate; primary/secondary absolute và relative gap bằng 0 trong artifact. Runtime oracle trung vị **0,904 s**, khoảng **0,831–3,989 s**. Oracle có tối đa hai additions mỗi chuyển giờ và không vượt daily budget tương ứng.
- Không có ngày nào trả regret `NA`. Negative-gain là số giờ mà tổng pickup quan sát trong zone-set mới nhỏ hơn zone-set của giờ trước; đây là metric hậu kiểm, không phải mục tiêu optimizer.

## Giới hạn và lưu ý artifact

- D2 là frozen descriptive evaluation trên snapshot HVFHV và quy tắc R8 đã đóng băng; không xác nhận tính đầy đủ hay thời điểm phát hành upstream, không chứng minh khả năng vận hành production, quan hệ nhân quả, statistical superiority hay novelty. Review chuyên gia độc lập vẫn PENDING.
- Runner gốc ghi metadata tổng quát `development` trong `development_results.json`, dù `scope` và schedule commitment cùng file ghi rõ locked July–September và đúng kỳ D2. Không sửa artifact gốc. `stage_d2_results_canonical.json` là bản dẫn xuất chỉ chuẩn hóa nhãn metadata; metric content giữ nguyên và được liên kết bằng SHA-256.
- `stage_d_execution_manifest.json` là bằng chứng bất biến **trước chấm**; trường `target_scoring_performed=false` ghi đúng trạng thái tại thời điểm schedule commitment. Kết quả sau chấm được liên kết trong `STAGE_D2_RESULT_MANIFEST.json`.

## Artifacts

- Kết quả canonical: `data/benchmarks/alternative_pickup_hotspots/v3/stage_d_d2_20261130_01/stage_d2_results_canonical.json`
- Kết quả gốc, giữ nguyên: `data/benchmarks/alternative_pickup_hotspots/v3/stage_d_d2_20261130_01/development_results.json`
- Schedule commitment và lịch: `data/benchmarks/alternative_pickup_hotspots/v3/stage_d_d2_20261130_01/schedule_commitment.json`, `schedules/*.npz`
- Manifest tiền chấm: `data/benchmarks/alternative_pickup_hotspots/v3/stage_d_d2_20261130_01/stage_d_execution_manifest.json`
- Manifest kết quả: `data/benchmarks/alternative_pickup_hotspots/v3/stage_d_d2_20261130_01/STAGE_D2_RESULT_MANIFEST.json`
