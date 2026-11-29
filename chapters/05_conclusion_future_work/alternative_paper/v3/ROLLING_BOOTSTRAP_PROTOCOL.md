# B hậu kiểm — bootstrap diagnosis và rolling-origin dưới R8

Soạn trước khi chạy, 29/11/2026. Dùng F2 May–June đã xem và residual retrospective đã lưu; không có external holdout, không xác minh real feed. Tất cả phân tích là hậu kiểm và không được dùng để khẳng định coverage xác nhận hay tính mới.

## Bootstrap diagnosis

So sánh 3 thống kê: full-sample temporal Pearson sau trừ mean zone–giờ tháng; bootstrap nguyên gốc lấy 5 block×7 ngày, tái center trên 35 ngày lặp và bỏ cặp qua ranh giới block; bootstrap cùng block nhưng giữ center gốc (không tái center). 500 lượt và seed 20261129; báo mean/median/phân vị bootstrap trừ observed, không gán nguyên nhân duy nhất. Không sửa artifact cũ. Mô phỏng AR(1) Gaussian độc lập: 200 dataset, 30 ngày, 48 chuỗi, rho=0.15, 100 bootstrap/lần, block 7, seed 20261129, khởi tạo stationary. So point estimator và hai biến thể bootstrap, báo empirical coverage đối với rho thật và Monte Carlo SE; lưu ý mô hình tổng hợp không phản ánh toàn bộ phụ thuộc thực. Block bootstrap 35 ngày và cùng estimator có thể tạo sai lệch; nếu coverage kém hoặc chênh lớn, NO-GO dùng CI hiện tại.

## Rolling origin R8

Mỗi origin O, chỉ ngày residual D có `D+8 ngày ≤ O`, nguồn F2, đủ 24×263 và feature cutoff được audit. Giả định R8 là simulated, không gán receipt thật. Ba cửa sổ lịch sử *cố định 14/21/28 ngày residual hợp lệ gần nhất* báo song song, không chọn theo performance; thiếu ngày thì cold-start/skip. Với mỗi zone/hour, empirical q10/q90 từ các residual lịch sử cùng zone/hour; prediction interval = F2 point forecast + hai quantiles, không clip, báo tỷ lệ coverage theo vùng/giờ, chiều rộng, và theo origin. Đây là marginal diagnostic của sai số, không phải joint scenarios, UAS hay DETOUR-R. Số lần lấy mẫu ít (14–28), không hứa đạt 80%, không kết luận calibration cho tháng chưa xem. Target của chính O chỉ đọc sau khi lưu lịch sử/interval; test thay nhãn >= O không thay output trước target của O. Ghi đủ input/code hash, origin, history dates và threshold giả định, coverage denominators. Đối chiếu điều kiện R8 từng origin và tính độc lập per-key; không sử dụng F0/F3/F4 May bị leakage.
