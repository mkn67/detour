# Kế Hoạch V8 (Bản 3 — Hợp Nhất & Nâng Cấp) · Alt Paper Hướng Tới FCDS (Ba Lan)

> **Mục tiêu:** Đưa Alt Paper (*Stable Top-$K$ Hotspot Selection*) lên chuẩn bài báo tạp chí **Foundations of Computing and Decision Sciences (FCDS, Poznań University of Technology, Ba Lan)** với kỷ luật thực nghiệm nghiêm ngặt, đóng góp toán–thuật toán trung thực, và tập dữ liệu xác nhận độc lập ngoài NYC (Châu Á / Châu Âu, từ 2023 trở đi).
> Các mục chưa tự kiểm tra trực tiếp được đánh dấu rõ `[chưa kiểm]`.

---

## 0. Nguyên tắc, Đích nộp & Phân vai dữ liệu

1. **Đích ưu tiên:** *Foundations of Computing and Decision Sciences (FCDS)* — Poznań University of Technology.
   - Đã kiểm tra: DOAJ ghi không thu APC; scope bao trùm *Combinatorial Optimization*, *Decision Sciences*, *Intelligent Decision Support Systems*, *Machine Learning / Data Mining*; chỉ mục WoS ESCI & Scopus (Q3/Q4 tuỳ năm/nhóm ngành — không khẳng định cứng Q3).
   - Kênh nộp đã kiểm từ `fcds.cs.put.poznan.pl`: gửi email tới Editorial Office (`FCDS@cs.put.poznan.pl` — kiểm tra lại trực tiếp trên trang chủ trước khi gửi); có sẵn mẫu `FCDS.sty` (LaTeX), `FCDSCameraReady.dot` (Word) và Typst.
2. **Đạo đức xuất bản & thứ tự ưu tiên:**
   - **Một nơi một lúc:** Tuyệt đối không nộp song song FCDS, MEV và IEEE MDM.
   - **Báo thầy trước khi chốt chuyển đích:** Vì thầy từng gợi ý MEV, cần trao đổi xác nhận trước khi chốt FCDS.
   - **Đồ án mẹ ưu tiên cao hơn:** Nếu phần luận văn / bài chính còn việc chưa chốt, tạm dừng plan này.
   - *(Ghi chú tham chiếu: IEEE MDM 2027 dự kiến hạn 25/01/2027 `[chưa kiểm trang CFP chính thức]`, giới hạn 10 trang kể cả phụ lục theo CFP MDM 2026 — không phù hợp nếu muốn trình bày đầy đủ chứng minh + 3 tập dữ liệu.)*
3. **Kỷ luật khoa học & khoá giao thức:**
   - Khoá giao thức bằng **SHA-256 + git tag trước khi chạy**: `v8-oploss-mcf-frozen` (Pha 1) và `v8-external-frozen` (Pha 2).
   - Báo cáo trung thực **cả kết quả dương, hoà và âm**, giữ nguyên toàn bộ caveat đã phát hiện (`H2` phần lớn cơ học, `Pure Diag L1 ≈ Swap-Risk`, lợi ích `c=2` vỡ khi bỏ Zone 231).
4. **Phân vai dữ liệu (ghi cứng vào protocol, không đánh tráo nhãn):**

| Tập dữ liệu | Vai trò khoa học | Ghi chú kỷ luật |
| :--- | :--- | :--- |
| **HVFHV Tuning (`n=61`)** | Chọn siêu tham số (`λ, β, κ, M`) | Nơi duy nhất được chọn tham số cho `OpLoss-DRO` & `σ-Hysteresis` |
| **HVFHV Benchmark (`n=92`) & Yellow Taxi (`n=92`)** | **Exploratory / Post-hoc** (đối với `OpLoss-DRO`) | `OpLoss-DRO` được thiết kế sau khi đã thấy kết quả 2 tập này — tạo tag mới **không** biến chúng thành confirmatory |
| **Tập thứ 3 ngoài NYC (Châu Á / Châu Âu, 2023+)** | **Confirmatory zero-shot duy nhất** | Chạy zero-shot nguyên cấu hình khoá từ `HVFHV Tuning` |
| **HVFHV 2025 (tuỳ chọn)** | **Out-of-time check** | Gọi đúng tên là *out-of-time*, không gọi là cross-domain |

---

## 1. Chẩn đoán hiện trạng & Động lực V8

### 1.1. Lỗi trình bày & ngữ pháp ở bản hiện tại (MDM / MEV)
- **Bản MDM (`main.pdf`, 13 trang):** Công thức `(13)–(14)` trong `Appendix A` (trang 11) tràn ngang rãnh cột, đè lên chú thích `Fig. 5` và `Step 2`.
- **Bản MEV (`main_mev.pdf`, 24 trang):** Lỗi ngữ pháp nặng từ script đổi ngôi tự động (`"This study formulate ... and specialize"`, `"this study have"`, `"standard additive residuals are compared e_add ..."`, `"Variant-relative calibration is reported CalRatio_rel ..."`), `--artifact` thành en-dash `–artifact`, chuỗi `\texttt` tràn lề phải, dư khoảng trắng `Table 2 )`.
- **Quyết định kỹ thuật:** **Bỏ hẳn script đổi ngôi bằng regex.** Bản FCDS (`publication_fcds/main_fcds.tex`) là **một nguồn LaTeX duy nhất**, viết tay chuẩn văn phong tạp chí, biên dịch và soi từng trang PDF.

### 1.2. Các lỗ hổng khoa học cốt lõi & Giả thuyết cần kiểm chứng
1. **Giả thuyết `H-Op` (chưa khẳng định là sự thật trước khi chạy):** Hàm lỗ của `Swap-Risk` cũ (`Error-DRO`) là $\max(0, -e^\top \Delta x)$, bỏ qua biên lãi dự báo $\hat{y}^\top \Delta x$, nên có nguy cơ phạt oan cú swap biên dày (ví dụ dự báo $+100$, sai số $-30 \Rightarrow$ thực lãi $+70$ bị phạt $30$, nặng hơn cú swap dự báo $+5$, sai số $-20 \Rightarrow$ thực lỗ $-15$ bị phạt $20$). Đây là **một giả thuyết** giải thích vì sao `Swap-Risk` cũ hòa `Greedy` về conditional `Neg.%` (`24,76% vs. 24,67%` HVFHV) và kém chọn lọc hơn `ConstCost` ở tầng High-$\hat{\sigma}$ *(đã xác nhận số nguyên chính xác từ `v6_sigma_tertiles.csv`: HVFHV `103/83 = 1,241` vs `69/51 = 1,353`; Yellow `96/74 = 1,297` vs `71/48 = 1,479` — Pha 0 vẫn đối chiếu lại trực tiếp từ schedule logs)*. Cũng có khả năng swap biên vốn có biên lãi nhỏ nên `OpLoss-DRO` không tách xa — phải kiểm nghiệm thực tế.
2. **Thiếu chiều sâu tối ưu tổ hợp (gu chính của FCDS):** `HiGHS` đang dùng như hộp đen; chưa có phân tích cấu trúc đồ thị, tính TU, LP relaxation gap, nguyên nhân timeout của `Pure SAA`, và khả năng mở rộng runtime.
3. **External validity yếu & trình bày dày chữ:** Hai tập hiện tại đều là NYC (cùng 263 zone, cùng quý 3/2026); nhiều đoạn tường thuật dày số (§V-C(3), §V-D(1), §V-E) cần gom thành bảng gọn.

---

## 2. Hai đóng góp toán–thuật toán của V8 (định vị khiêm tốn, chặt chẽ)

### 2.1. Proposition 2: Quy dẫn Min-Cost Flow & Phân tách Đa diện (TU Dichotomy)
- **Phạm vi:** Bài toán Top-$K$ trên $\mathcal{X}(I, K, c, \infty)$ với **mọi** chi phí chuyển đổi tách theo vùng không âm $w_{z,t}^{\text{add}} a_{z,t} + w_{z,t}^{\text{rem}} r_{z,t}$ (bao gồm `Nominal(c)`, `ConstCost(γ)`, `Pure Diag L1(λ)`, `PropConstCost(κ)`). Stage 2 (tối thiểu churn trong $\epsilon$) tương ứng thêm chi phí dương nhỏ trên cung thêm vào.
- **Đồ thị phân tầng ($O(TZ)$ đỉnh, $O(TZ)$ cung):**
  - Tách nút $(z,t)^{\text{in}} \to (z,t)^{\text{out}}$ (dung lượng $1$, chi phí $-\hat{y}_{z,t}$).
  - Cung giữ: $(z,t-1)^{\text{out}} \to (z,t)^{\text{in}}$ (dung lượng $1$, chi phí $0$).
  - Cung rút: $(z,t-1)^{\text{out}} \to H_t$ (dung lượng $1$, chi phí $w_{z,t}^{\text{rem}}$).
  - Cung hub cap giờ: $H_t \to H'_t$ (dung lượng $c$, chi phí $\gamma_t \ge 0$).
  - Cung thêm: $H'_t \to (z,t)^{\text{in}}$ (dung lượng $1$, chi phí $w_{z,t}^{\text{add}}$).
  - Nguồn $S$ cấp $1$ đơn vị vào $(z,0)^{\text{in}}$ với $I_z=1$, bảo toàn tổng luồng $K$ tới đích $T_{\text{sink}}$.
- **Phát biểu (chứng minh đầy đủ trong phụ lục):**
  1. **Không có ràng buộc ngân sách ngày $B$:** Ma trận ràng buộc là ma trận liên thuộc đồ thị có hướng $\implies$ **Totally Unimodular (TU)** $\implies$ LP relaxation gap $= 0$, giải chính xác trong thời gian đa thức.
  2. **Có ràng buộc ngân sách ngày $B$** (hoặc lát cắt hinge $u_t^{(s)}$): Tính TU có thể bị phá vỡ; cung cấp **phản ví dụ tường minh $8 \times 25$** (`gap = 0,165`, `max_frac = 0,50`). Hai phép chạy SciPy (`4,55e-13` và `0,165`) chỉ là *numerical sanity check*, không thay thế chứng minh toán.
- **Hệ quả (phát biểu chính xác, không nói quá):**
  - `ConstCost(γ)` là bài toán **Lagrange hoá ràng buộc $B$** trên đa diện TU; do có thể tồn tại duality gap, quét $\gamma \ge 0$ chỉ chạm chính xác các mức ngân sách nằm trên **bao lõm trên (upper concave envelope)** của hàm giá trị $v(B)$.
  - Khi $B$ không chặt tại nghiệm tối ưu của bài toán không-$B$, nghiệm đó đồng thời tối ưu cho bài toán có-$B$. Cần đo **tỉ lệ ngày $B$ chặt** và **tốc độ thực tế** (HiGHS hiện $\approx 0,9\text{ s/ngày}$) chứ không hứa trước mức tăng tốc.
- **Giả thuyết `H-TU` & `H-Degeneracy` (kiểm chứng thay vì suy đoán):** Vì `Swap-Risk` cũng chứa lát cắt hinge nhưng 92/92 certified, việc vỡ TU một mình không đủ giải thích timeout `14–82/92` của `Pure SAA`. Pha 1A sẽ đo trực tiếp cho tất cả các họ MILP: **(i) Root LP gap**, **(ii) Số B&B nodes của HiGHS**, và **(iii) Tỷ lệ suy biến/đối xứng** (tỷ lệ slack $u_t^{(s)}=0$ và biến phân số ở nghiệm gốc) để kiểm tra xem liệu sàn $\beta \hat{\sigma}$ có đóng vai trò *symmetry-breaking / LP tightening* hay không. Nếu dữ liệu không ủng hộ thì bỏ giải thích này.

### 2.2. `OpLoss-DRO`: Đối ngẫu $1$-Wasserstein trên Hàm Lỗ Vận hành Thật
- **Công thức:** Thay hàm lỗ sai số thuần bằng lỗ vận hành thật:
  $$\ell_t^{\text{op}}(e) = \max\!\big(0,\; -(\hat{y}_t + e)^\top \Delta x_t\big), \qquad \tilde{u}_t^{(s)} \ge -\sum_{z=1}^Z \big(\hat{y}_{z,t} + e_{z,t}^{(s)}\big)(x_{z,t} - x_{z,t-1}),\quad \tilde{u}_t^{(s)} \ge 0.$$
  Vẫn **0 biến nhị phân mới**. Do phép tịnh tiến $-\hat{y}_t^\top \Delta x_t$ không đổi hằng số Lipschitz $L_t(x) = \sum_z \hat{\sigma}_{z,t}(a_{z,t}+r_{z,t})$ theo metric $c_t$, đối ngẫu $1$-Wasserstein chính xác trên $\mathbb{R}^Z$ giữ nguyên dạng Theorem 1:
  $$\sup_{\mathbb{Q}\in\mathbb{B}_\rho(\hat{\mathbb{P}}_{M,t})} \mathbb{E}_{\mathbb{Q}}\!\left[\ell_t^{\text{op}}(e)\right] = \frac{1}{M}\sum_{s=1}^M \tilde{u}_t^{(s)} + \rho L_t(x).$$
- **Diễn giải trung thực & Rủi ro cần chốt chặn bằng baseline:**
  - Mục tiêu tương đương `lãi kỳ vọng − λ · (lower partial moment của lãi ròng) + phần Pure Diag L1`.
  - **Rủi ro chính:** Vì hinge chỉ kích hoạt khi biên dự báo mỏng, `OpLoss-DRO` có thể hành xử gần như một ngưỡng thích nghi theo $\hat{\sigma}$ (tức Hysteresis chuẩn hoá độ bất định).
  - **Thiết kế bảng đối chứng 3 trục (Factorial Design — tránh bỏ sót đối thủ thật):**

| Baseline / Phương pháp | Lookahead (24h)? | Margin-aware ($\hat{y}^\top \Delta x$)? | Kịch bản chung ($M=28$)? |
| :--- | :---: | :---: | :---: |
| `Hysteresis` (ngưỡng $\tau$) | Myopic | Có (ngưỡng cố định) | Không |
| **`σ-Hysteresis`** *(bắt buộc mới: swap nếu biên $> \kappa\hat{\sigma}$)* | Myopic | Có (theo $\hat{\sigma}$) | Không |
| `MCF-ConstCost (γ)` | Có (đa thức không-$B$) | Gián tiếp (trừ $\gamma$) | Không |
| `MCF-PureDiagL1 (λ_diag)` | Có (đa thức không-$B$) | Gián tiếp (trừ $\lambda_{\text{diag}}\hat{\sigma}$) | Không |
| `Error-DRO` (`Swap-Risk` cũ) | Có (MILP) | Không (chỉ $-e^\top \Delta x$) | Có |
| **`OpLoss (β=0)`** *(ablation mới)* | Có (MILP) | Có | Có (không sàn $L_1$) |
| **`OpLoss-DRO` (mới)** | Có (MILP) | Có | Có + sàn $L_1$ |

---

## 3. Kế hoạch thực thi theo 5 Pha (Pha 0 → Pha 4)

### Pha 0 · Chuẩn bị & Xác nhận *(0,5 ngày)*
1. **Kiểm toán lại số động lực từ schedule logs:** Đối chiếu trực tiếp đếm giờ High-$\hat{\sigma}$ (`103/83` vs `69/51` HVFHV; `96/74` vs `71/48` Yellow) từ lịch trình gốc, xác nhận khớp `v6_sigma_tertiles.csv`.
2. **Chốt đích nộp với GVHD:** Báo thầy về phương án nộp FCDS (Poznań) trước MEV và xác nhận đồ án mẹ đã xong/không bị ảnh hưởng.
3. **Tải kiểm tra `FCDS.sty` chính thức** từ `http://fcds.cs.put.poznan.pl/` để xác nhận cứng luật trình bày trước khi viết Pha 3 (thay vì đoán).

---

### Pha 1 · Khoá giao thức + Thí nghiệm lõi (`Proposition 2` & `OpLoss-DRO`) *(2–3 ngày)*
> **Dữ liệu:** `dist/compact_panels/hvfhv_2026_01_09_panel.parquet`, `yellow_2026_01_09_panel.parquet`.

1. **Khoá `chapters/05_conclusion_future_work/alternative_paper/v8/PROTOCOL_V8_OPLOSS_MCF.md`** (SHA-256 + git tag `v8-oploss-mcf-frozen`) với các điều khoản bất biến:
   - **Quy tắc khớp churn:** Mọi đối thủ được khớp churn bằng bisection tới churn của điểm `OpLoss-DRO` đã khoá (dung sai $\pm 3\%$).
   - **Endpoint chính (duy nhất):** `Loss_real / swap` tại mức churn khớp.
   - **Họ Holm chính (đúng 3 contrast trên endpoint chính):** `OpLoss-DRO` vs. (1) `MCF-ConstCost`, (2) `MCF-PureDiagL1`, (3) `σ-Hysteresis`. Phép kiểm: sign-flip chính xác + MBB-7d trên 13 khối tuần.
   - **Endpoint phụ (báo cáo riêng, hiệu chỉnh Holm riêng, gắn nhãn phụ):** `Conditional Neg.%`, `High-σ Selectivity Ratio`, `Pooled Coverage`, `CalRatio` (kèm báo cáo toàn đường biên `Coverage vs. Loss_real/swap`, không chỉ 1 điểm).
   - **Coverage Parity (TOST):** Biên tương đối đặt trước $\delta = 0,15\%$ của coverage `Nominal MILP` ($\approx 0,021\text{ pp}$ trên HVFHV, $\approx 0,057\text{ pp}$ trên Yellow — chỉnh lần cuối trước khi khoá tag).
2. **Thí nghiệm 1A (`run_v8_mcf_and_lp_audit.py`):**
   - Cài đặt solver **Exact Min-Cost Flow** và **Pure LP** cho chế độ không-$B$; kiểm sai lệch mục tiêu $\le 10^{-8}$ so với HiGHS MILP trên `92` ngày HVFHV và `92` ngày Yellow.
   - Ghi nhận cho cả 7 họ: `LP gap (%)`, `tỉ lệ ngày B chặt (%)`, `runtime median/p95/max (s)`, `timeout count`, **`root LP gap`**, **`HiGHS B&B nodes`**, và **độ suy biến slack (`H-TU` / `H-Degeneracy`)**.
   - Quét scalability theo $K \in \{5, 10, 15\}$ và $M \in \{14, 28, 56\}$.
3. **Thí nghiệm 1B (`run_v8_oploss_dro.py`):**
   - Chọn $(\lambda^*, \beta^*, \kappa^*)$ **duy nhất trên `HVFHV Tuning (n=61)`**.
   - Chạy so sánh toàn bộ 7 họ trên `HVFHV Benchmark (n=92)` và `Yellow Taxi (n=92)` (gắn nhãn *exploratory*) tại điểm khoá và trên lưới churn `≈ 25 / 28 / 32`.
4. **Cổng quyết định sau Pha 1 (chỉ quyết định hướng viết, chưa cho phép tuyên bố confirmatory):**
   - **Nhánh A:** `OpLoss-DRO` thắng `MCF-ConstCost` và `σ-Hysteresis` trên endpoint chính ($p_{\text{Holm}} < 0,05$) ở cả 2 tập NYC và đạt TOST coverage parity $\implies$ `OpLoss-DRO` là đóng góp phương pháp thứ 2, chờ Tập 3 xác nhận.
   - **Nhánh B:** Chỉ thắng 1 tập hoặc theo chế độ nhiễu/biên $\implies$ định vị *Structural Combinatorial Optimization & Regime Characterization* (`Proposition 2` + `Regime Map` + hướng dẫn chọn thuật toán).
   - **Nhánh C:** Hoà hoặc thua $\implies$ báo cáo trung thực kết quả âm của `OpLoss-DRO`, lấy `Proposition 2` + `Theorem 1` + `Observation 1` + `Regime Map` + kiểm chứng đa miền làm trục chính. Không ép số.
5. **Unit tests (`test_v8_mcf_and_oploss.py`):** Kiểm chứng TU không-$B$ (`gap=0`), phản ví dụ có-$B$ (`8×25`), đối ngẫu `OpLoss-DRO` khớp LP đối ngẫu trực tiếp, và nghiệm `MCF == HiGHS`.

---

### Pha 2 · Tập dữ liệu thứ 3 ngoài NYC (Châu Á / Châu Âu, 2023+) & Regime Map *(2–3 ngày)*
> **Phạm vi miền:** Do dữ liệu taxi/ride-hailing mở cấp chuyến từ 2023+ ở Châu Âu/Châu Á cực hiếm (Seoul chỉ mở Top-10 tổng hợp ngày), các ứng viên thực tế là **bike-share cấp chuyến** (đón = lượt thuê tại trạm). Phải gọi đúng bản chất là **kiểm tra chéo miền, quy mô và địa lý**, không gọi là cùng dịch vụ taxi.

1. **Danh sách ứng viên & Thứ tự ưu tiên (qua Cổng kiểm 1 giờ, luật chọn đặt trước chống cherry-pick):**

| # | Nguồn | Khu vực | Trạng thái | Cần kiểm trong 1 giờ |
| :-: | :--- | :---: | :--- | :--- |
| **1** | **Seoul Ddareungi** (`data.seoul.go.kr`, OA-15182 / OA-15245) | Châu Á | `[chưa tải thử]` Zip năm 2023–2025 (~1,7–2,0 GB/năm) + file giờ đến 2026-04 | Đủ cột mã trạm + giờ bắt đầu + toạ độ? Có cần API key/login? Giấy phép công bố bảng dẫn xuất? |
| **2** | **London Santander Cycles** (`cycling.data.tfl.gov.uk`) | Châu Âu | **Đã xác nhận schema CSV 2023–2025** (`Start Date`, `StartStation Id/Name`), ~8,5–8,8M chuyến/năm | Tải thử loạt CSV 2024–2025 + bảng toạ độ BikePoint API; kiểm mật độ giờ sau gộp ô |
| **3** | **Helsinki–Espoo City Bike OD** | Châu Âu | CC BY 4.0, zip năm từ 2016 `[chưa tải thử]` | Nghỉ mùa đông $\Rightarrow$ rủi ro không đủ 190 ngày liên tục |
| **4** | **Madrid BiciMAD** | Châu Âu | Mới thấy file tổng ngày `[chưa tải thử]` | Có file trip-level 2023+ hay không |

2. **Luật chọn đặt trước (chọn nguồn ĐẦU TIÊN trong bảng thoả đủ 4 điều kiện; mọi nguồn bị loại ghi rõ lý do vào phụ lục):**
   - (i) $\ge 190$ ngày liên tục từ `01/2023` trở đi (đủ 35 ngày lịch sử + 61 tune/warm-up + 92 eval);
   - (ii) Có thời điểm bắt đầu và định vị (mã trạm hoặc toạ độ), tỉ lệ thiếu $< 5\%$;
   - (iii) Gộp vào **lưới không gian cố định** (ô H3 hoặc ô vuông đều) tạo ra **$Z \in [150, 400]$ ô hoạt động** (gần mức $Z=263$ của NYC để tránh nhiễu hiệu ứng số vùng);
   - (iv) Giấy phép cho phép sử dụng nghiên cứu và công bố bảng dẫn xuất.
3. **Khoá giao thức `v8-external-frozen` & Dự đoán tiền đăng ký có thể bị bác bỏ (từ Corollary 1(ii)):**
   - **Dự đoán tiền đăng ký (Scale-Invariance Test):** Do số lượt thuê/ô/giờ trên bike-share nhỏ hơn nhiều so với NYC HVFHV, **`ConstCost(γ=15)` giữ nguyên sẽ cắt quá tay** (churn/ngày $< 50\%$ của `Greedy Cap-2` và tụt mạnh coverage), trong khi các chính sách bất biến thang đo (`Swap-Risk`, `OpLoss-DRO`, `MCF-PureDiagL1`) duy trì ổn định không cần chỉnh tham số. *Nếu dự đoán sai, báo cáo thẳng là sai.*
   - Chạy **zero-shot** (không tune lại $\lambda, \beta, M^*, \gamma$): lưới $c \in \{1, 2, 3\}$, leave-one-cell-out, và đúng **3 contrast của họ Holm chính**.
   - **Kiểm tra độ nhạy phân giải lưới (nghĩ xa hơn cho phản biện):** Chạy thêm 1 độ phân giải lưới thứ hai (ví dụ H3 res-7 vs res-8, $Z \approx 160$ vs $320$) trên đúng cửa sổ 92 ngày để chứng minh kết luận không phải hiện tượng giả tạo của kích thước ô.
4. **Thí nghiệm 2B — Synthetic Regime Map (`run_v8_regime_map.py`, 0,5 ngày):**
   - Quét có kiểm soát $\sigma_{\text{scale}} \in \{0.5, 1.0, 2.0, 3.0\}$ và tỉ lệ sốc chung $s_{\text{common}} \in \{0.0, 0.5, 0.8\}$ trên cấu trúc cầu thực $\to$ vẽ `Fig. 5` chỉ rõ ranh giới chế độ giữa `MCF-ConstCost`, `MCF-PureDiagL1`, `σ-Hysteresis`, và `OpLoss-DRO`.
5. *(Tuỳ chọn bổ sung nếu dư thời gian)*: `HVFHV 2025` (gọi đúng là **out-of-time**) hoặc `NYC Green/FHV` (sau 10 phút DuckDB kiểm số dòng & tỉ lệ null).

---

### Pha 3 · Viết bản gốc duy nhất cho FCDS (`publication_fcds/main_fcds.tex`) *(2–3 ngày)*
1. **Tuân thủ chặt `FCDS.sty` đã tải ở Pha 0:**
   - Đã xác nhận từ trang chính thức `fcds.cs.put.poznan.pl`: tiếng Anh, địa chỉ/affiliation ở **footnote trang 1**, **Abstract ~100 từ** (1 đoạn, không trích dẫn, không công thức), tài liệu tham khảo **xếp theo A–Z**, trích dẫn số `[1]`, hình độ tương phản cao (đọc tốt khi in đen trắng) kèm mô tả alt-text.
   - Đánh số mục, cỡ chữ, lề và độ dài: đối chiếu chính xác theo `FCDS.sty` vừa tải.
2. **Ký hiệu thống nhất 100% (0 quá tải ký hiệu):**
   - $\rho$: bán kính quả cầu $W_1$; $\phi$: oracle closure; $r_s$: Spearman; $s_{\text{common}}$: tỉ lệ sốc chung.
3. **Cấu trúc 6 bảng sắc nét (thay hoàn toàn các đoạn văn tường thuật dày số):**
   - **Table 1:** Summary of Notation.
   - **Table 2:** Complexity, Exact MCF vs. MILP Runtime, LP Relaxation Gap, Root Gap & HiGHS B&B Nodes (`Proposition 2` + kiểm định `H-TU`/`H-Degeneracy`).
   - **Table 3:** Lookahead Sensitivity ($K \times c$), Leave-One-Zone-Out Robustness, và Budget Design (`Estimand 1 vs. 2`).
   - **Table 4:** Full-Policy Evaluation trên HVFHV (exploratory), Yellow (exploratory), và Tập 3 ngoài NYC (confirmatory zero-shot): Coverage, Churn, `Loss_real/swap`, Cond. Neg.%, CalRatio, Runtime.
   - **Table 5:** Matched-Churn Holm-Adjusted Contrasts (3 contrast chính + endpoint phụ tách riêng) & kết quả kiểm định Scale Invariance trên Tập 3.
   - **Table 6:** Algorithm Selection Guide (khuyến nghị thực tế theo độ chặt $c$, giới hạn runtime, và mức chấp nhận rủi ro đổi lỗ).
4. **Chứng minh đầy đủ trong phụ lục (không tràn lề):** Theorem 1 (`Error-DRO` + `OpLoss-DRO`), Proposition 2 (`MCF/TU` + phản ví dụ $8 \times 25$ + điều kiện bao lõm của `ConstCost`), Observation 1.
5. **Tài liệu tham khảo (~38–42 mục, xếp A–Z):** Bổ sung 5–7 nguồn chuẩn cộng đồng FCDS về *Network Flows* (Ahuja–Magnanti–Orlin), *Total Unimodularity / Polyhedral Combinatorics*, và *Scheduling with Setup/Switching Costs*, đồng thời đối chiếu ngắn vị trí của `OpLoss-DRO` so với *Decision-Focused Learning* (training-free downstream DRO vs. end-to-end retraining).
6. **Vệ sinh thuật ngữ & trung thực:** Xoá toàn bộ nhãn nội bộ (`V4–V7`, `all-23`, `pre-locked` lặp dày, `Proposition 1`), ghi minh bạch trạng thái exploratory (NYC) vs. confirmatory (Tập 3), giữ đủ các caveat.

---

### Pha 4 · Kiểm định tự động & Đóng gói nộp FCDS *(1 ngày)*
1. Cập nhật `scripts/chapter_05/alternative_paper/v5/audit_manuscript_lint.py --venue fcds`:
   - Kiểm tra cứng: `0` lỗi ngữ pháp regex, `0` en-dash `--artifact`, `0` nhãn nội bộ (`V4–V7`, `IEEE MDM`, `Proposition 1`), `0` thiếu/thừa citation & label, `0` `\cite` hay công thức trong Abstract, `0` quá tải ký hiệu $\rho$.
   - Thêm các luật format đúng theo `FCDS.sty` đã tải.
2. Chạy `scripts/verify_all.py` (gồm `test_v8_mcf_and_oploss.py`) $\implies$ **`FINAL REPOSITORY VERIFICATION: ALL PASSED`**.
3. Đóng gói `publication_fcds/manuscript_fcds_overleaf.zip`, biên dịch PDF và **soi trực quan từng trang** (0 tràn công thức, 0 tràn lề, 0 chồng hình/bảng).
4. Soạn Cover Letter gọn gửi Editorial Office FCDS (kiểm lại email đích trên trang chủ `fcds.cs.put.poznan.pl` ngay trước khi gửi).

---

## 4. Tầm nhìn xa hơn (Hậu-V8 / Dự phòng vòng Major Revision — không làm phình V8)
- **Mở rộng quy mô lớn ($Z \ge 1{,}000$):** Dùng nghiệm `Proposition 2` MCF làm warm-start hoặc Lagrangian upper bound cho bài toán có-$B$ khi quy mô mạng lưới vượt ngưỡng HiGHS mặc định.
- **Forecaster xác suất / Conformal:** So sánh `OpLoss-DRO` với bài toán dự báo phân vị (quantile/conformal GBDT) nếu reviewer yêu cầu đánh giá ngoài bộ 3 forecaster hiện tại (`F1, F2, F4`).

---

## 5. Mốc thời gian tổng hợp (10–13 ngày)

| Pha | Thời lượng | Đầu ra chính | Cổng kiểm soát |
| :--- | :---: | :--- | :--- |
| **0 · Chuẩn bị** | 0,5 ngày | Đối chiếu log High-$\hat{\sigma}$, tải `FCDS.sty`, báo thầy | Đồ án mẹ ổn định & chốt đích FCDS |
| **1 · MCF/TU + `OpLoss-DRO`** | 2–3 ngày | `PROTOCOL_V8_OPLOSS_MCF.md`, Bảng 2, 4–5 (NYC), unit test | Cổng **Nhánh A / B / C** (exploratory) |
| **2 · Tập 3 ngoài NYC + Regime Map** | 2–3 ngày | Kết quả **confirmatory zero-shot** (Seoul / London) + kiểm tra 2 độ phân giải lưới + `Fig. 5` | Luật chọn 1h + dự đoán bác bỏ `ConstCost(γ=15)` |
| **3 · Viết bản gốc FCDS** | 2–3 ngày | `publication_fcds/main_fcds.tex` (1 nguồn, viết tay) | Khớp `FCDS.sty`, 0 tràn lề, 6 bảng sạch |
| **4 · Kiểm định & Đóng gói** | 1 ngày | `manuscript_fcds_overleaf.zip`, PDF đã soi từng trang, Cover Letter | `verify_all.py` + `audit_manuscript_lint.py` = **ALL PASS** |
