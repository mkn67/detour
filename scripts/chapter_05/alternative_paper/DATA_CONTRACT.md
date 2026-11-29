# Alternative Paper V2 — Data contract

## Phạm vi và nguồn

Đơn vị dự báo là số lượt pickup được ghi trong tập Silver theo Taxi Zone 1–263 và giờ dân sự. Silver là snapshot đã lọc theo mã Chương 2, bao gồm điều kiện cả pickup, drop-off, thời gian, quãng đường và giá. Đây là số chuyến còn lại sau lọc, không phải tổng nhu cầu gọi xe hay toàn bộ chuyến TLC. Mỗi khóa `(zone_id, local_timestamp)` là duy nhất. Zone 1 EWR được giữ; zone 264–265 nằm ngoài universe. Danh mục zone được cố định trước đánh giá.

## Zero, missing và chất lượng nguồn

Kiểm toán đối soát Raw qua bộ lọc hiện tại với Silver theo zone–giờ trên cả năm tệp tháng, đồng thời xác nhận checksum các tệp Silver so với panel. Với giờ có dữ liệu được ghi tại ít nhất một zone, một ô không có dòng Silver được gán `snapshot_count=0` và `snapshot_status=zero_in_audited_snapshot`. Con số 0 thể hiện chính xác số bản ghi đủ điều kiện trong snapshot cục bộ được đối soát. Với giờ không quan sát được bất kỳ bản ghi nào, toàn bộ các ô của giờ giữ NULL, mang `source_hour_unobserved`, và ngày đó bị loại khỏi đánh giá chính. Các phân phối được lưu theo zone, giờ, borough và tháng.

Sự hiện diện của dữ liệu trong một giờ không chứng minh feed của nhà cung cấp đã đầy đủ. Việc suy rộng kết quả ra tổng chuyến thực tế phụ thuộc tính đầy đủ của snapshot TLC, hiện chưa được xác nhận. Có 41.225 ô zero trong snapshot và không có giờ hoàn toàn không quan sát được. Phân loại này không thay thế việc xác minh độ đầy đủ thượng nguồn. Quarantine riêng giữ đầy đủ các cột Silver của 81 dòng có giờ địa phương không tồn tại.

## Thời gian và origin

`pickup_datetime` là TIMESTAMP không gắn múi giờ, được diễn giải là giờ dân sự America/New_York theo thiết kế nghiên cứu; snapshot không chứa offset để chứng minh riêng từng dòng. Không chuyển timestamp local-naive thành UTC bằng giả định UTC. Khóa giờ dùng local timestamp kèm offset trong panel. Khoảng nghiên cứu Jan–May không chứa giờ lặp khi kết thúc DST.

Ngày 08/03/2026 nhảy từ 01:59 sang 03:00 và có 23 giờ. Không tạo giờ 02:00. Có 81 bản ghi thuộc khoảng không tồn tại này trong Silver, lưu riêng dưới `quarantine_dst_20260308_02.parquet` và loại khỏi panel. Ngày 23 giờ bị loại khỏi primary 24-hour policy. Khi một lag rơi vào khoảng không tồn tại, lag là NULL và ngày đánh giá thiếu feature bị loại theo quy tắc common panel, không thay bằng 0.

Origin là 00:00 theo giờ địa phương của ngày D. Giao thức yêu cầu tất cả feature và dự báo cho 24 giờ D được tạo từ thông tin trước origin. Phiên gốc chưa đáp ứng yêu cầu này đối với lag D-1, như ghi trong phần kiểm toán bổ sung bên dưới. Lag D-1, D-7, D-14, D-21, D-28 được nối bằng ngày dân sự và cùng giờ địa phương, không dùng dịch 24 hay 168 giờ vật lý. F2 yêu cầu đủ cả bốn lag tuần. Các biến calendar của ngày D được biết trước origin. Cận trên timestamp nguồn của feature là cùng giờ tại D-1, được ghi vào `feature_max_timestamp`. Mô hình Jan–Mar được fit trước validation Apr. Giả định các chuyến trước origin đã sẵn có là giả định nghiên cứu, chưa xác nhận khả năng cập nhật hằng ngày của public TLC feed.

Ngày 08/03 không đủ 24 giờ. Với tiêu chí đủ toàn bộ lag cho mọi zone–giờ, các ngày 09, 15, 22, 29/03 và 05/04 cũng bị loại vì một lag rơi vào 08/03 02:00. Không thay đổi tập hợp zone dựa vào tháng test.

## Giao thức

Train Jan–Mar, validation Apr. Mô hình F3/F4 có cấu hình cố định trước lần chạy được ghi trong `config_before_training.json`; F0–F4 đánh giá trên cùng tập ngày hợp lệ. Chọn seasonal reference theo WAPE, hòa theo MAE và ID, giữ reference này cho so sánh policy chính. F_best trong F3/F4 là so sánh phụ. Mô hình xuất ra từ lần fit Jan–Mar chỉ dùng validation. Chưa refit Jan–Apr và chưa khóa cấu hình cuối cho holdout.

Tháng May có trong panel để audit data foundation, bao gồm đếm và trạng thái dữ liệu. Script huấn luyện chỉ truy vấn timestamp trước 01/05, không nạp nhãn May để tính feature, chọn mô hình hoặc đánh giá. Bất kỳ kết quả May nào sau khi khóa phải lưu ở một phiên mới và giữ nguyên manifest đã khóa.

## Khả năng sẵn có của dữ liệu

Trang TLC Trip Record Data cho biết các tệp công khai được phát hành hằng tháng, thường trễ khoảng hai tháng. Do đó giao thức giả định biết lịch sử đến trước 00:00 không thể triển khai trực tiếp bằng lịch phát hành public TLC. Backtest là mô phỏng với dữ liệu lịch sử đã công bố, giả định có nguồn nội bộ cập nhật kịp thời. TLC cũng ghi nhận hạn chế về độ chính xác và đầy đủ của bản ghi FHV do các cơ sở gửi. Nguồn: https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page (truy cập 29/11/2026).

## Kiểm toán thời điểm hoàn tất — phát hiện sau holdout

Snapshot Silver dùng điều kiện dựa trên dropoff và tiền cước. Audit tìm thấy 1.188.410 chuyến đón trước 00:00 nhưng kết thúc sau 00:00 ngày kế tiếp trong năm tháng. Vì vậy count D-1 đầy đủ của snapshot chứa thông tin chưa thể biết tại origin, cho dù timestamp pickup nằm trước origin. Kiểm thử thay nhãn từ origin trước đó không bắt được lỗi này. F0 và các mô hình F3/F4 dùng lag D-1 bị ảnh hưởng; toàn bộ số đo và chính sách F4 ban đầu là hồi cứu với thông tin hoàn tất tương lai.

Không có dòng Silver nào còn kết thúc sau 00:00 của ngày D+7 tính từ ngày pickup, max chênh timestamp là 21.885 giây. F1 và F2 dùng lag 7 ngày trở lên nên không mắc lỗi hoàn tất sau origin này trên snapshot đã kiểm tra, tuy vẫn giả định nguồn lịch sử sẵn có. Primary policy của backtest dùng F2.

`features_available.py` bổ sung count D-1 từ các chuyến có dropoff trước origin, cùng kiểm thử synthetic. Phiên validation sửa đổi là hậu kiểm sau khi đã xem May, không biến May thành holdout mới. Audit: `data/benchmarks/alternative_pickup_hotspots/completion_audit_20261129_01/`.
