# Alternative Paper (`V2 → V7`) — Script Index

Thư mục này chứa toàn bộ mã nguồn thực nghiệm, kiểm thử và đối soát cho nhánh nghiên cứu mở rộng **Stable Top-$K$ Hotspot Selection** (tách khỏi pipeline Spark DETOUR Chương 3–4).
Tài liệu trung tâm: [chapters/05_conclusion_future_work/alternative_paper/README.md](../../../chapters/05_conclusion_future_work/alternative_paper/README.md) · Bản thảo FCDS hiện hành: [publication_fcds/main_fcds.tex](../../../chapters/05_conclusion_future_work/alternative_paper/publication_fcds/main_fcds.tex) · Notebook tổng quan: [01_alternative_paper_workflow.ipynb](../../../notebooks/chapter_05/01_alternative_paper_workflow.ipynb).

## Cấu trúc thư mục rõ ràng theo vai trò & phiên bản

| Vị trí | Vai trò | Ghi chú khóa SHA-256 / Tái lập |
| --- | --- | --- |
| **Thư mục gốc** (`decision.py`, `features*.py`, `forecast_holdout.py`, `evaluate_month.py`, `prepare_fresh_holdout.py`, `fresh_*.py`, `score_fresh_forecasts.py`, `test_alternative.py`, `experiment_manifest.json`) | **9 module lõi V2 được khóa đường dẫn SHA-256** + `test_alternative.py` (`8/8` unit tests) | Giữ nguyên đường dẫn gốc vì được tham chiếu trực tiếp trong `freeze_*.json`, `STAGE_D_FREEZE_MANIFEST.json`, `v4` `schedule_commitment.json` và `v3/r8_development.py`. |
| [`audits/`](audits/) | **9 script kiểm toán & đối soát chủ động** (`audit_forecast_scores.py`, `audit_manuscript_tables.py`, `audit_oracle_replay.py`, `audit_pooled_scores.py`, `audit_sprint_evidence.py`, `check_*.py`, `verify_oracle_schedules.py`) | Được `scripts/verify_all.py` gọi trực tiếp; hỗ trợ chạy chỉ đọc hoặc xuất artifact khi truyền `--output`. |
| [`v3/`](v3/) | **Lõi Stage D/C V3, kiểm toán V3 & 11 bộ test** (`decision_certified.py`, `stage_d_runner.py`, `r8_development.py`, `uas_q.py`, các `audit_*.py` V3, `test_*.py`) | Các script V3 được khóa manifest giữ ở gốc `v3/`; các script audit V3 (`audit_two_day_hindsight_oracle.py`, `audit_gap_diagnostic.py`, `audit_c3b_hourly_cap_regression.py`, `audit_scenario_quality.py`) hỗ trợ `--verify-only` / chế độ chỉ đọc mặc định. |
| [`v3/diagnostics/`](v3/diagnostics/) | **8 script chẩn đoán thăm dò V3** (`bootstrap_diagnostic.py`, `c3a_paired_uncertainty.py`, `characterize_f2.py`, `decision_uncertainty_audit.py`, `distribution_rank_audit.py`, `stability_availability_audit.py`, `switch_gain_audit.py`, `switch_strata_audit.py`) | Tách khỏi `v3/` gốc để tránh nhiễu; tự động bỏ qua khi đóng gói Artifact Evaluation trong `v5/build_artifact_bundle.py`. |
| [`v4/`](v4/) | **Mở rộng lưới `3A/3B` & chẩn đoán 13 khối D2 (`V4`)** (`analyze_d2_diagnostics.py`, `r8_forecast_grid.py`, `run_v4_robustness.py`, `summarize_v4_robustness.py`, `test_*.py`) | Gắn với git tag `v4-robustness-protocol-frozen`. |
| [`v5/`](v5/) | **Nâng cấp V5, Yellow Taxi & xuất bản phẩm (`WP-A2/A3/A4`)** (`run_wp_a2_estimand2.py`, `swap_risk_milp.py`, `run_wp_a3_swap_risk.py`, `run_wp_a4_*.py`, `build_alt_paper_manuscript_docx.py`, `build_artifact_bundle.py`, `test_*.py`) | Bao gồm cả `build_alt_paper_manuscript_docx.py` đồng bộ `ALT_PAPER_MANUSCRIPT_MDM2027_V5.docx` từ `main.tex`; gắn tag `v5-wp-a2-a3-protocol-frozen` và `v5-dataset2-confirmatory-frozen`. |
| [`v6/`](v6/) | **Post-hoc V6 Pareto/mechanism audit** (`run_v6_frontier_sweep.py`, `run_v6_mechanism_audit.py`, `plot_v6_figures.py`, `test_v6_invariance_and_protocol.py`) | Gắn tag `v6-frontier-mechanism-frozen`; xuất grid/mechanism artifacts và biên bản `V6_DECISION_GATE_MEMO.md`. |
| [`v7/`](v7/) | **Post-hoc V7 exact $W_1$-DRO dual & multiplicative-shock ablation** (`v7_common.py`, `run_v7_mult_shock_ablation.py`, `test_v7_wdro_and_mult.py`) | Giao thức `V7-WDRO-MULT-20261218`; 4/4 math tests; M1/M2 Branch 2 decision gate (`V7_DECISION_GATE_MEMO.md`); không chạy Phase 2b. |
| [`legacy_v2/`](legacy_v2/) | **Công cụ lịch sử V2** (`build_panel*.py`, `train_validate*.py`, `make_*.py`, `seasonal_forecasts.py`, `build_review_package.py`) và [`legacy_v2/audits/`](legacy_v2/audits/) (**6 audit V2 không chạy trong CI**) | Tài liệu V2 đi kèm (`DATA_CONTRACT.md`, `IMPLEMENTATION_STATUS.md`) đã chuyển về [`chapters/05_conclusion_future_work/alternative_paper/v2/`](../../../chapters/05_conclusion_future_work/alternative_paper/v2/). |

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
