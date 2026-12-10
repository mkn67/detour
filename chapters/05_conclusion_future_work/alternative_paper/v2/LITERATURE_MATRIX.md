# Đối chiếu tài liệu cho Alternative Paper 5.4

Ngày rà soát 29/11/2026. Đây là rà soát định hướng dựa trên abstract và thông tin công bố ở các nguồn bên dưới. Cần kiểm tra toàn văn, baselines, protocol và tìm kiếm bổ sung trước khi kết luận về độ mới.

| Công trình | Bài toán và đầu ra theo nguồn | Quan hệ với nghiên cứu này | Ranh giới đối chiếu |
|---|---|---|---|
| Huang, Suleiman & Yaqub (2022), Hotspots Recommender | Dự báo hotspot cho ride-hailing và taxi bằng mô hình LSTM. | Cùng khai thác dự báo hotspot và dữ liệu di chuyển. | Cần đọc toàn văn để kiểm tra horizon, hàm mục tiêu và có hay không ràng buộc ổn định danh sách. [Nguồn](https://doi.org/10.1007/978-3-031-20891-1_7) |
| Gupta, Talwar & Wieder (2014), Changing Bases | Tối ưu tổ hợp qua nhiều thời điểm với chi phí khi thêm phần tử. | Cơ sở cho việc xét thay đổi tập lựa chọn qua thời gian. | Hard-cap MILP trong DETOUR là cách mô hình hóa ứng dụng, không thể tuyên bố ý tưởng ổn định nhiều thời điểm là mới. [Nguồn](https://arxiv.org/abs/1404.3768) |
| Elmachtoub & Grigas (2022), Smart Predict-then-Optimize | Dùng cấu trúc bài toán quyết định để thiết kế hàm mất mát SPO và surrogate SPO+. | Cùng đặt câu hỏi sai số dự báo liên quan thế nào đến chất lượng quyết định. | DETOUR huấn luyện theo Poisson loss rồi tối ưu riêng, chưa triển khai SPO/SPO+. [Nguồn](https://arxiv.org/abs/1710.08005) |
| Khetarpaul & Sharan (2026), Traffic-Aware Optimal Taxi Placement | Dùng graph và reinforcement learning, xét congestion và vị trí taxi, đánh giá mô phỏng Delhi. | Gần ứng dụng hotspot và quyết định không gian. | DETOUR chọn danh sách vùng theo số pickup quan sát được, không mô phỏng vị trí xe, congestion hoặc thời gian chờ. Nguồn là preprint. [Nguồn](https://arxiv.org/abs/2601.00607) |
| Brar và cộng sự, Vehicle Rebalancing Under Adherence Uncertainty, v3 (2026) | Xây dựng khuyến nghị phân bổ lại xe có xét mức độ tuân theo khuyến nghị của tài xế, đánh giá bằng mô phỏng theo dữ liệu NYC. | Liên quan trực tiếp đến quyết định không gian sau dự báo. | DETOUR không quan sát mức độ tuân thủ, nguồn cung hoặc số chuyến thực sự phục vụ. Nguồn là preprint. [Nguồn](https://arxiv.org/abs/2412.16632v3) |
| Brar và cộng sự, Wise Goose Chase (2025) | Lập đường đi riêng cho tài xế dựa trên dự báo cung–cầu và cơ hội ghép chuyến trên đường, đánh giá mô phỏng. | Cùng xét cách dùng dự báo trong quyết định di chuyển. | DETOUR không lập tuyến hay mô phỏng tài xế. Nguồn là preprint. [Nguồn](https://arxiv.org/abs/2505.02603) |

## Bốn bài nền của plan V2

Đã kiểm tra trang đầu của bản PDF đính kèm. Chi tiết split, baseline và các giả định mô hình vẫn cần được đối chiếu toàn văn theo từng mục trước khi viết khẳng định cụ thể.

| Công trình | Đối tượng trong bản PDF | Cách dùng tại 5.4 |
|---|---|---|
| Naji, Xue & Li (2024), *A Distributed VMD-BiLSTM Model for Taxi Demand Forecasting with GPS Sensor Data* | Dự báo taxi từ GPS, kết hợp VMD, BiLSTM và Spark. PDF trang 1. | Dùng làm đối chiếu bài toán forecast. Mô hình và dữ liệu khác nên không so trực tiếp chỉ số với DETOUR. [Nguồn](https://doi.org/10.3390/s24206683) |
| Tziorvas, Theodoropoulos & Theodoridis (2026), *MoDE-Boost* v1 | Gradient boosting cho dự báo nhu cầu xe đạp và scooter chia sẻ, horizon từ 5 phút đến một giờ. PDF trang 1. | Nguồn tham khảo về dự báo mobility và feature. DETOUR dùng zone taxi và forecast cả ngày trước. [Nguồn](https://arxiv.org/abs/2602.16573v1) |
| El Mallahi và cộng sự (2026), *A Spatio-Temporal Model for Intelligent Vehicle Navigation Using Big Data and SparkML LSTM* | Phân loại dạng chuyển động phương tiện bằng dữ liệu DETRAC và kiến trúc SparkML–LSTM. PDF trang 1. | Tham khảo kiến trúc xử lý dữ liệu, không dùng như baseline dự báo pickup. [Nguồn](https://doi.org/10.3390/wevj17010054) |
| Panduman, Ito & Onizuka (2026), *Flow-Join++* | Distributed join xử lý skew, dự đoán heavy hitter theo fanout và phối hợp nhiều phép join. PDF trang 1–2. | Tham khảo tư duy ra quyết định theo chi phí. Bài này thuộc join systems, không phải phương pháp dự báo pickup để so coverage. [Nguồn](https://doi.org/10.2197/ipsjjip.34.671) |

Các bảng này là tổng hợp có giới hạn, không phải bằng chứng rằng không có nghiên cứu trùng thiết kế.

## Công trình rất gần về stable top-K

**Cohen, Cormode, Duffield và Lund, “On the Tradeoff between Stability and Fit”.** So sánh dưới đây ưu tiên arXiv v1 (2013), đọc §§3, 5.1 và 6; đối chiếu metadata bản journal qua ACM/Crossref và bản accepted manuscript ở Warwick. Các nguồn này trình bày stable top-K, các swap giữa phần tử đang/chưa được chọn, và bài toán offline tối đa tổng trọng số với giới hạn tổng số lần thay. Với fixed-size top-K, khoảng cách giữa hai tập đếm số phần tử được thêm; bài toán offline của họ tương đương quét ngân sách tổng số swap. Vì vậy, stable top-K và offline switching budget không phải ý tưởng mới của DETOUR.

Điểm giao với DETOUR gồm tập K cố định, trọng số theo thời gian, số phần tử thay mới và đánh đổi fit–stability. Bài Cohen không dùng forecast day-ahead taxi; thí nghiệm của họ là top-1000 trên chuỗi 144 khoảng 10 phút từ log ISP (§6). Mô hình top-K của họ có chi phí/ổn định theo thay đổi và bản offline có ngân sách tổng; paper không dùng cùng giao thức pickup-zone. DETOUR đặt đồng thời cap thay mới mỗi giờ và ngân sách tổng ngày trong một bài toán lịch forecast, matched budget với greedy, rồi chấm coverage trên chuyến pickup đã quan sát. Đây là khác biệt về ràng buộc/giao thức và ngữ cảnh thực nghiệm, không chứng minh novelty thuật toán hay ưu thế so với Cohen.

| Khía cạnh | Cohen et al. | Alternative Paper 5.4 | Ranh giới kết luận |
|---|---|---|---|
| Quyết định | Tập top-K cố định theo trọng số đầu vào; stable extension dựa trên tập hiện tại (§5.1). | Chọn 10 zone pickup theo forecast mỗi giờ, có biến thể giữ tập và thay tối đa hai zone mỗi giờ. | Cùng loại quyết định tập con top-K; đây là tiền lệ trực tiếp. |
| Thời gian / tổng budget | Stable online theo thời điểm; offline tối ưu tổng fit trừ chi phí thay. Quét số swap K tương đương ràng buộc tổng số lần thay (§5.1). | Lịch 24 giờ, cap 2 mỗi bước và ngân sách ngày P4 ghép với tổng thay mới của P2. | DETOUR bổ sung hard cap mỗi giờ vào budget ngày; không thể nói offline total budget là mới. |
| Fit và dữ liệu | Tổng trọng số được chọn; minh họa top-K trên 144 bucket 10 phút, log IP-flow của ISP, K=1.000 (§6). | Dự báo số chuyến pickup zone–giờ, policy coverage tính theo nhãn pickup; NYC HVFHV snapshot. | Khác đối tượng, đơn vị, nguồn dữ liệu, forecast pipeline và outcome. Không so số đo giữa hai paper. |
| Phương pháp / bảo đảm | Phân tích cấu trúc và thuật toán stable top-K; offline top-K có formulation tối ưu theo ngân sách (§5.1). | Greedy Cap-2 và MILP tối ưu objective dự báo, rồi chấm bằng coverage thực tế. | P4 là formulation thực nghiệm của dự án, không phải thuật toán ổn định tổng quát mới; tối ưu predicted fit không đảm bảo realized coverage. |
| Mức so sánh | Có kết quả trade-off ổn định–fit, gồm so với EWMA top-K (§6). | Chỉ có cùng-workload policy comparisons trong hai snapshot và oracle hồi cứu. | Không có thực nghiệm tái lập trên cùng data/method; không được tuyên bố tốt hơn nghiên cứu trước. |

### Đọc các nguồn gần nhất và cách dùng trong paper

- **Huang, Suleiman & Yaqub (2022), accepted manuscript §§3, Algorithms 1–2, §§4.1–4.4.** Dự báo pickup/drop-off theo zone mỗi 10 phút cho năm nhà cung cấp ở NYC; recommender chọn đích theo demand–supply gap, mức hotspot/preference và khoảng cách tới tài xế. Họ báo RMSE/MAE với ARIMA và Holt–Winters trong dự báo cuốn chiếu và minh họa tình huống gợi ý. Algorithm 2 trả một location ID, không nêu switching budget giữa các thời điểm. Đây là tiền lệ mobility-hotspot gần; khác horizon, target, hành động (một gợi ý định vị tài xế so với danh sách 10 zone), nguồn/provider universe và metric. Không so trực tiếp hiệu năng.
- **Gupta, Talwar & Wieder (2014), arXiv v1 §§1–3; published ICALP chapter.** Mô hình hóa chuỗi chi phí theo thời gian và acquisition cost khi thay phần tử trong matroid bases/matchings; có phân tích online và offline. Uniform-matroid perspective làm cho bài này liên quan tới subset có kích thước cố định, nhưng không dùng taxi prediction hoặc coverage. Dùng làm nền cho multistage maintenance, không phải baseline thực nghiệm.
- **Elmachtoub & Grigas (2022), published article; arXiv v5 §§1–5.** SPO/SPO+ dùng downstream optimization structure trong loss huấn luyện và đánh giá decision error. DETOUR huấn luyện forecast theo loss dự báo (Poisson cho F3/F4), rồi giải quyết định riêng; chấm realized coverage/regret không biến pipeline đó thành decision-focused learning. Đây là đối chiếu khái niệm, không phải cùng phương pháp.
- **Naji et al. (2024), MoDE-Boost v1, El Mallahi et al. (2026), và Flow-Join++ (2026).** Được giữ như tài liệu ngữ cảnh cho forecast/mobility hoặc pipeline; các target, hệ thống, dữ liệu và decision khác nên không dùng để xác lập research gap hay so sánh số liệu. Chi tiết các section đã đọc có trong bảng ban đầu và `LITERATURE_COMPARISON.csv`.

### Research-gap statement được phép dùng

Trong phạm vi nguồn đã tìm và đọc ở `SEARCH_LEDGER.md`, có tiền lệ rõ cho stable top-K, ngân sách thay đổi nhiều thời điểm, dự báo taxi/hotspot và predict-then-optimize. Nghiên cứu này vì thế được trình bày như một **đánh giá thực nghiệm theo ngữ cảnh** về các policy danh sách pickup-zone với cap theo giờ, ngân sách ngày và coverage quan sát được. Tìm kiếm giới hạn này không đủ để kết luận rằng sự kết hợp đó chưa từng được nghiên cứu; không khẳng định “first”, novelty thuật toán, hay tốt hơn công trình trước.

### Cập nhật các tài liệu đã kiểm tra sâu hơn

- Huang và cộng sự, accepted manuscript, mục 3 và thuật toán 2: forecast pickup/drop-off theo các khoảng 10 phút từ dữ liệu NYC và gợi ý một vùng dựa trên thông tin nhu cầu, nguồn cung và khoảng cách. Các đoạn đã đọc chưa đủ để khẳng định toàn bài không có ràng buộc ổn định. https://doi.org/10.1007/978-3-031-20891-1_7
- Naji và cộng sự, PDF trang 10, mục 3.2.6–3.2.7: xây các cửa sổ 5–20 phút và mô tả dùng `randomSplit` train/test. So sánh này phục vụ giao thức forecast, không chứng minh khác biệt của policy chọn vùng. https://doi.org/10.3390/s24206683
- Tziorvas và cộng sự, PDF trang 10–12, mục 3.3: dự báo dùng XGBoost và feature theo từng spatial entity, bao gồm lag, rolling, EWMA và lịch. DETOUR chỉ mượn ý tưởng về nhóm feature, không tái lập MoDE-Boost. https://arxiv.org/abs/2602.16573v1
- El Mallahi và cộng sự, PDF trang 3, Hình 1: Spark xử lý đặc trưng và chuyển sang TensorFlow để train/evaluate LSTM. Bài phân tích phân loại chuyển động xe. https://doi.org/10.3390/wevj17010054
- Flow-Join++, PDF trang 4–5, mục 4.2–4.3: dự đoán fanout để nhận diện heavy hitter và đẩy bước phân vùng xuống sớm trong kế hoạch join. Bài này cung cấp bối cảnh ra quyết định, không phải đối chứng cho dự báo pickup. https://doi.org/10.2197/ipsjjip.34.671

### Chi tiết phương pháp và đánh giá đã đối chiếu

| Tài liệu / vị trí | Dữ liệu, horizon và split | Baseline/metric hoặc decision | Quan hệ với paper 5.4 |
|---|---|---|---|
| Naji et al., PDF trang 4, 10, 16–18 | GPS taxi Wuchang/Wuhan; các cửa sổ 5–20 phút dự báo kỳ tiếp; trang 10 nói dùng PySpark `randomSplit` 70/30. | Bốn forecasting baselines; MAE, RMSE, MAPE ở trang 18. | Split, dữ liệu và horizon khác. Không dùng các số đo của họ làm kết quả so trực tiếp với June của DETOUR. |
| MoDE-Boost v1, PDF trang 10–16, mục 3.3 và 4.1 | Mobility chia sẻ theo vùng và trạm, gồm Citi Bike NYC/Divvy, split thời gian 70/20/10; các horizon 5/15/30/60 phút. | XGBoost, feature lag/rolling/EWMA/calendar, so forecasting và latency, có so TimeGPT. | Cùng dùng đặc trưng lịch sử. DETOUR day-ahead và có lớp selection. Bảng 1 và đoạn mô tả lag trong PDF có chi tiết offset chưa trùng hoàn toàn, cần xem mã hoặc hỏi tác giả trước khi tái lập. |
| El Mallahi et al., PDF trang 3, 7–9 | UA-DETRAC, xử lý trajectory và phân loại hành vi, chia video train/test theo tập dữ liệu. | Spark xử lý đặc trưng; sơ đồ mô tả TensorFlow train/evaluate LSTM. | Khác target và protocol. Dùng cho thiết kế pipeline, không làm baseline forecast taxi. |
| Flow-Join++, PDF trang 4–5, 7–9 | TPC-H và Phone Bill, lognormal skew, hệ Spark. | Dự đoán fanout, heavy-hitter push-down, so join strategy và đánh giá scalabilty/ablation. | Không trùng bài toán pickup. Tham khảo phân tích cost và giới hạn, không so runtime với decision layer. |

Bảng so sánh có cấu trúc các trường dữ liệu, horizon, decision, constraint, metric, split và mức đã đọc tại [LITERATURE_COMPARISON.csv](LITERATURE_COMPARISON.csv). Trường `unknown` biểu thị chưa kiểm chứng.
