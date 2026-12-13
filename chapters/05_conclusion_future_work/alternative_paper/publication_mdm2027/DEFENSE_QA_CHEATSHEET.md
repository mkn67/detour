# Defense Q&A Cheatsheet — Trả lời Reviewer & Hội đồng (IEEE MDM 2027)

Tài liệu đối chiếu nhanh mọi câu hỏi phản biện về **tham số, thiết kế thực nghiệm, lý thuyết và giới hạn**, bám sát 100% mã nguồn và dữ liệu trong repo.

---

## 1. Tại sao $\lambda = 0.5$, $\beta = 0.25$, $M = 28$? (Có tune trên tập test không?)

**Không hề tune trên tập test (D2 hoặc Yellow Taxi).** Toàn bộ bộ tham số được chọn **tự động bằng quy tắc khóa trước** trên lưới **48 cấu hình** (`λ ∈ {0.1, 0.25, 0.5, 1.0, 1.5, 2.0} × β ∈ {0.0, 0.25, 0.5, 1.0} × M ∈ {28, 56}`) chỉ trên tập **HVFHV Dev (`May–Jun 2026`, $n=61$)** trong [PROTOCOL_WP_A2_A3_FROZEN.md](../v5/PROTOCOL_WP_A2_A3_FROZEN.md) và [dev_grid_48configs.csv](../../../../data/benchmarks/alternative_pickup_hotspots/v5/wp_a3_swap_risk_20261210/dev_grid_48configs.csv):

- **Quy tắc chọn (khóa trước):** Lọc các cấu hình thỏa mãn đồng thời 4 ràng buộc trên Dev: (i) `neg_gain <= Greedy`, (ii) `churn <= Nominal`, (iii) `CalRatio ∈ [0.5, 2.0]`, (iv) `61/61` nghiệm chứng chỉ optimality (`mip_gap <= 1e-8`). Trong **19/48** cấu hình đạt chuẩn, chọn cấu hình tối đa hóa **Dev pooled coverage**.
- **Vì sao $\beta = 0.25$ (shrinkage L1)?**
  - $\beta = 0.0$ (pure SAA, không có sàn đường chéo $L_1$): Bị *optimizer's curse* khi $Z = 263 \gg M$, `CalRatio` tụt xuống `0.465–0.488` ở $\lambda \ge 1.5$ (dự báo thấp hơn rủi ro thực >2 lần) và rớt chứng chỉ solver (`44/61`–`54/61`).
  - $\beta = 1.0$ (chỉ dùng độ lớn sai số từng zone, bỏ cấu trúc hiệp phương sai swap): Phạt quá tay, `CalRatio = 2.19–2.66` (loại toàn bộ 12/12 cấu hình ở $\beta=1$).
  - $\beta = 0.25$: Cân bằng giữa joint downside của cặp swap $(a_{z,t} - r_{z,t})$ và sàn $L_1$ từng zone, đưa `CalRatio` về quanh `1.0` (`0.96–1.18` trên Dev).
- **Vì sao $\lambda = 0.5$?** Trên Dev, $\lambda = 0.5$ ($\beta=0.25, M=28$) đạt **Dev pooled coverage cao nhất (`14.0955%`)** trong 19 cấu hình hợp lệ (so với `14.0877%` ở $\lambda=0.25$ và `14.0841%` ở $\lambda=1.0$), đồng thời `CalRatio = 1.110`, giảm churn xuống `29.33` (vs `37.08` Greedy) và `neg_gain` còn `19.24%`.
- **Vì sao $M = 28$ ngày (4 tuần)?** $M=28$ ngày vừa khớp chu kỳ 4 tuần (bằng đúng cửa sổ của mô hình dự báo `F2-R8`, giữ tính nhất quán không rò rỉ dưới $R8$), nhanh gấp ~1.8× so với $M=56$ (`122.5s` vs `221.1s` trên Dev), và cho Dev coverage cao hơn nhẹ (`14.0955%` vs `14.0938%` ở $M=56$).
- **Chuyển giao zero-shot:** Sau khi Dev chọn $(\lambda^*{=}0.5, \beta^*{=}0.25, M^*{=}28)$, tham số này được giữ nguyên **0% chỉnh sửa** khi chạy trên HVFHV D2 (`CalRatio = 1.313`) và Yellow Taxi (`CalRatio = 1.232`).

---

## 2. Tại sao chia 13 khối 7 ngày (`12 × 7 + 8`) mà không kiểm định theo 92 ngày hay theo giờ?

1. **Giờ và ngày liền kề KHÔNG độc lập (temporal autocorrelation + weekly seasonality):** Nhu cầu taxi có chu kỳ mạnh theo giờ trong ngày và thứ trong tuần (cuối tuần vs ngày thường). Nếu tính t-test hay bootstrap i.i.d. trên từng giờ hoặc từng ngày sẽ đánh giá thấp phương sai và thổi phồng ý nghĩa thống kê giả tạo.
2. **Đơn vị phân tích theo tuần (`7` ngày):** Cửa sổ đánh giá có đúng $92$ ngày lịch (`2026-07-01` → `2026-09-30`). Vì $92 = 12 \times 7 + 8$, quy tắc khóa trước trong [STATISTICAL_AUDIT.md](STATISTICAL_AUDIT.md) và [PROTOCOL_WP_A2_A3_FROZEN.md](../v5/PROTOCOL_WP_A2_A3_FROZEN.md#L38) gộp $r = 92 \bmod 7 = 1$ ngày dư vào khối tuần thứ 13 (thành `8` ngày) để **không bỏ sót ngày nào**.
3. **Hai lớp bảo vệ tương quan chuỗi:**
   - **Exact two-sided block sign-flip** trên $13$ khối liên tiếp (cho $p$-value nhỏ nhất khả dĩ là $2/2^{13} = 1/4096 = 0.000244$ khi $13/13$ khối cùng dấu), có hiệu chỉnh Holm-Bonferroni cho đa giả thuyết.
   - **Circular Moving-Block Bootstrap (`MBB-7d`, $L=7$ ngày, `10,000` mẫu)** để ước lượng khoảng tin cậy 95% bảo toàn tương quan nội tuần và liên ngày.

---

## 3. Tại sao lại dùng độ trễ $R8$ (8 ngày) và tách Estimand 1 vs Estimand 2?

- **Độ trễ $R8$ ($s + 8 \le D$):** Mô phỏng trễ vận hành thực tế khi chốt dữ liệu batch hàng tuần/hậu kiểm: tại ngày dự báo $D$, mô hình chỉ được thấy các ngày hoàn chỉnh $s \le D - 8$ (kiểm tra bằng unit test `test_forecasts_use_only_r8_eligible_dates`). Trong lớp sản phẩm mở rộng (`WP-AS1`), ta cũng đối chứng với replay nhân quả độ trễ 1 ngày (`R0-D1`) để chỉ ra biên độ cải thiện nếu hạ độ trễ.
- **Estimand 1 vs Estimand 2:**
  - *Estimand 1 (cũ, trong `3B`):* Ép mô hình nhiễu `F1` phải chạy trong ngân sách churn nhỏ hơn của `F2` ($B^{(F2)}$), làm `Greedy(F1)` cạn ngân sách sớm (`2.63` giờ/ngày có $c_t^{\text{rem}} = 0$), tạo lợi thế giả cho MILP (`3.4×` trên HVFHV, `2.3×` trên Yellow).
  - *Estimand 2 (mới, khóa tag `v5-wp-a2-a3-protocol-frozen`):* Mỗi mô hình dùng đúng ngân sách tự nhiên $B^{(m)} = \text{Churn}(\text{Greedy}(m))$ của nó; khi đó hiệu ứng "high-noise regime" biến mất (`SCENARIO_B_REJECT_HIGH_NOISE_REGIME`), chứng minh **độ chặt của ràng buộc đổi mỗi giờ ($c=1$ vs $c=2$)** mới là yếu tố chi phối giá trị của lookahead.

---

## 4. Giải thích nhanh Proposition 1 & "368 day-instances"

- **Proposition 1 nói gì?** Chặn trên **chính xác (tất định)** lợi thế điểm dự báo $\hat{J}(x^M) - \hat{J}(x^G)$ của `Nominal MILP` so với `Greedy Cap-c` bằng tổng phần thặng dư biên bị bỏ lại ở các giờ nghẽn cổ chai ($d_t > c_t^{\text{rem}}$):
  $$\hat{J}(x^M) - \hat{J}(x^G) \le \sum_{t=1}^{T-1}\sum_{j = c_t^{\text{rem}}+1}^{d_t} g_t^{(j)}.$$
- **Chứng minh ở đâu?** Full 2-step proof nằm ngay ở **Appendix A** trong `main.tex` (và bản rời `supplementary_proof.tex` / `PROPOSITION_GREEDY_MILP_BOUND.md`).
- **368 là gì?** `92` ngày HVFHV D2 × `4` chế độ (`F2 c=1`, `F2 c=2`, `F1 c=2 E1`, `F1 c=2 E2`) = **`368` lượt ngày**, chứa tổng cộng **`4,685` giờ nghẽn**. Ghi nhận `0/368` vi phạm (sai số số học $\le 10^{-5}$), độ chặt trung bình `56.6%–82.7%`.
- **Giới hạn của Proposition 1 (Corollary 3):** Proposition 1 chặn **predicted objective** $\hat{J}$, còn **realized coverage** $J(x^M) - J(x^G)$ có thêm số hạng nhiễu dự báo $\sum e_{z,t}(x^M_{z,t} - x^G_{z,t})$. Đây chính là lý do `Nominal MILP` tăng tỷ lệ swap lỗ (`neg-gain`) và cần `Swap-Risk MILP` để kiểm soát trực tiếp rủi ro đuôi của $\sum e_{z,t}(x_{z,t} - x_{z,t-1})$.

---

## 5. Vì sao gọi Yellow Taxi 2026 là "Pre-Locked Zero-Shot" chứ không lạm dụng "Clinical-Trial Confirmatory"?

- Trên repo, protocol [protocol_dataset2_yellow_confirmatory.json](../v5/protocol_dataset2_yellow_confirmatory.json) được commit & gắn tag `v5-dataset2-confirmatory-frozen` lúc **`2026-12-10 16:26:00 +0700`**, còn 9 file `yellow_tripdata_2026-01..09.parquet` được tải về lúc **`16:26:23–16:26:37 +0700`** (sau tag), và không hề có bước tune lại tham số trên Yellow Taxi (`lam=0.5, beta=0.25, M=28` bê nguyên từ HVFHV Dev).
- Tuy nhiên, vì dữ liệu TLC `01–09/2026` đã tồn tại công khai trên mạng tại thời điểm ngày `10/12/2026`, dùng nhãn **"pre-locked zero-shot out-of-domain validation"** (kèm footnote minh bạch) vừa bảo toàn toàn bộ giá trị khoa học chống p-hacking, vừa tránh bị reviewer bắt bẻ câu chữ.

---

## 6. Quan hệ với Thesis mẹ (`DETOUR`)

- **Tái sử dụng trực tiếp (Vertical Reuse):** Dùng chung tầng dữ liệu sạch `Silver` (`data/silver/fhvhv_2026_XX_clean.parquet`), bộ 263 Taxi Zones, múi giờ `America/New_York`, và kiểm toán đối soát DuckDB (`0` sai lệch đếm).
- **Tách biệt đóng góp:** Thesis mẹ giải bài toán hệ thống dữ liệu lớn (Spark skew `ND2/ND3/ND4`, Zero-Scan Cost Advisor, mô tả mật độ Manhattan); bản con giải bài toán tối ưu ra quyết định hạ nguồn (Stable Top-$K$ MILP, Proposition 1, Estimand Bias, Swap-Risk).

---

## 7. C2 Ablation: Shrinkage Swap-Risk khác gì chi phí đổi hằng số ($\gamma$ mỗi swap) hay Pure SAA / Pure Diagonal?

Chạy thực nghiệm post-hoc `WP-A6` ([run_wp_a6_c2_ablation.py](../../../../scripts/chapter_05/alternative_paper/v5/run_wp_a6_c2_ablation.py)) giữ nguyên $\lambda=0.5, M=28$ từ HVFHV Dev (hoặc tối ưu $\gamma^* = 15.0$ khớp churn trên Dev cho `ConstCost_MILP`, không chạm test D2/Yellow):
- **`Pure SAA` ($\beta=0, M=28$):** Giữ được coverage (`14.0609%` HVFHV, `37.7948%` Yellow), nhưng bị *optimizer's curse* nặng — `CalRatio` sụp xuống **`0.725`** (HVFHV) và **`0.591`** (Yellow), còn churn chỉ giảm nhẹ (`32.16` / `32.97`) và `neg-gain` cao (`21.83%` / `21.41%`).
- **`ConstCost_MILP` ($\gamma^*=15.0$, khớp churn trên Dev):** Đặt chi phí đồng nhất cho mọi zone giúp giảm churn tương đương (`27.90` / `26.64`), nhưng không phân biệt được zone biến động cao/thấp theo dữ liệu lịch sử $\Rightarrow$ giữ **`neg-gain` cao hơn `Swap-Risk`** trên cả HVFHV (`21.79%` vs **`19.42%`**) lẫn Yellow (`18.19%` vs **`17.96%`**) dù coverage thấp hơn hoặc tương đương.
- **`Pure Diag L1` ($\lambda=0.25, \beta=1.0$):** Cho churn thấp nhất nhưng phạt bảo thủ quá mức (`CalRatio = 2.812–2.981`) và thua coverage trên Yellow (`37.7862%` vs `37.7940%`).
- **Kết luận:** Cần cả **hai thành phần** (hiệp biến đồng thời qua các ngày $M$ + sàn $L_1$ $\beta=0.25$) mới vừa cân chỉnh được rủi ro (`CalRatio = 1.232–1.313`) vừa hạ đồng thời churn và `neg-gain` trên cùng coverage.

---

## 8. Bốn câu hỏi khó thường gặp khi phản biện (N1, N6, C5, B1)

1. **Proposition 1 (`N1`) có phải định lý sâu sắc không?** Thành thật khi trả lời: Không nên thổi phồng. Giá trị vế phải chặt của Proposition 1 bằng **đúng `0.0` sai khác** (trên toàn bộ 276 lượt kiểm định) so với khoảng hở thư giãn không ràng buộc $\hat{J}(x^{\text{unc}}) - \hat{J}(x^G)$ — giá trị của Proposition 1 là **công cụ chẩn đoán giải thích trực giác** (phân rã theo giờ nghẽn cổ chai $\max(0, d_t - c_t^{\text{rem}})$ để giải thích bước nhảy `10×` từ `Cap=1 → 2` và bẫy cạn ngân sách `Estimand 1`).
2. **Ngưỡng `H1–H3` của Yellow Taxi (`N6`) khóa lúc nào và kiểm định ra sao?** Được thêm vào file `protocol_dataset2_yellow_confirmatory.json` sau khi đã hoàn tất chạy HVFHV `WP-A3` (cách `~43 giây` trước tag `v5-dataset2-confirmatory-frozen`) nhưng **trước khi tải dữ liệu Yellow Taxi**. Ba giả thuyết được kiểm định đồng thời theo phép giao (**conjunctive intersection-union test**: cả 3 phải cùng PASS nên tỷ lệ dương tính giả Family-Wise không phình quá từng phép thử đơn lẻ): `H1` (`Swap-Risk − Greedy ≥ +0.050 pp` trên pooled coverage & $\ge 10/13$ khối tuần, kết quả `+0.1556 pp`, `13/13`), `H2` (churn $\le 0.90 \times$ Greedy, kết quả `0.778×`), `H3` (`neg-gain ≤ Nominal − 2.0 pp`, kết quả `-7.42 pp`).
3. **Độ tập trung theo zone (`C5`) trên cả 2 dataset ra sao?** Trên HVFHV D2, riêng Zone `61` đóng góp `+6,250 / +13,314` (`46.9%` net gain `Nominal − Greedy`). Trên Yellow Taxi, Zone `142` đóng góp `48.2%` (`+8,189 / +16,999`) của `Nominal − Greedy` và Zone `170` đóng góp `59.2%` (`+9,881 / +16,683`) của `Swap-Risk − Greedy` (trong khi Zone `48` âm `-10,592`). Điều này chứng minh hiệu ứng tuyệt đối nhỏ thường dồn vào vài zone biên tranh chấp — được nêu thẳng trong Threats to Validity.
4. **Định nghĩa nhất quán `negative-gain swap` (`B1`):** Trong giờ chuyển tiếp $t \ge 1$, so sánh **trên cùng giờ $t$** tổng pickup thực tế của tập zone đi vào $\mathcal{I}_t$ với tập zone rời đi $\mathcal{O}_t$: một bước chuyển tiếp được tính là `neg-gain` khi $\sum_{z \in \mathcal{I}_t} y_{z,t} < \sum_{z \in \mathcal{O}_t} y_{z,t}$. Mẫu số chính toàn bài là **tổng 23 bước chuyển tiếp/ngày** ($92 \times 23 = 2,116$ transitions), kèm mẫu số phụ **có điều kiện trên giờ có swap** ($|\mathcal{I}_t| > 0$).
