# Báo cáo đọc thử — Alternative Paper V2–V3

**Ngày tổng hợp:** 30/11/2026  

**Mục đích:** Bản đọc liền mạch để xem hướng nghiên cứu, kết quả và giới hạn của Alternative Paper trước khi biên tập thành bản gửi review. Đây là tài liệu tổng hợp từ artifacts hiện có, không phải một lượt thực nghiệm mới.

## 1. Tóm tắt đề tài

Alternative Paper nghiên cứu một quyết định vận hành dạng danh sách: mỗi giờ chọn 10 Taxi Zone có nhiều pickup để theo dõi. Nếu chọn lại độc lập theo từng giờ, danh sách có thể thay đổi liên tục; nếu giữ danh sách ổn định hơn, số pickup được bao phủ có thể giảm. Câu hỏi thực tế là: **có thể giảm mức thay đổi danh sách mà vẫn giữ gần như nguyên tỷ lệ pickup quan sát được hay không?**

Đề tài được chia thành hai lớp bằng chứng. **V2 là phần thực nghiệm chính:** dùng dự báo pickup theo zone–giờ, so sánh lựa chọn top-10 từng giờ với các chính sách có giới hạn thay đổi, rồi đo coverage và churn trên dữ liệu tháng 05 và 06/2026. **V3 là phần phát triển/thăm dò:** khảo sát scenario có phụ thuộc, kiểm thử formulation và chạy so sánh policy đầy đủ trên May/June theo R8 mô phỏng. Sprint C3 focused đã hoàn thành: C3b đạt trạng thái validation phát triển có điều kiện trên 61 origin, nhưng vẫn không phải holdout độc lập; C3a không ủng hộ joint-day làm phương pháp chính và Stage D vẫn NO-GO.

Kết quả đáng chú ý của V2 là giới hạn thay tối đa hai zone mới mỗi giờ giảm churn khoảng 16–18% trong hai tháng đã đo, trong khi coverage thay đổi ít. Một MILP tối ưu tổng forecast có kết quả coverage nhỉnh hơn greedy trên May; trên June khoảng bất định bao gồm 0. Các kết quả này mô tả snapshot lịch sử, không chứng minh hiệu quả điều xe, giảm thời gian chờ hay tác động chính sách.

## 2. Bài toán và cách đo

Đơn vị phân tích là **Taxi Zone × giờ**. Tập zone gồm LocationID 1–263. Tại mỗi giờ, một policy chọn K=10 zone. Hai chỉ số cần phân biệt:

- **Coverage:** tỷ lệ tổng pickup đã quan sát trong tháng rơi vào các zone được chọn ở giờ tương ứng. Đây là coverage của dữ liệu pickup đã ghi nhận, không phải tổng nhu cầu chưa được đáp ứng.
- **Churn:** tổng số zone mới được thêm vào danh sách giữa hai giờ liên tiếp. Churn đầu mỗi ngày được khởi tạo bằng 0; vì vậy chỉ số không tính thay đổi qua nửa đêm và không phải số xe điều động hay chi phí tiền.

Chính sách P1 chọn top-10 theo dự báo riêng ở từng giờ. P2 bắt đầu từ top-10 giờ đầu và giới hạn tối đa hai zone mới mỗi giờ (Cap-2). P3 dùng dự báo nhìn trước ba giờ cùng giới hạn thay đổi. P4 dùng MILP để tối đa tổng dự báo trong ngày với cùng khởi tạo, giới hạn mỗi giờ và ngân sách tổng số zone mới của P2. O1 là đối chứng hindsight không giới hạn churn; O2 là hindsight tối ưu dưới ràng buộc tương ứng. O1/O2 dùng nhãn thực tế tương lai nên chỉ là mốc đánh giá, không phải policy có thể triển khai.

Coverage gộp được tính bằng tổng pickup tại các zone được chọn chia tổng pickup của kỳ. Chênh lệch coverage được trình bày bằng **điểm phần trăm**. Khoảng bất định trong các so sánh chính được bootstrap ghép cặp theo ngày; đây là mô tả bất định trên số ngày quan sát được, không phải kiểm định xác nhận đăng ký trước.

### 2.1 Công thức và ký hiệu chính

Gọi `y[z,t]` là số pickup quan sát được tại zone `z`, giờ `t`; `w[z,t]` là forecast; `x[z,t] ∈ {0,1}` cho biết zone được chọn; `S_t` là tập zone được chọn ở giờ `t`. Coverage dùng nhãn quan sát để chấm lịch đã tạo, không phải nhu cầu chưa phục vụ.

**Sai số forecast:** với `N` cặp zone–giờ đủ điều kiện, `fᵢ` là forecast và `yᵢ` là pickup quan sát. MAE đo sai số tuyệt đối trung bình; WAPE chuẩn hóa tổng sai số tuyệt đối theo tổng pickup quan sát.

$$
MAE = (1/N) Σᵢ |yᵢ − fᵢ|;  WAPE = 100 · Σᵢ |yᵢ − fᵢ| / Σᵢ yᵢ
$$

Với `M` scenario dự báo `Xₘ` và giá trị quan sát `y`, CRPS thực nghiệm đo sai số phân phối bằng hai thành phần: khoảng cách scenario–quan sát và hiệu chỉnh độ phân tán giữa các cặp scenario.

$$
CRPS(F,y) = (1/M) Σₘ |Xₘ − y| − (1/(2M²)) ΣₘΣₙ |Xₘ − Xₙ|
$$

Trong phép kiểm tra ranh giới Top-10, `Xₘ` và `y` là chênh lệch pickup có dấu giữa các cặp zone thuộc hạng 8–10 và 11–13. CRPS được lấy trung bình theo 9 cặp, 24 giờ và 3 seed trong từng ngày; đơn vị là pickup/cặp–giờ. Ba seed và các cặp–giờ trong cùng ngày không được xem là các ngày độc lập. Khoảng q10–q90 của tổng pickup ngày được báo riêng bằng độ bao phủ và độ rộng `q₀.₉₀ − q₀.₁₀`; hai chỉ số này không thay thế CRPS ranh giới.

**Coverage pooled (tỷ lệ từ 0 đến 1):**

$$
C = (Σ_t Σ_z y[z,t] · x[z,t]) / (Σ_t Σ_z y[z,t])
$$

**Churn (số zone mới được thêm, tính lại từ đầu mỗi ngày):**

$$
Churn = Σ_{t≥1} Σ_z 1[x[z,t] = 1 ∧ x[z,t−1] = 0] = Σ_{t≥1} |Sₜ∖Sₜ₋₁|
$$

**Nominal MILP/P4:** tối đa tổng forecast, với `K=10`, khởi tạo `S₀`, cap `c=2` zone thêm mỗi giờ và ngân sách ngày `B` khớp với P2/greedy từ cùng forecast. Biến `a[z,t]` đánh dấu zone mới được thêm.

$$
maximize  Σ_t Σ_z w[z,t] · x[z,t]
$$

$$
Σ_z x[z,t] = K;  x[z,0] = 1[z ∈ S₀];  x[z,t], a[z,t] ∈ {0,1}
$$

$$
a[z,t] ≥ x[z,t] − x[z,t−1];  a[z,t] ≤ x[z,t];  a[z,t] ≤ 1 − x[z,t−1]
$$

$$
Σ_z a[z,t] ≤ c (t ≥ 1);  Σ_{t≥1} Σ_z a[z,t] ≤ B
$$

Vì `B` được lấy từ lịch P2 trước khi xem pickup thực tế, các policy constrained được so trên cùng ngân sách theo từng ngày. Hai bước giải của P4 tối ưu forecast trước, rồi tối thiểu churn trong dung sai mục tiêu đã định; điều đó không tối ưu trực tiếp coverage thực tế.

**Regret hậu kiểm có ràng buộc:** `Cᴴ` là coverage của hindsight oracle trên cùng feasible set, còn `Cᴾ` là coverage của policy. Chênh lệch coverage được đổi sang điểm phần trăm.

$$
Regret_pp = 100 · (Cᴴ − Cᴾ)
$$

Oracle này dùng nhãn thực tế sau khi lịch đã được lưu. Nó khác scenario oracle `C*_s`, vốn được tối ưu trên một scenario mô phỏng và không dùng nhãn tương lai tại forecast origin.

**UAS-Q:** với cặp bỏ/thêm `(i,j)` tại giờ `t`, forecast margin cộng quantile thấp của residual difference tạo điểm sàng lọc.

$$
G[i,j,t] = F2[j,t] − F2[i,t] + Q₀.₂₀(e[j,t] − e[i,t])
$$

Prototype dùng quantile thực nghiệm tuyến tính trên 28 residual difference R8-eligible, đúng giờ và đúng cặp zone; chỉ cân nhắc swap khi `G > 0` và vẫn thỏa `K`, cap, init và daily budget. Đây là heuristic phát triển trên May/June đã xem, không phải bảo đảm xác suất swap có lợi.

**Coverage-CVaR và Regret-CVaR theo scenario:** Với `p_s > 0`, `Σ_s p_s = 1`, `D_s = Σ_tΣ_z y[s,z,t] > 0`, và `C_s(x)` là coverage của lịch `x` trong scenario `s`, đặt `α ∈ (0,1]` là khối lượng xác suất ở đuôi (không phải mức tin cậy), `λ ∈ [0,1]` là trọng số rủi ro.

$$
C_s(x) = (Σ_tΣ_z y[s,z,t] · x[z,t]) / D_s;  R_s(x) = C*_s − C_s(x);  C*_s = max_{u∈X} C_s(u)
$$

$$
L-CVaR_α(C) = max_η {η − (1/α) Σ_s p_s · max(η − C_s(x), 0)}
$$

$$
minimize over x:  (1−λ) Σ_s p_s R_s(x) + λ · U-CVaR_α(R)
$$

`U-CVaR_α(R) = min_η {η + (1/α)Σ_s p_s·max(R_s(x)−η,0)}` là rủi ro ở đuôi regret cao; objective coverage-CVaR là `maximize over x: (1−λ)Σ_s p_s C_s(x) + λ·L-CVaR_α(C)`. Khi `λ=0`, tối thiểu expected regret tương đương tối đa expected scenario coverage nếu cùng feasible set `X` được dùng, vì `C*_s` không phụ thuộc vào `x`. Hai formulation được nêu để làm rõ prototype và đối chứng, không phải kết quả đã chọn: Coverage-CVaR chưa chạy full 61-origin; Regret-CVaR còn ở comparator synthetic. Cùng feasible set `X` phải được dùng cho policy và scenario oracle.

## 3. Dữ liệu và giao thức thời gian

Nguồn là snapshot NYC HVFHV từ tháng 01 đến tháng 06/2026 đã qua bộ lọc Silver của project. Dự báo dùng timestamp local-naive; metadata upstream về múi giờ và thời điểm feed thực sự nhận dữ liệu chưa được xác minh. Vì thế nghiên cứu giả định lịch sử cần thiết đã sẵn có trước mỗi mốc dự báo, nhưng chưa chứng minh một feed vận hành thực tế có thể cung cấp dữ liệu đúng thời điểm.

Jan–Mar được dùng phát triển mô hình; April dùng validation và chọn seasonal reference. May là kỳ đánh giá đầu tiên. Sau khi đã xem May, nhóm phát hiện một số lag D−1 dùng bản ghi chưa hoàn tất tại thời điểm dự báo. Quy tắc availability được sửa trước lần chạy June; do June được thiết kế sau khi xem May, **May và June không phải hai holdout độc lập đã đăng ký trước**. Kết quả May của một số cấu hình cũ được giữ lại như lịch sử, nhưng không dùng làm bằng chứng day-ahead hợp lệ sau khi phát hiện lỗi availability.

Các mô hình forecast gồm F0 (cùng giờ ngày trước), F1 (cùng giờ tuần trước), F2 (trung bình cùng giờ của bốn tuần trước), F3 (Poisson GLR) và F4 (HistGradientBoosting với Poisson loss). F2 là seasonal reference được chọn theo validation April. F0/F3/F4 có kết quả May hồi cứu bị ảnh hưởng bởi vấn đề lag D−1; các phiên bản được sửa được kiểm tra trên June, nhưng June vẫn là kỳ sau khi đã xem May.

## 4. Kết quả V2 — phần thực nghiệm chính

### 4.1 Sai số forecast trên May

| Forecast | MAE (chuyến/zone–giờ) | WAPE | P1 coverage |
|---|---:|---:|---:|
| F0 | 25,7251 | 23,8653% | 13,3802% |
| F1 | 17,5932 | 16,3213% | 13,9275% |
| F2 | 14,0945 | 13,0755% | 14,1399% |
| F3 | 35,0108 | 32,4797% | 14,0677% |
| F4 | 14,1059 | 13,0862% | 14,1614% |

Bảng này cần được đọc kèm cảnh báo availability: MAE/WAPE của F0, F3 và F4 là kết quả hồi cứu có vấn đề lag tại May. F2 là seasonal reference được chọn trên April; không nên xem các con số May này như một so sánh forecast hoàn toàn công bằng giữa mọi mô hình.

### 4.2 Đánh đổi coverage–churn trong May

| Policy | Coverage pooled | Churn |
|---|---:|---:|
| P0 — danh sách tĩnh | 12,9248% | 0 |
| P1 — top-10 từng giờ | 14,1399% | 1.381 |
| P2 — Cap-2 | 14,1101% | 1.164 |
| P3 — nhìn trước 3 giờ | 14,0495% | 913 |
| P4 — MILP matched | 14,1370% | 1.129 |
| O1 — hindsight không ràng buộc | 14,5428% | 1.685 |
| O2 — hindsight có ràng buộc | 14,4888% | 1.161 |

So với P1, P2 giảm churn **15,71%** (khoảng bootstrap 95%: 13,85–17,57%) và giảm coverage **0,0298 điểm phần trăm** (P2−P1, khoảng 95%: −0,0440 đến −0,0186 điểm phần trăm). Ngưỡng mục tiêu giảm churn 20% không đạt trong kết quả này.

P4 cao hơn P2 **0,0270 điểm phần trăm** coverage (khoảng bootstrap 95%: 0,0171–0,0394). P4 và P2 có cùng giới hạn cap và ngân sách thay đổi được ghép theo từng ngày. Cách diễn giải đúng là MILP đạt coverage quan sát cao hơn greedy trong mẫu May này dưới cấu hình đã dùng; không thể suy ra lợi thế tổng quát hay hiệu quả ngoài mẫu. O2 cao hơn P4 0,3518 điểm phần trăm nhưng dùng nhãn tương lai để tối ưu, nên chỉ là oracle hindsight.

### 4.3 Kết quả June sau sửa availability

Trên June, F2 đạt MAE 14,4242 chuyến/zone–giờ, WAPE 13,8124% và P1 coverage 14,0273%. Với các policy F2:

| Policy | Coverage pooled | Churn |
|---|---:|---:|
| P1 — top-10 từng giờ | 14,0273% | 1.318 |
| P2 — Cap-2 | 14,0190% | 1.087 |
| P4 — MILP matched | 14,0314% | 1.066 |
| O1 — hindsight không ràng buộc | 14,4527% | 1.620 |
| O2 — hindsight có ràng buộc | 14,3970% | 1.086 |

P2 giảm churn **17,53%** so với P1 (khoảng bootstrap 95%: 16,38–19,19%). Coverage P2−P1 là −0,0083 điểm phần trăm (khoảng 95%: −0,0180 đến 0,0006). P4−P2 là +0,0124 điểm phần trăm (khoảng 95%: −0,0020 đến 0,0230); khoảng này chứa 0, do đó chưa đủ căn cứ kết luận P4 cải thiện coverage realized trong June.

June là đánh giá theo thời gian sau khi sửa điều kiện availability, nhưng protocol được điều chỉnh sau khi May đã được xem. Vì vậy đây là kiểm tra tiếp nối hữu ích, không phải holdout độc lập. Hai tháng cho thấy Cap-2 giảm churn trong các snapshot đã đo; độ lớn giảm churn khác nhau và chưa đạt mục tiêu 20%.

### 4.4 Kết quả phụ

Một ablation April được thực hiện sau khi đã xem June: thêm nhóm đặc trưng C vào A+B cho WAPE 12,5133%, so với 12,5027% của A+B. Trong phép so sánh này chưa thấy C cải thiện WAPE; đây là phân tích thăm dò, không phải căn cứ để chọn lại mô hình và chấm lại June.

Phân tích không gian của May cho biết tần suất các zone được chọn, không phải mật độ chuyến/km², cũng không phải bằng chứng về công bằng địa lý. O2 schedule gốc không được lưu và được giải lại trong một audit hậu kiểm để đối chiếu objective.

## 5. V3 — hướng mở rộng thăm dò

V3 xuất phát từ quan sát rằng trong các giờ có thay zone, tổng pickup của nhóm zone được thêm thấp hơn nhóm bị bỏ ở 148/672 giờ của May và 153/645 giờ của June. Đây là chênh lệch gộp giữa hai tập trong từng giờ, không phải ghép cặp một-một giữa zone; do đó nó chỉ gợi ý câu hỏi về rủi ro khi đổi zone, không chứng minh một quy tắc dự đoán gain.

### 5.1 Scenario quanh ranh giới Top-10

Run R8 dùng forecast F2, 28 ngày residual và 100 scenario dưới giả định R8 mô phỏng availability. Trên 61 ngày May/June đã xem, CRPS cho chênh lệch pickup giữa các cặp zone hạng 8–10 và 11–13 là **35,0867** với joint-day, so với **34,9475** với independent-cell. Joint-day tốt hơn ở 26/61 ngày; chênh paired trung bình joint-day trừ independent-cell là +0,1391 pickup/cặp-giờ. Như vậy metric chính không cho thấy joint-day tốt hơn trên tập development này.

Riêng tổng nhu cầu cả ngày, khoảng q10–q90 của joint-day bao phủ 69,95% ngày với độ rộng trung bình 79.356 chuyến; independent-cell bao phủ 8,74% với độ rộng 4.965 chuyến. Coverage cao hơn đi cùng khoảng rộng hơn rất nhiều. Không kết luận joint-day calibrated hoặc hữu ích hơn cho policy; cũng không kết luận independent-cell calibrated. R8 là quy tắc mô phỏng, không phải receipt timestamp của feed thực tế.

### 5.2 Prototype CVaR và hindsight oracle

Prototype Coverage-CVaR tối đa hóa kết hợp giữa coverage scenario trung bình và CVaR của phần đuôi coverage thấp, trên cùng tập lịch khả thi. Regret-CVaR vẫn là comparator synthetic trong sprint này. UAS-Q đã được triển khai và đưa vào so sánh development ở C3 focused; UAS-SD cũng có trong ma trận policy. Kiểm thử synthetic và tích hợp xác nhận implementation trong phạm vi fixture/run, nhưng không chứng minh tính mới, calibration scenario hay lợi ích policy ngoài mẫu.

Hindsight oracle được chạy cho hai lịch đã lưu ngày 11/05 và 21/05, theo cùng K=10, khởi tạo, giới hạn hai zone mỗi giờ và ngân sách ngày của từng policy constrained. Solver có status tối ưu và gap bằng 0 theo artifact; kiểm tra feasibility và coverage khớp audit đã lưu. Regret (oracle coverage trừ policy coverage, điểm phần trăm) là:

| Policy constrained | 11/05 | 21/05 |
|---|---:|---:|
| Greedy Cap-2 | 0,3908 | 0,5683 |
| Lookahead-3 | 0,4246 | 0,5492 |
| Nominal MILP | 0,3691 | 0,5752 |
| Mean-scenario raw28 | 0,2917 | 0,5563 |
| Coverage-CVaR raw28 | 0,2779 | 0,5668 |
| Mean-scenario scale21 | 0,2965 | 0,5410 |
| Coverage-CVaR scale21 | 0,2978 | 0,5518 |

Đây là hindsight trên hai ngày development đã xem, không phải đánh giá holdout. Hai ngày không đủ để xếp hạng phương pháp. Hourly top-10 không đưa vào bảng regret vì không cùng feasible set với các lịch bị ràng buộc. Solver certificate và audit là bằng chứng số nội bộ, không phải review toán độc lập.

### 5.3 Kết quả policy trên development và quyết định phương pháp sau C3 focused

Run `c3b_full_20261130_01` mở rộng so sánh policy lên 61 origin May/June đã xem, tạo 488 dòng policy–origin. Có 183 dòng certificate cho các solve nominal, mean-scenario và hindsight oracle; chi tiết cấu hình và kiểm tra được lưu trong báo cáo C3b, ablation và manifest run. May/June vẫn là development đã xem dưới quy tắc availability R8 mô phỏng, không phải holdout.

| Policy | Coverage (%) | Churn trung bình | Regret (điểm %) | Negative-gain |
|---|---:|---:|---:|---:|
| Nominal MILP | 14,08013 | 36,197 | 0,372437 | 25,445% |
| Greedy Cap-2 | 14,05879 | 37,082 | 0,393782 | 21,525% |
| Fixed gain10 | 14,07010 | 36,328 | 0,382468 | 19,102% |
| Mean scenario | 14,03978 | 36,508 | 0,412790 | 25,303% |
| UAS-Q | 14,04697 | 31,148 | 0,405604 | 12,616% |
| UAS-SD | 14,01958 | 25,180 | 0,432990 | 5,488% |
| Lookahead | 13,98976 | 29,262 | 0,462810 | 51,604% |

Trong phép so cặp Nominal MILP−Greedy Cap-2, coverage chênh +0,021345 điểm phần trăm, dương ở 46/61 origin; khoảng bootstrap ghép cặp được báo cáo nằm phía trên 0. Churn giảm 0,885 lượt thêm và regret giảm 0,021345 điểm. Đây là khác biệt trong development đã xem, không phải hiệu quả ngoài mẫu.

UAS-Q là comparator theo hướng hạn chế các lần đổi có negative-gain: so với Nominal MILP, churn thấp hơn 5,049 lượt thêm và negative-gain thấp hơn 12,830 điểm phần trăm. Đổi lại, coverage thấp hơn 0,033167 điểm phần trăm và regret cao hơn 0,033167 điểm. Vì vậy UAS-Q không được chọn làm phương pháp thắng; nó biểu hiện một điểm trade-off có thể quan tâm nếu ưu tiên giảm thay đổi.

**Quyết định phương pháp:** Nominal MILP/P4 là phương pháp chính trong development, nhưng đây là nhánh V2 đã có chứ không phải đóng góp mới của V3. UAS-Q được giữ làm comparator; Fixed gain10 là comparator đơn giản. Không chọn UAS-Q, UAS-SD, mean-scenario, lookahead, joint-day hay Coverage-CVaR làm phương pháp thắng/primary dựa trên evidence hiện tại. Xem [báo cáo C3b](v3/C3B_FULL_DEVELOPMENT_REPORT.md), [matched ablation](v3/C3B_MATCHED_ABLATION.md), [quyết định chọn phương pháp](v3/METHOD_SELECTION_FINAL.md), [xác minh UAS-Q](v3/UAS_Q_VERIFICATION.md) và [điểm đọc hiện hành](v3/GAP_DECISION.md).

## 6. Cách diễn giải đóng góp

Điểm có thể trình bày chắc nhất hiện nay là một **đánh giá thực nghiệm theo ngữ cảnh** về đánh đổi giữa coverage pickup quan sát và churn của danh sách top-10, có đối chiếu greedy/MILP dưới ngân sách thay đổi ghép cặp, cùng provenance và kiểm toán. Không nên tự gọi đây là thuật toán stable top-K mới: các nghiên cứu trước đã xem xét tính ổn định hoặc chi phí chuyển đổi của lựa chọn top-K theo thời gian.

V3 cung cấp prototype và các chẩn đoán để hình thành hướng tiếp theo, chứ chưa phải đóng góp đã xác nhận. Đặc biệt, CVaR là công cụ tối ưu hóa đã có; chỉ ghép CVaR với scenario không đủ chứng minh novelty. Việc tìm prior art hiện là bounded search, chưa phải tổng quan hệ thống và chưa đủ để kết luận không có công trình gần.

## 7. Những điều chưa được khẳng định

- Không khẳng định May và June là hai holdout độc lập hoặc June được đăng ký trước toàn bộ nghiên cứu.
- Không khẳng định nguồn snapshot đầy đủ mọi chuyến upstream, đo được nhu cầu chưa phục vụ, hay có feed nội bộ đúng thời điểm.
- Không diễn giải churn thành số xe, chi phí vận hành hay lợi ích tài chính.
- Không khẳng định giảm churn tạo ra tác động nhân quả đến thời gian chờ, doanh thu hoặc hiệu quả giao thông.
- Không nói mô hình dự báo/scenario/policy nào tốt hơn ngoài các tập dữ liệu, protocol và chỉ số cụ thể đã nêu.
- Không tuyên bố novelty, calibration, hiệu quả ngoài mẫu hoặc tính sẵn sàng vận hành của V3.

## 8. Trạng thái hiện tại và bước còn thiếu

| Phần/gate | Trạng thái | Ý nghĩa |
|---|---|---|
| V2 | Kết quả thực nghiệm chính, có giới hạn theo kỳ và protocol | Có thể dùng làm phần kết quả chính của bản thảo; phải giữ rõ vấn đề May và thứ tự thời gian May–June. |
| C1 — formulation/research gap | **PARTIAL** | Cần review toán chuyên môn độc lập và rà soát prior art rộng hơn; chưa claim novelty. |
| C2 — prototype | **PASS, synthetic và development integration** | 39/39 kiểm thử; ba kiểm tra tích hợp NYC cùng residual/future-label checks đạt. Không suy rộng thành quy mô production hay tính đúng đắn solver độc lập. |
| C3a — chất lượng scenario | **NO-GO cho joint-day làm primary; PARTIAL tổng thể** | Trên 61 origin đã xem, joint-day không cải thiện CRPS/interval score; chưa có adequacy threshold có căn cứ và chưa xác nhận calibration. |
| C3b — policy | **CONDITIONAL development validation** | So sánh đầy đủ trên 61 origin/488 policy-origin rows; không phải holdout hay xác nhận ngoài mẫu. Nominal MILP leads development coverage/regret; UAS-Q giảm churn/negative-gain nhưng giảm coverage. |
| Chặng D — kỳ chưa xem | **NO-GO** | Chưa xác minh được kỳ mới chưa xem và chưa freeze protocol trước nhãn. |

Kỳ Jan–Jun trong repository đã được dùng cho phát triển, validation hoặc đánh giá. Các kỳ sau June và lịch sử sử dụng ngoài repository chưa xác minh. Chưa tạo freeze manifest chính thức, không mở/chấm holdout và không chọn policy từ kết quả development.

## 9. Kết luận đọc thử

Alternative Paper có câu chuyện kỹ thuật rõ: top-10 theo giờ tạo churn; Cap-2 giảm churn trong các snapshot đã đo; trên C3b development Nominal MILP có coverage cao nhất và regret trung bình thấp nhất trong các policy constrained được liệt kê, còn UAS-Q đánh đổi một phần coverage để giảm churn và negative-gain. Phần scenario không cho thấy joint-day tốt hơn theo CRPS chính. Các kết quả củng cố phần mô tả đánh đổi và kiểm toán development, nhưng không chứng minh policy mới hiệu quả ngoài mẫu.

Vì vậy, nên định vị bản thảo là **nghiên cứu đánh giá thực nghiệm có kiểm toán, kèm một validation phát triển có điều kiện cho policy**; không phải tuyên bố đã giải quyết tổng quát bài toán chọn hotspot ổn định. Các chặn chính cho claim mạnh hơn vẫn là kỳ thực sự chưa xem, protocol đóng băng trước nhãn, căn cứ thực tế cho ngưỡng scenario và review toán độc lập. C1 vẫn PARTIAL, C3a chưa qua gate primary và Stage D NO-GO.

## Tài liệu nguồn trong repository

- [Bản thảo thống nhất V2–V3](PAPER_DRAFT.md)
- [Ma trận claim–evidence](CLAIM_EVIDENCE.md)
- [Điểm đọc hiện hành và quyết định research gap](v3/GAP_DECISION.md)
- [Quyết định gate scenario](v3/SCENARIO_GATE_DECISION.md)
- [Kế hoạch tổng hợp V2–V3](PLAN_TONG_HOP_V2_V3.md)

