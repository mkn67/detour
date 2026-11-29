# Chặng B — kiểm tra bổ sung dependence và availability

Ngày 29/11/2026. Output `data/benchmarks/alternative_pickup_hotspots/v3/stability_availability_20261129_01/`; code `scripts/chapter_05/alternative_paper/v3/stability_availability_audit.py`. Phân tích hậu kiểm F2 May/June đã xem, không đánh giá holdout mới. Protocol và giả định được ghi trước chạy: `STABILITY_PROTOCOL.md`, `AVAILABILITY_SIMULATION_PROTOCOL.md`.

## 1. Độ ổn định/tương quan residual

| Thống kê mô tả | May (31 ngày) | June (30 ngày) |
|---|---:|---:|
| Temporal Pearson cùng zone–giờ, D đến D+1 | 0,1607 | 0,1110 |
| Phân vị 2,5%–97,5% của 500 mẫu bootstrap block 7 ngày cho temporal | [0,0389; 0,1755] | [0,0031; 0,1055] |
| Median spatial correlation, 300 cặp zone cùng borough × giờ | 0,2232 | 0,2258 |
| Phân vị 2,5%–97,5% bootstrap cho median spatial | [0,1597; 0,2989] | [0,2021; 0,2706] |
| Phân vị 2,5%–97,5% null spatial circular shift độc lập từng zone | [−0,0122; 0,0034] | [−0,0118; 0,0031] |

Pearson temporal đã trừ trung bình zone–giờ của chính tháng; mẫu cặp spatial được chọn ngẫu nhiên 300 cặp cùng borough và tính trên từng giờ, có nhiều cặp chia sẻ zone. Các cặp không độc lập và same-borough không có nghĩa kề nhau. Spatial null dịch vòng chuỗi ngày độc lập cho từng zone để phá đồng pha trong khi giữ 24 giờ/ngày và thứ tự từng chuỗi; temporal null hoán vị ngày độc lập từng zone. Hai null không kiểm soát đầy đủ weekday, trend, holiday, common shocks hay nonstationarity; đây không phải bằng chứng nhân quả hoặc phép xác nhận giả thuyết.

**Cảnh báo bootstrap:** mỗi mẫu ghép 5 block 7 ngày (35 ngày có lặp cho tháng gốc 30/31 ngày), tính các cặp trong block và tái center. Thống kê temporal quan sát June 0,1110 nằm ngoài khoảng phân vị bootstrap [0,0031; 0,1055], cho thấy cách lấy mẫu/center có thể gây lệch đáng kể. Vì vậy các khoảng trong bảng chỉ là *phân vị độ nhạy của quy trình hiện tại*, không được dùng như khoảng tin cậy xác nhận hay claim temporal effect. Cần review thống kê, ước lượng bias, weekday/confounder controls và đối chứng rolling ngoài mẫu trước khi dùng dependence cho quyết định.

Sự khác biệt mô tả giữa các kịch bản chưa xác nhận covariance hay rank phụ thuộc ổn định ở các tháng, mô hình hoặc thành phố khác. Bảng cặp được lưu, hash inputs/code, seed 20261129 và 500 lượt được ghi trong manifest. Synthetic checks xác nhận tương quan +1/−1 trong fixture và cặp cùng borough; kiểm định này chưa bao phủ mọi tính chất thống kê.

## 2. Inventory residual dưới giả định R8

Nếu **giả định** nhãn final của cả ngày D sẵn có vào 00:00 địa phương ngày D+8, một residual D có thể dùng tại origin O khi D+8 ≤ O. Đây là assumption mô phỏng, không phải thời điểm nhận feed được quan sát. Audit V2 báo 0 chuyến trong các snapshot đã kiểm có completion sau bảy ngày, nhưng điều đó không chứng minh TLC hay một hệ thống khác đã gửi đầy đủ dữ liệu D+8. TLC công bố trip data công khai theo tháng và thường trễ khoảng hai tháng: https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page .

Dùng riêng 61 origin F2 May/June đã lưu làm history: 40/61 origin có ít nhất 14 ngày residual R8; 33/61 có ít nhất 21 ngày; 26/61 có ít nhất 28 ngày. Các ngưỡng này là sensitivity để mô tả cold start, không phải điều kiện đủ thống kê hoặc ngưỡng đã tối ưu. Các ngày trước May có thể tồn tại ở phiên forecast khác nhưng chưa được kiểm đủ tính tương thích trong inventory này; đây không phải toàn bộ history có thể tạo trong tương lai.

`r8_eligible_pairs.csv` có 1.431 cặp origin–ngày history; kiểm lại độc lập không có cặp trùng, ngày tương lai hay vi phạm D+8 ≤ O. Không tạo timestamp receipt_verified, không tạo scenario hay forecast mới. Quy tắc R8 được đưa ra sau khi đã xem May/June nên kết quả này là retrospective. Áp dụng quy tắc không chứng minh scenario calibrated hay feed thật sẵn sàng.

## 3. Gate cập nhật

- **B1:** bounded literature có bổ sung; full text Li và Zhou chưa truy cập được, novelty rộng chưa xác minh.
- **B2:** kiểm tra logic mô phỏng R8 hoàn tất cho F2 May/June, PASS trong phạm vi giả định; **NO-GO khẳng định receipt thực tế**. Cần audit origin/model khác, source completeness và cold start trước mô phỏng thực nghiệm.
- **B3:** đã làm bootstrap và negative controls exploratory; temporal bootstrap có dấu hiệu lệch, dữ liệu chỉ hai tháng nên **NO-GO xác nhận cấu trúc covariance ổn định**. Có thể thiết kế nghiên cứu/statistical validation tiếp theo, không coi DETOUR-R đã qua gate.
