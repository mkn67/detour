# Chặng B — bootstrap diagnosis và rolling-origin R8

Ngày 29/11/2026. Mọi kết quả là **hậu kiểm thăm dò** trên F2 May/June đã được xem, nhãn snapshot và giả định availability R8. Không huấn luyện, sinh scenario, chạy UAS/DETOUR-R hoặc dùng holdout mới. Protocol `ROLLING_BOOTSTRAP_PROTOCOL.md` được ghi trước chạy.

## 1. Kiểm tra bootstrap temporal

Với 500 mẫu block 7 ngày, dùng cùng estimator nhưng đổi cách trừ mean trong bootstrap:

| Kỳ | Pearson quan sát | Median bootstrap trừ mean mỗi mẫu | Median bootstrap giữ mean của tháng |
|---|---:|---:|---:|
| May | 0,1607 | 0,1244 | 0,1569 |
| June | 0,1110 | 0,0671 | 0,0946 |

Thay cách center làm median bootstrap thay đổi rõ rệt. Điều này hỗ trợ giả thuyết việc tái center đóng góp vào lệch, không chứng minh đó là nguyên nhân duy nhất; block length, biên mẫu và estimator cũng có thể ảnh hưởng.

Kiểm chứng tổng hợp: 200 dataset AR(1) Gaussian, 30 ngày × 48 chuỗi độc lập, rho thật = 0,15; mỗi dataset 100 bootstrap. Point estimator trừ mean từng chuỗi có trung bình 0,1094. Khoảng percentile 95% bao rho thật trong **15,5%** bộ dữ liệu với bootstrap tái center và **47,5%** với mean cố định; sai số Monte Carlo chuẩn tối đa khoảng 3,54 điểm phần trăm cho 200 lần lặp. Cả hai thấp xa mức danh nghĩa trong fixture này, 100 bootstrap/lần cũng giới hạn độ chính xác. Không khái quát định lượng các tỷ lệ này sang NYC, vì fixture giả định AR(1) độc lập.

**Quyết định:** không dùng các khoảng bootstrap temporal trước đây làm CI xác nhận, kể cả biến thể fixed-center. Cần thiết kế suy luận khác được kiểm nghiệm trên mô phỏng sát cấu trúc và sample size thực tế, cùng dữ liệu ngoài mẫu. Chi tiết `bootstrap_diagnostic_20261129_01/manifest.json`; code hash và seed được lưu.

## 2. Rolling-origin dưới giả định R8

Tại mỗi origin, chỉ residual F2 của ngày D thỏa `D+8 ≤ origin` được sử dụng; D+8 là thời điểm *giả định* final snapshot sẵn có, không phải feed receipt được xác minh. Với mỗi zone–giờ, lấy q10/q90 của residual lịch sử và cộng vào forecast F2. Đây là **khoảng biên marginal**, không phải scenario joint, phương pháp tối ưu hay chính sách điều xe. Không clip khoảng để tránh thay đổi calibration mà không ghi nhận.

| History gần nhất | Origin đủ history / tổng 61 | Zone–giờ chấm | Coverage khoảng q10–q90 mô tả | Độ rộng trung bình (chuyến) |
|---|---:|---:|---:|---:|
| 14 ngày | 40 | 252.480 | 67,75% | 38,31 |
| 21 ngày | 33 | 208.296 | 72,34% | 39,92 |
| 28 ngày | 26 | 164.112 | 73,50% | 41,54 |

Mục tiêu danh nghĩa của q10–q90 là 80%, nhưng finite sample, chọn quantile và shift theo thời gian làm coverage khác; chưa xác lập calibration cho dữ liệu ngoài kỳ. Các hàng trên chấm các ngày **khác nhau**, không được suy 28 ngày tốt hơn chỉ dựa bảng đó. Trên cùng 26 origin có đủ cả ba cửa sổ, coverage mô tả là 68,91%, 71,63% và 73,50%; so sánh này cũng chưa có CI ghép cặp, đã xem và không dùng chọn tham số cuối. Tỷ lệ cận dưới âm khoảng 3,5–3,9%; số lượt đón không âm nên khi thiết kế scenario phải kiểm tra cách xử lý và tác động calibration.

`rolling_r8_20261129_01/history_manifest.json` lưu ngày lịch sử từng origin; kiểm lại độc lập 183 entry, **0 vi phạm** điều kiện D+8. `test_rolling_r8.py`: ba test PASS cho cutoff biên, cold start/missing và việc thay residual chưa đủ tuổi không thay interval. Kiểm thử này không chứng minh snapshot đã được nhận thực tế hay kiểm chứng mọi feature nguồn. Không có timestamp feed nào được xác nhận.

## 3. Quyết định sau chặng B

- GO tiếp về thiết kế validation dưới mô phỏng R8 có nhãn rõ ràng; forecast F2 và 61 origin được kiểm phạm vi, không ngoại suy feed thực tế.
- NO-GO dùng khoảng bootstrap hiện tại để khẳng định temporal dependence hoặc coverage ước lượng có ý nghĩa xác nhận.
- NO-GO claim uncertainty scenarios calibrated: diagnostic marginal cho thấy các cửa sổ đơn giản chưa đạt 80% mô tả trong sample và chưa kiểm joint dependence. Điều này không chứng minh các phương pháp risk-aware sẽ thất bại.
- NO-GO novelty claim; Li/Zhou full text và đối chiếu sâu còn thiếu. R8 được đề xuất sau khi xem May/June; May/June không phải holdout V3. Kỳ mới chỉ dùng sau khi freeze.

Bước tiếp theo có thể thiết kế phương pháp ước lượng uncertainty và hiệu chuẩn với rolling-origin development, đánh giá bằng synthetic checks, không xem holdout; review thống kê bootstrap riêng. Nếu thiếu nguồn feed, chỉ diễn giải là mô phỏng dưới giả định R8.
