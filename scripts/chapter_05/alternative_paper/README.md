# Alternative Paper (`V2 → V5`) — Script Index

Thư mục này chứa toàn bộ mã nguồn thực nghiệm, kiểm thử và đối soát cho nhánh nghiên cứu mở rộng **Stable Top-$K$ Hotspot Selection** (tách khỏi pipeline Spark DETOUR Chương 3–4).
Tài liệu trung tâm: [chapters/05_conclusion_future_work/alternative_paper/README.md](../../../chapters/05_conclusion_future_work/alternative_paper/README.md) · Hồ sơ bài báo MDM 2027: [publication_mdm2027/README.md](../../../chapters/05_conclusion_future_work/alternative_paper/publication_mdm2027/README.md) · Notebook tổng quan: [01_alternative_paper_workflow.ipynb](../../../notebooks/chapter_05/01_alternative_paper_workflow.ipynb).

## Cấu trúc thư mục rõ ràng theo vai trò & phiên bản

| Vị trí | Vai trò | Ghi chú khóa SHA-256 / Tái lập |
| --- | --- | --- |
| **Thư mục gốc** (`decision.py`, `features*.py`, `forecast_holdout.py`, `evaluate_month.py`, `prepare_fresh_holdout.py`, `fresh_*.py`, `score_fresh_forecasts.py`, `test_alternative.py`, `experiment_manifest.json`) | **9 module lõi V2 được khóa đường dẫn SHA-256** + `test_alternative.py` (`8/8` unit tests) | Giữ nguyên đường dẫn gốc vì được tham chiếu trực tiếp trong `freeze_*.json`, `STAGE_D_FREEZE_MANIFEST.json`, `v4` `schedule_commitment.json` và `v3/r8_development.py`. |
| [`audits/`](audits/) | **15 script kiểm toán & đối soát độc lập** (`audit_*.py`, `check_*.py`, `verify_oracle_schedules.py`) | Đã sửa hỗ trợ chạy trực tiếp không cần tạo thư mục tạm khi bỏ qua `--output`, hoặc ghi artifact audit khi truyền `--output`. |
| [`v2_tools/`](v2_tools/) | **Công cụ dựng panel, huấn luyện V2, vẽ hình, đóng gói ZIP & đồng bộ DOCX** (`build_panel*.py`, `train_validate*.py`, `make_*.py`, `build_alt_paper_manuscript_docx.py`, `DATA_CONTRACT.md`) | Đã sửa `build_alt_paper_manuscript_docx.py` để đồng bộ `ALT_PAPER_MANUSCRIPT_MDM2027_V5.docx` trực tiếp từ `main.tex` và kiểm tra toàn vẹn `.docx` ngay trong `.venv`. |
| [`v3/`](v3/) | **Prototype & Stage D (`V3`)** (`decision_certified.py`, `stage_d_runner.py`, `r8_development.py`, `uas_q.py`, các `audit_*.py` V3, `56/56` unit tests) | Các script audit V3 (`audit_two_day_hindsight_oracle.py`, `audit_gap_diagnostic.py`, `audit_c3b_hourly_cap_regression.py`, `audit_scenario_quality.py`) đã hỗ trợ chế độ kiểm tra chỉ đọc (`--verify-only` / mặc định an toàn). |
| [`v4/`](v4/) | **Mở rộng lưới `3A/3B` & chẩn đoán 13 khối D2 (`V4`)** (`analyze_d2_diagnostics.py`, `r8_forecast_grid.py`, `run_v4_robustness.py`, `summarize_v4_robustness.py`, `10/10` unit tests) | Gắn với git tag `v4-robustness-protocol-frozen`. |
| [`v5/`](v5/) | **Nâng cấp đóng góp nghiên cứu V5 & Yellow Taxi (`WP-A2/A3/A4`)** (`run_wp_a2_estimand2.py`, `swap_risk_milp.py`, `run_wp_a3_swap_risk.py`, `run_wp_a4_*.py`, `10/10` unit tests) | Gắn với git tag `v5-wp-a2-a3-protocol-frozen` và `v5-dataset2-confirmatory-frozen`. |

## Chạy nhanh toàn bộ kiểm thử & audit

```bash
# Chạy kiểm thử đơn vị toàn nhánh Alt Paper (8 + 56 + 10 + 10 = 84 tests)
.venv/bin/python -m unittest discover -s scripts/chapter_05/alternative_paper -p 'test_*.py' -v
.venv/bin/python -m unittest discover -s scripts/chapter_05/alternative_paper/v3 -p 'test_*.py' -v
.venv/bin/python -m unittest discover -s scripts/chapter_05/alternative_paper/v4 -p 'test_*.py' -v
.venv/bin/python -m unittest discover -s scripts/chapter_05/alternative_paper/v5 -p 'test_*.py' -v

# Chạy kiểm định tổng hợp toàn repo (Ch.2, Ch.3, Alt Paper, link Markdown, DOCX)
.venv/bin/python scripts/verify_all.py
```
