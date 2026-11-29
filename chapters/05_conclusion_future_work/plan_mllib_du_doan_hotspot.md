# Kế hoạch mở rộng Chương 5 (bản 3) — Demo dự báo chuyến đón theo giờ

**Cập nhật:** 29/11/2026 · **Trạng thái:** đề xuất, chưa triển khai.

Mục tiêu là bổ sung một demo nhỏ cho đồ án DETOUR: từ dữ liệu NYC HVFHV đã làm sạch, dự báo **số chuyến đón được ghi nhận theo Taxi Zone và giờ cho ngày kế tiếp**. Đây là số chuyến quan sát được trong dữ liệu Silver, không đại diện cho toàn bộ nhu cầu gọi xe. Ưu tiên hoàn thiện báo cáo 5 chương; demo là phần mở rộng, không chặn bàn giao. Kết quả benchmark AQE–Salting hiện có vẫn giữ nguyên.

## Phạm vi tối thiểu

- Dùng Silver tháng 01–05/2026. Bắt đầu kiểm tra luồng trên 1–2 zone và một khoảng ngắn; demo cuối chọn tối đa 10 zone theo số chuyến tháng 01–03. Khóa danh sách trước khi xem kết quả tháng 04–05 và giới hạn kết luận ở các zone đã chọn.
- Mỗi dòng là một cặp `(PULocationID, giờ)`. Dự báo tất cả các giờ hợp lệ của ngày kế tiếp từ dữ liệu có đến hết ngày trước đó. Dùng lag 24 giờ, lag 168 giờ và đặc trưng lịch như giờ, thứ, cuối tuần. Kiểm tra timestamp ở mốc 08/03 và giờ bị thiếu; chỉ điền 0 khi giờ tồn tại và dữ liệu đủ để xác định không có chuyến. Nếu chưa rõ thì gắn cờ thiếu và báo số giờ bị loại.
- Chạy hai mốc đơn giản: **cùng giờ ngày trước** và **cùng giờ tuần trước**. Thử **một mô hình Spark ML**: GLR Poisson với link log; không chạy lưới tham số. Nếu mô hình không chạy ổn hoặc không tốt hơn baseline, vẫn bàn giao baseline, biểu đồ và lý do. GLR chỉ được coi là mô hình tốt hơn khi số đo trên tập kiểm tra ủng hộ.

## Trình tự làm và đầu ra

| Bước | Việc cần làm | Đầu ra |
| --- | --- | --- |
| 1. Chuẩn bị | Gộp số chuyến theo zone–giờ từ Silver; kiểm tra khóa, độ phủ, lag và việc dùng dữ liệu đúng thời điểm. Chạy thử trên phạm vi nhỏ. | Một bảng tổng hợp và ghi chú nguồn, zone, giờ thiếu và quy tắc xử lý. |
| 2. Dự báo | Dùng tháng 01–03 để huấn luyện, tháng 04 để chọn cấu hình và mốc tham chiếu. Khóa danh sách zone, đặc trưng và cách tính sai số trước khi đánh giá tháng 05. Mô hình giữ cố định trong test; lag của những ngày đã qua được dùng nếu có tại thời điểm dự báo. | Một notebook hoặc script chạy lại được và bảng dự đoán gồm ngày giờ, zone, số thực tế và dự đoán từng phương án. |
| 3. Đánh giá và demo | So trên cùng các dòng zone–giờ hợp lệ. Báo MAE (chuyến/giờ) và WAPE khi tổng thực tế khác 0, chung và theo vùng. Chọn trước một tuần minh họa theo lịch để vẽ thực tế và dự đoán. Ghi phạm vi dữ liệu và số giờ bị loại. | Một bảng so sánh, một biểu đồ và các bước chạy lại. |

**Điểm dừng:** Có đầu ra bước 3 và ghi rõ Spark ML có cải thiện so với baseline hay không. Không mở rộng số zone, đổi tập test hay thêm mô hình để cố đạt kết quả đẹp. Nếu không đủ thời gian hoặc chất lượng dữ liệu chưa đạt, giữ nội dung ở mục **5.4.2 – Hướng phát triển**, thay đề xuất LightGBM cũ bằng demo Spark ML. Chỉ đưa kết quả vào báo cáo sau khi thực sự chạy và kiểm tra.

## Hướng để sau

Kiểm tra A0 bằng DuckDB (so độ phủ hotspot từ lịch sử với top-K thực tế cùng kỳ), tích hợp dự báo vào Selective Salting, benchmark join mới và bài báo **không thuộc đợt này**. Dự báo đúng nhiều chuyến chưa chứng minh Spark join nhanh hơn; nếu quay lại hướng đó, lập thử nghiệm độc lập.

Xem [mục 5.4.2 của bản thảo Chương 5](manuscript/chapter5_conclusion.md#542-demo-dự-báo-số-chuyến-đón-theo-vùng-và-giờ) để biết bốn bài tham khảo ảnh hưởng thế nào đến thiết kế demo và vì sao chúng không phải đối chứng hiệu năng của DETOUR.
