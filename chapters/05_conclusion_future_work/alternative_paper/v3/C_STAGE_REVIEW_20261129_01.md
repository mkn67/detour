# Rà soát chặng C — Alternative Paper 5.4

**Ngày:** 29/11/2026  
**Loại rà soát:** cross-check lại tài liệu, mã, test và artifact hiện hành. Reviewer là cùng agent/session đã tạo hoặc cập nhật formulation và các báo cáo trước đó; vì vậy đây là **self-review**, không phải review độc lập từ người thứ hai hay xác minh toán độc lập.

## Kết luận nhanh

| Phần | Trạng thái | Kết luận |
|---|---|---|
| C1 — formulation | **PARTIAL** | Dấu CVaR, normalization, xác suất, feasible set và oracle nhất quán trong phạm vi đã rà; còn thiếu review toán độc lập và đối chiếu prior art chuyên sâu hơn. |
| C2 — code/solver | **PASS giới hạn synthetic** | 25/25 test pass; MILP được so với vét cạn trên 48 tổ hợp fixture/parameter/objective; lỗi solver và nghiệm không chứng minh optimal fail closed. Không chứng minh hiệu năng hay hiệu quả NYC. |
| C3 — scenario diagnostics | **PARTIAL** | Run `_02` và manifest/hashes hợp lệ; history cutoff theo giả định R8 được kiểm lại cho 26 origin, 35 cold-start; replay 624/624 chỉ bao phủ 8 interval metrics. Scenario calibration chưa được xác lập. |
| C3 — policy pilot | **NO-GO** | Không chạy policy pilot dựa trên scenario ở May/June, kể cả exploratory theo R8: scenario adequacy chưa được chấp nhận theo tiêu chí định trước, dữ liệu đã xem và R8 không phải receipt time đã xác minh. |

## Phạm vi và đường dẫn thực tế

Các file trạng thái, formulation, review solver, scenario report và protocol `_03` nằm tại các đường dẫn đã yêu cầu. Run thực tế là `data/benchmarks/alternative_pickup_hotspots/v3/scenario_quality_audit_20261129_02/`; independent interval audit nằm dưới `independent_metric_audit_20261129_02/`. `LITERATURE_MATRIX.md` nằm ở thư mục `alternative_paper/` cha, không nằm trong `v3/`; ledger bổ sung nằm ở `v3/LITERATURE_LEDGER.md`. Không thấy đường dẫn thay thế cho run `_02`.

## C1 — formulation

- Với `C_s(x)=sum(y_s*x)/D_s`, từng scenario được chuẩn hóa bằng tổng riêng `D_s`; `D_s<=0` bị từ chối. Do mẫu số khác nhau, expected normalized coverage không đồng nghĩa tối đa tổng forecast/raw pickups của V2.
- Lower-tail coverage dùng `max_eta [eta - sum(p_s*max(eta-C_s,0))/alpha]`; regret dùng `min_eta [eta + sum(p_s*max(R_s-eta,0))/alpha]`. `alpha` là xác suất đuôi, `0<alpha<=1`; `lambda` nằm trong `[0,1]`. Với trọng số rời rạc không đều, tail phải lấy fractional probability mass tại ranh alpha; implementation và fixture reference làm vậy.
- `lambda=0`: `E[R(x)] = sum(p_s*C*_s)-E[C(x)]`. Hai objective chỉ có cùng arg-optimal schedules khi mỗi `C*_s` là hằng số theo quyết định trên cùng feasible set; ties có thể cho nhiều lịch. Điều này không chứng minh tương đương cho hindsight oracle hoặc feasible sets khác nhau.
- Coverage-tail và regret-tail không tương đương nói chung; fixture counterexample hiện có cho nghiệm khác. Scenario oracle tối ưu coverage của từng scenario trên cùng K, init, hourly cap và budget; không dùng nhãn thực. Hindsight oracle trên actual là chỉ số hậu kiểm khác, không khả dụng tại origin.
- Constraints K/init/additions/cap/budget và kiểm tra lại lịch sau solve nhất quán khi đọc implementation. Thứ tự tie là primary objective trong absolute tolerance, ít additions, tổng zone rank; còn hòa thì solver chọn lịch, không đảm bảo canonical. `time_limit` được áp dụng cho từng MILP, không phải tổng wall-clock cho cả regret solve.
- Prior art trong phạm vi đã đọc: Cohen et al. §§3, 5.1, 6 là tiền lệ trực tiếp cho stable top-K/offline switching budget; paper Mandi et al. về CVaR regret được ghi trong `PAPER_DRAFT.md` reference 11 và ledger nói đã đọc arXiv HTML §§3.4–3.7. Đây là nguồn scoping hữu hạn, không phải tìm kiếm đầy đủ hoặc chứng minh phương pháp V3 mới/tốt hơn. `C1_FORMULATION.md` cần trỏ rõ ledger cho CVaR-risk prior art, không chỉ matrix stable top-K.

**C1 vẫn PARTIAL:** không có reviewer khác để xác nhận toán độc lập; chưa có bằng chứng novelty; sensitivity số học cho alpha rất nhỏ còn thiếu.

## C2 — implementation và test

Đã đọc `scenario_milp.py`, `decision.py`, `tiny_scenario_reference.py`, `test_scenario_milp.py`, `test_tiny_scenario.py`, `test_joint_scenario.py`, `test_rolling_r8.py` và `test_scenario_quality.py`.

Lệnh chạy lại:

```sh
.venv/bin/python -m unittest discover -s scripts/chapter_05/alternative_paper/v3 -p 'test_*.py' -v
.venv/bin/python -m py_compile scripts/chapter_05/alternative_paper/v3/scenario_milp.py scripts/chapter_05/alternative_paper/v3/tiny_scenario_reference.py scripts/chapter_05/alternative_paper/v3/scenario_quality_audit.py scripts/chapter_05/alternative_paper/v3/audit_scenario_quality.py scripts/chapter_05/alternative_paper/v3/rolling_r8_diagnostic.py
```

Kết quả: **25 tests PASS**; compile PASS. Môi trường artifact/test: Python 3.12.16, NumPy 2.5.4, pandas 3.0.6, SciPy 1.18.1, HiGHS bundled 1.12.0. Test vét cạn dùng 4 fixture seed cố định × 2 alpha × 3 lambda × 2 objectives = 48 so sánh; bổ sung weighted tail/ties, zero-total, missing inputs, constraints, no-lookahead, main timeout/infeasible/gap và oracle timeout/secondary gap.

Solver chỉ chấp nhận status `0`, nghiệm và finite MIP gap trong ngưỡng; main có ba stage, regret oracle hai stage mỗi scenario, và output giữ diagnostics. Không thấy code path nào label incumbent chưa proven optimal là optimal. Các giới hạn còn lại: timeout là per-solve nên tổng thời gian regret có thể tăng theo số scenario; alpha rất nhỏ và quy mô lớn chưa stress-test; tie rank sum có thể còn hòa. Pilot `_04` chỉ synthetic smoke/resource run, không dùng làm bằng chứng runtime ở NYC. Không phát hiện lỗi code mới cần sửa trong lượt rà này.

**C2 PASS giới hạn:** test synthetic pass không xác nhận mọi input, tính đúng tổng quát hay benefit policy thực tế.

## C3 — scenario quality/provenance

Run manifest xác nhận 385.032 hàng residual, 61 origin, 24×263 panel, 26 origin scored, 35 cold starts, 100 scenario/method/seed, ba method và ba seed root; `policy_evaluation=false`, receipt timestamps chưa xác minh. Protocol `_03`, residual input, lookup, source code, outputs và replay manifest hashes được kiểm lại khớp. Không ghi đè `_01`.

Kiểm tra history độc lập từ ngày origin trong panel: với mỗi trong 26 origin scored, history có đúng 28 ngày và mọi ngày `d` tuân `d+8<=origin`; 35 origin đầu thiếu đủ history và được tính cold-start. Đây chỉ xác minh cutoff theo giả định R8; R8 không phải feed receipt hoặc xác nhận tính đầy đủ dữ liệu. `scenario_quality_audit.py` tạo scenarios từ history được lọc và forecast; actual được dùng ở bước scoring. Test joint scenario thay đổi residual chưa đủ tuổi và xác nhận scenario/schedule không đổi; test rolling R8 cũng xác nhận interval không đổi. Các test này không chứng minh feed availability.

| Chỉ số mô tả qua 3 seed | Joint-day | Independent-cell | Zone-shift |
|---|---:|---:|---:|
| Cell q10–q90 coverage | 74,70–75,02% | 74,72–74,77% | 74,82–74,90% |
| Daily totals trong interval / 26 theo seed | 20, 20, 21 | 0, 1, 0 | 1, 1, 1 |
| Mean daily interval width | 82.988–85.965 | 5.250–5.417 | 9.556–9.792 |
| Hourly-total coverage | 74,68–75,48% | 18,59–19,71% | 16,03–16,51% |
| Six-group total coverage | 75,64–76,92% | 27,56–28,21% | 33,97–35,26% |
| Energy score normalized | 20,799–20,836 | 20,492–20,511 | 20,795–20,812 |
| Raw cells bị clipping | 1,298–1,338% | 1,314–1,320% | 1,312–1,318% |

Joint-day hourly lag-1 correlation 0,8446–0,8459 gần history 0,8465 hơn independent-cell (gần 0) và zone-shift (0,4821–0,4879). Corrected within-hour group correlation của joint-day 0,6159–0,6271 cao hơn history 0,5952; independent gần 0, zone-shift −0,0458 đến −0,0410. Mọi phương pháp có scenario chứa ô âm trước clipping; clipping xảy ra ở 1,30–1,34% ô, nhưng clip mass chỉ khoảng 0,095–0,101% forecast total. Các metric không đồng thuận; joint-day daily intervals rất rộng. Các giá trị là min–max theo seed, không phải CI; cùng 26 origin được lặp seed, không phải 78 ngày độc lập. Correlation `_01` đã superseded.

Audit replay kiểm 8 interval metrics trên 78 origin-method rows cho seed root đầu tiên: **624/624 khớp**. Replay không bao gồm energy score, correlation, clipping, R8 history selection toàn pipeline, hoặc mọi output; không thể kết luận toàn pipeline đã được verify độc lập. Không dùng temporal bootstrap cũ làm CI vì fixture AR(1) cho under-coverage. Joint-day chưa được gọi calibrated; không có ngưỡng calibration accept/reject định trước.

**C3 diagnostics PARTIAL.** Có thể diễn giải là exploratory diagnostics trên May/June dưới R8; không thể diễn giải thành calibrated scenarios, holdout, external validation hoặc operational availability.

## Quyết định policy pilot

**C — NO-GO cho policy pilot dựa trên scenario ở NYC trong trạng thái hiện tại**, kể cả đặt nhãn exploratory/simulated R8. Lý do: chỉ 26 origin đã xem; q10–q90 cell coverage khoảng 75% so với nominal 80%; aggregate coverage khác mạnh giữa methods; joint-day daily interval rất rộng; dependence metrics là mô tả, chưa có uncertainty/gate đủ; không có acceptance threshold đã khóa; receipt timestamp không xác minh. Chạy risk-aware policy lúc này có thể biến một ensemble chưa được đánh giá đủ thành kết luận policy, trong khi May/June không còn là kỳ mới.

Không chạy policy hoặc tạo artifact policy mới trong review này. Công việc độc lập còn làm được: xin review toán ngoài; rà hoặc mô phỏng sensitivity cho window/clipping/dependence theo protocol trước; xác minh metadata receipt nếu có; chuẩn bị protocol cho kỳ chưa xem mà không mở nhãn. Nếu sau này scenario được chấp nhận cho một mục đích exploratory cụ thể, protocol cần khóa cùng forecast/universe/K/init/cap/budget cho greedy, lookahead, nominal MILP, mean-scenario và tối đa hai ứng viên; hourly top-K phải ghi rõ khác feasible set. Đo actual coverage, churn, constrained regret, tails, runtime, solver status/gap và oracle time; audit lại một phần metric độc lập. Điều đó vẫn không biến May/June thành holdout.

## Điều kiện trước chặng D

1. Reviewer toán độc lập xác nhận formulation, tolerance/tie behavior, discrete weighted CVaR và oracle.
2. Scenario adequacy criteria và inference/sample-size policy được khóa trước; nếu chỉ làm simulation, ghi rõ R8 và giới hạn diễn giải.
3. Có origin/kỳ dữ liệu chưa xem cùng manifest; freeze protocol, data/input hash, forecast/method, config, seed, metrics và failure rules trước khi đọc nhãn.
4. Nếu muốn claim vận hành, cần receipt/completeness evidence riêng; R8 và `feature_max_timestamp<origin` không thay thế evidence đó.

**Không đánh dấu chặng C hoàn tất và không chuyển sang holdout.**
