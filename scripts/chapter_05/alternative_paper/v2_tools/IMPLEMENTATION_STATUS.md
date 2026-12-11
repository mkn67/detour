# Alternative Paper V2 — Implementation status

Cập nhật 29/11/2026. Tài liệu và mã chỉ thuộc nhánh Alternative Paper mục 5.4.

## Đã hoàn thành

- Phân loại 41.225 ô không có count thành zero trong snapshot được đối soát. Có 0 giờ hoàn toàn không quan sát được. Đã lưu bảng phân phối theo zone, giờ, borough và tháng trong `data/benchmarks/alternative_pickup_hotspots/panel_audit_20261129_03/`. Không khẳng định feed thượng nguồn đầy đủ.
- Bảo toàn 81 dòng Silver trong `quarantine_dst_20260308_02.parquet`, lưu checksum. Panel ban đầu và kết quả trước được giữ nguyên.
- Thêm data contract, calendar lag và kiểm thử thay đổi toàn bộ nhãn từ origin trở về sau cho F0/F1/F2 và feature. Duy trì NULL cho lag không có.
- MILP hai lượt. Lượt 1 tối đa tổng forecast, lượt 2 tối thiểu churn với điểm forecast không thấp hơn nghiệm tối ưu quá 1e-7 tuyệt đối. Chỉ chạy lượt 2 khi lượt 1 được solver chứng minh tối ưu. Nếu lượt 2 thất bại thì lưu trạng thái và giữ nghiệm lượt 1, không nhận là nghiệm lexicographic tối ưu. Brute-force ba fixture nhỏ xác nhận cả mục tiêu và churn tối thiểu.
- Greedy, Lookahead-3 và MILP được kiểm tra cùng K, cap, khởi tạo và ràng buộc ngân sách tổng. Budget lấy từ greedy trên forecast cùng ngày. Trên 29 ngày validation tháng 04 với F2, cả hai bước MILP đều đạt optimal, MIP gap bước một bằng 0 và thỏa ràng buộc. Đây là kiểm tra feasibility và predicted objective, không phải kết luận về coverage thực tế.
- Huấn luyện F3 Poisson GLR và F4 HistGradientBoosting với Poisson loss trên 57 ngày Jan–Mar đủ feature, validation trên 29 ngày Apr. Forecast được lưu riêng không kèm nhãn. Cấu hình được ghi và hash trước khi đọc dữ liệu huấn luyện. Cả F3/F4 không phát sinh convergence warning.

## Validation tháng 04

| Model | MAE chuyến / zone-giờ | WAPE |
|---|---:|---:|
| F0 hôm trước | 24,2815 | 22,9327% |
| F1 tuần trước | 15,6889 | 14,8174% |
| F2 trung bình bốn tuần | 13,4725 | 12,7241% |
| F3 Poisson GLR | 33,3150 | 31,4644% |
| F4 HistGradientBoosting | 13,2202 | 12,4858% |

F2 là seasonal reference cho policy chính. F4 là mô hình ứng viên tốt nhất trong F3/F4 và dùng cho so sánh phụ. Đây là phép chọn trên validation, chưa chứng minh hiệu quả dự báo trên May hoặc giá trị quyết định thực tế. F3 hiện dùng one-hot zone và chuẩn hóa biến số, F4 dùng zone ID như biến số thứ tự; mã hóa này có thể hạn chế F4 và cần nêu rõ.

## Còn trước holdout

- Kiểm tra provenance và tính đầy đủ upstream của nguồn TLC, cũng như giả định lịch sử sẵn có tại origin. Snapshot đã đối soát không chứng minh trực tiếp hai điều này.
- Hoàn thiện đánh giá policy trên toàn bộ validation, phân tích chi phí/churn/coverage và oracle có ràng buộc, ghi solver diagnostics, kiểm tra tính ổn định thời gian chạy và timeout. Kết quả chênh lệch dự báo không chứng minh coverage thực tế tốt hơn.
- Đóng băng config, dự báo, policy, ngưỡng, cách xử lý thiếu, thống kê và code hash trước khi refit Jan–Apr và mở May holdout. Chưa thực hiện refit hoặc test May.

## Cách chạy kiểm thử

```bash
.venv/bin/python -m unittest discover -s scripts/chapter_05/alternative_paper -p 'test_*.py' -v
.venv/bin/python scripts/chapter_05/alternative_paper/audits/check_decision.py
.venv/bin/python scripts/chapter_05/alternative_paper/audits/check_features.py
```

Các script `audit_panel_nulls.py`, `train_validate.py` và `audit_matched_policies.py` cần `--output` là thư mục mới, xem `--help`. Các output cũ không bị ghi đè. Phiên validation `_01` có nhãn policy reference chưa đúng theo quyết định F_ref chính, vì vậy dùng phiên `_02` đã sửa trong manifest; hai phiên giữ nguyên cùng số đo validation.

## Cập nhật validation và holdout

- April E1 bổ sung hourly coverage cho F0–F4. E2/E3 chạy đủ 29 ngày, bao gồm O1/O2 và bootstrap block. Một lần replay April cho bảng và bootstrap giống hệt. F2 tiếp tục là forecast chính.
- Đã khóa protocol tại `data/benchmarks/alternative_pickup_hotspots/freeze_20261129_01.json` trước khi refit hoặc tạo May forecast. File ghi hash dữ liệu, mã, metric validation, K, cap, budget, solver và bootstrap. Forecast May được xây theo từng origin từ dữ liệu trước origin, lưu file không chứa nhãn. F3/F4 refit trên 86 ngày Jan–Apr hợp lệ.
- May có 31 ngày đủ điều kiện. P1 coverage 14,1399% và churn 1.381. P2 coverage 14,1101%, churn 1.164, giảm churn 15,71% so với P1 và mất 0,0298 điểm phần trăm coverage. Mục tiêu giảm 20% không đạt. P4 coverage 14,1370%, churn 1.129. P4−P2 là +0,0270 điểm phần trăm, bootstrap 95% [0,0171; 0,0394]. Đây là kết quả trên một tháng holdout.
- Hai bước MILP của P4 và O2 đều optimal trong 31 ngày, 62 lời giải; đã lưu thời gian và gap. Tất cả schedules được lưu và hash trước khi chấm nhãn. Có bản đồ tần suất chọn, bảng phân tầng mô tả và biểu đồ coverage–churn.
- Forecast May theo WAPE: F2 13,0755%, F4 13,0862%. P1 coverage tương ứng 14,1399% và 14,1614%. Không chọn lại forecast bằng May.
- Bản thảo độc lập V2: `chapters/05_conclusion_future_work/alternative_paper/v2/PAPER_DRAFT.md` (bản nâng cấp V5 IEEE MDM 2027 tại `chapters/05_conclusion_future_work/alternative_paper/publication_mdm2027/`). Rà soát literature hệ thống, F4 secondary policy, ablation A+B+C, sensitivity bootstrap và đóng gói paper vẫn chưa hoàn tất. Các kết quả đó không được suy diễn từ kết quả chính.
- TLC công bố trip record công khai hằng tháng, thường chậm khoảng hai tháng. Khả năng truy cập lịch sử trước origin là giả định của backtest với nguồn vận hành khác. Nguồn https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page
- Phiên `may_forecast_scores_20261129_01` dừng do lỗi cú pháp SQL trước khi chấm; kết quả tính tại phiên `_02`. Các artifact cũ vẫn được giữ.

## Điều chỉnh quan trọng — tính sẵn có theo thời điểm hoàn tất chuyến

Kiểm toán sau holdout phát hiện **1.188.410 chuyến** có pickup trước nửa đêm nhưng dropoff tại hoặc sau nửa đêm kế tiếp. Silver lọc theo các trường liên quan tới kết thúc chuyến, nên tổng D-1 hoàn chỉnh trong phiên forecast gốc có thể chứa thông tin chưa sẵn có lúc origin. Kiểm thử chỉ thay nhãn từ origin trở đi không phát hiện được vấn đề này. Vì F0, F3 và F4 dùng lag D-1, các kết quả validation/holdout gốc của chúng và policy secondary F4 chỉ có giá trị hồi cứu, không dùng để khẳng định dự báo day-ahead hợp lệ.

Đã kiểm tra lag tuần. Không có chuyến Silver nào kết thúc từ bảy ngày sau ngày pickup trở đi, độ dài lớn nhất theo timestamp là 21.885 giây. F1/F2 chỉ dùng lag từ bảy ngày trở lên. Đối chiếu hai phiên validation cho F1/F2 trùng hoàn toàn trên 183.048 dòng; do đó policy chính F2 không chịu lỗi hoàn tất sau origin đã phát hiện. Giả định nguồn dữ liệu quá khứ được cung cấp kịp thời vẫn áp dụng.

Đã tạo `features_available.py`, bảng count D-1 chỉ gồm chuyến hoàn tất trước origin và unit test synthetic. Với feature sửa, validation April cho F0 WAPE 23,3606%, F3 31,3105% và F4 12,5121%; F2 vẫn 12,7241%. Phiên này chạy sau khi đã xem May và chỉ dùng Jan–Apr. Cần holdout mới cho đánh giá độc lập của F0/F3/F4 đã sửa. Artifact gốc và protocol freeze được giữ nguyên, không sửa lịch sử kết quả. Chi tiết tại `completion_audit_20261129_01` và `availability_validation_20261129_01`.

Bootstrap sensitivity block 1, 3 và 7 ngày đã được lưu tại `may_bootstrap_sensitivity_20261129_01`, các khoảng đều cùng chiều. Policy secondary F4 nguyên bản đã chạy nhưng có giới hạn lag D-1 ở trên. File F4 được ánh xạ sang cột `F2` để dùng evaluator đã khóa, mapping và hash nằm trong manifest của `may_f4_forecast_20261129_01`.

## Holdout June sau sửa lag D-1 — 29/11/2026

- Người dùng tải Raw tháng 06 từ đường dẫn TLC. Tệp local là Parquet, có SHA-256 trong protocol. Qua bộ lọc Chapter 2 có 19.774.767 chuyến trong tháng; có 265.664 chuyến kết thúc sau nửa đêm tiếp theo và không có giờ nguồn hoàn toàn trống. Audit riêng tìm thấy 0 chuyến hoàn tất sau bảy ngày.
- Đã kiểm tra pipeline bằng dữ liệu tổng hợp trước khi đóng băng protocol June. Protocol được lưu tại `freeze_june_20261129_01.json` trước khi dựng panel và dự báo June. Nó ghi hash mã, dữ liệu, cấu hình model, policy, solver và bootstrap. Vì May đã được xem trước khi sửa lag và khóa June, June là tập kiểm tra mới cho giao thức đã điều chỉnh, không phải giao thức đăng ký trước toàn bộ nghiên cứu.
- F3/F4 được refit trên Jan–May với lag D-1 chỉ đếm chuyến hoàn tất trước origin. Forecast June được sinh tuần tự theo origin và lưu không kèm nhãn. Audit độc lập F0/F1/F2 trên 189.360 zone–giờ phát hiện 0 sai lệch. 7 unit test ban đầu và kiểm thử context hậu kiểm đều đạt.
- June, WAPE của F2 là 13,8124%, của F4 là 13,6994%. Khi dùng hourly top-10, coverage F2 là 14,0273%, F4 là 14,0078%. Chưa suy ra ý nghĩa thống kê của hai chênh lệch này.
- F2/P1 đạt coverage 14,0273%, churn 1.318; P2 cap 2 đạt 14,0190%, churn 1.087; P4 matched đạt 14,0314%, churn 1.066. P2 giảm churn 17,53%, bootstrap block 7 ngày 95% [16,38%; 19,19%], chưa đạt mốc 20%. P4−P2 đạt +0,0124 điểm phần trăm, khoảng [−0,0020; 0,0230], chưa loại trừ chênh lệch bằng 0. Cả 60 lời giải P4/O2 đều đạt optimal cả hai giai đoạn.
- Sensitivity June block 1/3/7 ngày cho khoảng P4−P2 lần lượt [−0,00091; 0,02528], [0,00018; 0,02440] và [−0,00196; 0,02302] điểm phần trăm. Không chọn kết luận dựa trên block thuận lợi nhất.
- Ablation A+B versus A+B+C chỉ dùng Jan–Apr sau khi đã xem June, được gắn nhãn exploratory. Trên cùng 51 ngày train và 29 ngày April, WAPE lần lượt 12,5027% và 12,5133%. Chưa kiểm định cấu hình C trên holdout mới, không chọn lại mô hình bằng June.
- Artifact June nằm tại `june_panel_20261129_01`, `june_forecast_20261129_01`, `june_forecast_audit_20261129_01`, `june_scores_20261129_01`, `june_evaluation_20261129_01`, `june_completion_audit_20261129_01`, `june_bootstrap_sensitivity_20261129_01`, `june_figures_20261129_02` và `june_spatial_20261129_01`. Các bản đồ là tỷ lệ giờ được chọn, không phải mật độ hay fairness.
- TLC nói trip record công khai phát hành hằng tháng và thường có độ trễ khoảng hai tháng. Forecast trước origin giả định nguồn khác cung cấp dữ liệu chuyến hoàn tất kịp thời. Tính đầy đủ của snapshot upstream cũng chưa xác nhận. [Nguồn TLC](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page)

Phân tích policy phụ June dùng F4 đã sửa cho P1 coverage 14,0078%, churn 1.352; P2 13,9877%, churn 1.101; P4 14,0127%, churn 1.080. P2 giảm churn 18,57%. P4−P2 là +0,0250 điểm phần trăm, bootstrap 7 ngày [0,0142; 0,0321]. Đây là kết quả phụ và chưa hiệu chỉnh nhiều phép so sánh. Toàn bộ 60 lượt giải P4/O2 đạt optimal ở cả hai giai đoạn. Để dùng evaluator đã khóa, forecast F4 được xuất dưới tên cột `F2`, manifest `june_f4_forecast_20261129_01/manifest.json` lưu mapping và xác nhận 0 sai lệch với F4 gốc; trường `forecast` trong config evaluator vì vậy là tên cột, còn danh tính mô hình là F4.

2026-11-29 diagnostic gap: scenario MILP ghi incumbent, dual bound, absolute gap và recompute objective; scale objective chính 1000, fail closed nếu thiếu chứng chỉ. Replay 01 fail; replay 02 hoàn tất một origin nhưng thiếu full diagnostics stage thành công. Nominal/oracle còn gọi decision.optimize V2 có tie-break trước kiểm gap của caller; cần bản V3 riêng và audit trước expansion. Xem `chapters/05_conclusion_future_work/alternative_paper/v3/C_STAGE_CLOSURE_20261129_02.md`.

Cập nhật sau diagnostic: `decision_certified.py` riêng V3 kiểm certificate trước tie-break, không sửa V2. Replay 03 và hai origin exploratory 11/05, 21/05 hoàn tất; 33/33 tests synthetic, 42 stage có certificate và 21/21 constrained schedules qua audit. C3b PARTIAL exploratory, regret NA; xem cuối `C_STAGE_CLOSURE_20261129_02.md`.
