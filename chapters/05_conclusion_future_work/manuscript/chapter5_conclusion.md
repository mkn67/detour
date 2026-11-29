# CHƯƠNG 5. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN

Chương này tổng hợp kết quả xây dựng pipeline, đánh giá các phương án xử lý lệch tải trên Apache Spark và phân tích mật độ trả khách tại Manhattan. Bản đồ Kepler.gl 3D minh họa cách khai thác dữ liệu Gold để tra cứu và so sánh các Taxi Zone. Phần cuối trình bày các giới hạn và hướng nghiên cứu tiếp theo.

## 5.1. Kết luận

### 5.1.1. Kết quả xây dựng pipeline và nhận diện khóa nóng

Đồ án tổ chức luồng dữ liệu từ Raw đến Silver và Gold. Silver cung cấp dữ liệu đầu vào cho phép tổng hợp ND2 và phép nối ND3. OD Matrix và danh sách khóa nóng được dựng lại trên đúng phạm vi Silver của từng mức, kể cả S2 tích lũy tháng 01–03 và S3 tích lũy tháng 01–05/2026. Manifest giúp truy nguyên bộ tệp sử dụng trong từng phiên.

Tập khóa nóng được chọn theo phân vị P95 bằng hạng gần nhất trên số chuyến đón khách theo vùng. Đây là quy tắc xác định ứng viên cho salting. Hiệu quả xử lý lệch tải vẫn cần kiểm tra qua kế hoạch thực thi, lượng công việc ở cấp tác vụ và thời gian toàn phần của phép toán.

### 5.1.2. Kết quả ND2

Baseline groupBy có trung vị thấp nhất ở hai pilot S1 và S2, lần lượt là 2,394 và 3,646 giây. Selective Salting có trung vị 5,284 và 7,832 giây. Uniform Salting có trung vị 5,098 và 8,542 giây. Hai biến thể salting đổi thứ tự giữa hai mức và các khoảng đo của chúng chồng lấn ở S1. Trong các phép đo được trình bày ở Chương 4, Selective Salting giảm lượng ghi shuffle so với Uniform Salting. Khi lựa chọn phương án cần cân nhắc thêm bước băm, tổng hợp hai giai đoạn và thời gian thực thi toàn phần.

### 5.1.3. Kết quả ND3

DuckDB đối soát đúng 60.133.386 chuyến và 33 cặp quận ở pilot S2. Nhánh Broadcast tham chiếu được ép bằng hint trong pilot S1 và S2. Trung vị của nhánh này lần lượt là 2,403 và 6,114 giây, thấp nhất trong các phiên tương ứng. Ở lần lặp S2, trung vị của từng phương án cao hơn khoảng 1,53–1,64 lần so với phiên đầu. Kết quả giữ theo từng phiên vì nguyên nhân của chênh lệch chưa xác định được.

Ở phiên mở rộng S3 gồm 10 block và 101.263.728 chuyến, nhánh tự chọn của Spark chạy với AQE tắt, ngưỡng 10 MiB và không có hint. Spark chọn BroadcastHashJoin trong cả 10 lượt của nhánh này, với trung vị 6,788 giây so với 27,884 giây của SMJ. AQE có trung vị 28,189 giây và kết quả ghép cặp chưa phân định lợi thế thực hành theo ngưỡng 5%. Kế hoạch AQE ghi nhận gộp phân vùng, chưa ghi nhận chia phân vùng lệch tải.

Salting S=8 giảm TSR và PSR trung vị từ 1,98 và 1,95 xuống 1,76 và 1,55 ở phiên S3 10 block. Thời gian trung vị tăng lên 32,345 giây, tổng thời gian task tăng từ 106,457 lên 124,898 giây và bảng OD tăng 25.256 dòng sau nhân bản. Nếu cộng thêm thời gian quét P95 lần đầu đo ở ứng dụng riêng, thời gian ước lượng là 36,298 giây. Các con số cho thấy cần đọc chỉ số cân bằng tải cùng tổng công việc và thời gian thực thi.

Các phiên bổ sung ở mục 4.7.4 làm rõ giới hạn của kết quả S3. Trong phiên 96 lượt trên dữ liệu tổng hợp, có bằng chứng AQE chia phân vùng lệch ở cả 8 block của workload 10 triệu dòng khi bật tối ưu skew; khoảng tin cậy của tỷ số thời gian so với nhánh chỉ gộp phân vùng chưa xác lập mức cải thiện vượt 5%. Thí nghiệm 32 lượt xác nhận số dòng sinh thêm tăng 700.000 giữa hai mức nhân bản nhưng chưa phân định được tác động của thay đổi này lên thời gian tương đối theo biên ±5%. Trong phiên đối chứng 16 lượt cùng plan, chênh lệch tương đối tuyệt đối giữa hai lượt trong mỗi cặp có trung vị 4,63%; đây là mô tả biến động của phiên đó. Các phép đo này chưa xác lập điều kiện Salting thắng AQE.

### 5.1.4. Tính đúng đắn, truy nguyên và độ ổn định

DuckDB xác nhận đầu ra logic theo từng phương án. Application ID, manifest, final plan và thông tin Worker cho phép truy nguyên kết quả về đúng phiên. Hai phiên lặp ND4 qua Airflow trên cùng đầu vào tháng 03 có 36 dòng đo ghi collector OK và audit cấp phương án PASS. Các phiên được đánh giá qua trung vị và khoảng nhỏ nhất–lớn nhất của từng phương án. Những phiên chỉ có ba lượt đo được diễn giải ở mức mô tả.

### 5.1.5. Phân tích mật độ trả khách

Trong Gold tháng 01/2026, trung vị mật độ theo zone của nhóm phía Nam cao hơn nhóm phía Bắc khoảng 2,91 lần ban ngày và 2,57 lần ban đêm. Năm zone biên bị loại khỏi phép so sánh Bắc–Nam và vẫn có thể tra cứu trong bản đồ. Các nhóm dựa trên đường tham chiếu xấp xỉ phố 60th. Kết quả mô tả địa điểm trả khách trong tháng quan sát. Dữ liệu trước chính sách và thiết kế đối chứng cần được bổ sung để đánh giá tác động của thu phí.

## 5.2. Đóng góp của đồ án

### 5.2.1. Pipeline và khả năng tái lập

Pipeline lưu riêng Silver, bảng chiều OD, danh sách P95, đầu ra benchmark và dữ liệu Gold. Các runner và DAG ghi lại đầu vào, cấu hình, thời điểm chạy và mã ứng dụng. Những phiên theo giao thức đã sửa thực thi action warm-up rõ ràng để truy được trong Event Log.

### 5.2.2. Đánh giá phương án thực thi trên Spark

Ma trận thực nghiệm tổ chức các nhánh đối chứng theo cùng dữ liệu và cấu hình trong một phiên. Phiên S3 10 block bổ sung so sánh ghép cặp, thời gian CPU của executor và chi phí phát hiện khóa nóng. Lưới dữ liệu tổng hợp phân tích riêng ảnh hưởng của mức lệch khóa và kích thước bảng chiều. Bảng 4.21 chuyển các quan sát thành các bước kiểm tra trước khi chọn phương án trên workload đích.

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

P95 dùng tần suất vùng đón để nhận diện ứng viên, trong khi tải nối còn phụ thuộc vào phân bố cặp OD, số kết quả khớp và cách chia phân vùng. S=8 là một cấu hình đã khảo sát. Lưới tổng hợp dùng dung lượng Parquet làm trục thiết kế. Chỉ các lượt có BroadcastExchange cung cấp số đo kích thước quan hệ broadcast.

Dữ liệu không gian quan sát một tháng. Taxi Zone là đơn vị tổng hợp và các nhóm Bắc/Nam dựa trên đường 60th xấp xỉ. Hai khung giờ dài 16 và 8 giờ mỗi ngày. Có thể so theo mật độ trung bình một giờ bằng cách chia cho tổng số giờ quan sát tương ứng. Khi chuyển bộ lọc trên bản đồ, nên dùng số liệu từ tooltip và bảng để so sánh giữa các kỳ vì thang hiển thị có thể thay đổi.

## 5.4. Hướng phát triển

### 5.4.1. Câu hỏi cho bài nghiên cứu thay thế

Bài nghiên cứu thay thế dùng dữ liệu HVFHV để hỏi: với danh sách chỉ theo dõi 10 vùng mỗi giờ của ngày kế tiếp, có thể giảm số lần thay vùng mà vẫn giữ phần lớn độ phủ lượt đón hay không? Câu hỏi thuộc phân tích không gian–thời gian và có thể đánh giá bằng backtest, độc lập với benchmark Spark join ở Chương 3–4. Mở rộng nhiều máy, chọn chiến lược join và Selective Broadcast vẫn là các hướng hệ thống riêng của DETOUR.

Hướng này được tổ chức thành một lộ trình thống nhất: V2 đánh giá các mô hình dự báo và chính sách chọn vùng đã triển khai; V3 dự kiến khảo sát cấu trúc sai số dự báo để phát triển và kiểm định phương pháp ra quyết định có xét bất định. UAS và DETOUR-R hiện chỉ là ứng viên, chưa được triển khai hoặc chứng minh có độ mới và hiệu quả. Việc tiếp tục phụ thuộc kết quả rà soát nghiên cứu liên quan, tính hợp lệ của dữ liệu tại thời điểm dự báo và các kiểm định được mô tả trong [kế hoạch V2–V3](../alternative_paper/PLAN_TONG_HOP_V2_V3.md).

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

Đánh giá cả ba phương án trên cùng tập vùng–giờ hợp lệ bằng MAE (chuyến/giờ) và WAPE khi tổng số chuyến thực tế khác 0. Bảng sai số nên có kết quả chung và theo vùng; biểu đồ dùng một tuần chọn trước để minh họa thực tế và dự báo. Nếu GLR không cải thiện so với các mốc lịch sử, vẫn báo kết quả và giải thích phạm vi áp dụng. Các bước tái lập nằm trong [plan demo Chương 5](../plan_mllib_du_doan_hotspot.md).

### 5.4.3. Chọn vùng đón với giới hạn thay đổi theo giờ

Demo dự báo có thể dùng ít vùng để kiểm tra luồng; nghiên cứu thay thế mở tập ứng viên lên các Taxi Zone có mã hợp lệ rồi chọn 10 vùng mỗi giờ. Trên cùng điểm dự báo, so danh sách cố định cả ngày, top-10 từng giờ và danh sách được thay tối đa hai vùng mỗi giờ. Một biến thể dùng dự báo vài giờ tiếp theo đã có từ hôm trước để kiểm tra liệu giữ các vùng sắp đông có ích hơn thay theo điểm giờ hiện tại. Dự báo và quy tắc chọn danh sách được đánh giá riêng.

### 5.4.4. Đánh giá độ phủ và độ ổn định

Nghiên cứu thay thế dùng tỷ lệ chuyến đón quan sát nằm trong danh sách, số vùng mới được thêm giữa các giờ và khoảng cách tới các oracle hồi cứu. Trong kết quả F2 tháng 06, Cap-2 giảm 17,53% số lượt thay so với top-10 mỗi giờ. MILP cùng ngân sách cao hơn Cap-2 0,0124 điểm phần trăm coverage; khoảng bootstrap 95% [−0,0020; 0,0230] bao gồm 0. Tháng 06 được bổ sung và khóa giao thức sau khi xem tháng 05 và sửa lỗi thời điểm hoàn tất chuyến trong lag D-1; do đó đây là đánh giá theo thời gian sau điều chỉnh, không phải holdout độc lập được đăng ký trước toàn bộ nghiên cứu. Diagnostic scenario exploratory trên May/June cho thấy joint-day bao phủ daily total 20–21/26 origin nhưng có khoảng q10–q90 rất rộng. Sau sửa phép tính correlation, within-hour group correlation joint-day là 0,6159–0,6271 so với lịch sử 0,5952; đây chỉ là thống kê mô tả, không xác nhận calibration. Availability và hiệu quả policy cũng chưa được xác minh. Các số liệu là kết quả nghiên cứu riêng trên snapshot; số vùng thay không đại diện số xe điều động. Giả định dữ liệu lịch sử sẵn có tại origin, tính đầy đủ của nguồn và giới hạn được trình bày trong [bản thảo alternative paper](../alternative_paper/PAPER_DRAFT.md).

Trong bước nghiên cứu tiếp theo, có thể phân tích sự phụ thuộc theo không gian và thời gian của sai số dự báo, độ ổn định của hotspot và lợi ích thực tế khi thay vùng. Nếu dữ liệu cho phép, các phân tích này sẽ làm cơ sở đề xuất và đối chiếu phương pháp chọn vùng có xét bất định dưới cùng các ràng buộc với V2. Tháng 05 và tháng 06 đã được xem, vì vậy chỉ dùng để phát triển hoặc phân tích khám phá V3; đánh giá xác nhận cần một giai đoạn dữ liệu mới chưa sử dụng và protocol được khóa trước.

### 5.4.5. Dữ liệu không gian và ranh giới CRZ

Dùng polygon Taxi Zone để minh họa các vùng **đón khách** được chọn theo giờ và những giờ mất nhiều độ phủ. Tầng Gold **trả khách** có thể mở rộng theo tháng như một phân tích mô tả riêng, với mật độ chuẩn hóa theo diện tích và số giờ quan sát. Đánh giá tác động của ranh giới thu phí cần kỳ trước/sau, cách gán mức tiếp xúc và nhóm đối chứng phù hợp; không suy từ bản đồ hoặc kết quả chọn vùng.

## 5.5. Tổng kết chương

Đồ án xây dựng pipeline taxi NYC, quy trình so sánh hiệu năng trên Spark và bộ đầu ra có thể truy nguyên. Tầng Gold cung cấp dữ liệu cho công cụ Kepler.gl 3D để khám phá mật độ trả khách theo vùng và khung giờ.

Các phép đo cho thấy giảm lệch tác vụ có thể đi kèm thời gian thực thi cao hơn. Chiến lược Spark tự chọn cho kết quả nhanh nhất trong phiên S3 khi bảng OD có thể broadcast. Kết luận áp dụng trong phạm vi workload, cụm và giao thức đã đo.

Hướng mở rộng gần nhất là dự báo lượt đón theo vùng–giờ và kiểm tra mức đánh đổi giữa độ phủ lượt đón với số lần thay vùng theo dõi. Kiểm chứng chiến lược nối trên workload đa dạng hơn, chạy nhiều máy và đánh giá tác động chính sách là các hướng riêng, cần dữ liệu và thiết kế thực nghiệm phù hợp.
