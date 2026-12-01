# Alternative Paper 5.4 — script index

Đây là mã cho Alternative Paper V2–V3, không phải pipeline Spark của các chương 3–4. Trạng thái nghiên cứu hiện hành: [`GAP_DECISION.md`](../../../chapters/05_conclusion_future_work/alternative_paper/v3/GAP_DECISION.md). Notebook giới thiệu workflow: [`01_alternative_paper_workflow.ipynb`](../../../notebooks/chapter_05/01_alternative_paper_workflow.ipynb).

## Cách đọc thư mục

Không phải mọi file Python đều là bước trong một pipeline duy nhất. Có bốn nhóm: mã lõi V2, audit tái lập kết quả đã lưu, công cụ chuẩn bị holdout tương lai, và prototype/audit V3. Các script chạy theo session thường được giữ nguyên vì SHA-256 của chúng xuất hiện trong manifest. Không đổi tên hoặc sửa các script đó nếu cần tái dựng session cũ; thay đổi phương pháp phải tạo phiên bản/protocol mới.

### 1. Mã lõi V2

| Giai đoạn | Script chính | Vai trò |
|---|---|---|
| Panel | `build_panel.py` | Dựng panel từ Silver nhiều tháng theo hợp đồng dữ liệu hiện hành. |
| Feature/forecast | `features.py`, `features_available.py`, `seasonal_forecasts.py`, `train_validate.py`, `train_validate_available.py` | Tạo lag/feature, forecast mùa vụ và kiểm định. Bản `*_available.py` áp dụng điều chỉnh availability sau kiểm toán completion-time. |
| Decision/evaluation | `decision.py`, `evaluate_validation.py`, `evaluate_month.py`, `context_ablation.py` | Greedy/MILP, đánh giá policy theo kỳ và ablation exploratory. |

Các script này tạo output mới; xem `--help` và dùng output directory chưa tồn tại.

### 2. Audit và tái tạo hình

- `audit_silver.py`, `audit_panel_nulls.py`, `audit_completion_time.py`, `audit_fresh_week_lag.py`: kiểm nguồn, null/missing và khả dụng theo thời điểm.
- `audit_matched_policies.py`, `audit_oracle_replay.py`, `audit_pooled_scores.py`, `audit_forecast_scores.py`, `audit_sprint_evidence.py`, `audit_manuscript_tables.py`: kiểm lại phép tính từ artifact đã lưu.
- `check_decision.py`, `check_features.py`, `check_forecasts.py`: kiểm quy tắc và fixture nhỏ; các file `test_*.py` là test suite.
- `make_sprint_figures.py`, `make_spatial_figures.py`: tạo biểu đồ tổng hợp và bản đồ tần suất chọn. Bản đồ May/June đã được hợp nhất; chỉ dùng một script:

```bash
.venv/bin/python scripts/chapter_05/alternative_paper/make_spatial_figures.py \
  --schedules data/benchmarks/alternative_pickup_hotspots/<session>/schedules.parquet \
  --month 2026-05 \
  --output data/benchmarks/alternative_pickup_hotspots/<output_moi>
```

Với dữ liệu tháng 06, đổi `--month 2026-06` và chọn schedules tương ứng. Không gọi bản đồ này là mật độ chuyến: nó biểu diễn tần suất zone được chọn trong schedules.

### 3. Chuẩn bị kỳ đánh giá mới — chưa được phép chạy như holdout

`prepare_fresh_holdout.py`, `freeze_fresh.py`, `fresh_forecast.py`, `fresh_evaluate.py`, `score_fresh_forecasts.py`, `audit_fresh_forecasts.py` và `plot_fresh_holdout.py` tạo workflow cho kỳ tương lai. Chúng chỉ là công cụ chuẩn bị; **Chặng D hiện NO-GO**, chưa có kỳ chưa xem được xác minh và chưa có freeze manifest chính thức. Không chạy để chọn kỳ hoặc xem nhãn trước khi gate D chuyển trạng thái.

Các script May cũ như `forecast_holdout.py` và `score_holdout_forecasts.py` là mã của protocol/session lịch sử; không dùng thay cho workflow June đã điều chỉnh availability.

### 4. V3 — prototype và diagnostic

Mã V3 ở thư mục con [`v3/`](v3/):

- Solver/reference: `scenario_milp.py`, `decision_certified.py`, `tiny_scenario_reference.py`.
- Runs/diagnostics: `r8_development.py`, `scenario_quality_audit.py`, `score_topk_scenarios.py`, `audit_two_day_hindsight_oracle.py`, `review_saved_oracle.py`.
- Audit các phép phân tích: `audit_r8_development.py`, `audit_scenario_quality.py`, `audit_gap_diagnostic.py`, `stability_availability_audit.py`, `rolling_r8_diagnostic.py`, `characterize_f2.py`, `switch_gain_audit.py`, `switch_strata_audit.py`, `distribution_rank_audit.py`, `bootstrap_diagnostic.py`.
- Test: `test_*.py`.

R8 là availability mô phỏng. May/June đã xem; kết quả V3 hiện chỉ là exploratory. Xem GAP decision trước mọi lần chạy và không ghi đè run cũ.

## Các script lịch sử chưa gộp

Một số script nhỏ ít được gọi trực tiếp từ README nhưng vẫn có SHA-256 trong manifest, là audit một lần, hoặc kiểm tra một giả thuyết riêng. Giữ chúng để bảo toàn khả năng tái lập; “ít được gọi” không đồng nghĩa “thừa”. `build_panel_pilot.py` là panel pilot tháng 01, khác `build_panel.py` về thời gian/phạm vi; `train_validate.py` khác `train_validate_available.py` ở quy tắc availability. Không gộp hai cặp này.

Các thư mục `__pycache__/` chỉ là bytecode Python sinh tự động, không phải source và không cần đưa vào commit/package.
