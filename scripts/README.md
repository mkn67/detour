# Scripts theo chương

Chạy lệnh từ project root. Thư mục `chapter_01`–`chapter_04` khớp trực tiếp với các chương; dữ liệu đầu vào/đầu ra vẫn dùng chung trong `data/`.

| Thư mục | Vai trò | Bắt đầu từ |
|---|---|---|
| `chapter_01/` | Khảo sát sơ bộ dữ liệu | `01_explore_and_hotspot.py` (script cũ; không phải nguồn hotspot benchmark chính thức) |
| `chapter_02/` | Làm sạch, Silver, audit, boundary và hình Chương 2 | `02_preprocess_and_audit.py` |
| `chapter_03/` | Lõi ND2/ND3 (`benchmark_engine.py`, `run_benchmark_nd2/3.py`) cùng các thư mục con `phase_c/`, `track1_v4/`, `v5_zero_scan/`, `spatial_and_viz/`, `analysis/`, `supplement_audit/`, `tests/` | `run_benchmark_nd2.py`, `run_benchmark_nd3.py`, `v5_zero_scan/zero_scan_metadata_advisor.py` |
| `chapter_04/` | Tính lại bảng kết quả/correctness và vẽ hình benchmark tháng 01 cho Chương 4 | `build_chapter4_evidence.py`, `build_chapter4_figures.py` |
| `chapter_05/` | Công cụ ND5 Kepler (`build_nd5_explorer.py`) và toàn bộ mã Alt Paper V2–V5 (`alternative_paper/`) | `alternative_paper/README.md` |
| `market_layer/` | Lớp mở rộng thị trường: `WP-AE2` (DuckDB vs Spark), `WP-AS2` (Economic Sensitivity matched-churn), `WP-AS1` (`R0` offline replay); kết hợp cùng `analytics/` & `stable_topk/` | `run_wp_ae2_duckdb_vs_spark.py`, `run_wp_as2_economic_sensitivity.py`, `run_wp_as1_intraday_r0_replay.py` |
| `verify_all.py` | Chạy kiểm định tổng hợp toàn repo (syntax, unit tests Market + Ch.3 + Alt Paper V2–V5, audit chỉ đọc, liên kết `.md`, `.docx`) | `.venv/bin/python scripts/verify_all.py` |

## Chương 1 — Khảo sát ban đầu

- `chapter_01/01_explore_and_hotspot.py`: script khảo sát ban đầu, giữ làm tư liệu; đường dẫn runtime còn theo cấu hình cũ và không dùng làm nguồn hotspot benchmark chính thức.
- Hotspot P95 tái lập cho benchmark được tạo trong pipeline Chương 2 bằng `chapter_02/02_preprocess_and_audit.py`.

## Chương 2 — Chuẩn bị dữ liệu

- `chapter_02/02_preprocess_and_audit.py`: lọc Raw tháng 01/2026, ghi Silver, audit tuần tự và hotspot P95.
- `chapter_02/02b_zone_boundary_check.py`: audit zone ứng viên quanh đường 60th Street.
- `chapter_02/02c_audit_filter_duckdb.py`: audit độc lập bằng DuckDB.
- `build_table_2_6.py`, `audit_cbd_congestion_fee.py` và `plot_figure_2_4.py`–`plot_figure_2_8.py`: bảng/hình khảo sát; ảnh đầu ra ở `data/zones/`.

Ví dụ: `python scripts/chapter_02/02_preprocess_and_audit.py`.

## Chương 3 — Benchmark và phân tích spatial

- ND2: `chapter_03/run_benchmark_nd2.py` (Baseline, Uniform Salting, Selective Salting).
- ND3: `chapter_03/run_benchmark_nd3.py` (Baseline SMJ, AQE, Salting Join).
- Engine dùng chung: `chapter_03/benchmark_engine.py`.
- Scaling tháng độc lập: `chapter_03/run_monthly_scaling_benchmarks.sh`.
- Hình quy mô input Raw theo tháng: ô Hình 3.4 trong `notebooks/chapter_03/04_chapter3_artifact_checks.ipynb`.
- Spatial Gold và Kepler: `chapter_03/spatial_and_viz/build_spatial_gold.py`, `chapter_03/spatial_and_viz/build_kepler_spatial_artifact.py`.
- Tạo/kiểm tra notebook và Zero-Scan (`WP-D2/D3`): `chapter_03/spatial_and_viz/generate_notebooks.py`, `chapter_03/spatial_and_viz/test_notebook_execution.py --all`, `chapter_03/tests/test_wp_d2_d3_zero_scan.py`.

Ví dụ chạy thử:

```bash
python scripts/chapter_03/run_benchmark_nd2.py --mode pilot
python scripts/chapter_03/run_benchmark_nd3.py --mode pilot
```

Benchmark đầy đủ yêu cầu Spark Standalone:

```bash
python scripts/chapter_03/run_benchmark_nd2.py --mode full --master spark://spark-master:7077
python scripts/chapter_03/run_benchmark_nd3.py --mode full --master spark://spark-master:7077
```

`pilot` và `full` sử dụng cùng tập Silver theo runner; khác nhau ở số lượt đo. Không xem pilot là tập con ngày/tuần. Trước khi chạy script ghi dữ liệu, xác nhận đường dẫn và sao lưu đầu ra cần giữ.

## Notebook

Notebook nằm trong `notebooks/chapter_03/`. Chúng dùng để đọc, chạy và kiểm tra luồng benchmark; script runner là đường chạy tái lập chính.

## Chương 4 — Tổng hợp kết quả

`chapter_04/build_chapter4_evidence.py` tính lại summary ND2/ND3 tháng 01, DuckDB audit và số lượt hợp lệ tháng 01–05 từ CSV official đã lưu. `chapter_04/build_chapter4_figures.py` tạo Hình 4.2 và Hình 4.4 với median và min–max. Hai script đọc artifacts đã có, không khởi chạy Spark.

```bash
python scripts/chapter_04/build_chapter4_evidence.py
python scripts/chapter_04/build_chapter4_figures.py
```

Các bảng được ghi vào `data/benchmarks/chapter4_evidence/`. Bản thảo mục 4.1–4.4 nằm tại `chapters/04_results_tradeoffs/manuscript/chapter4_results.md`.

Các script Chương 4 hiện đọc và tổng hợp artifacts đã lưu; chúng không điều phối Spark bằng Airflow và không khởi chạy benchmark mới. Trạng thái DAG được ghi tại `dags/README.md`.

## Bản đồ theo nội dung đồ án

Để xem từng Nội dung 1–4 nối với script, notebook và vị trí đầu ra nào, mở [`docs/project_map_content_1_to_4.md`](../docs/project_map_content_1_to_4.md). Dữ liệu giữ cấu trúc hiện tại; hình sinh từ dữ liệu được lưu cạnh artifacts nguồn trong `data/`, hình trình bày ở `docs/assets/`.
