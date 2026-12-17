# Defense Q&A Cheatsheet — Trả lời Reviewer & Hội đồng (IEEE MDM 2027)

Tài liệu đối chiếu nhanh mọi câu hỏi phản biện về **tham số, thiết kế thực nghiệm, lý thuyết và giới hạn**, bám sát 100% mã nguồn và dữ liệu trong repo.

---

## 1. Tại sao $\lambda = 0.5$, $\beta = 0.25$, $M = 28$? (Có tune trên tập test không?)

**Không hề tune trên tập test (D2 hoặc Yellow Taxi).** Toàn bộ bộ tham số được chọn **tự động bằng quy tắc khóa trước** trên lưới **48 cấu hình** (`λ ∈ {0.1, 0.25, 0.5, 1.0, 1.5, 2.0} × β ∈ {0.0, 0.25, 0.5, 1.0} × M ∈ {28, 56}`) chỉ trên tập **HVFHV Dev (`May–Jun 2026`, $n=61$)** trong [PROTOCOL_WP_A2_A3_FROZEN.md](../v5/PROTOCOL_WP_A2_A3_FROZEN.md) và [dev_grid_48configs.csv](../../../../data/benchmarks/alternative_pickup_hotspots/v5/wp_a3_swap_risk_20261210/dev_grid_48configs.csv):

- **Quy tắc chọn (khóa trước):** Lọc các cấu hình thỏa mãn đồng thời 4 ràng buộc trên Dev: (i) `neg_gain <= Greedy`, (ii) `churn <= Nominal`, (iii) `CalRatio ∈ [0.5, 2.0]`, (iv) `61/61` nghiệm chứng chỉ optimality (`mip_gap <= 1e-8`). Trong **19/48** cấu hình đạt chuẩn, chọn cấu hình tối đa hóa **Dev pooled coverage**.
- **Vì sao $\beta = 0.25$ (shrinkage L1)?**
  - $\beta = 0.0$ (pure SAA, không có sàn đường chéo $L_1$): Bị *optimizer's curse* khi $Z = 263 \gg M$. Ở **cùng $\lambda = 0.5$**, `Pure SAA` đánh giá thấp rủi ro với `CalRatio = 0.725` (HVFHV D2) và `0.591` (Yellow Taxi); trên Dev lưới 48 cấu hình, khi tăng $\lambda$ từ `0.1` lên `2.0`, `CalRatio` tụt từ `0.631` xuống điểm xấu nhất **`0.465`** và rớt chứng chỉ solver (`44/61`–`54/61`). (Cần tách rõ mốc so sánh: ở cùng $\lambda=0.5$, bước nhảy hiệu chuẩn là **`0.591–0.725 → 1.110–1.313`**, không lấy điểm cực đoan `0.465` của $\lambda=2.0$ làm vế so sánh cùng $\lambda$.)
  - $\beta = 1.0$ (chỉ dùng độ lớn sai số từng zone, bỏ cấu trúc hiệp phương sai swap): Phạt quá tay do thang đo L1 hai phía (`2√2 ≈ 2.83`), `CalRatio = 2.19–2.66` trên Dev (`2.812`/`2.981` trên D2/Yellow), loại toàn bộ 12/12 cấu hình ở $\beta=1$.
  - $\beta = 0.25$: Cân bằng giữa joint downside của cặp swap $(a_{z,t} - r_{z,t})$ và sàn $L_1$ từng zone, đưa `CalRatio` về vùng bảo thủ nhẹ `≥ 1` (`1.110` Dev, `1.313` HVFHV D2, `1.232` Yellow).
- **Vì sao $\lambda = 0.5$?** Trên Dev, $\lambda = 0.5$ ($\beta=0.25, M=28$) đạt **Dev pooled coverage cao nhất (`14.0955%`)** trong 19 cấu hình hợp lệ (so với `14.0877%` ở $\lambda=0.25$ và `14.0841%` ở $\lambda=1.0$), đồng thời `CalRatio = 1.110`, giảm churn xuống `29.33` (vs `37.08` Greedy) và `neg_gain` còn `19.24%`.
- **Vì sao $M = 28$ ngày (4 tuần)?** $M=28$ ngày vừa khớp chu kỳ 4 tuần (bằng đúng cửa sổ của mô hình dự báo `F2-R8`, giữ tính nhất quán không rò rỉ dưới $R8$), nhanh gấp ~1.8× so với $M=56$ (`122.5s` vs `221.1s` trên Dev), và cho Dev coverage cao hơn nhẹ (`14.0955%` vs `14.0938%` ở $M=56$).
- **Chuyển giao zero-shot:** Sau khi Dev chọn $(\lambda^*{=}0.5, \beta^*{=}0.25, M^*{=}28)$, tham số này được giữ nguyên **0% chỉnh sửa** khi chạy trên HVFHV D2 (`CalRatio = 1.313`) và Yellow Taxi (`CalRatio = 1.232`). Lưu ý hậu kiểm về tiêu chí `H3`: ngưỡng khóa `[0.5, 2.0]` rộng hơn mức tối ưu chống lạc quan vì chứa cả `Pure SAA` (`0.591–0.725`); tiêu chí đọc chặt thực sự là **`CalRatio ≥ 1`**.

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
- **368 là gì? (Numerical Sanity Check):** `92` ngày HVFHV D2 × `4` chế độ (`F2 c=1`, `F2 c=2`, `F1 c=2 E1`, `F1 c=2 E2`) = **`368` lượt ngày**, chứa tổng cộng **`4,685` giờ nghẽn**. Proposition 1 là **cận đã chứng minh giải tích** (không phải giả thuyết thực nghiệm); kiểm tra **`0/368` vi phạm** (sai số số học $\le 10^{-5}$) là **numerical sanity check** kiểm tra mã cài đặt và đo độ chặt thực tế (`56.6%–82.7%`).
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

## 7. C2 Ablation & Kiểm toán V6: Shrinkage Swap-Risk khác gì chi phí đổi hằng ($\gamma$), tỷ lệ cầu ($\kappa \hat{y}$), Pure SAA hay Pure Diagonal?

Trả lời chuẩn dựa trên **kiểm toán đường biên V6 (45 cấu hình × 92 ngày × 2 tập dữ liệu, nhãn `post-hoc frontier audit` dưới tag `v6-frontier-mechanism-frozen`, Quyết định Branch A)** kết hợp với ablation V5:
- **Tách rạch ròi 2 trục đánh đổi:**
  - *Trục Coverage vs. Churn:* Ở vùng churn tương đương (`~25–32/ngày`), cả 4 họ MILP (`Swap-Risk`, `Pure Diag L1`, `ConstCost`, `PropConstCost`) gần như trùng khít về coverage ($\le 0.036\text{ pp}$); riêng `ConstCost` ($\gamma=15$) đạt lãi thực/swap nhỉnh hơn (`38.85` vs `36.74` HVFHV; `22.24` vs `20.80` Yellow ở `g=10`) vì phạt hằng cắt trước các cú đổi lãi nhỏ. Không được phép lập luận $\gamma$ phải tune lại khi đổi thành phố.
  - *Trục Neg-Gain vs. Churn (tại mức churn `~28/ngày`, kiểm định MBB-7d 13 khối):*
    - **HVFHV D2 (`28.15`):** `SwapRisk_lam0.5` (`19.42%`) giảm `neg-gain` có ý nghĩa thống kê so với `ConstCost_g15` (`21.79%`, **`−2.36 pp`**, `p=0.00195`), `PropCost_k0.05` (`21.31%`, **`−1.89 pp`**, `p=0.00781`) và `PureDiagL1_lam0.5` (`21.31%`, **`−1.89 pp`**, `p=0.00049`).
    - **Yellow Taxi (`28.80`):** Giải thích vì sao `g=15` ở V5 chỉ chênh `-0.23 pp`: do `g=15` tụt churn xuống `26.64`. Khi ghép đúng churn (`~28.5/ngày`), `SwapRisk_lam0.5` (`17.96%`) thắng **`ConstCost_g10`** (`28.35`, `19.33%`: **`−1.37 pp`**, `p=0.02905`) và **`PropCost_k0.08`** (`28.35`, `20.84%`: **`−2.88 pp`**, `p=0.00049`). So với `Pure Diag L1` (chuẩn hóa $2\sqrt{2}$): hòa với `lam=0.75` ở churn thấp hơn (`27.04`, `+0.38 pp`, `p=0.567`) nhưng thắng tại `lam=0.5` sát churn (`29.10`, **`−1.51 pp`**, `p=0.03125`) và mốc `~32/ngày` (`−1.04 pp`, `p=0.0156`).
- **Ba cơ chế giải thích tại sao (`Stage 2 V6`):**
  1. **Tầng bất định $\hat{\sigma}$ cao (`Stage 2A`):** Ở phân vị $\hat{\sigma}$ cao nhất, `Swap-Risk` chặn **`48.1%`** bước đổi lỗ của Nominal trên HVFHV (so với `32.2%` của `ConstCost`), hạ `neg-gain` tầng này xuống `20.57%` vs `24.68%` (**`−4.11 pp`**; Yellow **`−2.13 pp`** vs `ConstCost_g10`).
  2. **Gãy quy mô Cao điểm `17–21h` vs Thấp điểm `01–05h` (`Stage 2B` + `Proposition 2`):** Phạt hằng `ConstCost_g10` trên Yellow nén biên giữ swap còn `-3.3 pp` (`Peak 75.3%` vs `OffPeak 78.6%`), phạt thừa giờ thấp điểm (`636` swap, net `6,885` vs `SwapRisk` `714` swap, net `7,201 > Nominal 7,044`) và phạt thiếu giờ cao điểm (`neg-gain 20.22%` vs `17.17%`). Còn `PropConstCost` ($\kappa \hat{y}$) làm **hỏng giờ thấp điểm Yellow (`neg-gain 28.26%` > Nominal `27.17%`)**, chứng minh co giãn theo mức cầu $\hat{y}$ không thay thế được chuẩn hóa theo bất định $\hat{\sigma}$.
  3. **Hiệu chuẩn `CalRatio` ổn định & nối `Proposition 1`:** Qua toàn dải $\lambda \in [0.1, 2.0]$, `Swap-Risk` giữ `CalRatio ∈ [1.058, 1.331]` (`92/92` certified) trong khi `Pure SAA` lạc quan `[0.427, 0.768]` (và timeout `31–82/92` ở $\lambda \ge 1$) còn `Pure Diag L1` `[2.642, 3.086]`. Ngoài ra, cận `Proposition 1` đạt tương quan Spearman $\rho = 0.7767$ ($p = 6.26 \times 10^{-57}$, $n=276$) và $\rho = 0.6192$ trong riêng $c=1$ ($p = 4.73 \times 10^{-11}$).

---

## 8. Năm câu hỏi khó thường gặp khi phản biện (N1, N6, C5, B1, và DuckDB vs Spark)

1. **Proposition 1 (`N1`) có phải định lý sâu sắc không?** Thành thật khi trả lời: Không nên thổi phồng. Giá trị vế phải chặt của Proposition 1 bằng **đúng `0.0` sai khác** (trên toàn bộ 276 lượt kiểm định) so với khoảng hở thư giãn không ràng buộc $\hat{J}(x^{\text{unc}}) - \hat{J}(x^G)$ — giá trị của Proposition 1 là **công cụ chẩn đoán giải thích trực giác** (phân rã theo giờ nghẽn cổ chai $\max(0, d_t - c_t^{\text{rem}})$ để giải thích bước nhảy `10×` từ `Cap=1 → 2` và bẫy cạn ngân sách `Estimand 1`). Còn `0/368` là **numerical sanity check** kiểm tra mã nguồn, không phải kết quả thực nghiệm.
2. **Ngưỡng `H1–H3` của Yellow Taxi (`N6`) khóa lúc nào và tiêu chí `H3` có chặt không?** Ba tiêu chí giao được khóa trong [protocol_dataset2_yellow_confirmatory.json](../v5/protocol_dataset2_yellow_confirmatory.json) (`v5-dataset2-confirmatory-frozen`, trước khi tải dữ liệu Yellow Taxi): `H1` (pooled coverage $> \text{Greedy Cap-2}$ với MBB-7d CI $> 0$ và sign-flip $p < 0.05$; đạt `+0.1556 pp`, `13/13` khối, `p=0.00024`), `H2` (churn $< \text{Greedy Cap-2}$ và `neg-gain` $< \text{Greedy}$ và $< \text{Nominal}$; đạt churn `28.80 < 37.04` [`-22.2%`] và `neg-gain 17.96% < 21.64% < 25.38%`), `H3` (`CalRatio ∈ [0.5, 2.0]`; đạt `1.232`). **Lưu ý hậu kiểm bắt buộc:** không sửa lại tiêu chí đã khóa tag, nhưng phải nói thẳng rằng `H3 ∈ [0.5, 2.0]` không phân biệt được `Pure SAA` (`0.591` trên Yellow, `0.725` trên HVFHV) nên thực chất chỉ loại các cấu hình quá bảo thủ (`Pure Diag L1` `2.81–2.98`); tiêu chí đọc chặt chống đánh giá thấp rủi ro là **`CalRatio ≥ 1.0`**.
3. **Độ tập trung theo zone (`C5`) trên cả 2 dataset ra sao?** Trên HVFHV D2, riêng Zone `61` đóng góp `+6,250 / +13,314` (`46.9%` net gain `Nominal − Greedy`). Trên Yellow Taxi, Zone `142` đóng góp `48.2%` (`+8,189 / +16,999`) của `Nominal − Greedy` và Zone `170` đóng góp `59.2%` (`+9,881 / +16,683`) của `Swap-Risk − Greedy` (trong khi Zone `48` âm `-10,592`). Điều này chứng minh hiệu ứng tuyệt đối nhỏ thường dồn vào vài zone biên tranh chấp — được nêu thẳng trong Threats to Validity.
4. **Định nghĩa nhất quán `negative-gain swap` (`B1`):** Trong giờ chuyển tiếp $t \ge 1$, so sánh **trên cùng giờ $t$** tổng pickup thực tế của tập zone đi vào $\mathcal{I}_t$ với tập zone rời đi $\mathcal{O}_t$: một bước chuyển tiếp được tính là `neg-gain` khi $\sum_{z \in \mathcal{I}_t} y_{z,t} < \sum_{z \in \mathcal{O}_t} y_{z,t}$. Mẫu số chính toàn bài là **tổng 23 bước chuyển tiếp/ngày** ($92 \times 23 = 2,116$ transitions), kèm mẫu số phụ **có điều kiện trên giờ có swap** ($|\mathcal{I}_t| > 0$).
5. **Nếu DuckDB xử lý 101M dòng trong `0,05–1,85 s` nhanh hơn Spark `6,8 s`, vậy dùng Spark làm gì? (`DETOUR` §5.4.3 / `WP-AE2`):**
   - **Thừa nhận thẳng:** Khi dữ liệu (`19,99M–101,26M` dòng) và bảng chiều vừa RAM một máy, DuckDB (`0,048–1,846 s`) nhanh hơn Spark (`6,788 s` Auto BHJ; `27,884 s` SMJ) là điều hiển nhiên vì không có chi phí khởi tạo JVM và shuffle phân tán. Không nên dùng Spark cho workload đơn nút nằm gọn trong RAM.
   - **Mục đích của benchmark Spark trong đồ án:** Dùng cụm Spark (và bộ sinh lệch tải tổng hợp) làm *mô hình thí nghiệm* để giải phẫu cơ chế lệch tải phân tán: vì sao `Salting` chậm `2,18×` khi overhead băm/nhân bản vượt lợi ích cân bằng, vì sao `AQE skew split` không kích hoạt (`skew_split_count = 0` dưới ngưỡng `16 MiB / 2× median` trên NYC), và cách `Zero-Scan Memory Guard` chặn OOM `Forced-Broadcast` ở `WideDim 240 MiB`.
   - **Miền ứng dụng của Spark:** Chỉ cần đến xử lý phân tán khi dữ liệu hoặc bảng băm/trạng thái vượt khả năng RAM/NVMe của một máy (như đã thử giới hạn spill trong `WP-M3` ở `1,49–7,93 GiB` và hướng đa nút ở Pha 2).
6. **Tại sao `25,61%` khung lỗ của `Nominal MILP` không phải bẫy riêng của MILP, và bằng chứng thực sự của *optimizer's curse* là gì?**
   - Ngay cả `Greedy Cap-2` cũng có **`23,02%`** khung lỗ trên HVFHV (`21,64%` trên Yellow) do nhiễu dự báo (lãi thực mỗi lần đổi hụt so với kỳ vọng: `50,66 → 40,89` pickup/swap trên HVFHV [`19,3%` shortfall]; `34,79 → 26,31` trên Yellow [`24,4%` shortfall]).
   - Chênh thực của `Nominal MILP` chỉ là **`+2,59 pp`** trên HVFHV (`25,61%` vs `23,02%`) và **`+3,74 pp`** trên Yellow (`25,38%` vs `21,64%`): lookahead MILP chấp nhận các lần đổi biên mỏng/đón đầu (`41,68` kỳ vọng → `33,30` thực tế [`20,1%` shortfall] trên HVFHV; `26,48 → 18,80` [`29,0%` shortfall, `60,14%` giờ có lãi thực thấp hơn kỳ vọng] trên Yellow), cộng với việc `Pure SAA` ($\beta=0$) đánh giá thấp rủi ro (`CalRatio = 0,591–0,725`) — đó mới là biểu hiện định lượng trực diện của *optimizer's curse*. `ConstCost MILP` ($\gamma=15$) cũng đạt độ hụt tương đương hoặc thấp hơn nhẹ `Swap-Risk` (`16,3%` [`46,40 → 38,85`] vs `16,7%` [`44,12 → 36,74`] trên HVFHV; `24,3%` [`30,06 → 22,76`] vs `25,2%` [`27,82 → 20,80`] trên Yellow), nên lợi thế riêng của rủi ro đổi lỗ nằm ở tỷ lệ khung đổi lỗ (`neg-gain`).
