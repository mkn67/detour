# Reproducibility — Alternative Paper 5.4

Bản dành cho review nội bộ ngày 29/11/2026. Giao thức June được khóa sau khi đã xem May và sửa lag D-1. Thư mục `data/benchmarks/alternative_pickup_hotspots/` chứa các phiên bất biến và manifest. `PROTOCOL_HISTORY.md` ghi chronology, `CLAIM_EVIDENCE.md` ghi provenance và trạng thái kiểm toán.

## Môi trường đã dùng

Python 3.12.16 trên Fedora Linux, DuckDB 1.5.6, NumPy 2.5.4, pandas 3.0.6, SciPy 1.18.1, scikit-learn 1.9.1, joblib 1.6.0, matplotlib 3.11.2 và geopandas 1.2.0. Tham khảo `freeze_june_20261129_01.json` cho các dependency gắn với lần chạy đã khóa. Môi trường khác có thể tạo khác biệt số học và cần ghi lại phiên bản. Danh sách phiên bản là snapshot môi trường hiện có, chưa kiểm tra cài đặt sạch từ internet.

## Đầu vào và giới hạn phân phối

- Các file forecast, panel zone–giờ, schedule, metrics, CI, audit và model đã fit trong các thư mục phiên được liệt kê bên dưới phục vụ kiểm tra phân tích.
- Raw TLC, Silver gốc, lookup và shapefile có thể có kích thước lớn và phải được cung cấp riêng nếu muốn dựng lại từ đầu. Kiểm tra checksum và nguồn. Package review nếu bỏ các file đó sẽ không tự tái tạo được các bước Raw → Silver → panel.
- Files mô hình `.joblib` dùng định dạng pickle; chỉ nạp chúng từ package và nguồn tin cậy.
- Forecast day-ahead giả định bản ghi hoàn tất được nhận trước origin. TLC public feed được công bố theo tháng và thường chậm. Snapshot không xác nhận độ đầy đủ upstream.

## Kiểm thử và audit

Chạy từ thư mục gốc project, với môi trường đã cài dependency tương ứng:

```bash
.venv/bin/python -m unittest discover -s scripts/chapter_05/alternative_paper -p 'test_*.py' -v
.venv/bin/python scripts/chapter_05/alternative_paper/audits/check_decision.py
.venv/bin/python scripts/chapter_05/alternative_paper/audits/check_features.py
.venv/bin/python scripts/chapter_05/alternative_paper/audits/audit_sprint_evidence.py \
  --output data/benchmarks/alternative_pickup_hotspots/<audit_moi>
.venv/bin/python scripts/chapter_05/alternative_paper/audits/audit_oracle_replay.py \
  --output data/benchmarks/alternative_pickup_hotspots/<oracle_replay_moi>
```

Oracle O2 của các phiên gốc có daily metrics và trạng thái solver, nhưng không lưu schedule. `oracle_replay_audit_20261129_01` là lịch tái giải hậu kiểm, không được coi là log gốc. Audit replay dùng solver, mã và constraints đã định danh.

## Tái lập June

Xem `scripts/chapter_05/alternative_paper/README.md` cho lệnh chuẩn bị panel, forecast và evaluation. Dùng thư mục output mới. Protocol `freeze_june_20261129_01.json` kiểm tra hash raw, input train và mã. Sửa code hoặc input yêu cầu tạo protocol và phiên mới, kèm giải thích, không thay bản cũ.

| Chức năng | Artifact |
|---|---|
| Protocol | `freeze_june_20261129_01.json` |
| Panel và count đã hoàn tất | `june_panel_20261129_01/` |
| Forecast và model | `june_forecast_20261129_01/` |
| Kiểm tra seasonal | `june_forecast_audit_20261129_01/` |
| Forecast score | `june_scores_20261129_01/` |
| F2 policy và oracle | `june_evaluation_20261129_01/` |
| F4 policy phụ | `june_f4_forecast_20261129_01/`, `june_f4_evaluation_20261129_01/` |
| Block sensitivity | `june_bootstrap_sensitivity_20261129_01/`, `june_f4_bootstrap_sensitivity_20261129_01/` |
| Figure | `final_sprint_figures_20261129_04/`, `june_spatial_20261129_01/` |

Chạy `make_sprint_figures.py` với output mới để tạo forest plot và tập điểm không bị chi phối. Để tạo bản đồ selection frequency cần Taxi Zone shapefile và geopandas. So sánh bằng giá trị số và thông tin trong manifest, vì PNG có thể khác byte theo phiên bản rendering.

## Sprint audit bổ sung

`audit_forecast_scores.py` tái tính MAE, WAPE và top-10 coverage bằng pandas từ June forecasts và panel. `bootstrap_sensitivity.py` tái tính khoảng block 1/3/7 từ daily metrics. Mã tạo `oracle_replay_audit_20261129_01` lưu schedule tái giải và so objective với kết quả gốc. `make_sprint_figures.py` tạo dữ liệu nguồn, forest plot và các điểm không bị chi phối của tập policy F2 tháng 06.

Chạy ví dụ score audit bằng output chưa tồn tại:

```bash
.venv/bin/python scripts/chapter_05/alternative_paper/audits/audit_forecast_scores.py \
  --forecasts data/benchmarks/alternative_pickup_hotspots/june_forecast_20261129_01/forecasts_no_labels.parquet \
  --panel data/benchmarks/alternative_pickup_hotspots/june_panel_20261129_01/panel.parquet \
  --scores data/benchmarks/alternative_pickup_hotspots/june_scores_20261129_01/forecast_metrics.csv \
  --output data/benchmarks/alternative_pickup_hotspots/<audit_moi>/forecast_scores.json
```

Tạo `<audit_moi>` trước khi chạy lệnh score. Các lệnh khác yêu cầu output directory mới; tên trong dấu `<>` là chỗ thay bằng tên thực tế.

## Final Research Sprint review package

The review package after the 2026-11-29 manuscript and evidence edits is `../review/releases/DETOUR_5_4_REVIEW_20261129_v10.zip`. Its external archive checksum is stored in the adjacent `.zip.sha256` sidecar; the archive also contains `SHA256SUMS` for its packaged files. Verify the archive and then run the test, decision, feature, and manuscript-table commands from the extracted project root. Package membership excludes raw TLC/Silver trip inputs, so it supports review and artifact checks but cannot reproduce Raw → Silver → panel from scratch.

The final internal review recorded 8 passing unit tests, passing decision and feature checks, and 54 numeric values in the main manuscript tables matching their source CSVs to four-decimal rounding. The archive was tested from an extraction after build. These checks do not resolve upstream completeness, timezone/provider semantics, origin-time feed availability, or broad novelty.

## Stage A — unified V2 results and V3 proposal

The v10 release is the earlier V2 snapshot. `../review/releases/DETOUR_5_4_REVIEW_20261129_v11.zip` is a distinct internal review package built after merging the proposed V3 section; it retains V2 results and labels V3 as unimplemented. Its internal `SHA256SUMS` covers packaged files; its adjacent `.sha256` file records the archive digest. Stage A logs and artifact-manifest hash checks are under `data/benchmarks/alternative_pickup_hotspots/stage_a_review_20261129_01/`.

The package includes the zone lookup and polygon shapefile selected by `build_review_package.py`. It excludes Raw TLC trip files and full Silver records, so it supports review and checks against included aggregated artifacts, not end-to-end ingestion. Dependencies are an observed environment, not a clean-install verification. Source timezone semantics, upstream completeness and origin-time feed arrival are unverified. See `STAGE_A_REVIEW.md` for the scope and remaining work.
