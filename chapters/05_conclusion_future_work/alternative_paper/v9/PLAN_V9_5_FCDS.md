# Kế hoạch V9.5 — Tập trung Bài toán Cốt lõi cho Bài báo FCDS

**Tiêu đề mục tiêu:** *Certified Switching Prices and Regularized Joint Scheduling for Budgeted Top-$K$ Selection*  
**Tạp chí đích:** *Foundations of Computing and Decision Sciences* (FCDS; $\le 28$ trang, phản biện *single-blind*).  
**Thư mục làm việc độc lập:** `chapters/.../v9/`, `scripts/.../v9/`, `data/benchmarks/.../v9/` *(giữ nguyên toàn bộ `v5–v8` cũ, không chỉnh sửa).*

---

## 1. Bài toán & Ba Câu hỏi Khoa học Trung tâm

Xét bài toán lập lịch đầu ngày (*day-ahead*) cho một điều phối viên chọn đúng $K$ khu vực cần giám sát trong $Z$ vùng ở mỗi giờ $t \in \{0, \dots, T-1\}$ ($T = 24$), sao cho tối đa hóa tổng nhu cầu đón khách phủ được dưới hai ràng buộc thực tế:
1. **Ràng buộc chuyển đổi rời rạc:** trần số lượt đổi mỗi giờ $s_t \le c$ kết hợp **ngân sách đổi cả ngày** $\sum_{t=1}^{T-1} s_t \le B$, hoặc chịu **chi phí vận hành $\kappa$** cho mỗi lượt đổi.
2. **Dự báo nhu cầu có nhiễu:** lịch được giải từ dự báo $\hat{y}_{z,t}$ (với độ bất định $\hat{\sigma}_{z,t}$) thay vì nhu cầu thực $y_{z,t}$.

Nối trực tiếp vào **Section 4 (*Conclusion and Future Research*, tr. 15)** của **Buchheim & Hügging (OJMO, 2026, `doi:10.5802/ojmo.52`)** — công trình đã quy dẫn xong lớp chỉ có trần từng kỳ `(BNDsel_tw)` về Min-Cost Flow (`Lemma 16`, tr. 13; `Theorem 17`, tr. 14–15) và chỉ ra lớp chỉ có chi phí chuyển đổi tất định giải được bằng LP, đồng thời nhận xét rằng với **tổng biến thiên $B$** ta có DP khi $K$ cố định hoặc liệt kê phân hoạch khi $T$ cố định ($\binom{B+T-2}{T-2} \approx 8{,}8 \times 10^{13}$ lượt giải MCF ở $T=24, B=28$ — bất khả thi thực tế), **nhưng độ phức tạp tổng quát khi không cố định $K, T$ vẫn đang để ngỏ**, và gợi mở hướng **chi phí tương lai bất định** — bài báo tập trung giải quyết trọn vẹn 3 câu hỏi:

1. **RQ1 · Cấu trúc tổ hợp & Thuật toán cho ngân sách tổng $B$ (`C1`):**
   - Khi thêm ràng buộc tổng ngân sách $\sum_{t=1}^{T-1} s_t \le B$ vào mạng luồng có trần theo giờ $c$, cấu trúc tích phân nguyên bị phá vỡ ra sao, và làm thế nào dựng **toàn bộ đường biên ngân sách** kèm nghiệm nguyên có **chứng chỉ sai số cộng** mà không cần gọi MILP lặp lại hàng chục lần?
2. **RQ2 · Giá trị biên của một lượt đổi dưới nhiễu dự báo (`C2`):**
   - Bóng giá chuyển đổi $\gamma^*(B)$ tính từ dự báo $\hat{y}$ phản ánh giá trị thực đo của lượt đổi ngoài mẫu đến mức nào — khi nào sai lệch đến từ *selection bias* (*Optimizer's Curse*), khi nào đến từ hiệu ứng làm mượt dự báo?
3. **RQ3 · Tách bạch chi phí vận hành $\kappa$ và điều chuẩn chống nhiễu $\lambda\hat{\sigma}$ (`C3`):**
   - Khi mỗi lượt đổi có chi phí thực $\kappa$ và dự báo có sai số $\hat{\sigma}_{z,t}$, việc lập lịch đồng thời 24 giờ kết hợp điều chuẩn theo $\hat{\sigma}$ (giữ nguyên tính TU của mạng luồng) mang lại giá trị ròng $V_{\text{real}}(\kappa) = \sum y x - \kappa \sum s_t$ ra sao so với lập lịch thiển cận (*myopic*) và các mốc tĩnh (*static*) qua các mức $\kappa$ và độ chính xác dự báo `WAPE`?

---

## 2. Đối chiếu Công trình Lõi (Prior-Art Grid)

| Công trình | Bài toán & Kỹ thuật chính | Chênh lệch / Điểm cần chốt so với bài này | Trạng thái kiểm định |
|---|---|---|---|
| **Buchheim & Hügging (2026)** · *OJMO* 7:Art. 4 (`10.5802/ojmo.52`) | `(BNDsel_tw)` $\to$ MCF (`Lemma 16`, tr. 13; `Thm 17`, tr. 14–15); lớp phí đổi tất định giải bằng LP; §4 (tr. 15) nêu nhận xét DP ($K$ cố định) & liệt kê phân hoạch ($T$ cố định) cho tổng biến thiên $B$ | Tổng $B$ khi không cố định $K, T$ còn mở; chưa có chứng chỉ làm tròn ngân sách tổng $B$ và chưa xét dự báo nhiễu $\hat{y}, \hat{\sigma}$ | **[Đã kiểm PDF gốc]** |
| **Berger, Bonifaci, Grandoni, Schäfer (2011)** · *Math. Program.* 128:355–372 (`10.1007/s10107-009-0307-4`) | 1-budgeted matching & matroid intersection: đối ngẫu Lagrange ra 2 nghiệm kẹp + *Patching Lemma* (*gasoline puzzle*) + đoán phần tử nặng $\to$ PTAS | **Trùng khung xương** với `Thm 1`; điểm khác dự kiến: mạng hub thời gian có trọng số $0/1$ trên chỉ $m$ cung hub nên mọi chu trình đơn vị có $|\Delta s(C_j)| \le m$ (không cần ghép nội chu trình hay đoán phần tử nặng) $\to$ **kiểm tại Cổng GO/NO-GO cuối Pha 1** | **[Đọc toàn văn đầu Pha 1]** |
| **Holzhauser, Krumke, Thielen (2016)** · *JOCO* 31(4):1720–1745 (`10.1007/s10878-015-9865-y`) | *Budget-constrained minimum cost flows*: khảo sát cả 3 biến thể — liên tục (đa thức mạnh đầu tiên), nguyên theo bậc (NP-khó yếu trên series-parallel, DP giả đa thức, PTAS/FPTAS lớp đặc biệt), nhị phân phí cố định (NP-khó mạnh) | Không xét chặn cộng $\gamma^*(m-1)$ trên mạng hub thời gian $0/1$ | **[Đã kiểm siêu dữ liệu & tóm tắt xuất bản]** |
| **Holzhauser, Krumke, Thielen (2016/2017)** · `arXiv:1607.02282` (*IPL* 2017) | *On the Complexity and Approximability of Budget-Constrained Minimum Cost Flows*: thuật toán chính xác đa thức yếu + FPTAS đa thức mạnh cho `BCMCFPR` liên tục (gồm DAG) | Giải **LP phân số** $V_{\text{LP}}(B)$, không làm tròn nguyên | **[Đã kiểm PDF `arXiv:1607.02282`]** |
| **Holzhauser, Krumke, Thielen (2017)** · *EJOR* 259(3):864–872 | *A network simplex method for the budget-constrained minimum cost flow problem*: thuật toán Network Simplex tổ hợp chuyên biệt cho `BCMCFPR` liên tục | Tập trung bài liên tục `BCMCFPR`, không xét làm tròn nguyên theo chu trình trên mạng hub $0/1$ | **[Đã kiểm siêu dữ liệu & tóm tắt EJOR]** |
| **Eisner & Severance (1976)** · *JACM* 23(4):619–635 | Thuật toán chia đôi dây cung dựng toàn bộ đường biên hàm lõm từng khúc theo tham số $\gamma$ | Dùng làm khung quét đường biên cho `Alg. 1` (trích dẫn tường minh, không nhận làm mới) | **[Đã kiểm nguồn chuẩn]** |
| **Cohen, Cormode, Duffield, Lund (2016)** · *ACM TALG* 13(1):Art. 7 (`arXiv:1302.2137`) | *On the Tradeoff between Stability and Fit*: stable Top-$K$ với phí đổi / ngân sách đổi từng bước (không đồng thời trần $c$ + tổng $B$) | Không có đồng thời trần $c$ + ngân sách $B$, không có chứng chỉ làm tròn mạng luồng hay đánh giá nhiễu dự báo | **[Đã kiểm `arXiv:1302.2137`]** |
| **Doron-Arad, Kulik, Shachnai (2026)** · *Math. Program.* (`arXiv:2302.05681`) | *An EPTAS for Budgeted Matching and Budgeted Matroid Intersection via Representative Sets*: dùng tập đại diện phụ thuộc $\varepsilon$ thay cho vét cạn | Giải EPTAS nhân $(1-\varepsilon)$ cho matching/matroid intersection tổng quát; khác với chặn cộng đối ngẫu $\gamma^*(m-1)$ độc lập $K, Z, w_{\max}$ | **[Đã kiểm PDF `arXiv:2302.05681`]** |
| **Doron-Arad, Shachnai, Shmerler (2026)** · `arXiv:2609.28708` (Sep 2026) | *Tight Approximation Results for Matroid Optimization with a Linear Constraint*: EPTAS thống nhất cho lớp $\mathcal{P}$-MOL qua trao đổi theo nhóm (*bucketed exchanges*, tổng quát hóa Hassin & Levin 2004) | Tối ưu hóa xấp xỉ đa thức $(1\pm\varepsilon)$ cho 1 matroid + 1 ràng buộc tuyến tính; phân biệt với ràng buộc phủ giao matroid | **[Đã kiểm PDF `arXiv:2609.28708`]** |
| **Smith & Winkler (2006)** · *Manage. Sci.* | *Optimizer's Curse*: thiên lệch chọn lọc khi tối ưu hóa theo ước lượng nhiễu | Nền tảng lý thuyết cho `C2` (*Swap-Value Shortfall* & hiệu chỉnh bóng giá $\gamma^-$) | **[Đã kiểm nguồn chuẩn]** |
| **Olivares-Nadal & DeMiguel (2018)** · *Oper. Res.* & **Gao, Chen, Kleywegt (2024)** · *Oper. Res.* | Tương đương giữa chuẩn phạt $L_1$/phí giao dịch và DRO Wasserstein bậc 1 | Nền tảng lý giải vì sao `Joint κ + DiagL1` giữ tính TU và thay thế hiệu quả hinge DRO nặng trong bài toán này | **[Đọc toàn văn đầu Pha 1]** |

---

## 3. Khung Toán học & Phương pháp (Cốt lõi của Bài)

### 3.1. Mô hình nền & Preliminaries
- Trình bày ngắn gọn mạng DAG-MCF cho lớp không-$B$ (ghi nhận Buchheim & Hügging 2026, `Lemma 16`–`Thm 17` cho trần $s_t \le c$ và tính giải được bằng LP của chi phí chuyển đổi tất định), mở rộng đồng thời **phí cung hub $\gamma_t \ge 0$** (chi phí vận hành $\kappa$) và **phí có hướng $\gamma^+_{z,t}, \gamma^-_{z,t}$** với $\gamma^+_{z,t} + \gamma^-_{z,t} \ge 0$ (điều chuẩn $\lambda\hat{\sigma}_{z,t}$), triệt self-swap bằng thứ tự từ điển, và thế Johnson cụt.
- **Lemma 1 (Chiếu tương đương LP nén $\leftrightarrow$ DAG):** Dưới $\gamma^+_{z,t} + \gamma^-_{z,t} + \gamma_t \ge 0$, LP nén $(x, a, r)$ và DAG-MCF có cùng giá trị tối ưu và cùng nghiệm đỉnh nguyên (dùng *dual simplex* hoặc *IPM + crossover*).

### 3.2. Đóng góp Lý thuyết & Thuật toán `C1` (Trả lời RQ1 — Chốt vị thế qua Cổng Pha 1)
- **Proposition 1 (Chứng chỉ phá TU khi có $B$):** Trên thể hiện $K=1, T=3\,(m=2), Z=2, c=1, B=1$, ma trận mạng mở rộng chứa ma trận con $5\times 5$ (`B_5`) có $|\det B_5| = 2$ (chứa trực tiếp hàng ngân sách $B$), cho $V_{\text{LP}} = 3/2$ vs. $V_{\text{IP}} = 1$ (gap $= 1/2$).
- **Theorem 1 (Đối ngẫu Lagrange & Làm tròn Chu trình có Chứng chỉ):**
  1. $V_{\text{LP}}(B) = \min_{\gamma \ge 0}[V_{\text{fee}}(\gamma) + \gamma B]$.
  2. Với $m = T - 1$ cung hub: nếu $\gamma^* = 0$, lấy trực tiếp luồng tối ưu từ điển $f^-$ tại $\gamma = 0$ (0 self-swap, gap $= 0$). Nếu $\gamma^* > 0$, mọi luồng tối ưu tại $\gamma^*$ đều tự động không chứa self-swap; phân rã bảo toàn dấu (*conformal unit-cycle decomposition*) của $f^+ - f^-$ tạo lịch nguyên khả thi $\hat{x}$ ($s(\hat{x}) \le B$) thỏa mãn chặn độc lập $K, Z$:
     $$0 \le V_{\text{LP}}(B) - V_{\text{IP}}(B) \le V_{\text{LP}}(B) - V(\hat{x}) = \gamma^*(B - s(\hat{x})) \le \gamma^*\!\left(\max_{j:\,\Delta s(C_j)>0}\Delta s(C_j) - 1\right) \le \gamma^*(m - 1).$$
  3. Chặn đạt **chặt tại $m = 2$** (từ Proposition 1); tính chặt cho $m \ge 3$ và độ phức tạp đồng thời $c + B$ được đặt rõ là câu hỏi mở.
- **Corollary 1 (Ngân sách mềm):** Giữa nghiệm sát dưới $s_\le \le B$ và sát trên $s_\ge \ge B$ từ cùng phân rã chu trình, tồn tại lịch nguyên tối ưu tại $\gamma^*$ có độ lệch ngân sách $\min(B - s_\le, s_\ge - B) \le \lfloor m/2 \rfloor$.
- **Algorithm 1 (*Full-Frontier Eisner–Severance* + *Lift-Once Cycle Subset-Sum DP*):**
  1. Dùng vòng lặp **Eisner–Severance (1976)** giải bài TU-LP nén trên HiGHS (ngưỡng dừng tương đối $\varepsilon_{\text{tol}} = 10^{-8}\max(1,|V(x_L)|)$) để tìm chính xác $\gamma^*$ cho một mức $B$ hoặc quét **toàn bộ các điểm gãy đường biên $B \in \{0,\dots,mc\}$**.
  2. **Lift-Once:** Nâng 1 lần duy nhất cặp nghiệm nguyên kẹp $(x_R, x_L) \mapsto (f^-, f^+)$ lên DAG, phân rã chu trình đơn vị $0$-cost, rồi chạy **Cycle Subset-Sum DP** trên $[0, mc]$ (dùng cả chu trình $\Delta s > 0$ và $\Delta s < 0$) để tối đa hóa $s(\hat{x}) \le B$ (thường chạm thẳng gap $= 0$).
  3. **Chứng chỉ đối ngẫu yếu:** Với mọi $\gamma_{\text{mid}} \ge 0$, $V_{\text{fee}}(\gamma_{\text{mid}}) + \gamma_{\text{mid}}B - V(\hat{x})$ luôn là cận trên hợp lệ cho $V_{\text{IP}}(B) - V(\hat{x})$, đồng thời dùng $V(\hat{x})$ làm *warm-start* nếu cần gọi MILP khép nốt phần dư.

### 3.3. Định lượng Bóng giá dưới Nhiễu `C2` (Trả lời RQ2)
- Vì $V_{\text{LP}}(B)$ lõm từng khúc theo $B$, siêu vi phân tại điểm nguyên $B$ là khoảng $[\gamma^+_{\text{right}}(B), \gamma^-_{\text{left}}(B)]$; chọn **bóng giá biên trái $\gamma^-_{\text{left}, d}(B)$** (giá trị cơ hội của lượt đổi thứ $B$; bằng `0` khi $B$ dư) và luôn báo kèm tỷ lệ ngày ngân sách chặt $p_{\text{bind}}(B)$.
- Tách bạch 2 phép đo (dùng lịch nguyên chính xác $x_d(B)$ để không trộn sai số làm tròn với sai số dự báo):
  1. **Swap-Value Shortfall (*Optimizer's Curse*, đúng trọng số $\Delta s_d$):** so sánh trực tiếp giá trị biên gộp dự báo với thực đo trên cùng tập ngày:
     $$\widehat{\Delta V}_{\text{pred}}^{\text{pool}}(B_1, B_2) = \frac{\sum_{d=1}^{N} \hat{y}_d^\top (x_d(B_2)-x_d(B_1))}{\sum_{d=1}^{N}(s(x_d(B_2))-s(x_d(B_1)))} \quad\text{vs.}\quad \widehat{\Delta V}_{\text{real}}^{\text{pool}}(B_1, B_2) = \frac{\sum_{d=1}^{N} y_d^\top (x_d(B_2)-x_d(B_1))}{\sum_{d=1}^{N}(s(x_d(B_2))-s(x_d(B_1)))}.$$
  2. **Shadow-Price Calibration (Dự báo vs. Oracle):** so sánh $\gamma^-_{\text{left, pred}, d}(B)$ với $\gamma^-_{\text{left, oracle}, d}(B)$ (trên toàn bộ $N$ ngày và tập ngày chặt $B$), làm rõ tương tác giữa *selection bias* và *forecast smoothing*.

### 3.4. Ma trận Lập lịch Điều chuẩn `2 × 3` cho `C3` (Trả lời RQ3)
Đánh giá trực tiếp trên giá trị ròng $V_{\text{real}}(\kappa) = \sum y x - \kappa \sum s_t$ (báo theo **pickups/giờ** và **% khoảng cách từ `Static` tới `Cap-Oracle`**):

| Chế độ | Không điều chuẩn (Plug-in biết $\kappa$) | Điều chuẩn phí đồng nhất ($\kappa + \delta$) | Điều chuẩn theo sai số ($\kappa + \lambda\hat{\sigma}$) |
|---|---|---|---|
| **Myopic (1h)** | `Myopic Plug-in` ($\Delta\hat{y} > \kappa$) | `Myopic Tuned-Fee` ($\Delta\hat{y} > \kappa + \delta_{\text{myo}}$) | `Myopic κ + σ-Buffer` ($\Delta\hat{y} > \kappa + \lambda_{\text{myo}}(\hat{\sigma}_+ + \hat{\sigma}_-)$) |
| **Joint (24h TU-LP)** | `Joint Plug-in` ($\gamma_t = \kappa$) | `Joint Tuned-Fee` ($\gamma_t = \kappa + \delta_{\text{jnt}}$) | `Joint κ + DiagL1` ($\gamma_t = \kappa$, $\gamma^\pm_{z,t} = \lambda\hat{\sigma}_{z,t}$) |

- **Tính đẹp của cấu trúc & Khóa bảo toàn TU:** `Joint κ + DiagL1` giữ trọn tính TU ($2\lambda\hat{\sigma}_{z,t} + \kappa \ge 0$), tách sạch chi phí vận hành thật $\kappa$ (trên cung hub) khỏi điều chuẩn chống nhiễu $\lambda\hat{\sigma}$ (trên cung thêm/bỏ). Khi cài đặt và dò lưới `C3`, **bắt buộc khóa $\kappa + \delta \ge 0$ (tức $\delta \ge -\kappa$)** cho `Joint Tuned-Fee` và **$\lambda \ge 0$ (với $\kappa \ge 0$)** cho `Joint κ + DiagL1` để đảm bảo $\gamma^+_{z,t} + \gamma^-_{z,t} + \gamma_t \ge 0$ và bảo toàn tính TU trên mọi cấu hình.
- **4 mốc đối chiếu công bằng:** `Static-24h Top-K` (0 swap), `Static-Hourly Top-K (Cap-c)` (học từ `May–Jun 2025`, trả đúng $\kappa$), `Unconstrained Top-K`, và `Cap-Oracle(κ)`.
- **Lưới $\kappa$:** trải từ `0` qua các phân vị của $\gamma^-_{\text{left, pred}}$ trên Tuning tới ngưỡng đứng yên $\kappa_{\text{static}}$ và $1{,}25\,\kappa_{\text{static}}$.
- **Độ nhạy theo chất lượng dự báo (`WAPE`) & Quy ước cutoff nhân quả đồng bộ:** đo đồng thời trên 3 độ trễ dự báo (**lag 1 ngày**, **lag 7 ngày**, **lag 14 ngày / F2**). Với ngày đánh giá $d$ và độ trễ $L \in \{1, 7, 14\}$, tập thông tin nhân quả được khóa tại $\mathcal{F}_{d-L}$ (cutoff $c_{\text{cut}}(L) = L$ ngày): cả dự báo $\hat{y}^{(L)}_d$ lẫn ngân hàng residual $M = 28$ ngày $\{y_s - \hat{y}^{(L)}_s\}$ dùng để tính $\hat{\sigma}_{z,t}$ (bỏ ngày DST `2025-03-09` và lùi thêm 1 ngày khi cần để đủ đúng $M = 28$ ngày hoàn chỉnh) đều **chỉ dùng các ngày đã quan sát $s \le d - L$**, đảm bảo phép so `WAPE` giữa 3 mức lag hoàn toàn đồng bộ và không rò rỉ.

---

## 4. Dữ liệu, Thiết kế Thực nghiệm & Kỷ luật Sạch

- **Dữ liệu sẵn có trên đĩa (không cần tải mới):**
  - **NYC 2025 (HVFHV & Yellow):** `hvfhv_2025_hourly_zone_counts.parquet` & `yellow_2025_hourly_zone_counts.parquet` (`01/01–30/09/2025`). Chuẩn hóa pad về cố định **263 zones**; bỏ ngày đổi giờ DST `2025-03-09` (khi 1 trong 4 lag `{14,21,28,35}` rơi trúng `2025-03-09`, lấy trung bình 3 lag hợp lệ còn lại để không sinh `NaN` và giữ đủ $M=28$).
  - **Chiều thời gian chuẩn:** Tune duy nhất trên **`May–Jun 2025` (61 ngày)** $\to$ Đánh giá chính trên **`Q3/2025` (92 ngày)**.
  - **NYC 2026 (`Q3/2026`, HVFHV & Yellow):** Chạy đủ 6 ô như kiểm tra lặp đa năm (*secondary multi-year check*).
  - **London Santander Cycles 2025 (`Z = 810`):** Dùng cho benchmark tính toán quy mô lớn ở `C1`.
- **Thống kê gọn, nhất quán:** Dùng **paired circular MBB-7d trên trọn `N = 92` ngày** cho mọi hiệu số chính (bỏ toàn bộ `Holm-8`, `LOZO`, `Spearman gộp c`, `Table 4 DRO` và độ lệch 91 vs. 92 ngày). Rút bài học DRO còn **1 đoạn ~6 dòng** ở phần Discussion (dẫn Gao, Chen, Kleywegt 2024). Bỏ từ *"lookahead"*, dùng *myopic vs. joint day-ahead scheduling*.

---

## 5. Lộ trình 4 Pha Tập trung Nghiên cứu

### Pha 1 · Kiểm định Độc lập Prior-Art, Cổng GO/NO-GO & Đặc tả Toán (2–3 ngày)
1. **Đọc toàn văn 6+1 PDF lõi trước khi viết chứng minh:** `Berger, Bonifaci, Grandoni, Schäfer (2011)` (*gasoline puzzle* / Patching Lemma), `Holzhauser, Krumke, Thielen (2016/2017)` (BCMCFP liên tục & bản nguyên), `Cohen et al. (2016) §5.1`, `Doron-Arad et al. (2026)`, `Olivares-Nadal & DeMiguel (2018)`, `Gao, Chen, Kleywegt (2024)`. *(Đã kiểm trực tiếp PDF `Buchheim & Hügging 2026` và `Holzhauser et al. arXiv:1607.02282`; xác minh `Mandi et al. 2024` là JAIR Vol. 81, tr. 1623–1701, `doi:10.1613/jair.1.15320`.)*
2. **Cổng GO/NO-GO cuối Pha 1 (chốt định vị `C1` theo 3 nhánh dứt khoát trước khi mở Pha 2):**

| Kết quả đọc `Berger et al. (2011)` & `Holzhauser et al. (2016/2017)` | Nhánh hành động |
|---|---|
| **Nhánh A · Khác biệt thực chất:** Chặn $\gamma^*(m-1)$ độc lập $K, Z, w_{\max}$ trên $m$ cung hub $0/1$ (không cần ghép nội chu trình hay đoán phần tử nặng như PTAS) thực sự mới | Giữ `Theorem 1` làm **centerpiece của `C1`**; viết 1 đoạn delta đối chiếu trực diện với *gasoline puzzle* (`Berger 2011`) và `BCMCFP` (`Holzhauser 2016/2017`). |
| **Nhánh B · Bị subsume một phần:** Ý tưởng làm tròn chu trình giữa 2 nghiệm Lagrange kẹp cho luồng $0/1$ đã có dạng tổng quát tương tự | Hạ `Theorem 1` thành **Lemma/Proposition** (trích rõ kế thừa); đẩy **Algorithm 1** (*Full-Frontier Eisner–Severance* + *Lift-Once Cycle Subset-Sum DP* + chứng chỉ đối ngẫu yếu) lên làm đóng góp chính của `C1`. |
| **Nhánh C · Bị subsume hoàn toàn:** Cả định lý chặn cộng lẫn khung thuật toán dựng đường biên đều bị bao hàm | Chuyển trọng tâm bài báo sang **`C2 + C3`** (*Shadow-Price Calibration / Swap-Value Shortfall* + tách bạch $\kappa$ vs. $\lambda\hat{\sigma}$ trong lớp TU qua ma trận `2 × 3` theo `WAPE`), giữ phần làm tròn làm *Preliminaries* có trích dẫn. |

**Kết quả Cổng GO/NO-GO cuối Pha 1 (ĐÃ CHỐT):** **Nhánh A** (kèm diễn đạt trung thực) — xem [PRIOR_ART_AUDIT_V9.md](PRIOR_ART_AUDIT_V9.md) và [MATH_SPEC_V9.md](MATH_SPEC_V9.md). *Ghi chú:* bản PDF gốc của `Berger et al. (2011)` trên CWI trả lỗi 404 nên cơ chế *gasoline puzzle* / $2w_{\max}$ được đối chiếu qua `Doron-Arad et al. (2023/2026)` và siêu dữ liệu Springer/IDSIA; tác giả kiểm lại PDF qua quyền truy cập trường trước khi nộp cuối.

3. **Soạn `v9/MATH_SPEC_V9.md`** bám đúng **Nhánh A** đã chốt: Preliminaries (Buchheim & Hügging 2026), `Lemma 1`, `Proposition 1`, `Theorem 1`, `Corollary 1`, `Algorithm 1`, Remark độ phức tạp mở. *(Các bài phụ `Heeger 2021`, `Genov 2024–2025`, `Godahewa 2025`, `Chen et al. 2026` kiểm ở Pha 4 khi chốt `Related Work`.)*

### Pha 2 · Cài đặt Bộ giải & Thực nghiệm Tính toán `C1` (3 ngày)
1. Cài `scripts/chapter_05/alternative_paper/v9/data_v9.py` (loader 263 zones + DST) và `chord_cycle_solver.py` + unit test (LP nén $\leftrightarrow$ DAG $\le 10^{-8}$, 0 self-swap, witness $m=2$, chứng chỉ đối ngẫu yếu 100%).
2. Chạy **Thực nghiệm 1 (RQ1):**
   - **Full-Frontier Sweep** trên NYC 2025 (`Z=263`) và London 2025 (`Z=810`): so sánh thời gian dựng cả đường biên ngân sách của `Algorithm 1` vs. HiGHS MILP (tách `build_s / presolve_s / solve_s`).
   - **Scaling & Stress Test:** mở rộng $Z \in \{263, 810, 2000\}$, $T \in \{24, 48\}$, $K \in \{10, 20\}$ kèm mẫu phân số cao kiểu chuỗi $B_5$ để đo tỷ lệ **gap $= 0$**, phân phối kích thước chu trình thực tế $\max_j \Delta s(C_j)$ so với $m-1$, và chất lượng *warm-start*.

### Pha 3 · Thực nghiệm Bóng giá `C2` & Ma trận Lập lịch `C3` (3–4 ngày)
1. Chạy nhanh kiểm tra `Static-24h` / `Static-Hourly` vs. Dynamic trên `May–Jun 2025` để xác nhận quy mô hiệu ứng và khóa lưới $\kappa$ + siêu tham số 4 ô có penalty trên tập Tuning.
2. Chạy **Thực nghiệm 2 (RQ2 — `C2`):** Đo $p_{\text{bind}}(B)$, $\widehat{\Delta V}_{\text{pred}}^{\text{pool}}$ vs. $\widehat{\Delta V}_{\text{real}}^{\text{pool}}$, và $\gamma^-_{\text{left, pred}}$ vs. $\gamma^-_{\text{left, oracle}}$ trên `Q3/2025` (HVFHV & Yellow) qua 3 độ trễ dự báo (`lag 1 / 7 / 14`).
3. Chạy **Thực nghiệm 3 (RQ3 — `C3`):** Ma trận `2 × 3` + 4 mốc tham chiếu theo $V_{\text{real}}(\kappa)$ trên `Q3/2025` (kèm độ nhạy `WAPE` theo lag `1 / 7 / 14`), kiểm tra cuốn chiếu liên tục **`2.208h`** (đủ 6 ô + `Static-24h`), và lặp kiểm tra trên **`Q3/2026`** (đủ 6 ô). Báo cáo trung thực đúng bản đồ chế độ thắng–hòa–thua thu được từ dữ liệu.

### Pha 4 · Viết Bản thảo `FCDS.sty` (18–22 trang) & Trao đổi Thầy Trí (4–5 ngày)
- Cấu trúc gọn **7 mục**:
  1. *Introduction* (bài toán điều phối watchlist, nối trực tiếp 2 câu hỏi mở Buchheim & Hügging 2026, 3 RQ)
  2. *Related Work* (bộ tài liệu đã xác minh theo nhánh đã chốt, `Table 1` thoáng)
  3. *Problem Formulation, Preliminaries, and Scheduling Policies* (tách $\kappa$ vs. $\lambda\hat{\sigma}$, $V(\kappa)$, 4 mốc, ma trận `2 × 3`)
  4. *Lagrangian Duality, Non-TU Witness, and Certified Cycle-Rounding* (`Lemma 1`, `Prop. 1`, `Theorem 1`, `Corollary 1`, `Algorithm 1`)
  5. *Computational Analysis of Budgeted Scheduling* (Thực nghiệm 1: Full-Frontier, NYC, London, Scaling)
  6. *Switching Prices and Regularized Scheduling Under Forecast Noise* (Thực nghiệm 2 & 3: `C2`, `C3`, độ nhạy `WAPE`, rolling `2.208h`, 2026, và 1 đoạn ngắn 6 dòng về DRO)
  7. *Limitations & Conclusion*
- Chuẩn hóa nộp FCDS: `fcds.sty`, macro `Nguy\~{\^{e}}n Mai K\`{y}` (0 warning Tectonic), footnote affiliation trang 1, `accsupp` alt-text cho mọi hình, xóa sạch biệt ngữ nội bộ, công bố repo + Zenodo DOI + script tái lập.
- Trao đổi bản thảo và kết quả với **ThS. Nguyễn Hồ Duy Trí** trước khi gửi `fcds@cs.put.poznan.pl`.
