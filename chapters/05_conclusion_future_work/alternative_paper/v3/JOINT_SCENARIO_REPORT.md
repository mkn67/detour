# Chặng C — diagnostic joint scenario F2 dưới giả định R8

Ngày 29/11/2026. Phân tích hậu kiểm May/June đã xem, không phải holdout V3. Protocol viết trước chạy: `JOINT_SCENARIO_PROTOCOL.md`. Feed receipt thực tế và completeness chưa xác minh; R8 là giả định final snapshot ngày D có thể sử dụng ở D+8. 28 residual days gần nhất, 100 scenario mỗi origin; 26 origin đủ lịch sử, 35 cold start. Forecast F2 và tập zone/giờ giống nhau. Joint-day lấy nguyên vector residual ngày; independent chọn ngày độc lập cho từng ô; cả hai cắt giá trị âm về 0. Đây không phải UAS hoặc tối ưu policy.

| Diagnostic | Joint-day | Independent |
|---|---:|---:|
| Số origin | 26 | 26 |
| Coverage marginal q10–q90 trung bình ô | 74,88% | 74,72% |
| Số ngày tổng chuyến thực nằm trong khoảng q10–q90 tổng | 20/26 | 0/26 |
| Độ rộng khoảng tổng/ngày trung bình | 82.988 | 5.417 |
| Energy score trung bình, chuẩn hóa sqrt(6312), thấp hơn là tốt hơn | 20,80 | 20,49 |
| Tỷ lệ ô scenario âm trước clipping trung bình | 1,34% | 1,31% |

Diagnostic cho thấy mức bao phủ theo từng ô gần nhau nhưng tổng ngày khác rõ. Kết quả không tự chứng minh joint-day calibrated: 26 ngày đã xem, không có CI, 100 kịch bản, phân phối và forecast có thể drift; total coverage có thể rộng quá, còn energy score là thước đo khác. Independent có khoảng tổng hẹp trong thiết kế này; không suy là đặc tính phổ quát. Clipping và q10–q90 cần sensitivity. Không chọn phương pháp theo kết quả May/June rồi gọi cùng dữ liệu là holdout.

Manifest `data/benchmarks/alternative_pickup_hotspots/v3/joint_scenario_diagnostic_20261129_01/manifest.json` lưu hash input/code, 52 records, 28 history dates mỗi origin, seed và score. Kiểm tra độc lập 52/52 history không vi phạm D+8 theo giả định. `test_joint_scenario.py` kiểm thay residual chưa đủ tuổi không thay scenario, cold start, energy fixture và solver timeout ở cả main/oracle; cùng các test V3 khác tổng 14 test pass.

**Gate:** có thể tiếp tục thiết kế calibration/out-of-sample validation và prototype nhỏ; chưa xác lập joint calibration hoặc feed availability, chưa kết luận hiệu quả của coverage-CVaR/regret-CVaR. MILP trên NYC chưa được chạy trong diagnostic này; không có kết quả triển khai hay claim novelty.
