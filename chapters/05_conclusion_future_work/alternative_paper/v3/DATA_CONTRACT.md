# V3 — data contract và gate point-in-time

Phạm vi chặng B là F2 dự báo day-ahead May/June đã lưu, cùng final snapshot đã đối soát. Forecast origin/target theo thời gian local-naive; UTC offset provider chưa xác minh. Panel gồm 263 zone. Snapshot count bằng 0 chỉ có nghĩa không có record hợp lệ trong snapshot audit, không chứng minh nguồn upstream hoàn chỉnh. Quarantine 81 record DST bảo toàn trong V2.

Output `characterization_20261129_01/residual_exploratory.parquet` có origin, target `local_timestamp`, zone, `feature_max_timestamp`, F2, snapshot_count, quality_flag, borough, residual = final snapshot − forecast, month, forecast_id, forecast/panel SHA-256 và label_available_at = NULL. F2 là seasonal rule, không có model pickle, nên model_hash NULL; forecast byte hash là định danh đầu vào, không được hiểu là model hash. `availability_status=unknown_feed_arrival_no_pit_calibration` trên mọi dòng.

Tính out-of-sample và forecast validity kế thừa protocol/audit V2; kiểm tra feature cutoff là kiểm tra metadata, không chứng minh độc lập tất cả feature calculations hay thời gian file được biết. May F0/F3/F4 gốc bị leakage nên không được đưa vào bảng này; April và June F0/F3/F4 chưa được đánh giá đầy đủ trong chặng B và không mặc nhiên loại khỏi mọi mục đích khác. Không dùng final snapshot residual để xây scenario ở origin nếu chưa có evidence hoặc giả định khả dụng được khóa trước.

| Kỳ | Hàng forecast | Hàng matched | Khóa trùng | cutoff >= origin | Nhãn có timestamp receipt xác minh |
|---|---:|---:|---:|---:|---:|
| May F2 | 195.672 | 195.672 | 0 | 0 | 0 |
| June F2 | 189.360 | 189.360 | 0 | 0 | 0 |

Kiểm tra độc lập `independent_check.json` và input hashes trong manifest. **Gate B2: GO cho phân tích hồi cứu có giới hạn; NO-GO cho khẳng định point-in-time của feed thật và calibration vận hành.** Có thể thiết kế backtest V3 dưới giả định availability bảo thủ được khai báo trước; cần bổ sung audit thời gian hoàn tất/receipt và kiểm nghiệm riêng theo từng origin trước khi gọi scenario hợp lệ. Không chọn một độ trễ tùy ý rồi tuyên bố dữ liệu thực sự sẵn có.

## Bổ sung: R8 chỉ cho mô phỏng

`AVAILABILITY_SIMULATION_PROTOCOL.md` quy định D+8 là giả định final snapshot khả dụng, dựa trên completion audit V2 cộng đệm một ngày; đây không phải nguồn receipt được xác minh. `stability_availability_20261129_01/` đã kiểm 1.431 cặp eligible và 61 origin; 40, 33, 26 origin có ≥14, ≥21, ≥28 ngày history May/June tương ứng. Những số này mô tả cold-start chứ không chứng minh đủ mẫu cho covariance; không bao hàm lịch sử trước May.
