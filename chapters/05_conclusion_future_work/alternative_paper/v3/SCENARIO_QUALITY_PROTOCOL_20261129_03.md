# Protocol C3 follow-up — sửa kiểm toán tương quan nhóm

**Đóng băng trước khi sửa code/chạy lại:** 2026-11-29  
**Run ID mới:** `scenario_quality_audit_20261129_02`  
**Loại phân tích:** retrospective exploratory; May/June đã xem; không phải holdout, calibration test hoặc policy validation.

## Lý do và phạm vi sửa

Review code run `scenario_quality_audit_20261129_01` phát hiện hàm cross-group correlation bỏ toàn bộ một giờ nếu bất kỳ nhóm nào có phương sai bằng 0. Kiểm tra variation trên cùng input cho thấy điều kiện này loại 5.592/5.616 origin-method-seed-hour slots; mỗi slot vẫn có 10–15 cặp nhóm biến thiên. Vì vậy, cross-group correlations của run `_01` bị đánh dấu **superseded / không dùng diễn giải**. Các metric interval không phụ thuộc hàm correlation này, nhưng run mới vẫn tính và replay lại để giữ provenance liền mạch.

Run mới chỉ sửa cách tổng hợp Pearson correlations giữa các nhóm:

1. Với từng origin, method, seed và giờ, chỉ giữ nhóm có phương sai dương qua ensemble/history.
2. Tính correlation cho mọi cặp nhóm hợp lệ; nếu dưới hai nhóm biến thiên, metric giờ đó là NA.
3. Ghi rõ số giờ có đóng góp và tổng cặp nhóm được tính cho history/scenario, không đổi NA thành 0.
4. Giữ nguyên input, R8, 28-day history, F2, 100 scenarios, các method, seed roots, sampling, clipping, quantile và mọi metric khác của protocol `_02`.

Đây là sửa lỗi đo lường đã phát hiện, không phải lựa chọn phương pháp theo kết quả. Không thêm method, model, threshold, bootstrap hay policy optimization. Không tuyên bố joint calibration.

## Input, information set và config

- Sole residual source: `data/benchmarks/alternative_pickup_hotspots/v3/characterization_20261129_01/residual_exploratory.parquet`, SHA-256 `6805930d454f1694eb3be8fbdb9fe1ca1638cc58e90480192dcf222ba902ac1b`.
- Zone lookup: `data/raw/taxi+_zone_lookup.csv`, SHA-256 `1a99e105092230f8620f301edcca7f80d3080642ff404d28ed957d3fa222c8ed`.
- Simulated R8 only: target residual day `d` eligible at origin `o` iff `d+8 days <= o`; use latest 28 eligible whole days. No claim that R8 is feed receipt time.
- Keep all 61 origins, expected 26 scored and 35 cold-start; fail if counts differ. The unique evaluation sample remains 26 origin days.
- Same three scenario methods and seed roots as protocol `_02`: `joint_day`, `independent_cell`, `zone_shift_control`; 100 equally weighted scenarios; seed root plus sorted full-origin index. May/June labels are used only after scenarios are generated to score this retrospective diagnostic.
- Keep q10–q90, linear quantiles, clipping `max(0,F2+residual)`, six service groups and all interval/energy/dependence/clipping metrics unchanged.

## Checks and reporting

- Hash the new protocol, input, lookup, source code and outputs. Use new run output directory; do not overwrite `_01` or its independent audit.
- Replay the eight core interval metrics for seed root `20261129` with the existing independent audit implementation. Require 78 origin-method rows and 624/624 matches.
- Report the corrected group-correlation hour/pair counts, per-seed ranges and NA behavior. Also report hourly-lag pair availability; no bootstrap CI because the prior AR(1) fixture under-covered.
- Treat all seed ranges as Monte Carlo sensitivity, not independent evaluation days. If metrics disagree or intervals remain too wide, scenario quality remains unresolved.
- **Policy gate remains NO-GO**: no new untouched period, no verified receipt timestamps and no prior evidence establishing calibrated scenarios. Do not run V3 policies on NYC under this protocol.
