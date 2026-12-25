# CHƯƠNG 5. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN

Chương này tổng hợp kết quả xây dựng pipeline, đánh giá các phương án xử lý lệch tải trên Apache Spark và phân tích mật độ trả khách tại Manhattan. Bản đồ Kepler.gl 3D minh họa cách khai thác dữ liệu Gold để tra cứu và so sánh các Taxi Zone. Phần cuối trình bày các giới hạn và hướng nghiên cứu tiếp theo.

## 5.1. Kết luận

**Bảng 5.A. Tổng hợp trả lời các câu hỏi nghiên cứu (RQ1–RQ3)**

| Câu hỏi nghiên cứu | Câu trả lời ngắn gọn | Bằng chứng |
|---|---|---|
| RQ1. Khi nào giảm mất cân bằng task đi cùng cải thiện thời gian thực thi toàn phần? | Chưa quan sát thấy trên dữ liệu NYC: ND2 Selective Salting giảm TSR (7,57 → 4,45) nhưng chậm hơn Baseline 2,18 lần; ND3 Salting S=8 giảm TSR/PSR (1,98/1,95 → 1,76/1,55) nhưng chậm hơn Baseline (32,345 s so với 27,884 s). | Mục 4.2, 4.3.1 |
| RQ2. Những chi phí nào tạo ra chênh lệch giữa AQE, Salting và Spark Auto Join? | Salting phát sinh chi phí băm khóa, tổng hợp hai giai đoạn (ND2), nhân bản thêm 25.256 dòng OD (ND3 S3), tăng tổng thời gian task từ 106,457 s lên 124,898 s và thêm 3,953 s quét P95 lần đầu; ngược lại, BroadcastHashJoin loại bỏ shuffle của phép nối. | Mục 4.3.1, 4.3.5 |
| RQ3. Độ lệch khóa, kích thước bảng chiều và cấu hình Spark ảnh hưởng thế nào đến điều kiện áp dụng? | Khi bảng chiều OD đủ nhỏ để broadcast, Spark tự chọn BroadcastHashJoin thắng 4,1 lần (6,788 s); cơ chế skew split của AQE chỉ kích hoạt trên workload tổng hợp 10 triệu dòng (8/8 block), tạo cơ sở cho ma trận khuyến nghị kỹ thuật. | Mục 4.3.2, 4.7.3–4.7.6 |

### 5.1.1. Kết quả xây dựng pipeline và nhận diện khóa nóng

Đồ án tổ chức luồng dữ liệu từ Raw đến Silver và Gold. Silver cung cấp dữ liệu đầu vào cho phép tổng hợp ND2 và phép nối ND3. OD Matrix và danh sách khóa nóng được dựng lại trên đúng phạm vi Silver của từng mức, kể cả S2 tích lũy tháng 01–03 và S3 tích lũy tháng 01–05/2026. Manifest giúp truy nguyên bộ tệp sử dụng trong từng phiên.

Tập khóa nóng được chọn theo phân vị P95 bằng hạng gần nhất trên số chuyến đón khách theo vùng. Đây là quy tắc xác định ứng viên cho salting. Hiệu quả xử lý lệch tải vẫn cần kiểm tra qua kế hoạch thực thi, lượng công việc ở cấp tác vụ và thời gian toàn phần của phép toán.

### 5.1.2. Kết quả ND2

Trên dữ liệu chính thức tháng 01/2026 (Bảng 4.3), Baseline groupBy đạt thời gian thực thi trung vị thấp nhất là 2,022 giây, trong khi Selective Salting S=8 đạt 4,400 giây và Uniform Salting S=8 đạt 4,859 giây. Dù Selective Salting giảm lượng ghi shuffle khoảng 77% so với Uniform Salting (0,103 MiB so với 0,451 MiB) và hạ tỷ số lệch TSR từ 7,57 xuống 4,45, chi phí băm khóa và tổng hợp hai giai đoạn vẫn khiến thời gian thực thi cao gấp 2,18 lần Baseline.

### 5.1.3. Kết quả ND3

Trong phiên đối chứng chính trên tập S3 tích lũy 101.263.728 chuyến (10 block ghép cặp), nhánh Spark tự chọn sử dụng BroadcastHashJoin đạt thời gian thực thi trung vị 6,788 giây, nhanh hơn khoảng 4,1 lần so với Baseline Sort-Merge Join (27,884 giây) và loại bỏ shuffle của phép nối. Spark AQE đạt trung vị 28,189 giây với kế hoạch gộp phân vùng (coalescing), chưa quan sát thấy chia phân vùng lệch trên dữ liệu NYC S3.

Salting S=8 giúp giảm TSR và PSR trung vị từ 1,98 và 1,95 xuống 1,76 và 1,55 trong phiên S3 10 block, nhưng thời gian thực thi trung vị tăng lên 32,345 giây, tổng thời gian task tăng từ 106,457 lên 124,898 giây và bảng OD tăng thêm 25.256 dòng sau nhân bản (tổng chi phí ước lượng lên 36,298 giây nếu cộng bước quét P95 lần đầu). Các con số cho thấy cần đọc chỉ số cân bằng tải cùng tổng công việc và thời gian thực thi.

Các phiên bổ sung ở mục 4.3.2 và 4.7.3 làm rõ giới hạn của kết quả S3. Trong phiên 96 lượt trên dữ liệu tổng hợp, có bằng chứng AQE chia phân vùng lệch ở cả 8 block của workload 10 triệu dòng khi bật tối ưu skew; khoảng tin cậy của tỷ số thời gian so với nhánh chỉ gộp phân vùng chưa xác lập mức cải thiện vượt 5%. Thí nghiệm 32 lượt xác nhận số dòng sinh thêm tăng 700.000 giữa hai mức nhân bản nhưng chưa phân định được tác động của thay đổi này lên thời gian tương đối theo biên ±5%. Trong phiên đối chứng 16 lượt cùng plan, chênh lệch tương đối tuyệt đối giữa hai lượt trong mỗi cặp có trung vị 4,63%; đây là mô tả biến động của phiên đó. Các phép đo này chưa xác lập điều kiện Salting thắng AQE.

### 5.1.4. Tính đúng đắn, truy nguyên và độ ổn định

DuckDB xác nhận đầu ra logic theo từng phương án. Application ID, manifest, final plan và thông tin Worker cho phép truy nguyên kết quả về đúng phiên. Hai phiên lặp ND4 qua Airflow trên cùng đầu vào tháng 03 có 36 dòng đo ghi collector OK và audit cấp phương án PASS. Các phiên được đánh giá qua trung vị và khoảng nhỏ nhất–lớn nhất của từng phương án. Những phiên chỉ có ba lượt đo được diễn giải ở mức mô tả.

### 5.1.5. Phân tích mật độ trả khách

Trong Gold tháng 01/2026, trung vị mật độ theo zone của nhóm phía Nam cao hơn nhóm phía Bắc khoảng 2,91 lần ban ngày và 2,57 lần ban đêm. Năm zone biên bị loại khỏi phép so sánh Bắc–Nam và vẫn có thể tra cứu trong bản đồ. Các nhóm dựa trên đường tham chiếu xấp xỉ phố 60th. Kết quả mô tả địa điểm trả khách trong tháng quan sát. Dữ liệu trước chính sách và thiết kế đối chứng cần được bổ sung để đánh giá tác động của thu phí.

## 5.2. Đóng góp của đồ án

### 5.2.1. Pipeline và khả năng tái lập

Pipeline lưu riêng Silver, bảng chiều OD, danh sách P95, đầu ra benchmark và dữ liệu Gold. Các runner và DAG ghi lại đầu vào, cấu hình, thời điểm chạy và mã ứng dụng. Những phiên theo giao thức đã sửa thực thi action warm-up rõ ràng để truy được trong Event Log.

### 5.2.2. Đánh giá phương án thực thi trên Spark

Ma trận thực nghiệm tổ chức các nhánh đối chứng theo cùng dữ liệu và cấu hình trong một phiên. Phiên S3 10 block bổ sung so sánh ghép cặp, thời gian CPU của executor và chi phí phát hiện khóa nóng. Lưới dữ liệu tổng hợp phân tích riêng ảnh hưởng của mức lệch khóa và kích thước bảng chiều. Bảng 4.23 chuyển các quan sát thành các bước kiểm tra trước khi chọn phương án trên workload đích. Đóng góp thực tiễn của phần đánh giá là cung cấp bằng chứng thực nghiệm và quy trình kiểm tra có hệ thống giúp kỹ sư dữ liệu tránh bẫy áp dụng Salting mặc định khi Catalyst hoặc chiến lược Broadcast đã đủ hiệu quả, đồng thời chỉ rõ các chi phí ẩn cần đo đạc (tổng thời gian CPU executor, số dòng dimension nhân bản và chi phí quét P95).

### 5.2.3. Đối soát độc lập và lưu bằng chứng

DuckDB kiểm tra số đếm và các đại lượng tổng hợp theo zone hoặc cặp quận. Với ND3, kiểm tra thêm tính duy nhất của khóa OD và số dòng sau nhân bản. CSV cấp lượt, task metrics, final plan và Event Log cho phép đối chiếu số liệu báo cáo với từng ứng dụng Spark.

### 5.2.4. Gold và bản đồ Kepler.gl 3D

Tầng Gold có 526 cặp Taxi Zone–khung giờ, tương ứng 263 vùng và 19.993.097 lượt trả khách tháng 01/2026. Bản đồ Kepler.gl cấu hình lớp đa giác 3D. Diện tích mặt đáy theo hình học Taxi Zone, còn chiều cao được tỷ lệ hóa theo mật độ chuyến/km². Màu biểu diễn thứ hạng mật độ theo thang phân vị. Chiều cao là mã trực quan để nhận biết vùng mật độ cao, còn tooltip cho biết số liệu và đơn vị cần dùng khi so sánh.

![Các đa giác Taxi Zone ở Manhattan được nâng theo mật độ trả khách trong Kepler.gl.](../../../docs/assets/chapter5/figure_5_1_kepler_manhattan_3d.png)

*Hình 5.1. Bản đồ Kepler.gl 3D thể hiện mật độ trả khách theo Taxi Zone tại Manhattan, tháng 01/2026.*

Bản đồ có bộ lọc khung giờ, nhóm vùng và Taxi Zone theo tên hoặc mã. Khi xem bản đồ, chọn một khung giờ để tránh chồng hai bản ghi có cùng đa giác. Bảng Top 10 Manhattan xếp riêng cho Ngày và Đêm theo mật độ chưa làm tròn. 526 dòng dữ liệu bản đồ và 20 thứ hạng được đối chiếu lại với Gold CSV.

Penn Station/Madison Sq West có ít lượt trả khách hơn Times Sq/Theatre District trong khung Ban ngày. Diện tích nhỏ hơn khiến mật độ của Penn Station/Madison Sq West cao hơn. Bảng 5.1 minh họa lý do cần hiển thị cùng lúc số chuyến, diện tích và mật độ.

**Bảng 5.1. Ví dụ tra cứu hai Taxi Zone trong khung Ban ngày, tháng 01/2026**

| Taxi Zone | Mã vùng | Lượt trả khách | Diện tích (km²) | Mật độ (chuyến/km²) |
|---|---:|---:|---:|---:|
| Penn Station/Madison Sq West | 186 | 101.155 | 0,3475 | 291.115 |
| Times Sq/Theatre District | 230 | 147.209 | 0,5256 | 280.055 |

*Số liệu hiển thị được làm tròn. Thứ hạng dùng số gốc trong Gold.*

## 5.3. Hạn chế

Cụm Spark dùng hai Worker trên cùng một máy vật lý. Các pilot ba lượt và chênh lệch giữa hai phiên S2 giới hạn kết luận về độ ổn định thời gian và khả năng mở rộng ngang. Phiên S3 10 block có số đo công việc theo tác vụ nhưng thiếu chuỗi telemetry host và cgroup liên tục để giải thích ảnh hưởng riêng của tải nền và I/O.

Pha 1 bổ sung hai nhóm bằng chứng riêng: (a) bất biến cấu trúc trên một host — physical plan, `skew_split_count = 0`, `+25.256` dòng OD, memory guard `272,0 MiB`, profiling zero-scan `0,684 ms` và `0` sai lệch DuckDB; (b) nhạy hạ tầng đơn máy — wall-time loopback, P/E-core, SSD dùng chung và mô hình mạng. WP-M1 dùng process-affinity fallback vì rootless Podman từ chối container `cpuset`; `Cpus_allowed_list` xác nhận worker `0–3/4–7`, master `8–9`, driver `10–11`, Airflow `12–13`, còn `cpu.stat` ghi nhận CFS throttling. Trên 8 block cùng plan, median noise là `2,55%` và max `9,07%`, so với unpinned `6,18%`/`19,20%`; đây là một lượt replay, không phải noise floor phổ quát (`Bảng A.5`).

WP-M2 trích 438 lượt Event Log để mô hình lưu lượng rời mỗi nút `(P−1)/P²·V_shuffle/B_net + V_max/B_net` với `TorrentBroadcast` dùng dung lượng `BroadcastExchange` thực đo và `c(P)=1+log₂(P)/P` trong kịch bản mô phỏng `P = 4` nút. Mô hình đánh giá `B_net ∈ {1; 2,5; 10}` Gbps và `T_local + T_net` là cận trên cộng không gối chồng, không phải dự báo wall-time đa nút. WP-M3 dùng `GROUP BY` high-cardinality ở ba mốc `1,487/4,465/7,929 GiB` trên NVMe (mở rộng lặp `1×/3×/6×`, giữ nguyên `group_count = 101.126.268`): lượt đo cô lập lại trên page cache ấm cho DuckDB `2/4 GiB` đạt `3,166/3,163; 12,391/11,858; 32,206/34,994 giây` với peak spill tạm trên NVMe đạt `478,8/0; 5.127,5/2.396,3; 12.603,8/8.762,5 MiB` (lượt đầu trước đó đạt `7,459/6,444; 24,548/21,935; 53,586/50,795 giây`), còn Spark `2×1.500 MiB` đạt `63,844; 148,893; 271,351 giây` (gồm khởi tạo `SparkSession`) với `Memory Spill` `8.048,0/24.720,0/49.824,0 MiB` và `Disk Spill` `1.150,6/3.525,4/7.012,8 MiB` trên Event Log. Cả hai engine đều xả spill thật ra đĩa dưới giới hạn RAM; trên một máy, DuckDB nhanh hơn Spark 8–20 lần ở mọi mốc đo, kể cả khi spill ra đĩa, còn lợi thế của Spark ở cụm nhiều nút chưa được kiểm chứng do Pha 2 đã hoãn (`Bảng A.5`).

P95 dùng tần suất vùng đón để nhận diện ứng viên, trong khi tải nối còn phụ thuộc vào phân bố cặp OD, số kết quả khớp và cách chia phân vùng. S=8 là một cấu hình đã khảo sát. Lưới tổng hợp dùng dung lượng Parquet làm trục thiết kế. Chỉ các lượt có BroadcastExchange cung cấp số đo kích thước quan hệ broadcast.

Dữ liệu không gian quan sát một tháng. Taxi Zone là đơn vị tổng hợp và các nhóm Bắc/Nam dựa trên đường 60th xấp xỉ. Hai khung giờ dài 16 và 8 giờ mỗi ngày. Có thể so theo mật độ trung bình một giờ bằng cách chia cho tổng số giờ quan sát tương ứng. Khi chuyển bộ lọc trên bản đồ, nên dùng số liệu từ tooltip và bảng để so sánh giữa các kỳ vì thang hiển thị có thể thay đổi.

## 5.4. Hướng phát triển

### 5.4.1. Câu hỏi cho bài nghiên cứu thay thế

Bài nghiên cứu thay thế dùng dữ liệu HVFHV để hỏi: với danh sách chỉ theo dõi 10 vùng mỗi giờ của ngày kế tiếp, có thể giảm số lần thay vùng mà vẫn giữ phần lớn độ phủ lượt đón hay không? Câu hỏi thuộc phân tích không gian–thời gian và có thể đánh giá bằng backtest, độc lập với benchmark Spark join ở Chương 3–4. Mở rộng nhiều máy, chọn chiến lược join và Selective Broadcast vẫn là các hướng hệ thống riêng của DETOUR.

Pha 1 đã hoàn tất WP-M1/M2/M3 trên một host; Pha 2 3–4 node thật đã được hoãn sau 18/12 để bảo toàn thời gian bảo vệ. Trước khi chạy Pha 2 cần xác nhận nguồn máy, đo `iperf3`, kiểm chứng MAPE của mô hình mạng và đối chiếu một–một với Pha 1.

Hướng này được tổ chức thành một lộ trình thống nhất: V2 đánh giá các mô hình dự báo và chính sách chọn vùng đã triển khai; V3 khảo sát cấu trúc sai số dự báo và quyết định có xét bất định ở mức prototype/thăm dò. Coverage-CVaR đã có prototype kiểm tra trên synthetic và kết quả exploratory; Regret-CVaR hiện là comparator synthetic, còn UAS chưa được triển khai. Chưa có bằng chứng xác nhận novelty hoặc hiệu quả policy của các phương pháp này. Việc tiếp tục phụ thuộc kết quả rà soát nghiên cứu liên quan, tính hợp lệ của dữ liệu tại thời điểm dự báo và các kết luận hiện hành trong V7 decision memo (`v7/V7_DECISION_GATE_MEMO.md`, lưu tại git tag `v9-fcds-pre-cleanup`).

### 5.4.2. Demo dự báo số chuyến đón theo vùng và giờ

Hướng mở rộng gần nhất là dự báo số chuyến đón được ghi nhận trong Silver theo `PULocationID` cho từng giờ của ngày kế tiếp, sử dụng thông tin có đến hết ngày trước đó. Đại lượng này mô tả các chuyến quan sát được; dữ liệu không cho biết số yêu cầu gọi xe không được đáp ứng. Khác với bản đồ Gold mô tả lượt **trả khách** tháng 01, demo dùng lượt **đón khách** tháng 01–05. Demo là phần tùy chọn của đồ án và chưa được thực nghiệm.

**Bảng 5.2. Cách sử dụng bốn tài liệu tham khảo trong hướng mở rộng**

| Tài liệu | Bài học áp dụng cho DETOUR | Giới hạn khi đối chiếu |
|---|---|---|
| Naji, Xue và Li (2024), [A Distributed VMD-BiLSTM Model for Taxi Demand Forecasting with GPS Sensor Data](https://doi.org/10.3390/s24206683), mục 3.1–3.2 và 4.1–4.4 | Tạo chuỗi theo khu vực và cửa sổ thời gian nhất quán; công bố sai số cùng phạm vi dữ liệu. | Bài dùng quỹ đạo GPS taxi ở Vũ Hán và mô hình VMD–BiLSTM. DETOUR dùng bản ghi chuyến NYC và một mô hình đếm đơn giản; sai số giữa hai nghiên cứu không so trực tiếp được. |
| Tziorvas, Theodoropoulos và Theodoridis (2026), [MoDE-Boost](https://arxiv.org/abs/2602.16573v1), mục 3.3 và 4.1–4.2 | Dùng lịch sử cùng giờ, chia dữ liệu theo thời gian và so với mốc dự báo theo mùa vụ. | Đây là bản tiền công bố dùng dữ liệu xe đạp và xe scooter chia sẻ, với các chân trời 5–60 phút; DETOUR dự báo từng giờ cho ngày kế tiếp và không tái lập XGBoost hay triển khai ở biên. |
| El Mallahi và cộng sự (2026), [A Spatio-Temporal Model for Intelligent Vehicle Navigation Using Big Data and SparkML LSTM](https://doi.org/10.3390/wevj17010054), Hình 1 và mục 3–4 | Mô tả rõ công việc nào chạy trong Spark và công việc nào thuộc mô hình. Trong demo đề xuất, Spark tổng hợp chuỗi theo vùng–giờ và Spark ML chạy mô hình đếm. | Bài phân tích chuyển động xe từ video UA-DETRAC. Phần mô tả Hình 1 chuyển đặc trưng sang TensorFlow để huấn luyện LSTM; bài không phải đối chứng cho dự báo số chuyến hoặc bằng chứng Spark ML có LSTM tích hợp. |
| Panduman, Ito và Onizuka (2026), [Flow-Join++](https://doi.org/10.2197/ipsjjip.34.671), mục 4.2, 4.4 và 5.2.3 | Đánh giá tín hiệu dự đoán qua quyết định sử dụng nó. Với danh sách vùng đón, đo độ phủ và số lần thay vùng bên cạnh sai số dự báo. | Bài dự đoán fanout theo khóa join trên workload OLAP TPC-H và Phone Bill; vùng nhiều lượt đón không phải khóa join gây lệch tải. Flow-Join++ không phải baseline của nghiên cứu thay thế. |

Nếu triển khai, chọn tối đa 10 vùng theo số chuyến tháng 01–03 và cố định danh sách trước khi đánh giá tháng 04–05. Dùng tháng 01–03 để huấn luyện, tháng 04 để chốt cấu hình và tháng 05 để kiểm tra. Mô hình GLR Poisson trong Spark ML dùng đặc trưng lịch và số chuyến cùng giờ của ngày trước, tuần trước. Hai giá trị lịch sử đó cũng là hai mốc dự báo độc lập. Tại mỗi lần dự báo, chỉ lấy số đếm đã có trước mốc chốt dữ liệu; kiểm tra giờ thiếu và giờ đổi mùa trước khi điền 0 hoặc tạo đặc trưng trễ.

Đánh giá cả ba phương án trên cùng tập vùng–giờ hợp lệ bằng MAE (chuyến/giờ) và WAPE khi tổng số chuyến thực tế khác 0. Bảng sai số nên có kết quả chung và theo vùng; biểu đồ dùng một tuần chọn trước để minh họa thực tế và dự báo. Nếu GLR không cải thiện so với các mốc lịch sử, vẫn báo kết quả và giải thích phạm vi áp dụng. Cần chốt protocol tái lập trước khi triển khai demo.

### 5.4.3. Chọn vùng đón với giới hạn thay đổi theo giờ

Demo dự báo có thể dùng ít vùng để kiểm tra luồng; nghiên cứu thay thế mở tập ứng viên lên các Taxi Zone có mã hợp lệ rồi chọn 10 vùng mỗi giờ. Trên cùng điểm dự báo, so danh sách cố định cả ngày, top-10 từng giờ và danh sách được thay tối đa hai vùng mỗi giờ. Một biến thể dùng dự báo vài giờ tiếp theo đã có từ hôm trước để kiểm tra liệu giữ các vùng sắp đông có ích hơn thay theo điểm giờ hiện tại. Dự báo và quy tắc chọn danh sách được đánh giá riêng.

### 5.4.4. Đánh giá độ phủ và độ ổn định

Nghiên cứu thay thế đo hai khía cạnh riêng: tỷ lệ pickup quan sát được trong danh sách (coverage) và số zone mới được thêm giữa các giờ (churn). Trên May với forecast F2, Cap-2 giảm churn 15,71% so với chọn top-10 từng giờ (1.164 so với 1.381 lần thêm zone), đồng thời coverage thấp hơn 0,0298 điểm phần trăm. MILP matched có coverage cao hơn Cap-2 0,0270 điểm phần trăm trong mẫu May. Trên June, Cap-2 giảm churn 17,53% (1.087 so với 1.318); coverage thấp hơn 0,0083 điểm phần trăm. MILP matched cao hơn Cap-2 0,0124 điểm phần trăm, nhưng khoảng bootstrap 95% [−0,0020; 0,0230] chứa 0. Vì vậy, kết quả June chưa phân định được khác biệt coverage giữa hai policy.

June được chạy sau khi đã xem May và sau khi sửa quy tắc availability cho lag D−1. Đây là đánh giá theo thời gian sau điều chỉnh, không phải holdout độc lập được đăng ký trước toàn bộ nghiên cứu. Hai tháng cho thấy Cap-2 giảm churn trong các snapshot đã đo, nhưng chưa đạt mục tiêu giảm churn 20%; số lần thêm zone cũng không đại diện số xe điều động. Các kết quả chi tiết và khoảng bất định được trình bày trong bản thảo Alternative Paper V2 (`v2/PAPER_DRAFT.md`, lưu tại git tag `v9-fcds-pre-cleanup`).

Trong bước nghiên cứu tiếp theo, có thể phân tích sự phụ thuộc theo không gian và thời gian của sai số dự báo, độ ổn định của hotspot và lợi ích thực tế khi thay vùng. Nếu dữ liệu cho phép, các phân tích này sẽ làm cơ sở đề xuất và đối chiếu phương pháp chọn vùng có xét bất định dưới cùng các ràng buộc với V2. Tháng 05 và tháng 06 đã được xem, vì vậy chỉ dùng để phát triển hoặc phân tích khám phá V3; đánh giá xác nhận cần một giai đoạn dữ liệu mới chưa sử dụng và protocol được khóa trước.

### 5.4.5. Thăm dò scenario và quyết định có xét rủi ro

V3 kiểm tra xem cách lấy mẫu scenario theo cả ngày (joint-day) có mô tả tốt hơn đối chứng lấy mẫu độc lập từng zone–giờ (independent-cell) đối với các zone cạnh ranh giới top-10 hay không. Phép chấm dùng forecast F2-R8, 28 ngày residual đủ điều kiện, 100 scenario và 61 ngày May/June đã xem. R8 là giả định mô phỏng thời điểm dữ liệu sẵn có, không phải timestamp nhận feed đã xác minh.

**Bảng 5.3. Chất lượng scenario quanh ranh giới Top-10 trên 61 ngày đã xem**

| Phương pháp scenario | CRPS chênh nhu cầu quanh hạng 10 ↓ | Ngày bao phủ tổng pickup trong khoảng q10–q90 | Độ rộng trung bình khoảng tổng ngày (chuyến) |
|---|---:|---:|---:|
| Independent-cell | 34,9475 | 8,74% | 4.965 |
| Joint-day | 35,0867 | 69,95% | 79.356 |

CRPS được tính cho chênh lệch pickup giữa các cặp zone hạng 8–10 và 11–13 theo forecast, rồi gộp theo ngày. Joint-day có CRPS cao hơn independent-cell 0,1391 pickup/cặp-giờ và tốt hơn ở 26/61 ngày; do đó kết quả chính không cho thấy joint-day dự báo chênh lệch tốt hơn trong tập development này. Joint-day bao phủ tổng pickup ngày thường xuyên hơn, nhưng khoảng dự báo trung bình rộng hơn khoảng 16 lần. Hai chỉ số này mô tả trade-off giữa độ bao phủ và độ rộng; không xác nhận phương pháp nào được calibration hoặc hữu ích hơn cho policy. Chi tiết protocol và giới hạn nằm trong quyết định gate scenario (`v3/SCENARIO_GATE_DECISION.md`, lưu tại git tag `v9-fcds-pre-cleanup`).

Prototype Coverage-CVaR kết hợp coverage scenario trung bình với coverage ở phần đuôi thấp. Với lịch lựa chọn zone x và coverage C_s(x) trong scenario s, lower-tail CVaR được định nghĩa như sau:

$$
C_s(x)=\frac{\sum_{t,z} y_{s,t,z}x_{t,z}}{D_s},\qquad
L_\alpha(x)=\max_\eta\left[\eta-\frac{1}{\alpha}\sum_s p_s\max\left(\eta-C_s(x),0\right)\right].
$$

Trong đó y là pickup của scenario, D_s là tổng pickup scenario (phải dương), p_s là xác suất scenario, α là xác suất phần đuôi thấp và λ là trọng số rủi ro. Mục tiêu prototype là:

$$
\max_x\ (1-\lambda)\sum_s p_s C_s(x)+\lambda L_\alpha(x),
$$

với cùng số zone được chọn, khởi tạo, giới hạn thay đổi mỗi giờ và ngân sách ngày. Tối ưu trên scenario không bảo đảm coverage thực tế cao hơn. Regret-CVaR hiện là comparator đã kiểm tra trên synthetic; nhánh UAS-Q và UAS-SD đã được triển khai và đối chứng tiếp trong [bản thảo FCDS hiện hành](../alternative_paper/README.md) (báo cáo Word V2–V5 cũ lưu tại git tag `v9-fcds-pre-cleanup`). Vì vậy các công thức và test prototype là nền cho hướng nghiên cứu tiếp, không phải bằng chứng novelty hoặc hiệu quả trên NYC.

Một hindsight oracle đã được giải cho hai lịch exploratory đã lưu ngày 11/05 và 21/05. Với từng ngày, oracle tối đa hóa pickup thực tế theo cùng K=10, khởi tạo, cap=2 và ngân sách ngày của policy constrained. Regret tính bằng điểm phần trăm:

$$
\operatorname{Regret}_{d}(\pi)=100\times\left[\operatorname{Coverage}_{d}(\text{oracle})-\operatorname{Coverage}_{d}(\pi)\right].
$$

**Bảng 5.4. Regret hindsight của các policy có cùng ràng buộc trên hai ngày exploratory**

| Policy có ràng buộc | Regret 11/05 (điểm %) | Regret 21/05 (điểm %) |
|---|---:|---:|
| Greedy Cap-2 | 0,3908 | 0,5683 |
| Lookahead-3 | 0,4246 | 0,5492 |
| Nominal MILP | 0,3691 | 0,5752 |
| Mean-scenario raw28 | 0,2917 | 0,5563 |
| Coverage-CVaR raw28 | 0,2779 | 0,5668 |
| Mean-scenario scale21 | 0,2965 | 0,5410 |
| Coverage-CVaR scale21 | 0,2978 | 0,5518 |

Các nghiệm có certificate số theo tolerance và coverage được đối chiếu lại với audit đã lưu. Đây là hindsight trên hai ngày development đã xem, không phải đánh giá holdout; không dùng hai ngày này để xếp hạng hoặc chọn policy. Hourly top-10 không xuất hiện trong bảng regret do khác tập ràng buộc khả thi. Ở bước tiếp nối sau bản thảo phát triển May–June, nhánh mở rộng (chi tiết lưu tại git tag `v9-fcds-pre-cleanup`; bản thảo hợp nhất hiện hành tại [alternative_paper/README.md](../alternative_paper/README.md)) đã hoàn tất đối chứng 61 ngày phát triển C3b và một kỳ đánh giá mô tả đã khóa 92 ngày (tháng 07–09/2026, tổng 59.409.097 lượt đón) với 92/92 chứng chỉ hindsight oracle hợp lệ (Nominal MILP đạt 14,0587% so với Greedy Cap-2 đạt 14,0363%, chênh +0,02241 điểm phần trăm theo nghĩa mô tả hẹp), phân rã chẩn đoán Proposition 1 (numerical sanity check `0/368` lượt ngày vi phạm) và giải pháp Shrinkage Swap-Risk MILP; review toán độc lập và kiểm chứng feed vận hành thực tế vẫn là bước mở rộng tiếp theo. Xem tổng hợp Stage D3, kết quả D2 và artifacts hindsight oracle (lưu tại git tag `v9-fcds-pre-cleanup`).

### 5.4.6. Dữ liệu không gian và ranh giới CRZ

Dùng polygon Taxi Zone để minh họa các vùng **đón khách** được chọn theo giờ và những giờ mất nhiều độ phủ. Tầng Gold **trả khách** có thể mở rộng theo tháng như một phân tích mô tả riêng, với mật độ chuẩn hóa theo diện tích và số giờ quan sát. Đánh giá tác động của ranh giới thu phí cần kỳ trước/sau, cách gán mức tiếp xúc và nhóm đối chứng phù hợp; không suy từ bản đồ hoặc kết quả chọn vùng.

### 5.4.7. Lớp mở rộng sản phẩm & kiểm chứng triển khai (Analytics & Applied ML)

Để tách bạch phần đóng góp học thuật đã khóa tag khỏi khả năng ứng dụng kỹ thuật thực tế, đồ án bổ sung một lớp mở rộng mô-đun (`pyproject.toml`, `Makefile`, CI, gói `stable_topk/` và `analytics/`) mà không làm thay đổi bất kỳ tệp giao thức hay kết quả benchmark đã khóa:

1. **Đối chứng máy đơn DuckDB vs Spark (`WP-AE2`) và Star Schema SQL 9 tháng (`WP-AE1/AE3`):** Trên dữ liệu vừa RAM máy đơn (`19,99M–101,26M` dòng), DuckDB `1.5.6` hoàn tất trong `0,048–1,846 s` (vs Spark S3 10-block Auto BHJ `6,788 s` và SMJ `27,884 s`) do không chịu chi phí JVM/shuffle. Kết quả này khẳng định không nên dùng Spark cho workload nằm gọn trong RAM một máy; giá trị của benchmark Spark nằm ở việc giải phẫu cơ chế lệch tải phân tán (vì sao Salting chậm `2,18×`, vì sao AQE skew split không kích hoạt với `skew_split_count = 0`, và vai trò của `Zero-Scan Memory Guard` khi chặn `Forced-Broadcast` trên `WideDim 240 MiB`) và đặt cơ sở cho kịch bản cụm nhiều nút khi Pha 2 được triển khai (còn trên một máy, `WP-M3` cho thấy DuckDB vẫn nhanh hơn Spark 8–20 lần kể cả khi spill vượt RAM). Lớp SQL Star Schema xử lý thống nhất `222,75 triệu` dòng thô (`212,13 triệu` dòng sạch, khớp từng dòng tháng 01 `20.940.373 → 19.993.097`) cả HVFHV lẫn Yellow Taxi trong `01–09/2026` trong `31,44 s` với `6/6` kiểm tra chất lượng dữ liệu (`reconciliation_diff = 0`), cung cấp chỉ số mô tả hậu CRZ (tỷ lệ mật độ Nam/Bắc 60th trung vị `2,96×–3,49×`, không hàm ý suy luận nhân quả DiD).
2. **Đóng gói engine tối ưu `stable-topk` (`WP-AS4`), đối chứng cùng mức churn (`WP-AS2`/`WP-A6`) và replay nhân quả `R0-D1` (`WP-AS1`):** `SwapRiskOptimizer` bổ sung cắt tập chủ động (`active_top_n`), fallback an toàn về Greedy Cap-`c` khi quá SLA và giải một pha (`lex_churn_eps = 1e-6`), đưa độ trễ `nyc_263z_active30` xuống **p50 = 169,60 ms** (**max = 248,97 ms** trên `n = 8` trials; chỉ báo p50 và max vì `n = 8` chưa đủ ước lượng p95 ổn định, chứng chỉ `100%`). Đối chứng ở mức churn tương đương trên `92 + 92` ngày (`WP-AS2` và ablation `WP-A6`) đặt `Swap_Risk_MILP` cạnh cả `Hysteresis_Greedy_MatchedDay` lẫn `ConstCost_MILP` ($\gamma=15$): `Hysteresis Greedy` đạt `neg-gain` thấp hơn (`13,99%` trên HVFHV; `13,94%` trên Yellow) nhưng đánh đổi bằng coverage tụt xuống dưới cả `Greedy Cap-2` (`14,0187%` vs `14,0363%` trên HVFHV; `37,5255%` vs `37,6384%` trên Yellow); trong khi đó `ConstCost_MILP` giữ coverage và churn gần tương đương `Swap_Risk_MILP` (`14,0643%` / `27,90` HVFHV; `37,7927%` / `26,64` Yellow), còn đóng góp riêng của `Swap_Risk_MILP` (`14,0657%` / `28,15` HVFHV; `37,7940%` / `28,80` Yellow) là giảm thêm `neg-gain` (`19,42%` vs `21,79%` [−2,36 pp] trên HVFHV; `17,96%` vs `18,19%` [−0,23 pp] trên Yellow) và thắng `36/48` (HVFHV) / `35/48` (Yellow) kịch bản giả định `(alpha, gamma)`. Dưới mô phỏng replay ngoại tuyến nhân quả tuyệt đối `00:00` (`ML_R0_D1_Causal`, chỉ dùng dữ liệu `<= d-1 23:00`), WAPE giảm từ `14,73% → 13,25%`, độ phủ `Swap_Risk_MILP` đạt `14,1547%` (hạ churn `27,46 < 27,86` và vượt `Hysteresis Greedy` `+0,0462 pp`), giảm `neg-gain` 23 khung xuống `16,59%` và cắt `26,9%` pickup mất do swap lỗ so với `Greedy Cap-2` (`17.418` vs `23.817`).
3. **Kiểm toán hậu kiểm đường biên & cơ chế V6 (`v6-frontier-mechanism-frozen`, commit `04028cf`, POST-HOC):** Trên lưới 45 cấu hình × 6 họ chính sách × 92 ngày × 2 tập NYC 2026, cả 4 họ MILP đầy đủ chân trời (`Swap-Risk`, `PureDiagL1`, `ConstCost`, `PropConstCost`) hội tụ sát trên trục độ phủ trong biên `≤ 0,036 pp` quanh vùng `25–32` swap/ngày. Khi phân tầng toàn bộ `2.116` khung chuyển tiếp theo độ bất định biên $\hat\sigma$ (hạng 8–13, tránh lệch chọn mẫu), ở tầng `High-σ̂` trên HVFHV, `Swap-Risk` chặn `48,1%` (`48,13%`) giờ đổi lỗ của `Nominal` so với `32,2%` (`32,24%`) của `ConstCost`, hạ `neg-gain` tầng cao xuống `20,57%` vs `24,68%` (`−4,11 pp`; Yellow `19,43%` vs `21,56%`, riêng `PureDiagL1` đạt `17,73%` / chặn `55,12%`). Ở chiều khung giờ trên Yellow Taxi, `ConstCost` cố định ($\gamma=10$) phạt thừa giờ thấp điểm (`01–05h`: `636` swap, lãi ròng `6.885` vs `Swap-Risk` `714` swap, `7.201`) và phạt thiếu giờ cao điểm (`17–21h`: `20,22%` neg-gain vs `17,17%`), còn `PropConstCost` theo mức cầu làm xấu giờ thấp điểm (`28,26%` > `Nominal` `27,17%`). Cận thặng dư giờ nghẽn của Proposition 1 tương quan hạng Spearman chặt với chênh lệch độ phủ thực tế (`MILP − Greedy`) khi gộp `c ∈ {1,2,3}` (`n = 276`: `ρ = 0,7767`, `p = 6,26 × 10⁻⁵⁷`; theo lượt đón `ρ = 0,7807`). Lưu ý diễn giải $\rho = 1/3$ (`β = 0,25`): `Swap-Risk`/`OpLoss-DRO` đã cài đặt tối ưu hinge thực nghiệm cộng sàn chéo `L1`, *không* phải bài toán DRO ràng buộc miền hỗ trợ `y ≥ 0` (trên miền thực, `99,93%` giờ–ngày vi phạm $\rho < \rho_{\min}$); do đó bản thảo FCDS hợp nhất hiện hành ([main_fcds.tex](../alternative_paper/manuscript/main_fcds.tex)) khuyến nghị `MCF-PureDiagL1` không cần kịch bản, bất biến quy mô và giải chính xác bằng TU-LP làm baseline mặc định khi không có ngân sách ngày `B_sw`.

## 5.5. Tổng kết chương

Đồ án xây dựng pipeline taxi NYC, quy trình so sánh hiệu năng trên Spark và bộ đầu ra có thể truy nguyên. Tầng Gold cung cấp dữ liệu cho công cụ Kepler.gl 3D để khám phá mật độ trả khách theo vùng và khung giờ.

Các phép đo cho thấy giảm lệch tác vụ có thể đi kèm thời gian thực thi cao hơn. Chiến lược Spark tự chọn cho kết quả nhanh nhất trong phiên S3 khi bảng OD có thể broadcast. Kết luận áp dụng trong phạm vi workload, cụm và giao thức đã đo.

Hướng mở rộng gần nhất là dự báo lượt đón theo vùng–giờ và kiểm tra mức đánh đổi giữa độ phủ lượt đón với số lần thay vùng theo dõi. Kiểm chứng chiến lược nối trên workload đa dạng hơn, chạy nhiều máy và đánh giá tác động chính sách là các hướng riêng, cần dữ liệu và thiết kế thực nghiệm phù hợp.

Nhánh nghiên cứu mở rộng ở Phụ lục B đã hoàn tất đối chứng 61 ngày phát triển C3b và một kỳ đánh giá mô tả khóa 92 ngày (tháng 07–09/2026); báo cáo Word V2–V5 cũ đã được dọn và lưu tại git tag `v9-fcds-pre-cleanup`, xem bản thảo hiện hành tại [alternative_paper/README.md](../alternative_paper/README.md); các khẳng định vượt ngoài phạm vi mô tả vẫn cần review toán độc lập và kiểm chứng feed vận hành thực tế.
