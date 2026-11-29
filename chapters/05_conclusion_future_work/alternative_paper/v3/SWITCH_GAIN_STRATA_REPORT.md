# Gain dự báo và gain thực tế khi P2 thay vùng — phân tích thăm dò

Ngày 29/11/2026. Protocol `SWITCH_GAIN_STRATA_PROTOCOL.md`; input `data/benchmarks/alternative_pickup_hotspots/v3/switch_gain_20261129_01/switch_gains.csv`; output `v3/switch_gain_strata_20261129_01/` trong benchmark root và script `scripts/chapter_05/alternative_paper/v3/switch_strata_audit.py`. May/June đã xem, P2 sử dụng F2. Mỗi quan sát là giờ có ít nhất một vùng được thay; gain là tổng lượt của tập thêm trừ tập bỏ ở giờ mục tiêu, không phải individual swap.

| Kỳ | Nhóm gain dự báo | Số giờ | Số giờ gain thực âm | Tỷ lệ âm | Gain dự báo trung bình | Gain thực trung bình |
|---|---|---:|---:|---:|---:|---:|
| May | thấp | 224 | 89 | 39,73% | 29,60 | 5,27 |
| May | giữa | 226 | 41 | 18,14% | 87,34 | 73,61 |
| May | cao | 222 | 18 | 8,11% | 200,64 | 170,45 |
| June | thấp | 217 | 87 | 40,09% | 28,73 | 3,63 |
| June | giữa | 213 | 50 | 23,47% | 77,65 | 58,33 |
| June | cao | 215 | 16 | 7,44% | 172,48 | 134,35 |

Các nhóm được chia lại theo phân vị gain dự báo của **từng tháng sau khi xem dữ liệu**; ngưỡng không phải threshold deployment hoặc tham số UAS. Ba giờ May bằng 0 được giữ riêng, không tính là âm. Các giờ trong cùng ngày có thể phụ thuộc; không có CI hoặc kiểm định xác nhận, không suy nguyên nhân, và không biết pattern có giữ trên dữ liệu chưa xem hay không. Mức âm cao ở nhóm dự báo thấp gợi ý kiểm tra **gain-only threshold** như baseline mạnh trước khi khẳng định lợi ích của uncertainty; chưa có evidence UAS-Q/SD tốt hơn baseline ấy.

Kiểm tra độc lập số giờ và số âm khớp toàn tập P2 gốc; script/đầu vào hash tại manifest. Gain gộp không xác định nhãn riêng cho từng cặp khi có nhiều swap; mọi phân tích UAS từng cặp phải chốt cách ghép trước và không dùng nhãn tương lai để quyết định ghép.

**Gate:** đủ để lên thiết kế thăm dò threshold trên development với split theo thời gian; chưa đủ để chọn ngưỡng, claim novelty, xác nhận calibration hay chạy đánh giá holdout. R8 là giả định, chưa chứng minh feed; joint scenario calibration vẫn chưa đạt. Không huấn luyện model hoặc chạy UAS/DETOUR-R trong phiên này.
