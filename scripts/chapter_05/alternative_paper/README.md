# Alternative Paper 5.4 — hướng dẫn project

Bắt đầu tại [notebook workflow](../../../notebooks/chapter_05/01_alternative_paper_workflow.ipynb). Notebook đọc kết quả V2, chẩn đoán scenario V3 và chuẩn bị lệnh chạy lại; ô chạy lại mặc định tắt.

## Tài liệu chính

- [Bản thảo V2–V3](../../../chapters/05_conclusion_future_work/alternative_paper/PAPER_DRAFT.md)
- [Plan thống nhất](../../../chapters/05_conclusion_future_work/alternative_paper/PLAN_TONG_HOP_V2_V3.md)
- [Trạng thái và gate](../../../chapters/05_conclusion_future_work/alternative_paper/SPRINT_STATUS.md)
- [Data contract](DATA_CONTRACT.md), [implementation status](IMPLEMENTATION_STATUS.md), `experiment_manifest.json`
- [V3 scenario quality và audit](../../../chapters/05_conclusion_future_work/alternative_paper/v3/CHANG_C_SCENARIO_QUALITY_REPORT.md)

## Script theo vai trò

| Nhóm | Tệp | Vai trò |
|---|---|---|
| Panel và availability | `build_panel.py`, `audit_silver.py`, `audit_panel_nulls.py`, `audit_completion_time.py`, `prepare_fresh_holdout.py` | Chuẩn bị và kiểm tra snapshot; zero, DST và thời điểm sẵn có có quy tắc riêng. |
| Forecast và feature | `features.py`, `features_available.py`, `seasonal_forecasts.py`, `train_validate.py`, `train_validate_available.py`, `fresh_forecast.py` | Xây feature/dự báo, validation và protocol June. |
| Decision và evaluation | `decision.py`, `evaluate_validation.py`, `evaluate_month.py`, `fresh_evaluate.py` | Greedy, lookahead, MILP và đánh giá theo phiên. |
| Audit, figures và package | `audit_*.py`, `check_*.py`, `score_*.py`, `make_*`, `build_review_package.py` | Kiểm tra evidence, tạo hình và package. Các phiên cũ lưu code hash trong manifest. |
| V3 scenario và solver | `v3/scenario_milp.py`, `v3/scenario_quality_audit.py`, `v3/audit_scenario_quality.py`, `v3/tiny_scenario_reference.py` | Prototype synthetic, chẩn đoán và đối chiếu scenario; chưa có kết quả policy V3 xác nhận trên NYC. |
| V3 residual và stability | `v3/characterize_f2.py`, `v3/rolling_r8_diagnostic.py`, `v3/bootstrap_diagnostic.py`, `v3/stability_availability_audit.py`, `v3/switch_*` | Phân tích thăm dò; từng script ghi input/config và output riêng. |

`build_panel_pilot.py` và các script còn lại phục vụ các phiên hoặc audit đã định danh. Không đổi tên/di chuyển chúng mà chưa kiểm tra freeze manifest và đường dẫn trong audit; nếu chỉnh thuật toán phải tạo version và protocol mới. `__pycache__` là file Python sinh tự động, không phải source.

## Vị trí artifacts và quy ước

- Input/output dưới `data/benchmarks/alternative_pickup_hotspots/`; mọi lệnh tạo output phải chọn run ID mới.
- May F0/F3/F4 gốc có leakage completion-time. June được đánh giá sau khi xem May và điều chỉnh protocol; không mô tả hai kỳ như hai holdout độc lập.
- R8 là giả định nhãn ngày D có thể được dùng ở D+8; chưa xác minh feed thực tế. Zero chỉ có nghĩa không có record hợp lệ trong snapshot được đối soát.
- Notebook không tự chạy benchmark, training hoặc ghi đè dữ liệu. Đọc manifest và protocol trước khi chủ động chạy lệnh tạo artifact.
