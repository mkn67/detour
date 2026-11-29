# Protocol thăm dò gain theo giờ

Ngày 29/11/2026; phân tích hậu kiểm, input `v3/switch_gain_20261129_01/switch_gains.csv` của P2 F2 May/June đã xem. Đơn vị là *giờ có ít nhất một vùng đổi*, gain là tổng các zone được thêm trừ tổng zone bị bỏ tại giờ mục tiêu; không coi là từng swap hay can thiệp. Không chọn candidate UAS/threshold, không huấn luyện hoặc chạy optimizer, không dùng holdout mới.

Trong từng tháng riêng, chia giờ theo ba nhóm xấp xỉ bằng nhau của forecast_gain bằng qcut và `duplicates=drop`, báo ranh giới thực tế, số giờ và số ngày, mean/median gain forecast, mean/median realized, tỷ lệ realized âm/bằng 0, residual gain = realized−forecast; mô tả tỷ lệ pooled và độ phân tán theo ngày. Ranh giới chọn theo dữ liệu đã xem, so sánh chỉ thăm dò, không giả định nguyên nhân, không diễn giải các giờ là độc lập. Không dùng kết quả để chọn ngưỡng xác nhận. Kiểm tra dữ liệu timestamp, gain dương, số ngày, đối chiếu tổng theo artifact gốc và ghi input/code hash.
