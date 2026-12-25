# Kế Hoạch V8 (Bản 13 — Final G0-Core Ready) · Alt Paper Hướng Tới FCDS (Ba Lan)

> **Chuẩn mực đích:** Xây dựng một bản thảo FCDS chặt chẽ về toán học và trung thực về bằng chứng (mục tiêu biên tập nội bộ **18–22 trang**; giới hạn chính thức của FCDS là **28 trang tạp chí**) theo mạch thống nhất **Structural Tractability (`C1`) $\to$ Decision Regimes (`C2`) $\to$ Conditional Risk-Aware Optimization (`C3`)**.
> **Nguyên tắc sống còn:** **`C1` và `C2` phải tự đứng vững thành một bài báo hoàn chỉnh** *(xác suất Nhánh C — `OpLoss-DRO` không vượt Cửa 2 — là cao, nên kiến trúc bài và RQ mặc định được thiết kế sẵn cho `C1 + C2`)*. **Không thêm thuật toán mới, không thêm dataset mới, không thêm tầng DRO mới** — việc duy nhất bây giờ là chứng minh chặt những gì đã tuyên bố và kiểm toán dứt điểm kết quả cũ.
> **Tách cổng chặn G0:** **G1** (chứng minh `Prop. 2` & solver MCF) **chỉ bị chặn bởi `G0-Core`** (`#1, #2, #10, #11` + kiểm toán mã lõi `#4–#6`); các chốt thuần thực nghiệm (`#3, #7, #8, #9`) nằm trong **`G0-Exp`** và chỉ chặn từ **G2** trở đi ([HOSTILE_REVIEW_V8_B7_SUPPLEMENT.md](v8/HOSTILE_REVIEW_V8_B7_SUPPLEMENT.md)).

---

## 0. Câu hỏi Nghiên cứu theo Nhánh, Phân biệt Ký hiệu Ngân sách & Danh mục Cấm làm

### 0.1. Hai phiên bản Câu hỏi Nghiên cứu (khớp tuyệt đối với nhánh dự phòng)
- **RQ mặc định — Nhánh `C1 + C2` (dùng khi `C3` không vượt đủ 3 cửa; không cần viết lại logic Introduction):**
  > ***"How do temporal switching constraints and switching-budget protocols determine the tractability and value of lookahead in finite-horizon stable Top-$K$ selection?"***
- **RQ mở rộng — Nhánh `C1 + C2 + C3` (CHỈ dùng khi `OpLoss-DRO` vượt đủ 3 cửa):**
  > ***"How do temporal switching constraints and forecast uncertainty jointly determine the tractability and value of risk-aware optimization in finite-horizon stable Top-$K$ selection?"***

Mạch lập luận xuyên suốt 3 nấc:
1. **Cấu trúc tính toán (`C1`):** Khi nào bài toán ổn định Top-$K$ giải chính xác bằng Min-Cost Flow đa thức, và khi nào ràng buộc ngân sách chuyển đổi ngày $B_{\text{sw}}$ hoặc lát cắt rủi ro làm mất chứng nhận tính nguyên LP?
2. **Chế độ quyết định (`C2`):** Khi nào độ chặt switching cap $c$ và giao thức ngân sách chuyển đổi (`Estimand 1 vs. 2` trên $B_{\text{sw}}$, giữ cố định $T_{\text{comp}}$ và $g_{\text{opt}}$) quyết định phương pháp đơn giản đã đủ tốt hay cần lookahead?
3. **Mở rộng rủi ro có điều kiện (`C3`):** Khi nào bất định dự báo biện minh cho tối ưu rủi ro phức tạp hơn (`Error-DRO` / `OpLoss-DRO`) sau khi kiểm soát chặt mức churn và tập holdout độc lập?

### 0.2. Phân biệt tuyệt đối 4 loại Ràng buộc / Ngân sách (chống lẫn $B_{\text{sw}}$ với $T_{\text{comp}}$)

| Ký hiệu | Định nghĩa duy nhất | Đơn vị | Vai trò trong bài |
| :---: | :--- | :--- | :--- |
| **$B_{\text{sw}}$** | **Ngân sách chuyển đổi watchlist mỗi ngày** ($\sum_{t=1}^{23} s_t \le B_{\text{sw}}$) | swaps / ngày | Ràng buộc tổng phá chứng nhận TU trong `C1` **và** là đối tượng của `Estimand 1 vs. 2` trong `C2` |
| **$c$** | **Giới hạn chuyển đổi mỗi giờ** ($s_t \le c$) | swaps / giờ | Dung lượng cung hub $H_t \to H'_t$ trong DAG-MCF; biến điều khiển chế độ *cap-tightness* |
| **$T_{\text{comp}}$** | **Ngân sách thời gian tính toán solver** (*wall-clock limit*) | giây / ngày | Cố định chặt (vd. 30–90 s/ngày) để kiểm soát thực thi solver; **tuyệt đối không lẫn với churn/$B_{\text{sw}}$** |
| **$g_{\text{opt}}$** | **Optimality gap mục tiêu của solver** | tương đối ($\le 10^{-8}$) | Mọi đối thủ trong `Estimand 1 vs. 2` đều được giải đến chứng nhận tối ưu $g_{\text{opt}}\le 10^{-8}$ trong giới hạn $T_{\text{comp}}$ |

### 0.3. Cấu trúc đóng góp & Hai phương án Tiêu đề chốt sẵn

| Tầng | Đóng góp | Nội dung cốt lõi | Điều kiện tồn tại |
| :--- | :--- | :--- | :--- |
| **Xương sống 1 (Core)** | **C1 · Structural Tractability (`Prop. 2`, MCF/TU)** | Quy dẫn chính xác DAG-MCF cho lớp không-$B_{\text{sw}}$ với chi phí đổi khả phân theo vùng; chứng minh TU & tính nguyên LP (exact arithmetic); ranh giới chính xác khi thêm $B_{\text{sw}}$ (ma trận con $|\det A'|>1$ từ đúng ma trận mở rộng có $B_{\text{sw}}$) và phân tích riêng từng cấu trúc risk hinge | Phải vượt qua **G0-A..G0-C** (soát prior-art 5 nhóm + bảng quan hệ với bản thảo cũ + chứng minh độc lập solver) |
| **Xương sống 2 (Core)** | **C2 · Decision Regimes (Cap-Tightness & Switching-Budget Protocols)** | **(A)** Lưới $c\in\{1,2,3\} \times K\in\{5,10,15\}$, leave-one-zone-out (Zone 231), ablation *ceteris paribus* cô lập giá trị lookahead; **(B)** Định nghĩa bình đẳng 2 estimand trên **$B_{\text{sw}}$** (`Estimand 1`: Shared daily switching budget $B_{\text{sw}}^{\text{shared}}$ vs. `Estimand 2`: Forecaster-native unstarved switching budget $B_{\text{sw}}(f)$, giữ cố định $T_{\text{comp}}$ và $g_{\text{opt}}$) $\to$ **Regime Map** chọn phương pháp | Tính lại toàn bộ tỷ số C2 theo đơn vị swap/churn thống nhất; chứng minh chênh lệch đến từ cơ chế cấp $B_{\text{sw}}$, không từ $T_{\text{comp}}$ hay $g_{\text{opt}}$ |
| **Nhánh có điều kiện (Gated)** | **C3 · Operational-Risk Modeling (`Error-DRO` / `OpLoss-DRO`)** | Chuyên biệt hóa $W_1$-DRO cho hàm lỗ chuyển dịch $\ell^{\text{op}}(e)=\max(0,-(\hat{y}+e)^\top\Delta x)$; chỉ nâng thành đóng góp trung tâm nếu qua đủ **3 cửa cứng** (Mục 0.4) | Trượt bất kỳ cửa nào $\implies$ **dừng/hạ cấp ngay**, giữ làm phân tích đối chứng/âm tính trung thực |

- **Hai phương án Tiêu đề chốt sẵn theo kết quả Cổng G2 (khớp nhánh novelty (b): *"known reduction, applied and delimited"*):**
  - *Phương án 1 (Mặc định — Xương sống C1 + C2):* *"Switching-Budget Integrality Boundaries and Lookahead Regimes in Finite-Horizon Stable Top-$K$ Selection"*
  - *Phương án 2 (Chỉ dùng nếu C3 qua đủ 3 cửa):* *"Switching-Budget Integrality Boundaries, Lookahead Regimes, and Risk-Calibrated Switching in Finite-Horizon Stable Top-$K$ Selection"*

### 0.4. Ba cửa cứng để `OpLoss-DRO` (`C3`) trở thành đóng góp trung tâm
1. **Cửa 1 (Toán học & Khớp định nghĩa):** Chứng minh khép kín `Theorem 1` (Mục 1.2: ground metric weighted $L_\infty \leftrightarrow L_1$ trên không gian hiệu dụng $\hat{\sigma}=0$, phân biệt **supremum equality** vs. **attainment**, đường rescaling $\beta\to 1^-$, giải thích relaxation $\mathbb{R}^Z$ vs. $y\ge 0$ + kiểm toán độ chặt outer bound trên cùng `(scenarios, metric, ρ, x)` kèm đếm riêng $\rho<\rho_{\min}$).
2. **Cửa 2 (Thắng rõ trên 2 tập NYC — chỉ là bước sàng lọc Exploratory; xác suất Nhánh C cao nên bài luôn sẵn sàng đứng trên `C1 + C2`):**
   - Tại **1 mức churn mục tiêu chính duy nhất** hiệu chỉnh trên tuning partition riêng của từng dịch vụ (`May–Jun 2026`, đủ 61 ngày không khuyết giờ), áp dụng quy tắc khóa churn chặt hai chiều: từng policy lệch $\le 1,0\text{ swap/ngày}$ so với target khóa trên Tuning **VÀ** chênh cặp $|\bar{s}_{A,\text{srv}} - \bar{s}_{B,\text{srv}}| \le 1,0\text{ swap/ngày}$ (lệch ngoài dung sai trên Benchmark $\implies$ không chỉnh tham số/nội suy, đánh dấu không đạt matched-churn confirmatory).
   - **KHOÁ ĐÚNG MỘT HỌ KIỂM ĐỊNH CHÍNH (cấm chọn cách đẹp hơn):** Toàn bộ **8 contrast gộp trên cả 2 dịch vụ** (`4 contrasts HVFHV + 4 contrasts Yellow`) nằm trong **MỘT họ Holm toàn cục duy nhất** tại $\alpha = 0,05$ *(kết quả 4-contrast theo từng dịch vụ chỉ báo cáo như chẩn đoán mô tả phụ, không có quyền quyết định Cửa 2)*:
     - **3 đối thủ full-horizon mỗi dịch vụ (`Error-DRO`, `MCF-ConstCost`, `MCF-PureDiagL1`):** `OpLoss-DRO` phải đạt đồng thời: **(i) MBB chính (`b = 7` ngày) paired 95% CI loại trừ 0 và $p_{\text{Holm,8}} < 0,05$** trên $D_d$, **(ii) hiệu ứng thực tiễn $\ge 5\%$ giảm $D_d$** so với đối thủ full-horizon đã hiệu chỉnh tốt nhất trên Tuning từng dịch vụ, và **(iii) Non-Inferiority một phía về coverage** so với `Nominal reference` với biên tuyệt đối $\delta_{\text{srv}}$ **khóa cứng tại đúng `20%` của lookahead headroom** (`Nominal − Greedy Cap-2` trên Tuning; tham chiếu Benchmark `0,0224 pp` HVFHV $\Rightarrow \delta_{\text{HVFHV}} \approx 0,0045\text{ pp}$, `0,1585 pp` Yellow $\Rightarrow \delta_{\text{Yellow}} \approx 0,0317\text{ pp}$, luôn in ngay cạnh headroom).
     - **Đối thủ thứ 4 mỗi dịch vụ (`σ-Hysteresis` — nằm trong cùng họ Holm 8 chiều):** Bắt buộc đạt kiểm định ghép cặp đồng thời theo **MBB (`b = 7` ngày)**: **coverage cao hơn có ý nghĩa ($p_{\text{Holm,8}}<0,05$)** VÀ **non-inferior về $D_d$** (cận trên 95% MBB CI của $D_{\text{OpLoss}} - D_{\text{Hyst}}$ nhỏ hơn biên non-inferiority khoá trước), hoặc thấp hơn có ý nghĩa về $D_d$ ($p_{\text{Holm,8}}<0,05$) nếu ở cùng mức coverage.
   - **Kỷ luật tối quan trọng:** $p$-value trên `HVFHV Benchmark` và `Yellow` **chỉ có nhãn Exploratory / Post-hoc**, không bao giờ được coi là xác nhận độc lập.
3. **Cửa 3 & Quyết định dứt khoát về Phạm vi Dữ liệu ngoài NYC:**
   - **Phạm vi lõi bắt buộc (NYC 2 dịch vụ × 2 năm):** `HVFHV` + `Yellow Taxi` (`2026` + `Q3/2025` as-of-time replay). Nếu dừng ở đây, ghi thẳng phạm vi địa lý là NYC trong Abstract/Limitations.
   - **Quyết định nhị phân cho 1 tập ngoài NYC (cổng tải 1 giờ tại Điểm Kiểm tra Giữa chừng):** Chọn đúng 1 nguồn theo thứ tự **London Santander Cycles** $\to$ **Seoul Ddareungi**. Qua cổng 1 giờ thì chạy 1 *cross-domain stress test* (H3 res-7/8); không qua thì chốt dứt khoát phạm vi NYC.

### 0.5. Danh mục Cấm làm (*Hard Non-Goals & Submission Ethics*)
- **Không** thêm thuật toán mới, thêm dataset mới, hay thêm một tầng DRO mới.
- **Không** thêm baseline chỉ để "cứu" kết quả `OpLoss-DRO` chưa đẹp.
- **Không** tuyên bố MCF luôn tốt hơn MILP, hoặc DRO luôn tốt hơn phương pháp đơn giản.
- **Không** gọi *historical temporal transfer* (`Q3/2025`) là *prospective / forward-in-time validation*.
- **Không** trình bày *potential operational implications* như thể đã đo trực tiếp; luôn giữ thuật ngữ ***pickup-volume coverage***, ***realized transition downside***, ***pickup-based reward proxy***.
- **Không** lẫn lộn ngân sách chuyển đổi ($B_{\text{sw}}$) với ngân sách tính toán ($T_{\text{comp}}, g_{\text{opt}}$).
- **Trạng thái nộp bài & đạo đức (bắt buộc xử lý trước khi gửi FCDS):** Đích ưu tiên **FCDS** (`fcds@cs.put.poznan.pl`, `FCDS.sty`). **Tuyệt đối không nộp song song:** nếu có bất kỳ phiên bản nào đã gửi MEV (hoặc venue khác) đang chờ xét, bắt buộc giải quyết dứt điểm trạng thái nộp đó trước khi gửi FCDS; báo GVHD trước khi chốt chuyển đích; ưu tiên hoàn tất đồ án mẹ nếu còn tồn đọng.

---

## 1. Yêu cầu Chứng minh Toán học & Kiểm toán Định nghĩa (Ưu tiên Cực cao)

### 1.1. `Proposition 2` — Structural Tractability (MCF/TU & Giới hạn tính nguyên)
1. **Không đánh đồng 3 thành phần ($c$, $B_{\text{sw}}$, risk hinge) và 3 mệnh đề (`TU`, `LP integrality`, `NP-hardness`):**
   - **$c$ (switching cap giờ):** Nằm trong dung lượng cung hub $H_t\to H'_t$ của DAG-MCF ở cả $c=1,2,3$ $\implies$ **không phá MCF**; tác động đến giá trị vận hành của lookahead (`C2`). *(MCF là full-horizon optimizer 24 giờ, không bao giờ mô tả là myopic.)*
   - **$B_{\text{sw}}$ (daily switching budget):** **Không được viết** *"cứ thêm $B_{\text{sw}}$ là TU luôn bị phá vỡ"*. Phải lấy **ma trận con vuông $A'$ có $|\det A'| > 1$ từ đúng ma trận ràng buộc mở rộng của formulation có $B_{\text{sw}}$**, kèm nghiệm LP phân số cụ thể với **RHS nguyên** và đối chiếu nghiệm IP trên cùng instance — bác bỏ tính TU của họ ma trận có-$B_{\text{sw}}$ và tính nguyên ở thể hiện đó, không suy diễn thành NP-hard.
   - **Risk hinge / joint scenarios:** Phân tích cấu trúc ma trận mở rộng **riêng biệt** (không gộp mọi dạng hinge thành một tuyên bố chung, không mượn phản ví dụ của $B_{\text{sw}}$). Nếu chưa có chứng minh phá TU riêng, chỉ viết chặt: *"the existing network-flow integrality guarantee does not automatically extend to the risk-constrained formulation."*
2. **Chứng minh tương đương độc lập với solver — Chuẩn hoá chiều ngược trên nghiệm tối ưu từ điển (G0-B):**
   - **2 giả thiết chi phí đổi tường minh:** khả phân theo vùng $\gamma^+_{z,t} a_{z,t} + \gamma^-_{z,t} r_{z,t}$ và chi phí vòng tròn không âm $\gamma^+_{z,t} + \gamma^-_{z,t} \ge 0$ (cùng $\gamma_t \ge 0$ trên hub).
   - **Chiều thuận & chiều ngược chính xác:** Mọi lịch Top-$K$ khả thi đều có biểu diễn luồng nguyên với cùng giá trị mục tiêu (bảo toàn cardinality $K$, mỗi vùng chọn tối đa 1 lần, ép trạng thái đầu $I$ bằng đúng $K$ cung $S\to (z,0)^{\text{in}}$ dung lượng $[0,1]$ với supply $K$). Ở chiều ngược, tương đương áp dụng cho **các luồng nguyên tối ưu từ điển (*lexicographically optimal integral flows*)**: mọi self-swap (rút rồi thêm lại cùng vùng qua hub) được thay bằng cung giữ mà không tăng chi phí chính và giảm chặt số lượt qua hub $\implies$ nghiệm tối ưu từ điển có dạng chính tắc *no-self-swap* tương ứng trực tiếp với một lịch Top-$K$ khả thi (khớp giá trị tối ưu và tập nghiệm tối ưu, **không** tuyên bố song ánh giữa *mọi* luồng khả thi và *mọi* lịch khả thi).
   - **Tối ưu từ điển với cặp chi phí (exact arithmetic):** Đặt cặp chi phí $c_e = (c_e^{\text{primary}}, \mathbf{1}\{e \text{ là cung hub}\})$ và tối thiểu hóa theo thứ tự từ điển trong cùng một DAG-MCF duy nhất (lưu ý: cặp chi phí **không tạo ra TU** — ma trận ràng buộc vốn bất biến và đã TU; tránh thêm ràng buộc $\ge V^*$ làm phá cấu trúc MCF). Riêng khi chạy trên solver số thực không hỗ trợ tuple cost mới tách ràng buộc $\ge V^*-\varepsilon_{\text{lex}}$ xuống mục *numerical verification*.
   - **Tách kích thước mạng, độ phức tạp phép toán và bit complexity:** $|V|=O(TZ),\; |E|=O(TZ)$ là kích thước formulation. Với **Successive Shortest Path (SSP)** giả định phép cộng/so sánh cặp chi phí là $O(1)$, khởi tạo thế Johnson trên DAG theo thứ tự tô-pô mất $O(|V|+|E|)=O(TZ)$, reduced pair costs không âm cho Dijkstra và tối đa $K$ lần tăng luồng cho độ phức tạp phép toán **$O(K \cdot TZ \log(TZ))$** (phân biệt rõ *arithmetic-operation complexity* với *bit complexity*).
   - **Tách Exactness lý thuyết khỏi Numerical Accuracy:** Ma trận TU + dữ liệu nguyên $\implies$ nghiệm tối ưu nguyên trong *exact arithmetic*; kiểm khớp solver MILP/LP ($\le 10^{-8}$) là kiểm chứng *implementation/numerical accuracy*.

### 1.2. `Theorem 1` — `Error-DRO` vs. `OpLoss-DRO` (Duality, Support, $\rho_{\min}$ Feasibility & Rescaling)
- Phân biệt rõ: $\ell^{\text{err}}(e) = \max(0, -e^\top \Delta x)$ (downside do sai số dự báo) vs. $\ell^{\text{op}}(e) = \max(0, -(\hat{y}+e)^\top \Delta x)$ (downside chuyển dịch sau khi xét cả biên lãi dự báo và sai số). Khoá chạy thuần trên **sai số cộng $e_{\text{add}} = y - \hat{y}$** (không trộn `M1/M2` đã loại ở V7).
- **4 yêu cầu bắt buộc trong chứng minh (G0-D):**
  1. **Ground metric & Dual norm trên không gian hiệu dụng ($\hat{\sigma}_{z,t}=0$):** Weighted $L_\infty$ khóa cứng tọa độ $\mathcal{Z}_0=\{z:\hat{\sigma}_{z,t}=0\}$ $\leftrightarrow$ dual norm weighted $L_1$ là $L_t(x)=\sum_z \hat{\sigma}_{z,t}(a_{z,t}+r_{z,t})$ (cận trên chứng minh trực tiếp bằng coupling $\pi\in\Pi(\mathbb{Q},\hat{\mathbb{P}}_{M,t})$).
  2. **Supremum equality vs. Attainment:** Dãy $\mathbb{Q}_\delta$ ($\delta\to 0^+$) chứng minh **exact supremum equality** trên $\mathbb{R}^Z$, đồng thời nêu rõ điều kiện có thể xảy ra **non-attainment** khi mọi kịch bản nằm trong vùng bất hoạt — tuyệt đối không gọi là attainment nếu chưa chứng minh tồn tại $\mathbb{Q}^\star$ hữu hạn.
  3. **Support $\mathbb{R}^Z$ vs. miền vật lý $y\ge 0$ & Bán kính khả thi $\rho_{\min}$:** Ghi minh bạch $\hat{y}_t + e_t^{(s)}$ có thể âm ở vài vùng–giờ và support $\mathbb{R}^Z$ là **conservative outer-bound relaxation** trên $\mathcal{C}_t = \{e : e \ge -\hat{y}_t\}$. Định nghĩa tường minh bán kính tối thiểu $\rho_{\min} = M^{-1}\sum_{s=1}^M d_s$ (với $d_s = +\infty$ nếu $\exists z\in\mathcal{Z}_0: e_z^{(s)}<-\hat{y}_{z,t}$, ngược lại $d_s = \max_{z\notin\mathcal{Z}_0}(-\hat{y}_{z,t}-e_z^{(s)})_+/\hat{\sigma}_{z,t}$, quy ước $\max\emptyset=0$): quả cầu bị chặn chỉ khả thi khi $\rho \ge \rho_{\min}$. Trong G2, bắt buộc **đếm số giờ–ngày có $\rho < \rho_{\min}$ (infeasible)**, báo riêng và **không** gộp vào trung bình gap; trên các trường hợp khả thi, so sánh restricted vs. unrestricted trên cùng `(scenarios, c_t, ρ, x)` (ghi rõ ước lượng/lower bound nếu bản bị chặn không giải exact).
  4. **Giới hạn $\beta\to 1^-$ & Phạm vi Joint Scenarios:** Chứng minh hội tụ về `Pure Diag L1` dọc đường rescaling **giữ cố định $\tilde{\lambda}\rho = \lambda\beta = \lambda_{\text{diag}}$ khi $\beta\to 1^-$**. Ghi rõ nguyên văn: *"Joint residual scenarios preserve cross-sectional dependence across zones within each hour; temporal dependence across hours is not explicitly modeled by the separate hourly ambiguity sets."*

### 1.3. Khóa Đồng nhất Biến, Ranh giới Ngày & Chống Leakage $\mathcal{F}_t$
- **Định nghĩa duy nhất trong toàn bộ công thức, solver và `stable_topk/metrics_v8.py`:** `Additions` $=\sum_z a_{z,t}$; `Removals` $=\sum_z r_{z,t}$; **`Swaps`** $s_t = \sum_z a_{z,t} = \sum_z r_{z,t}$; `Symmetric-difference churn` $= 2s_t$; `Cap c` giới hạn $s_t \le c$; **`Daily switching budget` $B_{\text{sw}}$** giới hạn $\sum_{t=1}^{23} s_t \le B_{\text{sw}}$ (**swaps/ngày**), tách biệt hoàn toàn với $T_{\text{comp}}$ và $g_{\text{opt}}$.
- **Initial-state, Day-boundary & Information set $\mathcal{F}_t$:** Đóng toàn bộ kiểm toán trong [HOSTILE_REVIEW_V8_B7_SUPPLEMENT.md](v8/HOSTILE_REVIEW_V8_B7_SUPPLEMENT.md) (`#4`, `#5`, `#6`) — cùng trạng thái đầu $I$ không dùng thông tin tương lai, ghi rõ quy tắc ranh giới $23{:}00\to 00{:}00$ và reset $B_{\text{sw}}$, cùng $\mathcal{F}_t$ nhân quả (tuân thủ lag $R8$) cho mọi baseline.

---

## 2. Thiết kế Thực nghiệm & Thống kê Khoá chặt (Ưu tiên Cực cao)

### 2.1. Phân vai Dữ liệu & Tách 2 tầng cho Historical Transfer

| Tập dữ liệu | Vai trò khoa học bắt buộc | Quy tắc thông tin & Diễn giải |
| :--- | :--- | :--- |
| **HVFHV Tuning (`n=61`, May–Jun 2026)** | Tuning set (HVFHV) | Chọn siêu tham số & hiệu chỉnh churn target cho HVFHV; $61 = 8\times 7 + 5$ (8 tuần đầy đủ để ước lượng $\hat{s}_{\text{week}}$ cho MDE) |
| **Yellow Tuning (`n=61`, May–Jun 2026)** | Tuning set (Yellow) | Kiểm tra đủ 61 ngày không khuyết giờ ở G0; hiệu chỉnh churn target riêng cho Yellow nhằm so sánh matched-churn công bằng |
| **HVFHV Benchmark (`n=92`, Jul–Sep 2026)** | **Exploratory / Post-hoc** (với `OpLoss-DRO`) | Không gọi là confirmatory dù có git tag vì `OpLoss-DRO` thiết kế sau khi quan sát tập này |
| **Yellow Benchmark (`n=92`, Jul–Sep 2026)** | **Exploratory / Post-hoc** (với `OpLoss-DRO`) | Như trên; tách riêng kết quả *Per-Service Matched-Churn* vs. *Zero-Shot Transfer từ HVFHV* (báo rõ realized churn) |
| **NYC Q3/2025 (`n=92`, Jul–Sep 2025)** | **Historical temporal transfer / backward holdout** *(vì 21/12/2026 chưa hết Q4/2026)* | Tách 2 tầng: *(i) As-of-time historical replay* cho $\hat{y},\hat{\sigma}$, residual bank (chỉ dùng lịch sử 2025 trước ngày đánh giá, cấm lấy residual Q3/2026); *(ii) Retrospective structural transfer* cho siêu tham số Q3/2026. **Lưu ý chất lượng & schema TLC:** TLC lưu ý dữ liệu chuyến đi do nhà cung cấp báo cáo (không bảo đảm tuyệt đối về độ đầy đủ/chính xác), và dữ liệu **2025+ bổ sung cột `cbd_congestion_fee`** $\implies$ ghi rõ thay đổi schema & kiểm tra chất lượng trong pipeline ETL |
| **Dữ liệu tương lai chưa chạm tới** *(vd. Q4/2026 khi hoàn tất)* | **Forward-in-time holdout** | Nhánh tương lai khi TLC phát hành đủ quý |

### 2.2. Endpoint, Quy tắc Biên & Bộ 7 Đối chứng + 1 Mô hình đề xuất
- **Primary Endpoint (khớp trực tiếp hàm loss, tránh lệch $|T_{\text{act}}|$ và không chia cho 0):**
  $$D_d = \frac{1}{23}\sum_{t=1}^{23}\max\!\big(0,\; -y_{d,t}^\top \Delta x_{d,t}\big)$$
  *(mean hourly transition downside trên toàn bộ 23 transition hour trong ngày; giờ không đổi có loss $=0$)*.
- **Secondary Endpoints (Holm riêng):**
  - $D_d^{\text{active}} = \frac{1}{|T_{\text{act},d}|}\sum_{t\in T_{\text{act},d}}\max(0, -y_{d,t}^\top\Delta x_{d,t})$ *(bỏ qua ngày không có swap khi tính trung bình có điều kiện và báo rõ số ngày $|T_{\text{act},d}|=0$)*;
  - **Pooled `Total Downside / Total Swaps`** (báo cáo minh bạch như chỉ số tỷ lệ gộp phụ, không quy gán loss từng swap rời rạc; ghi rõ quy tắc khi tổng swap $=0$, xử lý tie và loss $=0$);
  - `Conditional Transition Neg.%`, `Pooled Coverage`, `CalRatio`, `Runtime`.
- **Quy tắc khớp churn ngoại sinh & xử lý biên:**
  - Khóa trước **1 mức churn mục tiêu chính** (hiệu chỉnh trên Tuning của từng dịch vụ bằng bisection) + 2 mức phụ cho đường biên Pareto 3 trục.
  - **Điều kiện matched-churn confirmatory hai chiều:** Từng policy lệch $\le 1,0\text{ swap/ngày}$ so với target khóa trên Tuning **và** chênh cặp $|\bar{s}_{A,\text{srv}}-\bar{s}_{B,\text{srv}}|\le 1,0\text{ swap/ngày}$. Nếu một phương pháp **không thể đạt mức churn mục tiêu** hoặc Benchmark trôi ngoài dung sai, **không** chỉnh tham số hay nội suy lại để gán nhãn confirmatory — ghi thẳng không đạt matched-churn confirmatory và báo cáo realized churn/frontier ở kết quả phụ. Khóa rõ quy tắc khi ngày có **0 swap**, xử lý **tie** và **loss $=0$** trong `stable_topk/metrics_v8.py`.
- **Bộ 7 đối chứng + 1 mô hình đề xuất (cùng dữ liệu, cùng $\mathcal{F}_t$, cùng quy tắc tuning):**
  `Nominal MILP` (mốc danh nghĩa), `Greedy` (mốc heuristic myopic), `MCF-ConstCost` (lookahead đơn giản), `MCF-PureDiagL1` (phạt rủi ro biên), `Error-DRO / Swap-Risk` (mô hình cũ), `OpLoss (β=0)` (ablation), `σ-Hysteresis` (thích nghi theo $\hat{\sigma}$ — **kiểm định ghép cặp chính thức trong cùng họ Holm 4 chiều**), `OpLoss-DRO` (mô hình đề xuất).
- **Ablation cô lập `Value of Lookahead` (Ceteris Paribus cho C2):** Giữ y hệt $(I, \mathcal{F}_t, K, c$, công thức switching cost, objective), so `24h Full-Horizon MCF` với `1h Myopic greedy` (không dự trữ ngân sách tương lai). **Tách rõ 2 chế độ:** *(i) Không có $B$ ($B=\infty$):* cô lập thuần túy tác động của **cap-tightness** lên giá trị lookahead; *(ii) Có $B < \infty$:* full-horizon so với myopic no-reservation đo **hiệu ứng tổng hợp của horizon planning và intertemporal budget management** — không quy kết thành tác động riêng của cap $c$.

### 2.3. Kiểm định Thống kê (Khóa trước trong `PROTOCOL_V8` — Tính lại 100% số cũ theo `13×7+1`)
- **Xử lý ngày dư thứ 92 ($92 = 13\times 7 + 1$) & Bắt buộc tính lại toàn bộ `p`-value / CI cũ:** Chính dùng 13 khối tuần `1..91` (khai báo minh bạch ngày 92 tách riêng) + độ nhạy gộp ngày 92 vào khối 13 (8 ngày) và cửa sổ `2..92`. **Lưu ý bắt buộc:** Vì các bản V5–V7 cũ chia `12×7 + 8`, **mọi `p`-value và CI cũ đều phải tính lại từ đầu** theo khung thống nhất mới, tuyệt đối không trộn số cũ với số mới.
- **Khung suy luận chính vs. bổ trợ (KHÔNG đánh đồng sign-flip là tự động exact):**
  - **Khung chính — Moving Block Bootstrap (`MBB`, khóa duy nhất độ dài khối chính `b = 7` ngày)** trên chuỗi 92 ngày ghép cặp theo ngày (khớp chu kỳ 7 ngày giao thông đô thị) để tính 95% CI ghép cặp và bootstrap $p$-value. Các độ dài **`b ∈ {5, 10, 14}` ngày** chỉ là **sensitivity checks**, không có quyền quyết định thay cấu hình chính `b = 7`.
  - **Kiểm tra bổ trợ — 13-week block `Sign-Flip`:** Vì 13 tuần liên tiếp **không tự động độc lập hay đối xứng dấu**, chỉ dùng sign-flip làm kiểm tra bổ trợ (ghi rõ giả định mạnh hơn về block-level sign-symmetry và sàn $p_{\min}=2/2^{13}\approx 2,44\times 10^{-4}$).
- **KHOÁ ĐÚNG MỘT HỌ HOLM CHÍNH (`8 contrasts` toàn cục):** Gộp `4 contrasts HVFHV + 4 contrasts Yellow = 8 contrasts` (`Error-DRO`, `MCF-ConstCost`, `MCF-PureDiagL1`, và kiểm định ghép cặp `σ-Hysteresis`) vào **một họ Holm duy nhất** tại $\alpha = 0,05$ *(per-service 4-contrast chỉ báo cáo mô tả phụ — không chọn cách cho số đẹp hơn)*.
- **MDE theo sai biệt ghép cặp từng contrast:** Dùng **weekly paired differences $\Delta D_{w,j} = D^{\text{OpLoss}}_w - D^j_w$** cho từng đối thủ trong họ chính (xây từ `Tuning` bằng rolling-origin / out-of-fold, mô phỏng power có Holm-8 correction và báo bất định vì Tuning chỉ có 8 tuần đầy đủ $61=8\times 7+5$).
- **Coverage Non-Inferiority (khóa cứng đúng `20%` Lookahead Headroom — KHÔNG để khoảng `20–25%`):** Dùng kiểm định **Non-Inferiority một phía** (`Coverage(OpLoss-DRO) ≥ Coverage(Nominal) − δ_srv`, kèm TOST 2 phía bổ trợ) với biên tuyệt đối $\delta_{\text{srv}}$ **khóa tại đúng `20%` của lookahead headroom** (`Nominal − Greedy Cap-2` đo trên Tuning; tham chiếu Benchmark `0,0224 pp` HVFHV $\Rightarrow \delta_{\text{HVFHV}} \approx 0,0045\text{ pp}$, `0,1585 pp` Yellow $\Rightarrow \delta_{\text{Yellow}} \approx 0,0317\text{ pp}$), luôn in ngay cạnh con số headroom.
- **Controlled Scale Transformation (Xác nhận `Cor. 1(ii)` — giới hạn đúng phạm vi):** Nhân đồng loạt **$(y,\hat{y},e,\hat{\sigma}) \mapsto (s y, s\hat{y}, s e, s\hat{\sigma})$** với $s\in\{0,05; 0,2; 1; 5\}$. **Ghi rõ phạm vi:** chỉ kiểm tra bất biến quyết định toàn policy đối với các họ **thuần nhất bậc 1 theo thang đo** (`MCF-PureDiagL1`, `Error-DRO`, `OpLoss-DRO`, `σ-Hysteresis` khi không có phí cố định ngoài thang đo); với các chính sách có phí đổi cố định theo đơn vị pickup (`MCF-ConstCost(γ)`, `Hysteresis(τ)`), giữ nguyên $\gamma, \tau$ minh họa tính không bất biến, còn nếu scale cùng $\gamma, \tau$ thì chỉ gọi là kiểm tra **tính nhất quán số học của bài toán tối ưu**, không gọi là bất biến toàn policy.

---

## 3. Lộ trình Stage-Gated & Ngân sách Thời gian (Tổng 4–6 tuần, có Điểm Kiểm tra Giữa chừng)

> **Cơ chế chống sa lầy:** Tách G0 thành **`G0-Core`** (chặn G1, timebox tối đa **3–5 ngày**) và **`G0-Exp`** (chặn từ G2 trở đi), kèm **1 Điểm Kiểm tra Giữa chừng (*Mid-Point Check* cuối Tuần 2 / sau G2)** để chốt cứng 2 quyết định: **(1)** bài đứng trên `C1+C2` (Nhánh C) hay gồm cả `C3`, và **(2)** chạy 1 cross-domain stress test (`London`/`Seoul`, cổng tải 1 giờ) hay khóa dứt khoát phạm vi NYC.

| Giai đoạn | Dự toán | Việc cần chốt | Điều kiện đi tiếp (*Hard Gate*) |
| :--- | :---: | :--- | :--- |
| **G0-Core · Audit Lõi & Hostile Review** | **3–5 ngày** *(timebox)* | Đóng `#1, #2, #10` (prior-art 5 nhóm + **bảng Relationship to Previous Manuscript** + **cổng Novelty 6.2**), `#11` (trang FCDS, giải quyết trạng thái nộp cũ, schema `cbd_congestion_fee` Q3/2025, `FCDS.sty`, báo GVHD) + **kiểm toán mã khẩn cấp `#4–#6`** (đơn vị $B_{\text{sw}}$/swap/churn, ranh giới ngày, leakage $\mathcal{F}_t$) | Qua cổng Novelty 6.2 (`(a)` hoặc `(b)`) & sạch lỗi định nghĩa/leakage trong mã lõi $\implies$ **Mở G1 ngay** |
| **G1 · Pha 1A (MCF/TU)** | 4–6 ngày | Hoàn thành `Prop. 2` độc lập với solver + subdeterminant $|\det A'|>1$ từ đúng ma trận có $B_{\text{sw}}$ + cài Exact DAG-MCF & LP (`run_v8_mcf_and_lp_audit.py`), bảng runtime/LP gap/B&B nodes/scalability | Proof và implementation cùng khớp ($\le 10^{-8}$) |
| **G0-Exp + G2 · Pha 1B (OpLoss-DRO)** | 5–7 ngày | Đóng `#3, #7, #8, #9` (gửi soi kỹ `#3` & `#7` trước khi freeze: C2 estimands trên $B_{\text{sw}}$, họ Holm 8 chiều duy nhất, MBB chính `b=7`, biên Non-Inferiority đúng `20%` headroom, $\rho_{\min}$); chạy 7 đối chứng + `OpLoss-DRO` trên NYC Exploratory | **ĐIỂM KIỂM TRA GIỮA CHỪNG (cuối Tuần 2):** Chốt nhánh `C1+C2` vs. `C1+C2+C3` **và** chạy cổng tải 1 giờ cho `London`/`Seoul` để chốt dứt khoát phạm vi NYC vs. +1 non-NYC |
| **G3 · Pha 1C (Freeze Protocol)** | 1–2 ngày | Khoá `PROTOCOL_V8` (SHA-256 + git tag): $D_d$, primary churn target, họ Holm 8 chiều duy nhất, MBB chính `b=7`, biên Non-Inferiority `20%` headroom, MDE ghép cặp từ 8 tuần Tuning, tính lại toàn bộ `p`/CI cũ theo `13×7+1` | Không đổi protocol sau khi xem kết quả holdout |
| **G4 · Pha 2 (Transfer, Regime Map & [1 Non-NYC nếu qua cổng])** | 6–9 ngày | Chạy `Q3/2025` (2 tầng), `C2` cap-tightness ($K\times c$, ex-Zone 231, ceteris-paribus lookahead, tính lại Estimand 1 vs. 2), scale transformation $(y,\hat{y},e,\hat{\sigma})$, lát cắt 1D $(\lambda,\beta,M)$, Regime Map + **1 cross-domain stress test** (`London`/`Seoul`, H3 res-7/8) nếu đã chốt mở ở Mid-Point Check | Kết luận nhất quán, không phụ thuộc 1 cấu hình đơn lẻ |
| **G5 · Pha 3–4 (Manuscript & Clean-Room)** | 7–10 ngày | 1 nguồn `publication_fcds/main_fcds.tex` viết tay theo `FCDS.sty` (**18–22 trang**, **5 bảng chính gọn**); clean-room reproduction `D1–D5` (`verify_manuscript_tables.py`, `audit_manuscript_lint.py --venue fcds`), hiệu đính tiếng Anh, soi từng trang PDF | Mọi claim truy ngược được về proof/evidence; **tự chấm 6 tiêu chí FCDS theo Mục 6.3** + ít nhất 1 vòng *mock review* ngoài theo form 10 điểm FCDS |

---

## 4. Kiến trúc 5 Bảng Chính & 6 Tiêu chí FCDS (`01`–`06`)

1. **Table 1 · Literature Gap Matrix:** Đặt bài trực diện cạnh 5 nhóm prior-art (Cohen, Gupta, Bampis, Cai–Sha–Wong, Wasserstein DRO) với cột khác biệt điều kiện 6 trục — đánh giá bằng độ bao phủ & tính đối kháng, không đếm số lượng tài liệu.
2. **Table 2 · Complexity and Structural Results (`C1`):** MCF, TU, phân tách 4 trường hợp ràng buộc, runtime, LP gap, B&B nodes, scalability.
3. **Table 3 · Cap-Tightness and Budget Design (`C2`):** Chế độ $K\times c$, leave-one-zone-out, ceteris-paribus lookahead ablation, và `Estimand 1 vs. 2` (tính lại theo đơn vị mới).
4. **Table 4 · Master Results (gọn, chia sub-panel theo tập):** So sánh 7 đối chứng + `OpLoss-DRO` trên `Coverage` (kèm biên Non-Inferiority đặt cạnh lookahead headroom), `Churn`, `Transition Downside` ($D_d$, $D_d^{\text{active}}$), và bằng chứng thống kê (**$p_{\text{Holm,8}}$** trên **một họ Holm-8 duy nhất** gồm `σ-Hysteresis`, `CalRatio`). **Ngay sau Table 4 bắt buộc trả lời thẳng:** ***"Why do we need DRO when simpler baselines match coverage?"*** (chỉ rõ lợi ích quyết định cụ thể, điều kiện tồn tại và có giữ được sau khi khớp churn hay không).
5. **Table 5 · Transfer and Decision Guide:** `Q3/2025` (2 tầng), controlled scale transformation, cross-domain stress test (nếu chạy), và hướng dẫn chọn thuật toán theo chế độ. *(Notation, proof dài, bảng độ nhạy chi tiết đẩy sang Appendix / Supplementary Material.)*

---

## 5. Bảng Ưu tiên & 3 Việc Làm Ngay Trong G0

| Thành phần | Mức ưu tiên |
| :--- | :---: |
| **MCF/TU proof (đặc biệt chứng minh phá TU + subdeterminant)** | **Cực cao** |
| **`OpLoss-DRO` duality, supremum vs. attainment & support $y\ge 0$** | **Cực cao** |
| **Data leakage $\mathcal{F}_t$ & phân tách Exploratory vs. Holdout** | **Cực cao** |
| **Endpoint $D_d$, Per-Service Churn Matching & Statistical Protocol** | **Cực cao** |
| **Novelty đối kháng với 5 nhóm prior-art (`G0-A`)** | **Cực cao** |
| **Budget estimand interpretation (`Estimand 1 vs. 2`)** | **Cao** |
| **1 tập ngoài NYC (`London`/`Seoul`)** | **Quyết định nhị phân tại Mid-Point Check (cổng tải 1 giờ)** |
| **Thêm thuật toán mới** | **Thấp (không ưu tiên)** |

**3 việc làm ngay trong `G0-Core` (timebox 3–5 ngày — không chờ `G0-Exp`):**
1. Kiểm toán mã lõi khẩn cấp cho `#4` (đơn vị swap/churn/$B$), `#5` (initial-state/day-boundary), và `#6` (residual leakage $\mathcal{F}_t$ + Yellow Tuning 61 ngày).
2. Hoàn tất soát prior-art đối kháng 5 nhóm (`v8/HOSTILE_PRIOR_ART_AUDIT.md`) + chốt nhánh **(a)/(b)/(c)** của Cổng dừng Novelty 6.2 & xác nhận trang chính thức FCDS (`#11`).
3. Viết trọn vẹn bản kiểm toán toán học (`v8/MATH_AUDIT_V8.md`) cho `Proposition 2` (2 chiều trên nghiệm tối ưu từ điển + tuple-cost TU + subdeterminant phá TU) để mở **G1** ngay.

---

## 6. Kiểm tra Phù hợp với FCDS (Đối chiếu Hướng dẫn Chính thức)

> **Nguồn đối chiếu (`21/12/2026`):** `fcds.cs.put.poznan.pl` — *Guide for Authors*, *Editorial Policy*, và *Instructions for Reviewers*. Các mục mang tính chính sách vận hành (email nộp, phí APC, `FCDS.sty` mới nhất) sẽ xác nhận lại trực tiếp trên trang gốc ở G0 (`#11`) trước khi viết.

### 6.1. Bảng đối chiếu yêu cầu FCDS $\leftrightarrow$ Plan Bản 13

| Yêu cầu của FCDS | Kế hoạch Bản 13 | Trạng thái |
| :--- | :--- | :---: |
| **Scope:** combinatorial optimization, computational complexity, decision support, ML, scheduling | Trục `C1` (MCF/TU, giới hạn tính nguyên LP) + `C2` (decision regimes) nằm đúng scope; urban mobility là miền thực nghiệm | ✅ Phù hợp |
| **Bước tiến rõ ràng so với state of the art** & tránh phân mảnh bản thảo *(editor có quyền từ chối độc lập)* | `G0-A` đối chiếu 5 nhóm prior-art + **bảng *Relationship to Previous Manuscript*** + **Cổng dừng Novelty 6.2** | ⚠️ Rủi ro lớn nhất — quyết định tại G0 |
| **Độ dài:** giới hạn chính thức thường $\le 28$ trang tạp chí | **Mục tiêu biên tập nội bộ 18–22 trang** *(không phải giới hạn cứng của journal)*, proof dài & sensitivity xuống Appendix | ✅ |
| **Abstract ~100 từ, non-technical, không `\cite`** | Abstract ~100 từ, 0 `\cite`, 0 công thức; không dùng ký hiệu/nhãn nội bộ (`D_d`, `Cửa 2`, `P4_matched`) | ✅ |
| **Keywords** đặt ngay dưới Abstract, cách nhau bằng dấu phẩy | 4–6 keywords (vd. *stable top-k selection, min-cost flow, total unimodularity, switching constraints, distributionally robust optimization, urban mobility*) | ✅ Đã khóa |
| **Địa chỉ / affiliation tác giả ở footnote trang đầu** | **Bổ sung bắt buộc** theo đúng `FCDS.sty` | 🆕 Đã khóa |
| **Đánh số mục bằng chữ số Ả Rập** (`1`, `1.1`, …) | Tuân thủ trực tiếp theo `FCDS.sty` | ✅ |
| **Hình vẽ: Alt text cho mọi hình + độ tương phản / pattern dễ đọc** | **Bổ sung bắt buộc:** viết `alt text` đầy đủ cho 100% hình và dùng màu/nét/pattern tương phản cao (đọc rõ cả khi in đen trắng) | 🆕 Đã khóa |
| **Trích dẫn `[1]`, danh mục xếp A–Z** *(tên bài không phải tiếng Anh ghi ngôn ngữ gốc trong ngoặc)* | Kiểm tự động qua `audit_manuscript_lint.py --venue fcds` | ✅ |
| **Chất lượng tiếng Anh tốt** *(viết kém có thể bị desk-reject)* | 1 vòng hiệu đính tiếng Anh thủ công (bỏ hẳn script regex đổi ngôi) | ✅ Đã khóa |
| **Đạo đức xuất bản:** không nộp song song, không ghostwriting/guest authorship, khai báo COI | **Bắt buộc xác nhận không có bản đang chờ xét tại MEV/venue khác trước khi gửi FCDS**; thêm mục *Author Contributions* & *Conflict of Interest* | ✅ Đã khóa |
| **Khai báo hỗ trợ AI (AI Disclosure)** | **Chưa nêu là bắt buộc trên Guide for Authors của FCDS** $\implies$ đánh dấu *cần xác nhận theo chính sách nhà xuất bản* (vẫn giữ sẵn câu khai báo minh bạch nội bộ) | `[cần xác nhận]` |
| **Nộp bài:** email `fcds@cs.put.poznan.pl`, PDF / LaTeX / Word (camera-ready bắt buộc source files) | `manuscript_fcds_overleaf.zip` + PDF đã soi từng trang | ✅ |
| **Open Access / APC** | Trang Open Access xác nhận bản điện tử truy cập mở, **nhưng không tự chứng minh miễn APC hiện hành** $\implies$ bắt buộc xác nhận trực tiếp với Editorial Office / chính sách nhà xuất bản trước khi nộp | `[cần xác nhận]` |
| **Reviewer chấm 6 tiêu chí, thang 10** | Ánh xạ ở Mục 4 + Checklist tự chấm 6.3 + 1 vòng *mock review* ngoài ở G5 | ✅ |

### 6.2. Cổng dừng / Chuyển hướng Novelty (Kill / Re-position Gate sau G0-A)
Vì FCDS đánh giá novelty rất gắt (editor có quyền từ chối độc lập với reviewer), `v8/HOSTILE_PRIOR_ART_AUDIT.md` bắt buộc chốt **một trong ba nhánh**:

| Kết luận G0-A | Hành động bắt buộc |
| :--- | :--- |
| **(a) Khoảng trống rõ:** chưa có công trình nào phủ đồng thời fixed-$K$ + chi phí thêm/bỏ có hướng khả phân + cap giờ $c$ + chân trời hữu hạn + ranh giới tính nguyên dưới $B$ | Giữ nguyên trục `C1` $\to$ `C2` $\to$ (`C3`) cho FCDS |
| **(b) Phép quy dẫn MCF đã là chuẩn** *(vd. trường hợp riêng của multistage uniform matroid / time-expanded MCF)* | Hạ quy dẫn MCF thành *"known reduction, applied and delimited"*; chuyển trọng tâm sang **ranh giới phá tính nguyên dưới $B$ + risk hinge** và **C2 decision regime map**; viết lại tiêu đề & contributions trước khi mở G1 |
| **(c) Cả C1 lẫn C2 đều đã bị literature bao phủ** | **Dừng nhắm FCDS**; trao đổi GVHD đổi sang venue thiên về thực nghiệm/ứng dụng, không cố ép novelty |

### 6.3. Checklist tự chấm theo form 10 điểm FCDS (điền ở G5 cùng vòng mock review ngoài)
- [ ] **01 · Novelty / Originality:** 1 đoạn trong Intro chỉ rõ bước tiến so với 5 nhóm prior-art; Table 1 có cột *"điều kiện còn khác"*.
- [ ] **02 · Mathematical & Formal Correctness:** Mọi mệnh đề có giả thiết tường minh; proof đầy đủ trong Appendix; không nhầm *supremum equality* với *attainment*; không suy NP-hard từ phản ví dụ; đếm riêng $\rho < \rho_{\min}$.
- [ ] **03 · Clarity:** 1 câu hỏi trung tâm xuyên suốt; thống nhất định nghĩa swap/churn/$B$; phân tách rõ *Exploratory* vs. *Holdout* và *reward proxy* vs. *causal utility*.
- [ ] **04 · Compactness:** 18–22 trang ($\le 28$); tối đa 5 bảng chính; không lặp số liệu giữa văn xuôi và bảng.
- [ ] **05 · Quality of Presentation:** 1 nguồn `FCDS.sty`; địa chỉ tác giả ở **footnote trang đầu**, có **Keywords**, **Alt text** cho mọi hình, hình tương phản/pattern dễ đọc khi in đen trắng, COI & Author Contributions (xác nhận chính sách AI Disclosure & APC); 0 lỗi tràn công thức/lề qua soi PDF; tiếng Anh đã hiệu đính.
- [ ] **06 · Completeness of References:** Đủ 5 nhóm prior-art + nền tảng (network flows, TU, Wasserstein DRO); kiểm DOI/arXiv từng mục; xếp A–Z.

### 6.4. Quy ước Đánh số lại & Vệ sinh Nhãn Nội bộ khi viết `main_fcds.tex`
Toàn bộ nhãn dùng trong kế hoạch (`Proposition 2`, `Theorem 1`, `Observation 1`, `Corollary 1`, `Cửa 1–3`, `G0–G5`, `P4_matched`, `V5–V8`) là **nhãn làm việc nội bộ**. Khi viết `main_fcds.tex`, đánh số lại sạch theo thứ tự xuất hiện (ví dụ mệnh đề MCF/TU trở thành *Proposition 1*) và cấu hình `audit_manuscript_lint.py --venue fcds` chặn tuyệt đối mọi nhãn nội bộ còn sót.
