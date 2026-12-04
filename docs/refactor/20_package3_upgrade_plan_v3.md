# Kế hoạch Nâng cấp Đồ án — Gói 3 (Phiên bản v3 — Đã phản biện kỹ thuật)

> **Tóm tắt thay đổi từ v2 → v3 (theo 10 điểm phản biện hệ thống):**
> - **Tách 2 luồng độc lập:** **Track 0 (Đóng băng bản bảo vệ ngay)** chỉ vá lỗi làm tròn `39,8% → 39,7%` (đã vá xong trong `BigData_thesis_final.docx`), không xáo trộn số liệu sát ngày bảo vệ. **Track 1 (Lõi nghiên cứu cho bản Paper)** chạy trước, **Track 2 (Portfolio/Demo)** chạy sau khi lõi thực nghiệm hoàn tất.
> - **Cố định 1 cấu hình cụm duy nhất:** `2 executors × 2 cores × 1.500 MiB` (`spark.cores.max=4`, khớp phiên S3 Phase C 10 block ở Bảng 4.1, không ghi chung chung `2×2 GB`).
> - **Bổ sung đối thủ bắt buộc `Forced Broadcast` + tìm điểm OOM thật** trên bảng chiều bán tổng hợp `25–60 MiB` để tách rạch ròi *ngưỡng cấu hình `10 MiB`* với *giới hạn phần cứng `1.500 MiB` heap*.
> - **Mở rộng lưới Synthetic v4 lên 18 ô (`3 × 3 × 2`) có `Zipf = 2,0`** + bắt buộc kiểm marker `SortMergeJoin(skew=true)` ở từng ô để không lẫn *coalescing* với *skew split*.
> - **Sửa Gate Advisor (hết tự mâu thuẫn):** Đổi thành **regret không tệ hơn quy tắc cố định tốt nhất quá biên `δ = 5%`** (và chứng minh tránh được OOM/chọn sai ở các ô biên), giảm số tham số phân tích xuống tối đa 3 ngưỡng vật lý.
> - **Sửa 3 chi tiết thực thi:** (1) Sampling đọc theo **file / row-group Parquet** thay vì `df.sample()` full scan và **đo thực tế rồi báo** (bỏ gate cứng `< 0,5 s`); (2) **Đo dung lượng thật trong JVM** (`BroadcastExchange` / Spark UI), không giả định tỷ lệ `3×`; (3) **Bỏ `PartialBroadcast-Cached`** trên tập 100M dòng (chỉ giữ `PartialBroadcast-Direct`).
> - **Định vị học thuật chuẩn xác:** `Partial Broadcast` được gọi đúng là **đánh giá thực nghiệm một biến thể PRPD (Xu et al., 2008) / Flow-Join trên Spark 3.5.9**; `ND3-WideDim` được gọi đúng là **bảng chiều bán tổng hợp (semi-synthetic)**.
> - *Ghi chú xác minh số mục:* Trong `BigData_thesis_final.docx` hiện hành, bằng chứng 96 lượt skew split ở Zipf `2,0` nằm tại **mục `4.3.2`** (`B[574]`, đã chuyển từ `4.7.4.1` ở bản nháp cũ).

---

## 1. Kiến trúc 3 Luồng Độc lập (An toàn Bảo vệ + Chuẩn Paper + Portfolio)

```mermaid
flowchart LR
    T0["Track 0 (XONG): Đóng băng BigData_thesis_final.docx (đã sửa 39,8% -> 39,7%)"]
    T1A["Track 1A: Lưới 18 ô (Zipf 0.8/1.4/2.0 x Dim 5/25/60 MiB x Fact 5M/10M) + Forced Broadcast & điểm OOM thật"]
    T1B["Track 1B: ND3-WideDim bán tổng hợp (NYC S3) + Partial Broadcast (PRPD/Flow-Join) + cgroup Telemetry"]
    T1C["Track 1C: Sampling Advisor (file/row-group Parquet, <=3 tham số) chấm trên 6 ô held-out (regret <= best_fixed + 5%)"]
    T2["Track 2 (Portfolio sau khi Track 1 xong): Silver 06-09 + Gold 9 tháng + Dashboard 3 tab + pytest/Makefile"]
    T1A --> T1B --> T1C --> T2
```

---

## 2. Chi tiết Triển khai theo Thứ tự Ưu tiên

### Track 0 — Đóng băng Bản Bảo vệ Hiện tại *(Đã hoàn tất)*
- **Đã sửa:** Lỗi làm tròn `39,8% → 39,7%` (`25.256 / 63.572 = 39,728%`) tại `B[600]` trong `docs/deliverables/BigData_thesis_final.docx`.
- **Quy tắc:** Không chèn số liệu thực nghiệm mới từ Track 1 vào bản bảo vệ này trước buổi bảo vệ để tránh lệch bảng/hình/slide; mọi kết quả Track 1 được viết cho **bản Paper mở rộng** (và chỉ tích hợp vào luận văn nếu bạn chủ động quyết định sau khi hoàn tất Track 1).

---

### Track 1 — Lõi Thực nghiệm Hệ thống (Chạy trên 1 cấu hình cụm thống nhất)

> **Cấu hình cụm chuẩn cố định cho toàn bộ Track 1:**
> `2 executors × 2 cores × 1.500 MiB heap` (`spark.cores.max=4`, Podman container limit `2,5 GiB`/worker), xác nhận qua sự kiện `SparkListenerExecutorAdded` trong Event Log của mọi phiên chạy. Gắn `sample_host_cgroup.py` (`0,5 s`/mẫu) theo từng block.

#### Bước 1.1 — Sửa Lưới Synthetic v4 (18 ô) + Tìm điểm OOM thật của `Forced Broadcast`
- **Thiết kế lưới 18 ô (`3 × 3 × 2`):**
  - `Zipf skew ∈ {0,8; 1,4; 2,0}` *(bắt buộc có `2,0` để kích hoạt skew split thật như mục `4.3.2`)*.
  - `Dimension Parquet ∈ {5 MiB, 25 MiB, 60 MiB}` *(đo và báo cáo **kích thước thực tế trong JVM / `BroadcastExchange`** cho từng mức, KHÔNG giả định tỷ lệ `3×`)*.
  - `Fact rows ∈ {5M, 10M}`.
  - Chia rạch ròi: **12 ô thiết kế/hiệu chỉnh + 6 ô held-out độc lập** (chọn trước khi chạy, không mở nhãn trước khi khóa Advisor).
- **Đối thủ bắt buộc ở mọi ô (`6 nhánh`):**
  1. `SMJ` (Baseline, broadcast off, AQE off)
  2. `AQE-Coalesce` (AQE on, `skewJoin.enabled=false`)
  3. `AQE-Skew` (AQE on, `skewJoin.enabled=true`) — **bắt buộc ghi cờ `has_skew_split` từ marker `SortMergeJoin(skew=true)` trong final plan từng ô** để không bao giờ lẫn coalescing với skew split!
  4. `Forced Broadcast` (`broadcast(dim)` hoặc nâng ngưỡng `autoBroadcastJoinThreshold`) — **để kiểm chứng xem ở 25–60 MiB Parquet broadcast còn thắng hay bắt đầu OOM/GC thrashing**; bổ sung 1 phép dò tăng dần kích thước bảng chiều (`60 → 90 → 120+ MiB` hoặc đo giới hạn RAM thực tế) để xác định **điểm OOM / ngưỡng phần cứng thật trên heap `1.500 MiB`**.
  5. `Salting S=8` (chỉ áp dụng tập khóa nóng, không nhân bản toàn bộ).
  6. `Partial Broadcast (PRPD/Flow-Join variant)` — **chỉ dùng biến thể `Direct`** (tách khóa nóng broadcast + khóa lạnh SMJ/AQE rồi `unionByName`; **bỏ `Cached`** trên tập lớn để không spill/mất công bằng trên heap `1.500 MiB`).

#### Bước 1.2 — Thực nghiệm Bán Tổng hợp trên NYC (`ND3-WideDim`, tập `S3`)
- **Định vị rõ:** `ND3-WideDim` là **bảng chiều bán tổng hợp (semi-synthetic)** — giữ nguyên 100% khóa `(PULocationID, DOLocationID)` thật từ NYC `S3` (`101.263.728` chuyến) để bảo toàn phân bố skew thật (`max/median > 2.500×`), bổ sung payload thuộc tính nhân tạo (và đo kích thước thật trong JVM) ở 2 mức:
  - Mức A: vượt ngưỡng cấu hình mặc định `10 MiB` nhưng **còn trong giới hạn phần cứng** (để đối chiếu `Forced Broadcast` vs `Partial Broadcast` vs `AQE` vs `SMJ`).
  - Mức B: **vượt điểm OOM thật của `Forced Broadcast`** trên `1.500 MiB` heap (khi `Forced Broadcast` thất bại hoặc suy thoái nặng do GC/spill) để đo thực tế ưu thế của `Partial Broadcast` (chỉ broadcast tập `dim_hot` siêu nhỏ!) và `AQE`.
- **Giao thức:** 8 block ghép cặp trên cùng cấu hình `2×2 cores × 1.500 MiB`, đối soát logic 100% bằng DuckDB (`diff == 0`) + cgroup telemetry.

#### Bước 1.3 — Xây dựng & Kiểm chứng `Sampling Skew Advisor` (Không Leakage, Không Tự Mâu Thuẫn)
- **Kỹ thuật Profiling nhanh đúng bản chất:**
  - **Không dùng `df.sample()`** (vì Spark vẫn quét toàn bộ file).
  - Dùng **Parquet file-level / row-group-level sampling** (đọc metadata Parquet footer lấy kích thước & tổng số dòng + đọc 1–2 file/row-group đại diện để ước lượng `hot_key_row_share`).
  - **Không đặt `< 0,5 s` làm gate cứng** — đo trung vị + khoảng thời gian profiling thực tế rồi cộng thẳng vào wall-time đầu-cuối của nhánh `Auto-Advisor`.
- **Mô hình quyết định tối giản (≤ 3 tham số vật lý, khóa TRƯỚC khi chạy 6 ô held-out):**
  1. `dim_jvm_mb <= safe_broadcast_limit` (ngưỡng an toàn phần cứng đo từ Bước 1.1, không phải ngưỡng mặc định 10 MiB mù quáng) → **`BroadcastHashJoin`**.
  2. Ngược lại, nếu `hot_dim_jvm_mb <= safe_broadcast_limit` và `hot_key_row_share >= θ_hot` (phần nóng nhỏ nhưng gánh nhiều dòng) → **`Partial Broadcast (PRPD variant)`**.
  3. Ngược lại → **`AQE-Skew`** (hoặc `Salting` chỉ khi lưới 12 ô hiệu chỉnh thực sự quan sát thấy vùng `Salting` thắng `AQE-Skew` vượt biên 5%).
- **Gate Nghiệm thu Track 1 (Hết tự mâu thuẫn):**
  - 100% lượt chạy hợp lệ (`collector OK`, DuckDB `PASS`, có cờ `SortMergeJoin(skew=true)` tường minh ở từng ô).
  - Trên **6 ô held-out độc lập**, `Auto-Advisor` (tính cả thời gian profiling) đạt:
    1. **Không xảy ra OOM** (tránh được lỗi chọn `Forced Broadcast` ở các ô vượt ngưỡng phần cứng).
    2. **Regret thời gian trung vị không tệ hơn quy tắc cố định tốt nhất (`best_fixed_rule`) quá biên `δ = 5%`** (và báo cáo đầy đủ bảng đối chiếu với Oracle từng ô, `Always-AQE`, `Always-SMJ`, `Always-ForcedBroadcast`).

---

### Track 2 — Nâng cấp Portfolio & Demo *(Chỉ chạy SAU khi Track 1 đạt Gate)*
1. **Mở rộng Silver `06–09/2026` + Tầng Gold Manhattan 9 tháng** (`build_spatial_gold_9m.py`): mật độ `chuyến/km²/giờ`, phân rã Weekday/Weekend, chuỗi 9 tháng tỷ số Nam/Bắc `60th Street` & `cbd_congestion_fee`.
2. **Interactive Defense Dashboard** (`scripts/app/detour_dashboard.py` — cài `streamlit`, `plotly`, `pydeck` vào `.venv`): 3 tab đọc từ artifacts tĩnh (Skew & Decision Boundary Explorer, Manhattan 9M 3D Explorer, V2–V3 Stage D2 Explorer).
3. **Chuẩn kỹ sư & Bảo vệ:** `tests/test_pipeline_integrity.py` (`pytest`), `Makefile`, và `docs/deliverables/DEFENSE_SLIDES_AND_QA.md` (18 slide + 15 Q&A phản biện).
