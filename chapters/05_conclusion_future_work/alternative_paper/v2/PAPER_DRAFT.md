# Forecasting Is Not Enough: Stability-Constrained Day-Ahead Pickup Hotspot Selection on NYC HVFHV Trips

**Bản thảo thống nhất V2–V4 — review nội bộ, cập nhật 07/12/2026.** Nghiên cứu đánh giá chọn top-10 Taxi Zone pickup theo giờ dưới giới hạn thay đổi, bằng dự báo trên snapshot NYC HVFHV và coverage pickup quan sát được. Trên May, Cap-2 giảm churn 15,71% so với chọn theo giờ; MILP matched có coverage cao hơn greedy 0,0270 điểm phần trăm. Trên June sau khi sửa điều kiện thời điểm hoàn tất lag D-1, Cap-2 giảm churn 17,53%; chênh lệch coverage MILP−greedy là +0,0124 điểm phần trăm với khoảng bootstrap 95% [−0,0020; 0,0230]. C3 focused bổ sung development đã xem trên 61 origin May/June: Nominal MILP đạt coverage 14,08013%, còn UAS-Q giảm churn nhưng có coverage thấp hơn. Stage D sau đó hoàn tất đánh giá mô tả đã khóa trên July–September: pooled Nominal MILP−Greedy coverage +0,02241 điểm phần trăm (+13.314 pickup records), 92 ngày, không có loại trừ target và không có claim ưu thế thống kê. Phân tích độ bền hậu kiểm trên cùng D2 cho thấy chênh lệch coverage theo 13 khối thời gian định trước cùng dương; đây không phải đánh giá xác nhận và không thay đổi chế độ mô tả đã khóa. V4 mở rộng mô tả trên 61 origin development và 92 origin D2 hậu kiểm: lợi thế Nominal–Greedy lớn hơn ở cap 1 nhưng gần 0 ở cap 3; F2 có WAPE toàn cục trung bình thấp nhất trong cả hai kỳ; UAS-Q chưa chứng minh ưu thế tại churn tương đương. Kết quả vẫn dựa trên snapshot và availability R8 giả định; tính đầy đủ/upstream release timing chưa được xác minh. Nghiên cứu không tuyên bố thuật toán stable top-K mới, hiệu quả điều xe thực tế hay tác động nhân quả.

## Abstract / Tóm tắt

Bài toán lựa chọn hotspot theo từng giờ có thể tạo ra danh sách thay đổi thường xuyên dù số chuyến được bao phủ thay đổi ít. Nghiên cứu xây dựng pipeline dự báo số chuyến pickup theo zone–giờ và đánh giá lựa chọn top-10 có giới hạn số vùng thay mới. Trên snapshot NYC HVFHV đã lọc, Jan–Mar được dùng phát triển, April validation và May là kỳ đánh giá đầu tiên. Mô hình tham chiếu là trung bình cùng giờ của bốn tuần trước, được chọn trên April. Trên 31 ngày May, lựa chọn từng giờ đạt coverage 14,1399% với 1.381 lượt thay. Greedy Cap-2 đạt 14,1101% với 1.164 lượt thay, giảm 15,71% churn và giảm 0,0298 điểm phần trăm coverage. Lập lịch cả ngày bằng MILP, với cùng khởi tạo, cap và ngân sách thay vùng của greedy, đạt 14,1370% và 1.129 lượt thay. Hiệu số coverage của MILP so với greedy là +0,0270 điểm phần trăm, khoảng bootstrap ghép cặp 95% [0,0171; 0,0394]. Trên June, kỳ đánh giá sau khi xem May và sửa lag D-1, P2 giảm churn 17,53% so với P1. P4 hơn P2 0,0124 điểm phần trăm coverage, khoảng bootstrap 95% [−0,0020; 0,0230]. Phân tích C3b bổ sung trên 61 origin development đã xem cho thấy Nominal MILP đạt coverage 14,08013%, còn UAS-Q giảm churn so với Nominal nhưng đánh đổi coverage; đây không phải holdout. Kết quả mô tả các snapshot và giả định dữ liệu lịch sử có sẵn trước từng origin. V4 bổ sung lưới K×cap và so sánh F1-R8-lag14/F2-R8/F4-R8 trên cùng origins: mean F2 global WAPE là 13,72% development và 14,73% D2; Nominal−Greedy matched coverage dưới F2 là +0,0213 và +0,0219 điểm phần trăm. July–September đã mở nhãn trước V4 nên các số này là post-hoc robustness, không phải holdout mới. Nguồn số liệu May: §4.2 và `may_backtest_20261129_01`; June sau sửa availability: §4.4 và `june_evaluation_20261129_01`; C3b: §4.6 và `c3b_full_20261130_01`; V4: §§4.9–4.10 và [full-grid report](../v4/V4_FULL_GRID_RESULTS_20261207_01.md). Khoảng bootstrap có giới hạn nêu ở §3.4 và §6; không coi đây là đánh giá vận hành hay holdout độc lập đã đăng ký trước.

## 1. Introduction / Bối cảnh và câu hỏi

Một danh sách theo dõi các vùng pickup được chọn lại theo giờ tạo ra đánh đổi giữa số chuyến quan sát được bao phủ và độ ổn định của danh sách. Nghiên cứu đặt ba câu hỏi: (RQ1) các mô hình dự báo có cải thiện sai số/coverage so với seasonal reference trong các tháng được đánh giá hay không; (RQ2) Cap-2 thay đổi coverage và churn thế nào so với chọn top-10 từng giờ; và (RQ3) MILP theo ngày có tăng realized coverage so với greedy khi dùng cùng khởi tạo và ngân sách thay vùng hay không?

Các đóng góp trong phạm vi evidence là: (i) một backtest mô tả có forecast pickup-zone theo giờ và policy top-K với ràng buộc thay đổi; (ii) đối chiếu greedy và MILP theo ngân sách ghép, trên May và một đợt June sau khi sửa availability; và (iii) kiểm toán nguồn, lịch, solver và bất định để làm rõ mức diễn giải cho kết quả này. Các claim này dựa tương ứng trên protocol/manifest §3.5, bảng §4.2 và §4.4, cùng [claim–evidence matrix](CLAIM_EVIDENCE.md). Đây là đóng góp thực nghiệm theo ngữ cảnh, không phải novelty thuật toán hay chứng minh superiority so với literature.

V4 mở rộng cùng hướng đánh giá thay vì đề xuất thuật toán mới: một lưới K×cap trên F2-R8 và một so sánh forecast-to-decision trên F1-R8-lag14, F2-R8 và F4-R8. Thiết kế, các origin đã xem và giới hạn diễn giải được báo riêng ở §§4.9–4.10. D2 là post-hoc vì nhãn đã được mở trước các run V4.

Từ các kết quả thăm dò, câu hỏi V3 **ứng viên** là: liệu có thể nhận diện trước các thay đổi danh sách có nguy cơ làm giảm lợi ích thực tế, và liệu một lịch có xét bất định có giảm regret trong các trường hợp bất lợi dưới cùng ràng buộc hay không? Đây là câu hỏi hình thành sau khi xem dữ liệu, chưa là RQ xác nhận; chỉ đánh số RQ4 và xác định đóng góp sau khi hoàn thành gate của V3.

Bản thảo thống nhất hai phần của cùng hướng nghiên cứu: kết quả V2 là phần thực nghiệm chính; mục 3.6 và §4.6 trình bày mở rộng V3 có xét bất định và quyết định policy phát triển. Prototype CVaR đã được kiểm thử synthetic; C3 focused bổ sung UAS-Q và so sánh policy trên development May/June. Các kết quả V3 chưa phải xác nhận ngoài mẫu, không chứng minh calibration hoặc novelty, và không được trình bày như đóng góp phương pháp đã thắng.

Không gán đổi vùng thành chi phí tiền, số lần điều xe hay thời gian chờ. Mục tiêu giảm churn 20% và mất không quá 0,10 điểm phần trăm coverage là ngưỡng thực hành hình thành sau pilot, không phải thông số đo từ doanh nghiệp hay kiểm định non-inferiority chính thức.

## 2. Related Work / Công trình liên quan và vị trí của nghiên cứu

### 2.1 Stable top-K and multistage selection

Cohen và cộng sự hình thức hóa đánh đổi giữa độ phù hợp và ổn định, đồng thời đưa ra mở rộng stable top-K giữ lại phần tử của tập hiện tại khi tổn thất fit nhỏ hơn chi phí thay. Formulation offline của họ tối đa tổng trọng số được chọn trừ tổng số lần thay; §5.1 cũng mô tả cách quét ngân sách tổng swap tương đương. Minh họa ISP của bài dùng 144 khoảng 10 phút và K=1.000 (§6). Gupta và cộng sự nghiên cứu duy trì cơ sở matroid và matching qua nhiều giai đoạn khi chi phí thay đổi, có tính acquisition cost cho phần tử mới. Đây là các tiền lệ trực tiếp về chọn tập kích thước cố định và ràng buộc chuyển đổi qua thời gian. Vì vậy, DETOUR không nhận stable top-K hay ngân sách thay tổng thể là đóng góp mới.

### 2.2 Taxi demand and hotspot recommendation

Huang và cộng sự dự báo nhu cầu/cung pickup và drop-off theo khoảng 10 phút cho năm nhà cung cấp ở NYC, sau đó gợi ý một địa điểm dựa trên chênh lệch cung–cầu, ưu tiên nhà cung cấp và khoảng cách tới vị trí hiện tại của tài xế (accepted manuscript §3, Algorithms 1–2; §§4.1–4.4). Đây là bối cảnh mobility gần với nghiên cứu này, nhưng hành động là gợi ý vị trí riêng cho tài xế; họ không dùng danh sách top-10 pickup quan sát theo giờ như DETOUR, và Algorithm 2 không nêu ngân sách thay đổi theo thời gian. Metric dự báo và các kịch bản của họ không so sánh trực tiếp được với coverage/churn ở đây.

### 2.3 Bất định nhu cầu và quyết định vận hành

Miao và cộng sự nghiên cứu điều phối taxi dưới bất định nhu cầu có cấu trúc không gian–thời gian, dùng tập bất định xây từ dữ liệu và bài toán điều phối luồng xe [12]. Bài toán của họ và lựa chọn danh sách zone theo dõi ở đây có biến quyết định và thông tin đầu vào khác nhau; sự khác nhau đó chưa đủ để chứng minh đóng góp mới về phương pháp. Dự báo bất định theo vùng và sinh scenario có phụ thuộc cũng đã được nghiên cứu trong các bối cảnh khác [13, 14]. Cần tiếp tục đọc đầy đủ các nguồn gần trước khi đánh giá novelty của hướng mở rộng.

### 2.4 Forecast-to-decision evaluation

Elmachtoub và Grigas định nghĩa loss SPO/SPO+ dùng cấu trúc bài toán tối ưu downstream khi huấn luyện mô hình dự báo. DETOUR huấn luyện F3/F4 bằng objective dự báo, rồi tối ưu riêng tổng forecast và đánh giá coverage pickup thực tế. Việc báo cáo kết quả quyết định không biến quy trình đó thành phương pháp huấn luyện decision-focused. Tổng hợp các nguồn này xác lập những bài toán lân cận phù hợp, không tạo cơ sở để tuyên bố “đầu tiên”.

The bounded search process, sources, exact queries and screening limits are documented in [SEARCH_LEDGER.md](SEARCH_LEDGER.md); the feature-by-feature evidence and version notes are in [LITERATURE_MATRIX.md](LITERATURE_MATRIX.md) and [LITERATURE_COMPARISON.csv](LITERATURE_COMPARISON.csv). The search is not an exhaustive systematic review and cannot establish that no prior work combines similar components.

## 3. Methodology / Dữ liệu và phương pháp

### 3.1 Dữ liệu và thời gian

Nguồn là snapshot NYC HVFHV tháng 01–06/2026 qua bộ lọc Silver của dự án. June được chuẩn bị riêng từ Raw với cùng biểu thức lọc, còn Jan–May dùng Silver đã có. Biến đích là số chuyến được ghi nhận sau lọc, không đại diện nhu cầu chưa được đáp ứng. Universe gồm Taxi Zone 1–263. Audit Raw–Silver theo zone–giờ khớp cho cả năm tháng. Có 41.225 ô bằng 0 trong snapshot đã đối soát. Độ đầy đủ của nguồn upstream vẫn chưa xác định.

Timestamp được diễn giải là local-naive America/New_York. Ngày 08/03 chỉ có 23 giờ dân sự. 81 dòng mang timestamp trong giờ không tồn tại 02:00–02:59 được lưu quarantine và loại khỏi panel. Ngày dự báo cần 24 giờ và đủ feature cho tất cả zone. Lag được nối theo cùng giờ dân sự trong các ngày trước.

Mỗi origin là 00:00 địa phương. Snapshot công khai TLC phát hành theo tháng, thường chậm khoảng hai tháng. Backtest do đó giả định một nguồn vận hành nội bộ cung cấp lịch sử trước origin, và chưa chứng minh tính khả thi với lịch phát hành công khai.

### 3.2 Dự báo

F0 lấy cùng giờ ngày trước, F1 lấy cùng giờ tuần trước và F2 lấy trung bình cùng giờ của bốn tuần trước. F3 là Poisson GLR với one-hot zone. F4 là HistGradientBoosting với Poisson loss, dùng zone ID dưới dạng số thứ tự. Các lag được gắn với pickup trước origin. Kiểm toán sau backtest phát hiện lag D-1 dùng một số bản ghi chưa hoàn tất vào origin, ảnh hưởng F0/F3/F4. Apr chọn F2 làm seasonal reference và F4 là ứng viên tốt nhất trong F3–F4 theo WAPE. Sau đó F3/F4 được refit trên Jan–Apr. Forecast May được tạo từng origin, lưu không kèm nhãn, trước khi dựng schedule và chấm kết quả.

### 3.3 Policies and hindsight references

P1 chọn top-10 mỗi giờ. P2 khởi tạo bằng top-10 tại giờ đầu và tối đa thay hai vùng mỗi giờ. P3 dùng điểm trung bình forecast ba giờ nhìn trước và cùng ngân sách ngày. P4 dùng MILP để tối đa tổng forecast của cả ngày, với cùng khởi tạo, cap 2 và tổng ngân sách bằng số vùng thay mới của P2. Bước MILP thứ hai tối thiểu churn trong dung sai mục tiêu 1e-7. P0 chọn một tập top-10 theo tổng dự báo ngày và giữ cố định.

Với tập zone $z\in\mathcal Z$ và chỉ số giờ của từng ngày $t=0,\ldots,23$, điểm dự báo là $w_{z,t}$ và $x_{z,t}\in\{0,1\}$ cho biết zone có được chọn tại giờ đó hay không. Biến $a_{z,t}\in\{0,1\}$ chỉ định nghĩa với $t=1,\ldots,23$ và nhận giá trị 1 khi zone được thêm so với giờ trước; không tính chuyển đổi qua nửa đêm. P4 giải bài toán sau với K = 10 và cap c = 2:

$$
\begin{aligned}
\max_{x,a} \quad & \sum_{t,z}w_{z,t}x_{z,t} \\
\text{s.t.} \quad & \sum_z x_{z,t}=K \quad \forall t, \\
& x_{z,0}=\mathbb{1}[z\in S_0], \\
& a_{z,t}\ge x_{z,t}-x_{z,t-1},\quad a_{z,t}\le x_{z,t},\quad a_{z,t}\le 1-x_{z,t-1}, \\
& \sum_z a_{z,t}\le c \quad \forall t\ge1,\qquad \sum_{t\ge1,z}a_{z,t}\le B.
\end{aligned}
$$

$S_0$ là top-K theo forecast giờ đầu, còn $B$ là số vùng mới mà P2 thêm trong cùng ngày. Bước thứ hai tối thiểu tổng $a_{z,t}$ khi mục tiêu forecast được giữ trong dung sai tuyệt đối $10^{-7}$. Hai bước đều cần đạt optimal để gọi kết quả là nghiệm lexicographic. P2 là một nghiệm khả thi của bài toán này theo cùng forecast và ràng buộc; vì vậy P4 tối ưu không kém P2 về mục tiêu **dự báo**, trong dung sai solver.

O1 là top-10 theo nhãn thực tế từng giờ, không bị giới hạn churn. O2 dùng nhãn thực tế và giải cùng bài toán ràng buộc như P2/P4. Oracle chỉ dùng trong đánh giá. Với $y_{z,t}$ là số chuyến thực tế, coverage pooled và churn của một policy được tính:

$$
\text{Coverage}=\frac{\sum_{t,z}y_{z,t}x_{z,t}}{\sum_{t,z}y_{z,t}},\qquad
\text{Churn}=\sum_{t\ge1}|S_t\setminus S_{t-1}|.
$$

Coverage là tỷ lệ tổng pickup quan sát được trong tháng rơi vào một vùng được chọn; churn là số vùng mới được thêm giữa hai giờ kế tiếp (tính lại từ đầu mỗi ngày). Vì vậy churn đo thay đổi danh sách, không phải số xe hay chi phí vận hành. Hiệu số coverage được báo bằng điểm phần trăm. Regret có ràng buộc là coverage của O2 trừ coverage policy khi hai lịch cùng init, cap và budget. Khoảng cách tới O1 là một đại lượng khác vì O1 không chịu các ràng buộc đó.

### 3.4 Phân tích thống kê

So sánh chính dùng cùng ngày và cùng forecast. Khoảng tin cậy 95% tính bằng 10.000 lần bootstrap ghép cặp theo block bảy ngày liên tiếp, seed 20261129, tính lại tỷ lệ pooled. May có 25 block hợp lệ. Với một tháng test, khoảng tin cậy có độ bất định và không bao quát các tháng hay thành phố khác. Đây không phải thiết kế non-inferiority chính thức.

### 3.5 Experimental Setup / Thiết lập thực nghiệm và vai trò bằng chứng

Jan–Mar được dùng phát triển, April là validation, May là tháng đánh giá đầu tiên, còn June là lần đánh giá sau khi sửa quy tắc thời điểm hoàn tất của lag D−1. F2 là reference dự báo chính cho kết quả policy; F4 là phân tích phụ. Điểm May F0/F3/F4 với lag D−1 được giữ làm kết quả hồi cứu vì có bản ghi chưa hoàn tất tại origin. Protocol June được khóa sau khi đã xem May, nên đây là đánh giá theo thời gian sau điều chỉnh chứ không phải holdout độc lập đăng ký trước. Ablation A+B+C trên April chạy sau June và chỉ mang tính thăm dò. `PROTOCOL_HISTORY.md` ghi chronology và hash.

Phần kết quả phân biệt số đo mô tả, ước lượng có khoảng theo mục 3.4, phát biểu solver về objective dự báo và phân tích hậu kiểm/oracle. Các chẩn đoán temporal bootstrap ở mục 4.6 là phép phân tích khác, không được dùng làm bằng chứng xác nhận.

### 3.6 Mở rộng có xét bất định — formulation, prototype và phát triển policy

Kết quả ở mục 4 đặt ra câu hỏi tiếp theo: liệu thông tin về sai số dự báo có giúp lập lịch hotspot ổn định hơn trong các trường hợp dự báo sai? Các phân tích development đã kiểm tra residual ngoài mẫu theo zone/giờ, scenario dependence, biến động quanh top-K và realized gain khi thay vùng; các dấu hiệu này được dùng để hình thành heuristic UAS-Q rồi so sánh trong C3 focused. Vì thiết kế được phát triển trên May/June đã xem, kết quả chỉ mô tả development, chưa xác nhận cấu trúc phụ thuộc ổn định ngoài mẫu hoặc hiệu quả của phương pháp.

Residual được định nghĩa là $e_{z,t}=y_{z,t}-\hat y_{z,t}$. Tại mỗi forecast origin, chỉ residual từ các forecast ngoài mẫu và nhãn đã sẵn có trước origin mới được dùng để tạo kịch bản. Quy tắc hoàn tất chuyến và giả định về thời điểm feed đến hệ thống cần được ghi cùng provenance. Forecast May F0/F3/F4 bản gốc có leakage D−1 nên không dùng làm residual hợp lệ để hiệu chỉnh. May và June đã được xem; với phần mở rộng, cả hai là dữ liệu phát triển hoặc khám phá.

**UAS-SD — heuristic chuẩn hóa theo độ lệch chuẩn.** Với vùng $i$ đang chọn và ứng viên $j$, điểm sàng lọc dựa trên margin dự báo chia cho độ lệch chuẩn residual difference. Điểm này không tự nó là xác suất thay vùng thành công. Phiên bản development được đưa vào ma trận C3b; kết quả được báo như comparator đã xem, không phải validation độc lập hoặc ngưỡng đã hiệu chuẩn.

**UAS-Q — heuristic theo quantile sai số chênh lệch.** Với cặp thay thế $i\rightarrow j$ tại giờ $t$, $\widehat\Delta_{ij,t}=\hat y_{j,t}-\hat y_{i,t}$, $\Delta_{ij,t}=y_{j,t}-y_{i,t}$ và $e_{z,t}=y_{z,t}-\hat y_{z,t}$, ta có đẳng thức $\Delta_{ij,t}=\widehat\Delta_{ij,t}+(e_{j,t}-e_{i,t})$. Prototype C3 dùng điểm

$$
G^*_{ij,t}=\widehat\Delta_{ij,t}+Q_{0.20}(e_{j,t}-e_{i,t}),
$$

trong đó $Q_{0.20}$ là quantile thực nghiệm tuyến tính của 28 residual difference đủ điều kiện theo R8, đúng giờ và đúng cặp zone; prototype không pool residual qua các cặp. Các cặp được xét theo forecast margin giảm dần; chỉ đổi khi $G^*>0$, còn ngân sách và thỏa $K=10$, khởi tạo cố định, cap 2/giờ, daily budget ghép với P2. Nếu thiếu 28 mẫu hoặc giá trị không hữu hạn thì không đổi. Alpha, cửa sổ residual và quy tắc nhiều swap được đánh giá trên May/June đã xem, nên đây là prototype phát triển, không phải protocol tiền đăng ký, calibration hay bảo đảm gain thực tế dương. Kết quả 148/672 và 153/645 ở mục 4.6 chỉ là động cơ ban đầu, không phải nhãn trực tiếp cho từng cặp.

**DETOUR-RC — tối ưu scenario với coverage-CVaR, ứng viên.** Cho $x$ là lịch thỏa cùng K, initialization, hourly cap và daily budget của mục 3.3. Một scenario có thể được xây từ forecast và residual lịch sử, nhưng cần kiểm tra calibration và ảnh hưởng việc đưa số âm về 0. Với xác suất scenario $p_s$, $\sum_s p_s=1$, và tổng số chuyến scenario $D_s>0$ cố định theo scenario, định nghĩa $C_s(x)=\sum_{t,z} y_{s,z,t}x_{z,t}/D_s$. Khi $\alpha$ là xác suất phần đuôi thấp, $0<\alpha\le1$, lower-tail CVaR của coverage là:

$$
L_\alpha(x)=\max_{\eta}\left\{\eta-\frac{1}{\alpha}\sum_s p_s\max(\eta-C_s(x),0)\right\}.
$$

Mục tiêu ứng viên là $\max_x (1-\lambda)\sum_s p_s C_s(x)+\lambda L_\alpha(x)$ với $0\le\lambda\le1$. Phải quy định trước cách xử lý scenario có $D_s=0$. Prototype MILP đã tuyến tính hóa biểu thức đuôi và kiểm trên các fixture vét cạn; pilot Coverage-CVaR NYC được báo riêng ở §4.6. Tối ưu trên scenarios không đảm bảo coverage thực tế tốt hơn. Đây là quyết định day-ahead chung cho các scenario; không mô tả là multistage recourse.

**DETOUR-RR — ứng viên risk-aware theo regret.** Với feasible set $\mathcal X$ cố định theo thông tin trước origin và chung cho mọi scenario, bao gồm cùng $K$, initialization, cap và budget, đặt $C_s^*=\max_{u\in\mathcal X} C_s(u)$ và $R_s(x)=C_s^*-C_s(x)$. Oracle ở đây là nghiệm tốt nhất **trong scenario mô phỏng**, không dùng nhãn thực tế tương lai; phải báo solver status/gap và xử lý scenario không giải được tối ưu. Với $\alpha\in(0,1]$ là *tỷ lệ xác suất đuôi xấu*, ứng viên đối chiếu là

$$
\min_{x\in\mathcal X}(1-\lambda)\sum_s p_sR_s(x)+\lambda\min_{\eta}\left\{\eta+\frac{1}{\alpha}\sum_s p_s\max(R_s(x)-\eta,0)\right\}.
$$

Prototype regret-CVaR được kiểm bằng fixture synthetic; chưa chạy policy regret-CVaR trên hai ngày NYC. Đây là upper-tail CVaR của regret; với phân phối rời rạc có hòa ở ngưỡng cần dùng định nghĩa tối ưu trên thay vì mặc định trung bình một số lượng scenario nguyên. Khi $\lambda=0$ và các $C_s^*$ là hằng số độc lập với $x$ trên cùng feasible set, tối thiểu expected regret tương đương tối đa expected coverage. Khi thêm tail risk, regret-CVaR và lower-tail coverage-CVaR không nhất thiết có cùng nghiệm vì các $C_s^*$ có thể khác giữa scenarios. Sự khác nhau này là động cơ để so sánh, không phải bằng chứng về tính mới hay ưu thế. Các scenario phải được đánh giá calibration và tính phụ thuộc trước; chẩn đoán q10–q90 ở mục 4.6 chưa đủ chứng nhận chất lượng joint scenario. Nghiên cứu CVaR-of-regret đã có [11].

Để cô lập hiệu ứng, so nominal MILP tối ưu tổng forecast, MILP tối ưu mean scenario coverage, upper-tail regret-CVaR, lower-tail coverage-CVaR, risk-aware MILP tiêu chuẩn và các phương án ứng viên dưới cùng forecast, K, initialization, cap và budget. Mean scenario coverage có trọng số $1/D_s$ nên không nhất thiết bằng objective tổng forecast của V2 kể cả khi $\lambda=0$. Thiết kế xác nhận cần test brute force trên bài toán nhỏ, kiểm feasibility và solver, đánh giá calibration, ablation phụ thuộc không gian/thời gian, cùng một giai đoạn holdout mới chưa xem sau khi khóa protocol. Nếu không đủ residual hợp lệ hoặc không phân biệt được prior art thì thu hẹp hoặc dừng hướng phương pháp. Trạng thái/gate hiện hành được ghi tại [V7 decision memo](../v7/V7_DECISION_GATE_MEMO.md).

## 4. Results / Kết quả

### 4.1 Sai số và coverage của forecast trên May

| Forecast | MAE chuyến / zone–giờ | WAPE | P1 coverage |
|---|---:|---:|---:|
| F0 | 25,7251 | 23,8653% | 13,3802% |
| F1 | 17,5932 | 16,3213% | 13,9275% |
| F2 | 14,0945 | 13,0755% | 14,1399% |
| F3 | 35,0108 | 32,4797% | 14,0677% |
| F4 | 14,1059 | 13,0862% | 14,1614% |

Các giá trị F0, F3 và F4 là kết quả hồi cứu trước khi phát hiện lag ngày trước dùng thông tin chuyến chưa kết thúc tại origin. Chúng không đủ điều kiện làm so sánh dự báo day-ahead hợp lệ. F1 và F2 chỉ dùng lịch sử từ bảy ngày trở lên theo audit thời điểm hoàn tất chuyến. F0/F3/F4 đã được sửa và kiểm tra tiếp trên June như trình bày ở mục 4.4. Giao thức June được khóa sau khi đã xem May.

### 4.2 Đánh đổi coverage và churn

| Policy | Coverage pooled | Churn tổng |
|---|---:|---:|
| P0 static | 12,9248% | 0 |
| P1 hourly | 14,1399% | 1.381 |
| P2 Cap-2 | 14,1101% | 1.164 |
| P3 Lookahead-3 | 14,0495% | 913 |
| P4 matched | 14,1370% | 1.129 |
| O1 unrestricted | 14,5428% | 1.685 |
| O2 constrained | 14,4888% | 1.161 |

P2 giảm churn 15,71% so với P1, khoảng bootstrap 95% [13,85%; 17,57%]. Mất coverage 0,0298 điểm phần trăm, với khoảng cho P2−P1 là [−0,0440; −0,0186] điểm phần trăm. Ngưỡng giảm churn 20% không đạt trong kết quả này. Churn đầu ngày được đặt bằng 0 nên bảng không bao gồm các thay đổi qua đêm.

P4 cao hơn P2 0,0270 điểm phần trăm coverage, khoảng bootstrap [0,0171; 0,0394]. Các lịch P4 dùng ngân sách không vượt P2 từng ngày, và hai bước MILP của P4 và O2 đều đạt trạng thái optimal trên 31 ngày. O2 cao hơn P4 0,3518 điểm phần trăm. Schedule O2 gốc không được lưu; một lượt audit hậu kiểm đã giải lại oracle và khớp objective từng ngày. Kết quả này mô tả lợi thế trong snapshot và forecast đã chọn, không chứng minh cải thiện vận hành ngoài thực tế.

Biểu đồ [coverage–churn](../../../../data/benchmarks/alternative_pickup_hotspots/may_description_20261129_01/coverage_churn.png) và bảng [phân tầng weekday/weekend và khung giờ](../../../../data/benchmarks/alternative_pickup_hotspots/may_description_20261129_01/descriptive_strata.csv) được sinh từ schedule và panel đã lưu. Phân tầng mang tính mô tả.

### 4.3 Phân bố không gian

Bản đồ [tần suất chọn P2 và P4](../../../../data/benchmarks/alternative_pickup_hotspots/may_spatial_20261129_01/selection_frequency.png) và [chênh lệch tần suất](../../../../data/benchmarks/alternative_pickup_hotspots/may_spatial_20261129_01/selection_difference.png) dùng polygon Taxi Zone và biểu diễn phần trăm giờ được chọn. Chúng không phải bản đồ mật độ chuyến/km² hay bằng chứng về công bằng địa lý. Polygon được đọc với CRS EPSG:2263; kiểm tra kết hợp không phát hiện zone được chọn thiếu ID hình học.

### 4.4 June — đánh giá theo thời gian sau khi sửa lag D-1

Sau khi xem May và phát hiện lỗi thời điểm hoàn tất, mô hình được sửa, cấu hình June được khóa và F3/F4 được huấn luyện lại trên Jan–May. June gồm 30 ngày và 19.774.767 chuyến qua bộ lọc. Forecast từng ngày chỉ đọc lịch sử trước origin. Bộ dữ liệu trước origin vẫn giả định được cung cấp kịp thời. F0/F1/F2 được kiểm toán độc lập trên 189.360 zone–giờ, không có sai lệch. Kiểm toán dữ liệu June không phát hiện chuyến nào còn chưa hoàn tất sau bảy ngày tính từ ngày pickup, và 265.664 chuyến đón trong June có dropoff tại hoặc sau nửa đêm tiếp theo.

| Forecast | MAE chuyến / zone–giờ | WAPE | P1 coverage |
|---|---:|---:|---:|
| F0, lag D-1 đã sửa | 25,3507 | 24,2754% | 13,2603% |
| F1 | 18,2360 | 17,4625% | 13,7558% |
| F2 | 14,4242 | 13,8124% | 14,0273% |
| F3, lag D-1 đã sửa | 33,4614 | 32,0421% | 13,9148% |
| F4, lag D-1 đã sửa | 14,3062 | 13,6994% | 14,0078% |

F4 có WAPE thấp hơn F2 0,113 điểm phần trăm, còn coverage top-10 thấp hơn 0,0195 điểm phần trăm trên tháng này. Đây là số đo mô tả, chưa tính khoảng tin cậy cho chênh lệch giữa hai forecast.

| Policy F2 | Coverage pooled | Churn tổng |
|---|---:|---:|
| P1 hourly | 14,0273% | 1.318 |
| P2 Cap-2 | 14,0190% | 1.087 |
| P4 matched | 14,0314% | 1.066 |
| O1 unrestricted | 14,4527% | 1.620 |
| O2 constrained | 14,3970% | 1.086 |

P2 giảm churn 17,53%, với khoảng bootstrap ghép cặp 95% [16,38%; 19,19%], và coverage P2−P1 là −0,0083 điểm phần trăm [−0,0180; 0,0006]. Ngưỡng giảm churn 20% không đạt. Coverage P4−P2 là +0,0124 điểm phần trăm [−0,0020; 0,0230]. Khoảng này bao gồm 0 nên chưa đủ cơ sở kết luận P4 cải thiện realized coverage trong June. Hai lượt MILP của P4 và O2 đều optimal trên cả 30 ngày. May đã được xem trước khi sửa giao thức, vì vậy June là tháng kiểm tra sau lựa chọn có điều chỉnh dựa trên thông tin của May, không phải bằng chứng cho một giao thức được đăng ký trước toàn bộ nghiên cứu.

Trong phân tích phụ dùng forecast F4 đã sửa, P1 đạt coverage 14,0078% với churn 1.352, P2 đạt 13,9877% với churn 1.101 và P4 đạt 14,0127% với churn 1.080. P2 giảm churn 18,57% so với P1. P4−P2 là +0,0250 điểm phần trăm, khoảng bootstrap block 7 ngày [0,0142; 0,0321]. Đây là so sánh phụ theo từng ngày với forecast F4, chưa có hiệu chỉnh cho nhiều phép so sánh. Mọi lượt giải P4/O2 đều đạt optimal.

[Biểu đồ coverage–churn June](../../../../data/benchmarks/alternative_pickup_hotspots/final_sprint_figures_20261129_04/june_f2_frontier.png), [biểu đồ forest coverage](../../../../data/benchmarks/alternative_pickup_hotspots/final_sprint_figures_20261129_04/paired_effects_forest.png) và [biểu đồ forest giảm churn](../../../../data/benchmarks/alternative_pickup_hotspots/final_sprint_figures_20261129_04/churn_reduction_forest.png) được tạo từ bảng metric đã lưu. Viền đen đánh dấu các điểm không bị chi phối trong số các policy đã thực nghiệm; các điểm không hàm ý kết quả tại các giá trị trung gian. P0 khởi tạo theo tổng forecast cả ngày, các policy theo giờ dùng top-K giờ đầu.

Sensitivity bootstrap dùng block 1, 3 và 7 ngày cho June cho thấy khoảng P4−P2 phụ thuộc độ dài block. Block 1 và 7 ngày chứa 0, còn block 3 ngày cho cận dưới 0,00018 điểm phần trăm. Các khoảng được diễn giải như kiểm tra độ nhạy, với số ngày quan sát có hạn.

### 4.5 Ablation đặc trưng trên April

Sau khi đã xem June, một phân tích thăm dò so sánh F4 dùng A+B với A+B+C trên cùng 51 ngày train và 29 ngày validation April. Nhóm C gồm tổng D-1 của các chuyến đã hoàn tất trước origin và trung bình tổng ngày D-2 đến D-8. WAPE của A+B là 12,5027%, còn A+B+C là 12,5133%. Trên cấu hình và tập so sánh này chưa thấy C cải thiện WAPE. Kết quả hậu kiểm chưa được dùng để chọn lại mô hình hay chấm lại June. Chi tiết nằm trong `context_ablation_20261129_01/metrics.csv` và `config.json`.

### 4.6 Phân tích thăm dò làm cơ sở cho V3

**Phạm vi:** forecast F2 và snapshot May–June đã được xem. Kết quả dưới đây chỉ mô tả dữ liệu đã lưu, không phải holdout V3. Có 195.672 zone–giờ May và 189.360 zone–giờ June ghép được với forecast; kiểm tra metadata không phát hiện feature cutoff từ origin trở về sau. Thời điểm feed thực sự nhận nhãn chưa được xác minh, vì vậy các residual này chưa chứng minh điều kiện point-in-time của một hệ thống vận hành.

Trong schedule P2 đã lưu, số giờ có tổng lượt đón thực tế ở các zone được thêm thấp hơn các zone bị bỏ là 148/672 giờ có thay vùng ở May và 153/645 giờ ở June. Đây là so sánh tổng hai tập trong giờ mục tiêu, không ghép các cặp một–một và không tính giờ không đổi. Nó gợi ý kiểm tra lợi ích dự báo khi chuyển vùng, nhưng không chứng minh heuristic UAS cải thiện kết quả.

Một diagnostic rolling-origin giả định nhãn final ngày D có thể dùng tại 00:00 ngày D+8 (*R8*); giả định này không phải thời điểm nhận feed được đo. Trên cùng 26 origin có đủ cả ba cửa sổ residual F2, khoảng q10–q90 theo zone–giờ đạt coverage mô tả 68,91%, 71,63% và 73,50% tương ứng 14, 21 và 28 ngày lịch sử. Phép so sánh này chưa có khoảng bất định ghép cặp, các ngày đã được xem và không dùng để chọn cửa sổ cuối; khoảng marginal cũng không chứng minh scenario joint được hiệu chuẩn. Kiểm tra logic đã ghi nhận 0 vi phạm cutoff R8 trong 183 mục lịch sử; ba kiểm thử bao gồm thay residual chưa đủ tuổi đều đạt.

Các thống kê tương quan residual ban đầu chỉ mang tính mô tả. Kiểm tra thêm trên dữ liệu AR(1) tổng hợp cho thấy hai biến thể bootstrap temporal có độ bao phủ thấp trong mô phỏng; các khoảng temporal cũ vì thế không được dùng làm bằng chứng xác nhận. Không suy tỷ lệ sai lệch trong mô phỏng sang toàn bộ dữ liệu taxi. Nguồn và protocol: characterization (`v3/CHARACTERIZATION.md`), rolling-origin và bootstrap (`v3/ROLLING_BOOTSTRAP_REPORT.md`), quy tắc availability (`v3/AVAILABILITY_SIMULATION_PROTOCOL.md`) và quyết định gate (`../v7/V7_DECISION_GATE_MEMO.md`).

Một diagnostic scenario riêng được khóa protocol trước khi chạy nhưng vẫn là phân tích retrospective trên May/June đã xem. Với 100 kịch bản và ba seed, joint-day có cell coverage q10–q90 trung bình 74,70–75,02%; daily total nằm trong khoảng 20, 20 và 21 trong 26 origin theo từng seed, nhưng mean daily interval width rất lớn (82.988–85.965 chuyến). Independent-cell đạt 0, 1 và 0/26 ngày với khoảng hẹp hơn (5.250–5.417); zone-shift đạt 1/26 mỗi seed. Sau sửa lỗi aggregation, within-hour group correlation của joint-day là 0,6159–0,6271 so với lịch sử 0,5952; independent-cell gần 0 và zone-shift âm. Kết quả cross-group cũ bị supersede vì lỗi loại giờ. Các tương quan là mô tả, không có kiểm định/CI dependence; cao hơn history không xác nhận calibration. Ba seed không phải ngày đánh giá độc lập. Kết quả không chứng minh phương pháp tốt hơn. Tám metric interval lõi được replay độc lập cho seed đầu: 624/624 so sánh khớp. R8 vẫn là giả định, không phải feed receipt đã đo. Chi tiết metrics, seed ranges, hashes và giới hạn ở báo cáo scenario quality (`v3/CHANG_C_SCENARIO_QUALITY_REPORT.md`), protocol đã sửa (`v3/SCENARIO_QUALITY_PROTOCOL_20261129_03.md`) và [manifest scenario cũ](../../../../data/benchmarks/alternative_pickup_hotspots/v3/scenario_quality_audit_20261129_02/manifest.json).

Một R8 development run sau đó tạo lại forecast/residual theo lags D−14/21/28/35, dùng cùng simulated availability rule. Run này vẫn trên May/June đã xem. Trên 61 origin với 28 residual days, ba scenario methods × ba seeds tạo 549 records. Joint-day clipped cell coverage trung bình là 72,76%, còn daily-total coverage 69,95% với khoảng daily interval trung bình 79.356 chuyến; independent-cell và zone-shift có aggregate metrics thấp hơn nhiều. Trên sensitivity 7 origin, scale21 làm cell interval hẹp hơn (40,80 xuống 36,32) nhưng cell coverage giảm (74,32% xuống 66,34%) và cell CRPS/normalized energy score xấu hơn. Implementation replay riêng khớp 9.120/9.120 interval comparisons, sai số tối đa `4,88×10⁻⁸`; không bao gồm energy score, CRPS, correlation hay toàn bộ scenario-generation pipeline, và không phải external audit. Trong joint-day summaries, clipping tăng mean daily total khoảng 624 pickups, giảm SD khoảng 254 và interval width từ khoảng 80.413 xuống 79.356; cell coverage thay đổi không đáng kể ở độ chính xác báo cáo. Dependence chỉ được tính sau clipping nên chưa có so sánh raw–clipped cho dependence. Những kết quả này là diagnostics mô tả, không xác nhận calibration hoặc adequacy cho policy.

Engineering smoke tại 15/05 tạo tám lịch và được audit nội bộ; expansion ban đầu dừng ở 01/05 do MIP gap vượt tolerance. Đây là kết quả lịch sử và vẫn được giữ nguyên. Sprint C3 focused sau đó chạy so sánh policy trên 61 origin May/June (488 policy-origin rows), với 183 certificate rows cho nominal, mean-scenario và oracle. C1 còn PARTIAL; C2 PASS cho synthetic/development integration; C3a NO-GO để dùng joint-day làm phương pháp scenario chính; C3b là conditional development validation. Stage D1 đã freeze và D2 hoàn thành ở descriptive mode. Chi tiết D2 tại [báo cáo kết quả](../v3/STAGE_D2_RESULTS.md), [tổng hợp D3](../v3/STAGE_D3_SYNTHESIS.md) và điểm đọc hiện hành (`../v7/V7_DECISION_GATE_MEMO.md`); các closure cũ là snapshot lịch sử.

**Chẩn đoán scenario quanh Top-10.** Với forecast F2-R8, 28 ngày residual đủ điều kiện, 100 scenario và ba seed, chấm CRPS chênh pickup của 9 cặp zone hạng 8–10 so với 11–13 cho mỗi giờ, rồi gộp theo ngày. Trên 61 ngày May/June đã xem, joint-day đạt CRPS trung bình 35,09 so với 34,95 của independent-cell; joint-day thấp hơn ở 26/61 ngày. Joint-day có coverage q10–q90 tổng ngày 69,95% với độ rộng trung bình 79.356 pickup, so với 8,74% và 4.965 của independent-cell. Khoảng rộng và mức coverage phải được đọc cùng nhau; điểm chính không cho thấy lợi thế của joint-day và không chứng nhận independent-cell calibrated hay policy nào tốt hơn. Seeds không phải ngày độc lập; CRPS mới chưa được replay độc lập. Nguồn: [protocol và kết quả](../v3/SCENARIO_GATE_DECISION.md), `r8_boundary_20261130_01/{manifest.json,summary.csv,paired_boundary_crps.csv}`.

**Hindsight oracle hậu nghiệm trên hai ngày pilot.** Oracle tối đa pickup thực tế với cùng K=10, initialization, cap=2 và daily budget của từng lịch constrained; chỉ dùng nhãn sau khi lịch đã lưu. Ngày 11/05 oracle đạt 88.416/586.257 pickup, ngày 21/05 đạt 96.320/690.424; primary và tie-break đều được solver báo status 0 và gap 0. Audit feasibility và 14 coverage policy khớp audit đã lưu. Regret là oracle coverage trừ policy coverage, đơn vị điểm phần trăm; hourly top-K bị loại vì feasible set khác.

| Policy constrained | 11/05 regret (điểm %) | 21/05 regret (điểm %) |
|---|---:|---:|
| Greedy cap-2 | 0,3908 | 0,5683 |
| Lookahead-3 | 0,4246 | 0,5492 |
| Nominal MILP | 0,3691 | 0,5752 |
| Mean scenario raw28 | 0,2917 | 0,5563 |
| Coverage-CVaR raw28 | 0,2779 | 0,5668 |
| Mean scenario scale21 | 0,2965 | 0,5410 |
| Coverage-CVaR scale21 | 0,2978 | 0,5518 |

Nguồn: `r8_hindsight_oracle_20261130_01/{manifest.json,constrained_regret.csv,coverage_crosscheck.json}`. Đây là hai ngày development đã xem, R8 mô phỏng; chứng chỉ số và audit nội bộ không phải review toán độc lập. Không dùng bảng để chọn policy cho holdout hoặc tuyên bố superiority.

**So sánh policy trên development — C3b focused.** Run `c3b_full_20261130_01` đánh giá 61 origin May/June đã xem, với 488 dòng policy–origin. Nominal MILP đạt coverage 14,08013%, churn 36,197 và regret trung bình 0,372437 điểm phần trăm; Greedy Cap-2 đạt 14,05879%, 37,082 và 0,393782. Chênh lệch coverage ghép cặp Nominal−Greedy là +0,021345 điểm phần trăm; 46/61 origin có chênh lệch dương và khoảng bootstrap ghép cặp trong báo cáo ablation nằm phía trên 0. Đây là kết quả development sau khi đã xem May/June, không phải bằng chứng hiệu quả ngoài mẫu.

UAS-Q đạt coverage 14,01679%, churn 28,754, regret trung bình 0,435781 điểm phần trăm và tỷ lệ negative-gain 11,618%. Các số này đã được sửa theo audit hourly-cap: so với Nominal MILP, UAS-Q giảm churn 7,443 additions và negative-gain 13,828 điểm phần trăm, nhưng coverage thấp hơn 0,063344 điểm và regret cao hơn 0,063344 điểm. Vì vậy Nominal MILP/P4 vẫn là primary development method (phương pháp V2 đã có) và UAS-Q là comparator thận trọng về churn/negative-gain, không phải winner. Fixed gain10 là comparator đơn giản; sau cap correction, coverage trung bình thấp hơn Greedy 0,001898 điểm phần trăm và khoảng ghép cặp chứa 0. Kết quả chi tiết và audit: [C3B_FULL_DEVELOPMENT_REPORT.md](../v3/C3B_FULL_DEVELOPMENT_REPORT.md), [C3B_MATCHED_ABLATION.md](../v3/C3B_MATCHED_ABLATION.md), METHOD_SELECTION_FINAL.md (`v3/METHOD_SELECTION_FINAL.md`), UAS_Q_VERIFICATION.md (`v3/UAS_Q_VERIFICATION.md`).

### 4.7 Locked descriptive evaluation — July–September

Theo protocol đã freeze, lịch được tạo và commit trước khi evaluator đọc target. Gồm 92/92 ngày lịch (31 ngày tháng 7, 31 ngày tháng 8, 30 ngày tháng 9), bốn policy mỗi ngày và chung mẫu số 59.409.097 pickup. Không có ngày bị loại. Nominal MILP đạt pooled coverage 14,0587% (8.352.147 lượt); Greedy Cap-2 đạt 14,0363% (8.338.833 lượt). Primary difference là +0,02241 điểm phần trăm, tương ứng +13.314 pickup quan sát được bao phủ. Chênh lệch theo ngày dương 71 ngày và âm 21 ngày; khoảng quan sát của chênh lệch paired là −0,05699 đến +0,11053 điểm phần trăm. Không thực hiện kiểm định ưu thế theo chế độ đã đăng ký.

| Policy | Pooled coverage | Churn trung vị/ngày | Negative-gain giờ | Regret trung vị (pp) | Runtime trung vị/ngày |
|---|---:|---:|---:|---:|---:|
| Nominal MILP | 14,0587% | 37 | 542/2.116 | 0,3743 | 0,904 s |
| Greedy Cap-2 | 14,0363% | 38 | 487/2.116 | 0,3833 | 0,002 s |
| UAS-Q | 13,9469% | 27 | 243/2.116 | 0,4563 | 0,860 s |
| Fixed gain10 | 14,0355% | 33 | 398/2.116 | 0,3832 | 0,009 s |

92/92 constrained hindsight oracle được solver chứng nhận; regret là đối chiếu hậu nghiệm với lịch biết nhu cầu thực tế trong cùng feasible set, không phải baseline khả thi trước kỳ. Nominal có pooled coverage cao nhất và median regret thấp nhất trong bốn phương án, nhưng chênh lệch coverage gộp với Greedy nhỏ (+0,02241 pp, +13.314 pickups; trung bình +144,7 covered pickups/ngày), dấu chênh theo từng ngày không đồng nhất (71/92 dương, 21/92 âm), và Nominal có nhiều negative-gain hours hơn Greedy. UAS-Q giảm churn và negative-gain nhưng coverage thấp hơn; Fixed gain10 có coverage gần Greedy với churn trung vị thấp hơn. Không có policy thắng trên mọi metric. Kết quả và provenance đầy đủ ở [STAGE_D2_RESULTS.md](../v3/STAGE_D2_RESULTS.md); interpretation ở [STAGE_D3_SYNTHESIS.md](../v3/STAGE_D3_SYNTHESIS.md).

### 4.8 Post-hoc D2 robustness diagnostics

Sau khi D2 đã được chấm, một phân tích hậu kiểm đã tái lập chính xác 368/368 dòng policy–ngày từ panel và lịch đã commit, rồi chia 92 ngày thành 12 khối liên tiếp 7 ngày và một khối cuối 8 ngày. Chênh lệch pooled coverage Nominal−Greedy dương ở 13/13 khối, dù chỉ 71/92 chênh lệch theo ngày dương. Exact sign-flip diagnostic cho 13 khối cho p=0,00024 (Holm-adjusted p=0,00293 trên 12 outcome–contrast checks); moving-block bootstrap với độ dài 2 và 3 khối cho percentile 95% intervals lần lượt [0,01787; 0,02734] và [0,01790; 0,02690] điểm phần trăm. Đây là phân tích post-hoc trên cùng kỳ đã mở nhãn; D2 protocol vẫn là descriptive, nên các p-value/interval này không được diễn giải thành kiểm định xác nhận hay statistical superiority. Các giả định đổi dấu/khối cũng không chứng minh 13 khối độc lập.

Ngày Independence Day 04/07 có chênh lệch Nominal−Greedy +626 pickups (+0,09877 pp), còn Labor Day 07/09 là −318 pickups (−0,05699 pp). Khi bỏ hai cửa sổ cuối tuần ba ngày đã định trước (03–05/07 và 05–07/09), chênh lệch pooled là +0,02151 pp trên 86 ngày, gần kết quả toàn kỳ. Các cửa sổ nhỏ chỉ mang tính mô tả. Theo quy tắc core đã khóa ở 90% số giờ trong lịch Greedy Cap-2, chỉ zone 61 là core (2.130/2.208 giờ); Nominal−Greedy đóng góp +0,01052 pp ở core và +0,01189 pp ở các zone non-core. Non-core ở đây là cách phân lớp lịch chọn, không phải hạng dự báo 8–13.

Nominal MILP bao phủ thêm 13.314 pickups so với Greedy trong khi khoảng cách tới constrained hindsight oracle là 264.862 pickups; tỷ lệ thu hẹp khoảng cách gộp là 5,03%. Moving-block bootstrap hậu kiểm cho percentile intervals 4,13–5,95% (độ dài 2 khối) và 4,18–5,94% (độ dài 3 khối). Tỷ lệ này là mô tả hindsight trong feasible set của D2, không phải phần lợi ích vận hành có thể đạt. Protocol, mã, figure, hash và bảng đầy đủ được lưu tại [báo cáo diagnostic D2](../../../../data/benchmarks/alternative_pickup_hotspots/v4/d2_diagnostics_20261207_01/D2_DIAGNOSTICS_REPORT.md).

### 4.9 V4 3A — lưới K×cap trên F2-R8

Lưới 3A chạy đủ 9 cấu hình trên 61 origin May–June development và lặp lại trên 92 origin July–September đã mở nhãn. Mỗi cấu hình có lịch Greedy và Nominal MILP; tại K=10 có thêm UAS-Q. 549/549 solver run development và 828/828 D2 solver run của Nominal MILP được chứng nhận; 3.213/3.213 dòng metric là `OK`, không loại target.

Mẫu hình mô tả ở cả hai kỳ là lợi thế coverage của Nominal so với Greedy lớn hơn tại cap 1, giảm ở cap 2 và gần 0 ở cap 3. Với K=10, cap 2, paired mean Nominal−Greedy là +0,0213 pp trong development (median +0,0201; min–max −0,1131 đến +0,1427; 46/61 origin dương) và +0,0219 pp trên D2 (median +0,0191; min–max −0,0570 đến +0,1105; 71/92 dương). Đây là mô tả theo origin, không phải khoảng bất định hay kiểm định sau điều chỉnh đa so sánh.

UAS-Q giảm churn trung bình nhưng không tăng coverage so với Greedy cap tương ứng. Tại K=10/cap 2, churn trung bình là 28,75 so với 37,08 ở development và 27,15 so với 36,47 trên D2; coverage mean thấp hơn lần lượt 0,0420 và 0,0882 pp. Kiểm tra frontier bằng churn nguyên chính xác chỉ có 7/549 development và 11/828 D2 cặp UAS-Q–Greedy trùng churn; không có cặp exact-match ở cùng cap 2 hoặc cap 3. Do đó không kết luận UAS-Q nằm ngoài đường cong Greedy Cap 1–3 ở mức churn tương đương.

### 4.10 V4 3B — sai số forecast và regret dưới ngân sách ghép

3B giữ cùng K=10, cap=2, khởi tạo top-10 F2-R8, daily budget của Greedy F2 và tập zone–giờ cho F1-R8-lag14, F2-R8, F4-R8. Tất cả 61 development và 92 D2 origin đều có ba forecast khả dụng. Mọi hindsight oracle được chứng nhận (61/61, 92/92); 918/918 policy metric rows là `OK`, không loại target.

Mean global WAPE của F1/F2/F4 lần lượt là 16,50%/13,72%/14,02% trên development và 17,15%/14,73%/14,78% trên D2. Boundary-rank WAPE tương ứng là 16,11%/13,33%/13,38% và 16,31%/14,20%/14,06%. F2 có mean global WAPE thấp nhất ở cả hai kỳ; F4 gần F2 và không tốt hơn nhất quán. D2 có boundary WAPE của F4 thấp hơn F2 0,143 pp nhưng global WAPE cao hơn 0,051 pp.

Nominal−Greedy mean coverage theo F1/F2/F4 lần lượt là +0,0876/+0,0213/+0,0270 pp ở development và +0,1232/+0,0219/+0,0219 pp ở D2. Các chênh lệch theo origin có cả dấu dương và âm. Mean constrained regret của Nominal thấp hơn Greedy với F2 (0,3724 so với 0,3938 pp development; 0,4250 so với 0,4470 pp D2) và F4 (0,3887 so với 0,4157; 0,4305 so với 0,4525), nhưng Nominal có tỷ lệ negative-gain hourly transitions cao hơn ở F2/F4. Kết quả vì vậy là một đánh đổi, không phải thắng đồng nhất; regret dùng hindsight oracle chỉ là khoảng cách hậu nghiệm trong cùng feasible set.

Số median, min–max từng origin, regret tail, churn, negative-gain magnitude, runtime, solver diagnostics và hashes được lưu trong [V4 full-grid report](../v4/V4_FULL_GRID_RESULTS_20261207_01.md) và các bảng dẫn từ đó. July–September chỉ là post-hoc robustness; các phân tích không nâng cấp D2 thành independent validation.

## 5. Discussion / Thảo luận

Mục tiêu ổn định phụ thuộc mức cap và phương pháp lập lịch. Với forecast F2 trong May, P4 tận dụng cùng ngân sách được suy từ P2 để tăng coverage thực tế. Lợi thế đó không tự động xuất hiện khi MILP tối đa forecast, do forecast có sai số. So sánh O2 cho thấy vẫn còn khoảng cách so với quyết định hindsight có cùng ràng buộc.

Thứ hạng theo coverage và sai số forecast không nhất thiết giống nhau: tối ưu tổng dự báo có thể đạt objective dự báo tối ưu mà không cải thiện kết quả thực tế. Khoảng P4−P2 của May dương trong mẫu này, còn khoảng của June F2 chứa 0. Khác biệt đó phù hợp với việc objective forecast khác nhãn quan sát; không xác lập cơ chế nhân quả hay giá trị ngoại suy. Hai tháng đánh giá cần được đọc theo trình tự vì quyết định protocol June được đưa ra sau khi xem May.

Kết quả C3b development và D2 locked descriptive evaluation đều cho thấy đánh đổi phụ thuộc metric: Nominal MILP nhỉnh pooled coverage so với Greedy trong D2, còn UAS-Q giảm churn/negative-gain với coverage thấp hơn. D2 không cho thấy một phương án thắng toàn diện, và không phải kiểm định statistical superiority. R8 là availability assumption mô phỏng; feed timing/completeness chưa xác minh. CVaR và stochastic optimization là công cụ đã có; chỉ kết hợp chúng chưa xác lập đóng góp phương pháp mới. C3a không ủng hộ joint-day làm phương pháp scenario chính theo CRPS/interval score. External expert review vẫn pending.

V4 củng cố cách đọc trade-off, không tạo winner mới: F2 là forecast tham chiếu tốt nhất theo mean global WAPE trong hai giai đoạn, Nominal có lợi thế coverage/regret nhỏ ở F2/F4, nhưng negative-gain transitions vẫn phổ biến và UAS-Q không chứng minh equal-churn advantage. D2 V4 là post-hoc, không independent validation.

## 6. Limitations / Hạn chế

Nguồn dữ liệu là snapshot lịch sử đã lọc. Các giá trị 0 và mẫu số coverage mô tả panel đã lưu, không nhất thiết bao gồm toàn bộ chuyến upstream hay nhu cầu chưa được đáp ứng. Nghiên cứu giả định bản ghi khả dụng tại origin sau khi áp dụng quy tắc hoàn tất; điều này không xác lập feed nội bộ thời gian thực. Lịch phát hành dữ liệu TLC công khai theo tháng và timestamp local-naive không xác minh metadata múi giờ của nhà cung cấp hay tính đầy đủ upstream.

Kết quả gốc May của F0/F3/F4 với D−1 là hồi cứu sau khi audit phát hiện vấn đề. June dùng quy tắc đã sửa nhưng được chọn sau khi đã xem May. Mỗi kỳ đánh giá chỉ bao gồm một tháng; khoảng block-bootstrap phụ thuộc scheme lấy mẫu. So sánh policy F4 là phân tích phụ, chưa hiệu chỉnh đa so sánh. Ablation A+B+C là phân tích thăm dò trên April sau June. Lịch O2 gốc không được lưu; audit dùng lịch replay hậu kiểm.

Bài không đo nhu cầu chưa được đáp ứng, điều xe, thời gian chờ, doanh thu, phản ứng tài xế hay tác động của chính sách thu phí. Churn không phải đại diện cho các kết quả đó. Runner khởi tạo lại danh sách theo top-K của giờ 00:00 và đặt ngân sách riêng từng ngày; do đó churn không tính chuyển tiếp qua nửa đêm (23:00→00:00) và có thể thấp hơn churn trong triển khai liên tục. D2 là kỳ evaluation đã khóa theo repository audit và researcher declaration, nhưng vẫn dùng snapshot và R8 giả định; không xác minh được thời điểm feed bên ngoài được phát hành hoặc độ đầy đủ upstream. Phân tích sign-flip, moving-block, ngày lễ, core/non-core và Oracle-gap trong §4.8 được thực hiện sau khi D2 đã mở nhãn; chúng không thay đổi protocol/gate descriptive và không phải kiểm định xác nhận. C3b vẫn là validation phát triển có điều kiện trên May/June đã xem. Scenario calibration và review chuyên gia độc lập còn thiếu. Tìm kiếm tài liệu là scoping review có giới hạn do một người thực hiện, không phải systematic review; novelty và ưu tiên rộng vẫn chưa được xác minh.

Các lưới V4 dùng chung snapshot, R8 availability giả định và các origin đã xem. So sánh 3A/3B là mô tả, không có practical-significance threshold được đăng ký trước, không có kiểm định xác nhận và không hiệu chỉnh đa so sánh. D2 labels đã được mở trước V4; không dùng như holdout độc lập. WAPE rank-boundary được định nghĩa theo thứ hạng F2, không phải nhãn ranh giới độc lập; regret là hindsight-only. Solver certificate xác nhận tối ưu objective dự báo, không tối ưu realized coverage. V4 không xác minh availability của feed thật hoặc completeness upstream.

## 7. Conclusion / Kết luận

Trong các kỳ được đánh giá, Cap-2 giảm số lần thay danh sách so với top-10 từng giờ nhưng không đạt mục tiêu churn 20% đặt sau pilot. C3b development cho thấy Nominal MILP nhỉnh coverage; D2 locked descriptive evaluation cũng ghi nhận Nominal pooled coverage cao hơn Greedy 0,02241 điểm phần trăm, nhưng chênh lệch theo ngày không đồng nhất và không phải bằng chứng statistical superiority. V4 cho thấy Nominal−Greedy coverage theo K×cap lớn hơn ở cap 1 và gần 0 ở cap 3; F2 có mean global WAPE thấp nhất trong 3B. UAS-Q giảm churn nhưng mean coverage thấp hơn và exact equal-churn support quá ít để gọi là có lợi thế trên Greedy cap frontier. Các kết quả mô tả đánh đổi giữa coverage và tính ổn định, không chứng minh hiệu quả ngoài phạm vi snapshot, vận hành hay nhân quả. D2 V4 là post-hoc, không phải independent validation. C1 còn PARTIAL, C3a không chọn joint-day làm primary, C3b vẫn là conditional development validation. V3/V4 chưa chứng minh novelty và external expert review còn pending. Xem [claim–evidence matrix](CLAIM_EVIDENCE.md), [V4 full-grid report](../v4/V4_FULL_GRID_RESULTS_20261207_01.md), [D2 results](../v3/STAGE_D2_RESULTS.md) và [D3 synthesis](../v3/STAGE_D3_SYNTHESIS.md).

## 8. References / Tài liệu tham khảo

1. Cohen, E., Cormode, G., Duffield, N., & Lund, C. (2016 online; 2017 print). On the Tradeoff between Stability and Fit. *ACM Transactions on Algorithms, 13*(1), Article 7. https://doi.org/10.1145/2963103. Preprint version examined: arXiv:1302.2137v1, §§3, 5.1, 6.
2. Elmachtoub, A. N., & Grigas, P. (2022). Smart “Predict, then Optimize”. *Management Science, 68*(1), 9–26. https://doi.org/10.1287/mnsc.2020.3922. Full-text version examined: arXiv:1710.08005v5.
3. Gupta, A., Talwar, K., & Wieder, U. (2014). Changing Bases: Multistage Optimization for Matroids and Matchings. In *ICALP 2014*, pp. 563–575. https://doi.org/10.1007/978-3-662-43948-7_47. arXiv:1404.3768v1.
4. Huang, H., Suleiman, B., & Yaqub, W. (2022). Hotspots Recommender: Spatio-Temporal Prediction of Ride-Hailing and Taxicab Services. In *Web Information Systems Engineering – WISE 2022*, pp. 81–94. https://doi.org/10.1007/978-3-031-20891-1_7.
5. Naji, Xue, & Li. (2024). A Distributed VMD-BiLSTM Model for Taxi Demand Forecasting with GPS Sensor Data. *Sensors, 24*(20), 6683. https://doi.org/10.3390/s24206683.
6. Tziorvas, G., Theodoropoulos, G., & Theodoridis, Y. (2026). MoDE-Boost (arXiv v1). https://arxiv.org/abs/2602.16573v1.
7. El Mallahi et al. (2026). A Spatio-Temporal Model for Intelligent Vehicle Navigation Using Big Data and SparkML LSTM. *World Electric Vehicle Journal, 17*(1), 54. https://doi.org/10.3390/wevj17010054.
8. Panduman, Ito, & Onizuka. (2026). Flow-Join++. *IPSJ Journal of Information Processing, 34*, 671. https://doi.org/10.2197/ipsjjip.34.671.
9. NYC Taxi and Limousine Commission. TLC Trip Record Data. https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page.


10. Rockafellar, R. T., & Uryasev, S. (2000). Optimization of Conditional Value-at-Risk. *Journal of Risk, 2*(3), 21–41. https://doi.org/10.21314/JOR.2000.038.
11. Mandi, J., Berden, S., Bucarey, V., Dominguez, C., & Guns, T. (2026). Risk-Averse Decision-Focused Learning: Minimizing CVaR of Regret. arXiv preprint. https://arxiv.org/abs/2611.19575. Đưa vào để đối chiếu; chưa tái lập phương pháp.

12. Miao, F., Han, S., Lin, S., et al. (2019). Data-Driven Robust Taxi Dispatch Under Demand Uncertainties. *IEEE Transactions on Control Systems Technology, 27*(1), 175–191. https://doi.org/10.1109/TCST.2017.2766042. Bản tác giả: https://www.georgejpappas.org/wp-content/uploads/2024/04/Paper97.pdf.
13. Li, C., Geng, M., Chen, Y., et al. (2024). Demand forecasting and predictability identification of ride-sourcing via bidirectional spatial-temporal transformer neural processes. *Transportation Research Part C, 158*, 104427. https://doi.org/10.1016/j.trc.2023.104427. Đã xem abstract; chưa kiểm tra toàn văn.
14. Zhou, R., Chen, S., Han, Y., et al. (2024). Probabilistic spatiotemporal scenario generation method for dynamic optimal power flow in distribution networks. *International Journal of Electrical Power & Energy Systems, 155*, 109667. https://doi.org/10.1016/j.ijepes.2023.109667. Đã xem abstract; chưa kiểm tra toàn văn.

Các tài liệu 5–8 và 12–14 là nguồn bối cảnh, không phải baseline hiệu năng trực tiếp. Phạm vi đọc của các nguồn V3 được ghi tại prior-art matrix (`v3/PRIOR_ART_MATRIX.csv`).
