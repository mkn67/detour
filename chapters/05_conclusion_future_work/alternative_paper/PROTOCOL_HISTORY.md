# Lịch sử giao thức và phạm vi diễn giải

Cập nhật 29/11/2026. Các mốc thời gian là thời gian sửa tệp trên máy, hiển thị UTC; chúng hỗ trợ đối chiếu chuỗi artifact và có thể thay đổi khi sao chép. Hash và nội dung manifest cung cấp thêm thông tin, bản thân timestamp không chứng minh độc lập việc chưa quan sát nhãn.

| Giai đoạn | Artifact và mốc UTC | Phạm vi và điều đã biết |
|---|---|---|
| Pilot January | `pilot_january_20261129_01/manifest.json`, 28/11 18:09 | Exploratory, dùng 261 zone có quan sát, tái lập 576 giờ. Không gộp trực tiếp với protocol 263 zone. |
| Validation April | `validation_20261129_02/validation_manifest.json`, 28/11 18:22 | Train Jan–Mar, chọn forecast trên April. F0/F3/F4 phiên gốc dùng lag D-1 chưa kiểm soát thời điểm kết thúc chuyến. |
| Freeze May | `freeze_20261129_01.json`, 28/11 18:33 | Protocol lưu F2 reference, matched budget, solver, bootstrap, hash mã và panel trước forecast May theo thứ tự ghi artifact. |
| Forecast/schedule/score May | `may_forecast_20261129_01/forecast_manifest.json` 18:33; `may_backtest_20261129_01/schedule_manifest.json` 18:34; `metrics.csv` 18:34 | Forecast và schedule được lưu, hash trước scoring theo workflow. F2 là policy chính. Kết quả May của F0/F3/F4 cần nhãn hồi cứu. |
| Audit và sửa availability | `completion_audit_20261129_01/manifest.json`, 28/11 18:39; `availability_validation_20261129_01/validation_manifest.json`, 18:40 | Phát hiện lag D-1 dùng một số chuyến hoàn tất sau origin; sửa để đếm những chuyến hoàn tất trước origin. April corrected validation chạy sau khi May được xem. |
| Freeze June | `freeze_june_20261129_01.json`, 29/11 06:28 | Khóa giao thức và hash raw/code/train trước khi dựng panel và forecast June. Quyết định sửa và mở June được đưa ra sau khi xem May. |
| June panel/forecast/schedule/score | `june_panel_20261129_01/manifest.json` 06:28; `june_forecast_20261129_01/manifest.json` 06:28; `june_evaluation_20261129_01/schedule_manifest.json` 06:29; `metrics.csv` 06:30 | Train Jan–May với lag D-1 sửa, forecast tuần tự 30 ngày, sau đó score. F2 primary; F4 secondary. |
| Ablation A+B+C | `context_ablation_20261129_01/config.json`, 29/11 06:33 | Phân tích April sau khi June đã được chấm; exploratory, không dùng để chọn lại model June. |
| Sprint audit | `final_sprint_audit_20261129_01/`; `oracle_replay_audit_20261129_01/` | Audit lại schedule/daily metrics, bootstrap và tái giải oracle O2 sau thực nghiệm. O2 gốc chỉ lưu metric và trạng thái, lịch chi tiết được tạo trong phiên audit replay. |

## Kiểm tra provenance

- Đối chiếu hash của freeze với forecast manifest và hash forecast với schedule manifest cho May và June đều khớp; các file mã ghi trong hai freeze khớp hash hiện tại.
- Trong June F4, giá trị F4 được xuất dưới tên cột F2 để chạy evaluator đã khóa. `june_f4_forecast_20261129_01/manifest.json` mô tả mapping và ghi nhận 0 sai lệch với F4 gốc. Kết quả này là phân tích phụ.
- Dropoff trước origin là điều kiện được kiểm tra, còn thời điểm ghi nhận/nhận dữ liệu tại hệ thống vẫn là giả định. TLC phát hành dữ liệu công khai hằng tháng, thường chậm khoảng hai tháng. https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page
