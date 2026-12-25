# NYC HVFHV Data Pipeline & Spark Skew Benchmarks

**Một project dữ liệu lớn từ Raw đến benchmark phân tán và bản đồ Manhattan.** Project dùng dữ liệu chuyến xe công nghệ HVFHV của New York để nghiên cứu lệch tải trong Apache Spark, kiểm chứng kết quả bằng DuckDB và phân tích mô tả điểm trả khách theo Taxi Zone.

> **Trạng thái đồ án:** Bản đồ án hoàn chỉnh (Chương 1–5, Tài liệu tham khảo và Phụ lục A–B) đã được tổng hợp tại [BigData_thesis_final.docx](docs/deliverables/BigData_thesis_final.docx); ND4 tháng 03 chạy toàn DAG Airflow thành công ngày 20/11/2026 (lưu tách khỏi chuỗi monthly run cũ), và DETOUR V5 đã hoàn thiện bộ chọn `Zero-Scan Metadata Cost Advisor` cùng mô hình chi phí hòa vốn (`WP-D2/WP-D3`). Hướng nghiên cứu mở rộng V2–V6 đã hoàn tất đối chứng C3b, đánh giá khóa Stage D2, mở rộng V4, `Swap-Risk MILP`, xác nhận zero-shot trên Dataset #2 NYC Yellow Taxi 2026 và kiểm toán hậu kiểm V6 tại [ALT_PAPER_FULL_REPORT_V2_V5.docx](docs/deliverables/ALT_PAPER_FULL_REPORT_V2_V5.docx) ([bản thảo FCDS hiện hành](chapters/05_conclusion_future_work/alternative_paper/publication_fcds/main_fcds.tex)).

**Pha 1 (13/12) đã hoàn tất WP-M1/M2/M3 (`Bảng A.5`):** process-affinity fallback cho rootless Podman (`2,55%/9,07%` vs `6,18%/19,20%`), mô hình mạng kịch bản `P = 4` nút theo lưu lượng rời mỗi nút và `BroadcastExchange` thực đo, cùng benchmark out-of-core DuckDB vs Spark ở `1,487/4,465/7,929 GiB` (`group_count` cố định `101.126.268`) xác nhận cả hai engine đều spill ra NVMe (DuckDB `2 GiB` peak spill `478,8–12.603,8 MiB`; Spark `2×1.500 MiB` Disk Spill `1.150,6–7.012,8 MiB`). Pha 2 3–4 node được hoãn sau 18/12 để bảo toàn lịch bảo vệ; xem [báo cáo WP-M1](data/benchmarks/phase_c/pinned_cpuset_audit/report/comparison.json), [mô hình WP-M2](data/benchmarks/phase_c/track1_v4_20261204T073741Z/wp_d3_network_aware.json) và [WP-M3](data/benchmarks/phase_c/wp_m3_out_of_core/wp_m3_out_of_core_report.json).

**Tìm nhanh:** [Tài liệu nộp chính thức (.docx)](docs/deliverables/) · [Trung tâm tài liệu (docs/)](docs/README.md) · [Bản đồ project](chapters/README.md) · [Alt Paper (V2–V5 & MDM 2027)](chapters/05_conclusion_future_work/alternative_paper/README.md) · [Hồ sơ nghiên cứu](docs/refactor/README.md) · [Scripts ND2/ND3, Phase C & Zero-Scan](scripts/chapter_03/README.md) · [Scripts Alt Paper](scripts/chapter_05/alternative_paper/README.md) · [Industry Demos](notebooks/industry_demos/).

## Lớp sản phẩm & kiểm chứng mở rộng (Analytics & Applied ML)

Song song với phần học thuật đã đóng băng (`v4-robustness-protocol-frozen`, `v5-wp-a2-a3-protocol-frozen`, `v5-dataset2-confirmatory-frozen`, `v5-detour-wp-d2-protocol-frozen`), repo được bổ sung lớp sản phẩm chạy trực tiếp trên môi trường máy đơn (NYC TLC HVFHV + Yellow Taxi, 01–09/2026):

### Quickstart 3 lệnh

```bash
.venv/bin/pip install --no-deps --no-build-isolation -e .
make test
.venv/bin/stable-topk benchmark-sla --output data/market_layer/wp_as4_serving_sla
```

Các target đầy đủ nằm trong [`Makefile`](Makefile) (`make wp-ae2`, `make wp-ae1-ae3`, `make wp-as2`, `make wp-as1`, `make verify`, `make verify-artifact`) và CI workflow [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

### Tóm tắt kết quả lớp thị trường (đã đo trên cấu hình hiện tại)

| Hạng mục | Thành phần | Kết quả chính & phạm vi diễn giải |
|---|---|---|
| **WP-AE2 — Engine Selection** | [`scripts/market_layer/run_wp_ae2_duckdb_vs_spark.py`](scripts/market_layer/run_wp_ae2_duckdb_vs_spark.py) | Trên tập `19,99M–101,26M` dòng vừa RAM máy đơn, DuckDB 1.5.6 hoàn tất ND2 (**0,0483 s** vs Spark `2,022 s`), ND3 (**0,3968 s** vs Spark AQE `7,157 s`), S3 5 tháng `101.263.728` dòng (**1,846 s** vs Spark 10-block 2×2-core Auto BHJ `6,788 s`, SMJ `27,884 s`, AQE `28,189 s`) — đúng kỳ vọng khi bỏ qua chi phí JVM/shuffle. Spark vẫn là công cụ phân tích cơ chế lệch tải: AQE skew split không kích hoạt ở NYC S3 (`skew_split_count = 0`); trên WideDim 240 MiB (`1.500 MiB/executor`), `Forced-Broadcast` bị `MEMORY_GUARD_REFUSED` và `SMJ` (`66,81 s`) nhanh hơn `AQE-Skew` (`73,48 s`). Mô hình quy đổi chi phí cloud giả định `$0,05/vCPU-h` chỉ mang tính minh họa giả định. |
| **WP-AE1 / WP-AE3 — SQL Star Schema & 9M CRZ** | [`analytics/`](analytics/run_pipeline.py) | Mô hình SQL 3 tầng trên DuckDB xử lý **222,75 triệu dòng thô → 212,13 triệu dòng sạch** (HVFHV `180,45M`, Yellow `31,68M`) qua `01–09/2026` trong **31,44 s** (tháng `01/2026` HVFHV khớp từng dòng `20.940.373 → 19.993.097` với Chương 2), đạt **6/6** kiểm tra chất lượng dữ liệu (`reconciliation_diff = 0`). Phân tích mô tả hậu CRZ (không suy luận nhân quả DiD): mật độ trả khách Nam/Bắc 60th duy trì tỷ lệ trung vị **2,96×–3,49×**, tỷ lệ chuyến có `cbd_congestion_fee > 0` đạt **97,7%–99,5%** phía Nam so với **18,7%–59,3%** phía Bắc. |
| **WP-AS4 — Engine `stable-topk`** | [`stable_topk/`](stable_topk/solver.py) | Thư viện chuẩn scikit-learn (`SwapRiskOptimizer`) kèm CLI `stable-topk`, cắt tập chủ động (`active_top_n`) và fallback an toàn về Greedy Cap-c khi quá hạn SLA. Với một pha giải `lex_churn_eps=1e-6` đo trên `n = 8` trials/profile, cấu hình `nyc_263z_active30` đạt **p50 = 169,60 ms, max = 248,97 ms** (nhanh hơn ~9,4× ở p50 so với full 263 zone `1.592,20 ms`, chứng chỉ 100%); `city_1000z_active35` đạt **p50 = 485,26 ms, max = 1.083,55 ms** (chỉ báo `p50` và `max` vì `n = 8` chưa đủ ước lượng `p95` ổn định). |
| **WP-AS2 — Matched-Churn Sensitivity** | [`scripts/market_layer/run_wp_as2_economic_sensitivity.py`](scripts/market_layer/run_wp_as2_economic_sensitivity.py) | Đánh giá công bằng 92 ngày HVFHV D2 + 92 ngày Yellow Taxi (chứng chỉ `92/92`) cùng baseline `Hysteresis Greedy` khóa theo đúng churn ngày. Tại mức churn tương đương (~28,15 vs 27,98 trên HVFHV; ~28,80 vs 28,57 trên Yellow), `Swap_Risk_MILP` giữ độ phủ **14,0657%** (+27.903 lượt đón so với `Hysteresis_Greedy_MatchedDay` 14,0187%; `neg_gain` 23 khung `19,42%` [trên giờ có swap `24,76%`]) trên HVFHV và **37,7940%** (+28.790 lượt đón so với 37,5255%; `neg_gain` 23 khung `17,96%`) trên Yellow. Trên lưới 48 kịch bản giả định `(alpha, gamma)`, `Swap_Risk_MILP` dẫn đầu **36/48** (HVFHV) và **35/48** (Yellow), chỉ nhường `Greedy_Cap1` ở 12 kịch bản `alpha` rất cao (lưu ý: `alpha, gamma` là tham số giả định). |
| **WP-AS1 — Offline `R0-D1` Causal Replay** | [`scripts/market_layer/run_wp_as1_intraday_r0_replay.py`](scripts/market_layer/run_wp_as1_intraday_r0_replay.py) | Replay ngoại tuyến **nhân quả tuyệt đối `00:00`** (`ML_R0_D1_Causal`, chỉ dùng dữ liệu `<= d-1 23:00` để 0% rò rỉ tương lai vào 24h MILP; `HistGradientBoostingRegressor` Poisson + Quantile q10/q90 huấn luyện `01–06/2026`, kiểm tra `07–09/2026`) mô phỏng độ trễ 1 ngày vs batch `F2-R8` (8 ngày). `ML_R0_D1` giảm WAPE từ **14,73% → 13,25%** (RMSE `29,07 → 26,23`, bao phủ khoảng 80% thực tế `75,95%`), nâng độ phủ `Swap_Risk_MILP` lên **14,1547%** (`+0,0253 pp` vs `Greedy Cap-2` `14,1294%`, `+0,0462 pp` vs `Hysteresis Greedy` ở churn `27,46 < 27,86`), hạ `neg_gain` 23 khung còn **16,59%** (`21,56%` trên giờ có swap) và giảm `26,9%` pickup mất do swap lỗ so với `Greedy Cap-2` (**17.418** vs `23.817`). |

> **Demo tương tác:** Xem [`notebooks/industry_demos/01_stable_topk_sla_and_roi.ipynb`](notebooks/industry_demos/01_stable_topk_sla_and_roi.ipynb) và [`notebooks/industry_demos/02_nyc_crz_multimonth_analytics.ipynb`](notebooks/industry_demos/02_nyc_crz_multimonth_analytics.ipynb).

## Bài toán

Trên dữ liệu chuyến xe NYC HVFHV, nhu cầu tập trung mạnh ở một số Taxi Zone (sân bay, đầu mối nội đô), khiến phép tổng hợp trên Spark xuất hiện lệch tác vụ rõ rệt (task chậm nhất ở Baseline tháng 01/2026 lâu gấp **7,57 lần** task trung vị). Phản xạ phổ biến là áp dụng **salting** để chia đều khóa nóng; tuy nhiên salting phát sinh chi phí băm khóa, tổng hợp hai giai đoạn và nhân bản bảng chiều, trong khi cơ chế tổng hợp cục bộ, AQE hoặc Broadcast Join của Spark có thể đã đủ hiệu quả.

Project triển khai đo đạc có đối chứng để xác định khi nào giảm lệch tải thực sự rút ngắn thời gian thực thi toàn phần và khi nào nên dùng chiến lược bản địa của Spark:

- **ND2 — Aggregation:** tổng hợp số chuyến, giá vé trung bình và tổng quãng đường theo `PULocationID`; so sánh Baseline GroupBy, Uniform Salting S=8 và Selective Salting S=8.
- **ND3 — Shuffle Join:** nối chuyến với OD dimension theo `(PULocationID, DOLocationID)`; so sánh Baseline Sort-Merge Join, Spark AQE, Salting Join S=8 và Spark Auto Join (Broadcast).
- **Spatial analysis (tầng Gold):** tổng hợp điểm trả theo `DOLocationID` và khung Ngày/Đêm quanh ranh giới thu phí tắc nghẽn Manhattan (phố 60th, CRZ), chuẩn hóa theo diện tích Taxi Zone và xuất Gold/Kepler.gl.

Đây là OD key-based join, không phải geometric Spatial Join.

**Công nghệ:** Apache Spark 3.5.9 · PySpark · Parquet · DuckDB · Python · GeoPandas/Shapely · Podman Compose · Spark REST API · Kepler.gl.

## Pipeline

![Sơ đồ pipeline dữ liệu và benchmark](docs/assets/readme/pipeline-architecture.png)

Luồng chính: **Raw Parquet → tiền xử lý → Silver + hotspot P95 + OD dimension → ND2/ND3 trên Spark → metrics và execution plan → DuckDB correctness audit**. Nhánh spatial dùng Silver tháng 01 cùng Taxi Zone geometry để tạo Gold và bản đồ.

### Những gì project hiện thực

- Tiền xử lý Raw Parquet, audit bộ lọc và tạo Silver.
- Tìm hotspot bằng nearest-rank P95; lưu artifact để các lần chạy có thể tái lập.
- Chạy benchmark Spark Standalone, ghi application ID, manifest, worker evidence, task/stage metrics và physical plan.
- Đối soát kết quả aggregate/join độc lập bằng DuckDB.
- Tạo Gold GeoParquet/CSV và Kepler.gl artifact cho phân tích không gian.

## Kết quả chính

Các số dưới đây là median của **3 lượt đo official Standalone chạy ngày 03/11/2026 trên Silver tháng 01/2026**, Spark 3.5.9, hai Worker. Đây là thống kê mô tả với ba lượt đo, không phải kiểm định ý nghĩa thống kê hay khẳng định tổng quát cho mọi cụm/workload. Dung lượng dùng MiB (1 MiB = 1.048.576 byte).

### ND2 — Aggregation

| Phương án | Thời gian median | Shuffle Write median |
|---|---:|---:|
| Baseline GroupBy | 2,022 s | 0,057 MiB |
| Selective Salting S=8 | 4,400 s | 0,103 MiB |
| Uniform Salting S=8 | 4,859 s | 0,451 MiB |

Selective Salting ghi ít Shuffle Write hơn Uniform Salting khoảng 77% và nhanh hơn khoảng 9%, nhưng vẫn chậm hơn Baseline khoảng 2,2 lần. TSR/PSR ở stage được chọn thấp hơn Baseline; điều đó không chuyển thành wall-time tốt hơn.

### ND3 — Shuffle Join

| Phương án | Thời gian median | TSR median | Shuffle Read median | Memory / Disk Spill median |
|---|---:|---:|---:|---:|
| Baseline Sort-Merge | 8,165 s | 3,95 | 295,72 MiB | 0 / 0 MiB |
| Spark AQE | 7,157 s | 1,04 | 295,22 MiB | 480 / 128,37 MiB |
| Salting Join S=8 | 13,858 s | 3,84 | 326,47 MiB | 0 / 0 MiB |

AQE có median ngắn hơn Baseline khoảng 12% trong ba lượt đo nhưng có spill; final plan không cho thấy skew-specific partition split. Salting Join tăng OD dimension tháng 01 từ **58.747 lên 83.646 hàng** (**+24.899 hàng**), không phải mức tăng byte.

### Kiểm tra qua các tháng

ND2 và ND3 cũng đã chạy trên Silver tháng 02–05. Cả năm tháng là **các input độc lập**, không phải tập dữ liệu tích lũy. Trong toàn bộ 90 run-level records hiện có, collector đều `OK` và DuckDB validation đều `PASS`. Silver dao động khoảng 19,0–21,1 triệu dòng, nên đây là kiểm tra độ ổn định trên dải kích thước hẹp, không phải benchmark scaling quy mô lớn.

### Spatial result

![Mật độ điểm trả khách ở Manhattan](docs/assets/readme/manhattan-dropoff-density.png)

Gold tháng 01 phân loại 263 Taxi Zone thành 41 zone phía Nam, 23 phía Bắc, 5 vùng mơ hồ và 194 zone ngoài Manhattan theo đường 60th Street xấp xỉ. Đây là mô tả địa lý, **không phải phân loại CRZ chính thức hay kết quả nhân quả**. Daytime dài 16 giờ, Nighttime 8 giờ; chỉ so Bắc–Nam trong cùng khung giờ, hoặc chuẩn hóa theo giờ nếu đối chiếu Ngày với Đêm.

## Bắt đầu

### Yêu cầu

- Fedora/Linux với Podman và `podman-compose`.
- Project dependencies và dữ liệu đầu vào trong `data/`.
- Với benchmark official: Spark Standalone 3.5.9, Master, hai Worker; Driver chạy trong container `spark-driver` hoặc Airflow service khi điều phối ND4.
- Môi trường container được mô tả trong [`docker-compose.yml`](docker-compose.yml), [`Dockerfile.spark`](Dockerfile.spark), [`Dockerfile.airflow`](Dockerfile.airflow) và [`requirements-spark.txt`](requirements-spark.txt).

### Khởi động cụm Compose

```bash
podman compose up -d --build
podman ps -a
```

Mở Spark Master UI tại [http://localhost:8080](http://localhost:8080) và xác nhận hai Worker đã đăng ký. Nếu Podman không tải được image từ Docker Hub, Compose sẽ chưa khởi động; kiểm tra DNS/TLS tới registry trước khi chạy lại.

#### Chạy Spark Standalone trên host khi registry không truy cập được

Project có PySpark 3.5.9 trong `.venv` và JDK 17 ở `/usr/lib/jvm/java-17`. Có thể dùng cụm host fallback:

```bash
scripts/chapter_04/start_spark_host_fallback.sh
```

Nó bật Master ở `spark://127.0.0.1:7077` và hai Worker, UI tại [http://localhost:8080](http://localhost:8080). Dừng bằng:

```bash
scripts/chapter_04/stop_spark_host_fallback.sh
```

Fallback này chạy các tiến trình trực tiếp trên host, không có giới hạn CPU/RAM cgroup của Compose và không được dùng làm kết quả benchmark official. Nó phù hợp để kiểm tra Spark hoặc chạy pilot có provenance riêng.

Có thể chạy Pi smoke test từ Driver trong Compose để kiểm tra cụm:

```bash
podman exec spark-driver /opt/spark/bin/spark-submit \
  --master spark://spark-master:7077 \
  --deploy-mode client \
  --conf spark.driver.host=spark-driver \
  --conf spark.driver.bindAddress=0.0.0.0 \
  /opt/spark/examples/src/main/python/pi.py 10
```

### Chạy thử benchmark

Pilot dùng cùng Silver tháng 01 với benchmark official; pilot chỉ giảm số lượt đo, **không dùng tập dữ liệu nhỏ hơn**.

```bash
python scripts/chapter_03/run_benchmark_nd2.py --mode pilot
python scripts/chapter_03/run_benchmark_nd3.py --mode pilot
```

Để kiểm tra thêm mốc Broadcast Hash Join trên cụm Compose, dùng `--include-broadcast` với runner ND3 ở chế độ pilot; `--pilot-iterations 3` chạy ba lượt và xoay thứ tự phương án. Nhánh này được ép bằng hint và không ghi vào các CSV `official_standalone`. Lần thử có kiểm chứng ngày 21/11/2026 cùng lệnh chạy và giới hạn diễn giải nằm tại [pilot ND3 Broadcast](chapters/03_pipeline_skew_benchmarks/docs/phase_b/pilot_nd3_broadcast_20261121.md).

### Chạy ND4 bằng Airflow trên tháng 03/2026

```bash
podman compose up -d --build spark-master spark-worker-1 spark-worker-2 airflow-standalone
podman exec airflow-standalone airflow dags unpause chapter4_nd4_march_2026_benchmark
podman exec airflow-standalone airflow dags trigger chapter4_nd4_march_2026_benchmark
```

DAG chạy ND2 rồi ND3 tuần tự, thu Spark REST/Event Log, manifest và Worker evidence, sau đó đối soát bằng DuckDB. Lần chạy ND4 ngày 20/11/2026 có ba lượt đo/phương án; ND2 có action warm-up, ND3 cũ không tạo job warm-up. Runner ND3 đã được sửa ngày 21/11/2026 và có pilot riêng xác nhận warm-up hoạt động; kết quả ND4 cũ chưa được chạy lại. Bảng, biểu đồ và provenance của lần chạy đã hoàn tất nằm tại `data/benchmarks/nd4_airflow/2026_03/nd4-march-clean-20261120/`. Tạo lại gói tổng hợp sau một lần chạy mới bằng:

```bash
python scripts/chapter_04/build_nd4_march_artifacts.py --airflow-run-id <dag-run-id>
```

Airflow UI: [http://localhost:8085](http://localhost:8085). Kết quả lần chạy 20/11/2026 đã lưu tách biệt với các artifacts tháng 03 cũ.

### Chạy lại toàn bộ

Tiền xử lý tháng 01:

```bash
python scripts/chapter_02/02_preprocess_and_audit.py
```

Benchmark official và benchmark tháng 02–05 cần đúng volume, dependencies và Spark network trong container Driver. Xem hướng dẫn lệnh đầy đủ cùng điều kiện kiểm tra ở [artifact audit Chương 3](chapters/03_pipeline_skew_benchmarks/docs/chapter3_artifact_audit.md) và [scripts README](scripts/README.md). Kiểm tra biến môi trường/đường dẫn và sao lưu output cần giữ trước khi chạy lại các bước ghi dữ liệu.

## Kết quả và tài liệu

| Artifact | Vị trí |
|---|---|
| ND2/ND3 run CSV, summary, audit, plans | `data/benchmarks/` |
| Kết quả từng tháng độc lập | `data/benchmarks/scaling/` |
| Gold GeoParquet, CSV, Kepler.gl | `data/gold/` |
| Hướng dẫn notebook | [notebooks/README.md](notebooks/README.md) |
| Scripts theo chương | [scripts/README.md](scripts/README.md) |
| Bản thảo và audit Chương 3 | [chapters/03_pipeline_skew_benchmarks/README.md](chapters/03_pipeline_skew_benchmarks/README.md) |
| Sổ thực nghiệm và audit | [docs/refactor/README.md](docs/refactor/README.md) |
| Tổ chức tài liệu Chương 1–5 | [chapters/README.md](chapters/README.md) |

## Bản đồ theo 4 nội dung đồ án

| Nội dung | Mã nguồn bắt đầu từ | Notebook | Ảnh/bằng chứng chính |
|---|---|---|---|
| **1 — Môi trường và khảo sát dữ liệu** | `scripts/chapter_02/02_preprocess_and_audit.py`; các audit/figure ở `scripts/chapter_02/` | Chưa có notebook riêng; quy trình chính chạy bằng script | Hình khảo sát ở `data/zones/`; cấu hình cụm ở `docker-compose.yml` |
| **2 — Lệch tải trong aggregation** | `scripts/chapter_03/run_benchmark_nd2.py` và `benchmark_engine.py` | `notebooks/chapter_03/02_benchmark_aggregation_salting.ipynb` | Bảng, plan và hình benchmark ở `data/benchmarks/` |
| **3 — Lệch tải trong join** | `scripts/chapter_03/run_benchmark_nd3.py`, `build_monthly_od_matrix.py` | `notebooks/chapter_03/03_benchmark_join_skew.ipynb` | Run CSV, DuckDB audit và execution plan ở `data/benchmarks/` |
| **4 — Tự động hóa và đánh giá** | `dags/chapter4_march_benchmark.py`, `Dockerfile.airflow`, `scripts/chapter_04/build_nd4_march_artifacts.py` | Chưa có notebook riêng | DAG tháng 03 chạy thành công cả ba task; runs, audit, bảng, hình và provenance ở `data/benchmarks/nd4_airflow/2026_03/nd4-march-clean-20261120/` |

> **Phạm vi hiện thực:** DAG Airflow tháng 03 chạy thành công ngày 20/11/2026 trên Compose với hai Worker; cả ba task của run `nd4-march-clean-20261120` đều `success`. Kết quả nằm ở `data/benchmarks/nd4_airflow/2026_03/nd4-march-clean-20261120/`, tách khỏi chuỗi monthly run cũ. Một lượt thử trước cần chạy lại bước đóng gói; lượt clean sau khi cập nhật image xác nhận toàn DAG. Xem [bản đồ mã nguồn và artifact](docs/project_map_content_1_to_4.md).

Hình được chia theo mục đích: hình trình bày cố định nằm trong `docs/assets/`; hình sinh từ số liệu và bảng kiểm toán ở cạnh dữ liệu/kết quả trong `data/zones/`, `data/benchmarks/` hoặc `data/gold/`. Vị trí dữ liệu hiện tại được giữ nguyên.

## Giới hạn hiện tại

- Năm input tháng Spark (tháng 01–05) có quy mô gần nhau; chưa kiểm chứng hiệu năng trên cụm nhiều máy vật lý tách biệt.
- Chưa có LightGBM/ML skew detector, SparkListener tùy biến hoặc phép đo mức sử dụng CPU/RAM cgroup theo từng application.
- Tầng Gold Chương 3–4 dùng một tháng (`01/2026`); lớp mở rộng `analytics/` (`WP-AE1/AE3`) đã mở rộng theo dõi mô tả 9 tháng (`01–09/2026`, HVFHV + Yellow Taxi) nhưng vẫn là dữ liệu hậu chính sách với ranh giới 60th Street xấp xỉ — không suy ra tác động nhân quả (DiD) của chính sách thu phí.
- DAG ND4 đã chạy thành công trên Compose; run xác nhận clean hoàn tất cả ba task (Airflow UI ở cổng 8085). Docker Hub có thể gặp timeout lại; host fallback không tương đương Compose và không được gộp vào kết quả official.

Xem [ghi chú đối chiếu nghiên cứu](chapters/shared/research_alignment_notes.md) để biết project tham khảo CIBPartitioner, MFTune và nghiên cứu chính sách Zhang et al. ở phạm vi nào; project không tuyên bố đã triển khai các phương pháp đó.
