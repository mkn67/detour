# Scripts Chương 3 — Benchmark, Phase C, Track 1 (`v4`), Zero-Scan (`V5`) & Không gian

Chạy từ project root. Thư mục đã được tách rõ giữa **lõi ND2/ND3 ở gốc** và các nhóm thí nghiệm/kiểm thử trong từng thư mục con:

## 1. Lõi chính tại gốc (`scripts/chapter_03/`)

| Vai trò | Script |
|---|---|
| Engine chung ND2/ND3 & DuckDB audit | `benchmark_engine.py` |
| Aggregation (Nội dung 2 — DAG Airflow & notebook) | `run_benchmark_nd2.py` |
| Shuffle Join (Nội dung 3 — DAG Airflow & notebook) | `run_benchmark_nd3.py` |
| OD theo tháng & preflight khóa | `build_monthly_od_matrix.py`, `audit_od_matrix_keys.py` |
| Scaling tích lũy S2 & tháng 01–05 | `prepare_cumulative_s2.py`, `run_monthly_scaling_benchmarks.sh`, `aggregate_scaling_benchmarks.py` |
| Chẩn đoán phân bố khóa OD | `profile_nd3_join_keys.py` |

## 2. Thư mục con theo vai trò

| Thư mục | Nội dung chính |
|---|---|
| [`phase_c/`](phase_c/) | Lưới synthetic v3, độ nhạy cấu hình, AQE plan audit, ablation 96 lượt (`run_phase_c_supplement_*`), replication 32 lượt, đối chứng nhiễu `same_plan_noise_*`, cô lập P/E-core (`pin_podman_process_affinity.sh`) và đối chứng `RangePartitioner` (`run_partitioner_comparison_audit.py`) |
| [`track1_v4/`](track1_v4/) | Track 1 `v4`: lưới 18 ô, `S3 WideDim`, thăm dò `Forced-Broadcast` boundary, profiler lấy mẫu, `freeze_track1_advisor.py`, `audit_track1_spark_events.py`, `sample_host_cgroup.py` |
| [`v5_zero_scan/`](v5_zero_scan/) | **DETOUR V5 (`WP-D2/WP-D3`)**: `zero_scan_metadata_advisor.py`, `run_wp_d2_cell.py`, `run_wp_d2_zero_scan_suite.py`, `fit_wp_d3_breakeven_cost_model.py`, `fit_wp_d3_network_aware.py` |
| [`spatial_and_viz/`](spatial_and_viz/) | Tầng Gold không gian (`build_spatial_gold.py`, `build_kepler_spatial_artifact.py`), sinh hình Chương 3 (`plot_*.py`) và notebook (`generate_notebooks.py`, `test_notebook_execution.py`) |
| [`analysis/`](analysis/) | Tổng hợp suy diễn thống kê (`compute_formal_inference_tables.py` — Wilcoxon–Holm & Cliff's δ), telemetry, hotspot stability, task-work & đồng bộ DOCX (`update_wp_m6_docx.py`) |
| [`supplement_audit/`](supplement_audit/) | Audit SQL execution, IO/spill, metric `Generate` và kiểm toán đối chứng 96 lượt / 32 lượt / 16 lượt |
| [`tests/`](tests/) | Unit tests Chương 3 (`test_wp_d2_d3_zero_scan.py`, `test_wp_r1_inference.py`) chạy qua `make test` và CI |

Trạng thái phiên bổ sung, lệnh và giới hạn: [nhật ký](../../docs/refactor/09_paper_supplement_execution_log.md) và [audit confirmation](../../docs/refactor/10_confirmation_evidence_audit.md). Không gộp pilot, confirmation và các phiên NYC vào cùng một mẫu.

> **Lưu ý provenance lịch sử:** Các tệp đã chuyển sang `track1_v4/`, `phase_c/`, `analysis/` hoặc `supplement_audit/` được di chuyển giữ nguyên logic/nội dung; các biên bản và `code_config_hashes.json` sinh trước khi gom thư mục vẫn có thể ghi đường dẫn cũ `scripts/chapter_03/<tên file>`.

---

## Tham khảo lệnh chạy chính

```bash
# Chạy thử / chính thức ND2 & ND3
python scripts/chapter_03/run_benchmark_nd2.py --mode pilot
python scripts/chapter_03/run_benchmark_nd3.py --mode pilot
python scripts/chapter_03/run_benchmark_nd2.py --mode full --master spark://spark-master:7077
python scripts/chapter_03/run_benchmark_nd3.py --mode full --master spark://spark-master:7077

# Kiểm tra suy diễn thống kê & unit tests Chương 3
.venv/bin/python scripts/chapter_03/analysis/compute_formal_inference_tables.py
.venv/bin/python -m unittest discover -s scripts/chapter_03 -p 'test_*.py' -v
```
