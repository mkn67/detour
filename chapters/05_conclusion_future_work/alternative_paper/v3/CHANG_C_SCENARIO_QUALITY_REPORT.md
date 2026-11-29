# Chặng C — scenario quality và gate sau audit

**Ngày:** 29/11/2026

**Trạng thái tổng:** C1 **PARTIAL**; C2 **PASS cho prototype synthetic**; C3 **PARTIAL cho diagnostic, NO-GO cho policy validation**. Kết quả chỉ dùng mô tả/thăm dò; không xác nhận calibration, availability thực tế, hiệu quả policy hay novelty.

## C1 — formulation và ứng viên

`C1_FORMULATION.md` đặc tả information set theo giả định R8, universe 263 zone, 24 giờ, K=10, initialization, hourly cap=2, daily budget matched từ P2, probability, tail-probability alpha, lambda, tie-breaking, zero-total, UAS pairing/cold-start, và oracle cùng feasible set. Chỉ giữ Coverage-CVaR làm ứng viên risk-aware cho prototype; Regret-CVaR là comparator synthetic do chi phí oracle; UAS-SD/UAS-Q chưa được chọn vì thiếu evidence per-swap và ngưỡng được khóa trước.

Các kiểm tra đại số/counterexample được mô tả trong `C1_FORMULATION.md` và có fixture ở bộ test: risk-neutral regret/coverage tương đương khi scenario oracle là hằng số trên cùng feasible set; hai tail objective có thể chọn nghiệm khác; tổng forecast và mean scenario coverage không mặc định tương đương khi mẫu số thay đổi. Đây là kiểm tra cho formulation cụ thể, không phải định lý mới. **Gate PARTIAL:** chưa có review toán độc lập về sign/linearization, dung sai/gap và chưa xác lập novelty so với prior art. Giữ hướng empirical.

## C2 — prototype và kiểm thử

- Lệnh: `.venv/bin/python -m unittest discover -s scripts/chapter_05/alternative_paper/v3 -p 'test_*.py' -v`
- Kết quả mới nhất: **25 tests PASS**; review formulation/solver cùng agent ghi tại `FORMULATION_SOLVER_REVIEW_20261129_01.md` (không phải review độc lập).
- Bộ test bao gồm feasibility/K/init/cap/budget/ties; weighted discrete CVaR và biên alpha/lambda; zero-total/missing/cold-start; vét cạn trên fixture nhỏ; timeout, infeasible/non-optimal/gap và oracle failure; R8 no-lookahead.
- Pilot `data/benchmarks/alternative_pickup_hotspots/v3/chang_c_synthetic_20261129_03/manifest.json` là smoke/resource run tổng hợp, không phải NYC. Các stage MILP ghi status optimal và gap 0; regret-CVaR gọi thêm oracle. Một pilot nhỏ không chứng minh runtime theo quy mô hoặc hiệu quả policy.
- Run `_03` là artifact tham chiếu đã sửa tên metric CPU thành `total_cpu_seconds`; artifact `_02` được giữ nguyên nhưng trường `main_cpu_seconds` bao gồm cả oracle, không được diễn giải là thời gian main solver riêng.

**Gate PASS giới hạn:** kiểm thử logic và synthetic solver qua; không cho phép nhận định hiệu quả trên NYC. Không có policy optimization trên NYC trong chặng này.

## C3 — protocol, kết quả và kiểm tra độc lập

Protocol gốc được ghi tại `SCENARIO_QUALITY_PROTOCOL_20261129_02.md`, run `_01`. Review sau đó phát hiện lỗi tổng hợp cross-group correlation: hàm bỏ cả giờ khi có ít nhất một nhóm không biến thiên, loại 5.592/5.616 origin-method-seed-hour slots dù từng slot còn 10–15 cặp nhóm hợp lệ. Vì vậy toàn bộ correlation cross-group ở `_01` được đánh dấu **superseded, không dùng diễn giải**; interval metrics không phụ thuộc lỗi này.

Trước khi sửa code/chạy lại, protocol follow-up `SCENARIO_QUALITY_PROTOCOL_20261129_03.md` được đóng băng; run mới là `scenario_quality_audit_20261129_02`. Đây vẫn là phân tích retrospective May/June đã xem, giả định simulated R8 (nhãn ngày D có thể dùng tại D+8), không phải feed receipt được đo. Không có holdout, training hay policy optimization.

**Lệnh chạy:**

```sh
.venv/bin/python scripts/chapter_05/alternative_paper/v3/scenario_quality_audit.py \
  --residuals data/benchmarks/alternative_pickup_hotspots/v3/characterization_20261129_01/residual_exploratory.parquet \
  --lookup data/raw/taxi+_zone_lookup.csv \
  --protocol chapters/05_conclusion_future_work/alternative_paper/v3/SCENARIO_QUALITY_PROTOCOL_20261129_03.md \
  --output data/benchmarks/alternative_pickup_hotspots/v3/scenario_quality_audit_20261129_02
```

Manifest xác nhận 385.032 dòng, 61 origin, 24 giờ × 263 zone, 26 origin đủ 28 residual ngày theo R8 và 35 cold starts. Mỗi origin/method/seed có 100 scenario xác suất đều; tổng 234 dòng metrics. Ba seed là sensitivity Monte Carlo trên cùng 26 origin, không phải 78 ngày độc lập. Mọi input/code/protocol/output hash và phiên bản Python 3.12.16, NumPy 2.5.4, pandas 3.0.6, SciPy 1.18.1 được lưu trong manifest.

### Kết quả mô tả

Các khoảng dưới đây là min–max của **ba giá trị tổng hợp theo seed**, không phải confidence interval. Cả ba phương pháp dùng nominal q10–q90 (80%):

| Metric | Joint-day | Independent-cell | Zone-shift control |
|---|---:|---:|---:|
| Cell coverage, trung bình ô | 74,70–75,02% | 74,72–74,77% | 74,82–74,90% |
| Số daily totals trong q10–q90 / 26, theo ba seed | 20, 20, 21 | 0, 1, 0 | 1, 1, 1 |
| Mean daily interval width | 82.988–85.965 | 5.250–5.417 | 9.556–9.792 |
| Hourly-total coverage | 74,68–75,48% | 18,59–19,71% | 16,03–16,51% |
| Six-group total coverage | 75,64–76,92% | 27,56–28,21% | 33,97–35,26% |
| Scenario hourly lag-1 correlation; lịch sử 0,8465 | 0,8446–0,8459 | −0,0062 đến −0,0009 | 0,4821–0,4879 |
| Scenario within-hour group correlation; lịch sử 0,5952 | 0,6159–0,6271 | −0,0008 đến 0,0006 | −0,0458 đến −0,0410 |
| Normalized energy score | 20,799–20,836 | 20,492–20,511 | 20,795–20,812 |
| Raw cells bị clipping | 1,298–1,338% | 1,314–1,320% | 1,312–1,318% |

Run `_02` sửa cách tính correlation bằng cách chỉ dùng các nhóm có phương sai dương trong từng giờ và ghi số giờ/cặp đóng góp. Mỗi method/seed dùng đủ 24 giờ; scenario correlation trung bình từ khoảng 240,4–240,6 cặp nhóm/origin, history khoảng 254,8. Joint-day within-hour correlation (0,6159–0,6271) cao hơn history (0,5952), không còn thấp hơn như báo cáo `_01`; independent-cell gần 0 và zone-shift âm. Đây chỉ là thống kê mô tả trên 28 ngày history và ensemble, không có sai số chuẩn/kiểm định dependence, nên không kết luận mức nào “đúng hơn” hay calibrated. Joint-day có hourly aggregate lag-1 gần history hơn controls trong các số mô tả, nhưng daily q10–q90 rất rộng. Vì vậy coverage 20–21/26 không tự chứng minh calibration hoặc tính hữu ích. Energy score không cùng chiều với một số aggregate coverage; không chọn phương pháp bằng một metric. Mỗi ensemble có ít nhất một scenario chứa giá trị âm trước clipping; khối lượng bị loại khoảng 0,095–0,101% forecast total.

Không có bootstrap CI: prior AR(1) diagnostic cho thấy under-coverage. Các tương quan dựa trên 28 ngày lịch sử và 100 scenario; không phải kiểm định dependence ổn định. Label-receipt timestamp chưa xác minh, 35 origin là cold start theo rule R8, và cả May/June đã được xem.

### Replay độc lập và provenance

`audit_scenario_quality.py` tái sinh scenarios độc lập và tính lại 8 metric interval lõi cho seed root đầu tiên của run `_02`. Kết quả: **78 origin-method rows, 624 phép so sánh, 0 mismatch**. Manifest audit ghi hash residual, lookup, run manifest, metrics CSV và code audit. Đây không phải independent validation của toàn pipeline hay replay độc lập các correlation/energy score; correlation summary được đọc từ output run.

Lệnh replay:

```sh
.venv/bin/python scripts/chapter_05/alternative_paper/v3/audit_scenario_quality.py \
  --run-dir data/benchmarks/alternative_pickup_hotspots/v3/scenario_quality_audit_20261129_02 \
  --residuals data/benchmarks/alternative_pickup_hotspots/v3/characterization_20261129_01/residual_exploratory.parquet \
  --lookup data/raw/taxi+_zone_lookup.csv \
  --output data/benchmarks/alternative_pickup_hotspots/v3/scenario_quality_audit_20261129_02/independent_metric_audit_20261129_02
```

## Gate cuối chặng C

| Gate | Kết quả | Căn cứ / blocker |
|---|---|---|
| C1 — formulation | **PARTIAL** | Formulation và counterexample được kiểm tra bằng fixture; còn review toán độc lập và prior-art comparison rộng hơn. Không claim novelty. |
| C2 — prototype/tests | **PASS (synthetic only)** | 25/25 tests; pilot `_04` ghi code/input hashes, status/gap, oracle/main time và resource note. C1 review vẫn cùng agent, không phải độc lập. Không phải hiệu quả/runtime trên NYC. |
| C3 — scenario quality | **PARTIAL** | Protocol, diagnostics và replay độc lập đã chạy. Joint-day có aggregate dependence gần hơn controls nhưng daily interval rộng; calibration chưa xác lập. |
| C3 — policy pilot trên dữ liệu NYC | **NO-GO** | May/June đã xem; scenario adequacy chưa đạt gate định trước, receipt chưa xác minh và không có kỳ chưa xem. Không chạy policy matrix, kể cả gắn nhãn exploratory R8. |

### Điều kiện trước chặng D

1. Review toán độc lập formulation và implementation; review hiện tại là cùng agent, nhất là CVaR rời rạc, tie stages, timeout/gap và oracle.
2. Xác minh availability/receipt hoặc giữ R8 như giả định mô phỏng; không viết rằng R8 là feed thực.
3. Nếu muốn holdout, chốt trước protocol, input manifest, method/config/seed, metric và nguồn nhãn cho kỳ mới chưa xem. Không dùng May/June làm holdout.
4. Chỉ đánh giá policy sau khi scenario quality và runtime/solver gate đạt; tất cả constrained policies phải dùng chung feasible set. Nếu không đạt, giữ kết quả C này ở mức exploratory và dừng claim ứng dụng.

## Artifact paths

- Protocol gốc: `v3/SCENARIO_QUALITY_PROTOCOL_20261129_02.md`; follow-up: `v3/SCENARIO_QUALITY_PROTOCOL_20261129_03.md`
- Run `_01`: giữ nguyên artifact; cross-group correlation superseded.
- Run mới: `data/benchmarks/alternative_pickup_hotspots/v3/scenario_quality_audit_20261129_02/`
- Independent interval replay: `data/benchmarks/alternative_pickup_hotspots/v3/scenario_quality_audit_20261129_02/independent_metric_audit_20261129_02/`
- Solver review/pilot: `v3/FORMULATION_SOLVER_REVIEW_20261129_01.md`; `data/benchmarks/alternative_pickup_hotspots/v3/chang_c_synthetic_20261129_04/`
- Code/tests: `scripts/chapter_05/alternative_paper/v3/scenario_quality_audit.py`, `audit_scenario_quality.py`, `test_scenario_quality.py`
