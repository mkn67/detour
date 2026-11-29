# Chặng C — khởi động formulation và kiểm thử nhỏ

Ngày 29/11/2026. Chỉ kiểm tra toán trên dữ liệu tổng hợp tí hon; chưa đánh giá NYC, chưa chọn phương pháp cuối và chưa khẳng định novelty. Chặng B vẫn NO-GO cho production feed, joint scenario calibration và covariance ổn định. R8 là giả định mô phỏng, không phải feed được xác nhận.

Hai đối tượng so sánh chính để khảo sát: coverage-CVaR và regret-CVaR trên cùng feasible set, probabilities và scenarios. UAS-SD/Q vẫn là phương án dự kiến, chưa lựa chọn cuối hay triển khai. Score/quantile là công cụ đã biết; việc chọn baseline không tạo novelty.

Đã tạo `scripts/chapter_05/alternative_paper/v3/tiny_scenario_reference.py`: liệt kê đầy đủ lịch nhỏ với khởi tạo, K, cap, budget; tính coverage theo scenario và oracle đúng trong tập lịch liệt kê; tính lower/upper tail theo xác suất đuôi, kể cả phân phối rời rạc và hòa. Đây là reference dạng vét cạn chỉ cho fixture nhỏ, không phải MILP quy mô thực.

`test_tiny_scenario.py` kiểm tra probability weights, tails có ties, α=1, zero total, ràng buộc lịch, đẳng thức expected regret = expected oracle − expected coverage, và ví dụ hai scenario cho thấy hai tail objectives có thể khác. Kết hợp `test_rolling_r8.py`: 8 test PASS qua `python -m unittest discover -s scripts/chapter_05/alternative_paper/v3 -p 'test_*.py' -v`. Các kiểm thử chưa chứng minh correctness của MILP hoặc calibration dữ liệu thật.

**C1:** formulation ứng viên đã nêu trong paper, chưa được review độc lập hoặc xác lập mathematical novelty. **C2:** reference/test tổng hợp ban đầu PASS; thiếu MILP scenario, failure/gap diagnostics, kiểm tra R8 end-to-end và kiểm thử mở rộng. **C3:** chưa chạy; cần kịch bản joint có calibration và đối chứng hợp lệ, cùng init/cap/budget và đo thời gian oracle riêng. Chưa khóa holdout, chưa có kết quả UAS hay risk-aware trên dữ liệu thực. Không chuyển sang kết luận xác nhận khi các gate chưa đạt.
