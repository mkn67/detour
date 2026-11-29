# Chặng C — tổng hợp sau R8 development run

**Run:** `r8_development_20261129_01`, tạo ngày 29/11/2026

**Phạm vi:** Alternative Paper 5.4. Báo cáo này supersede trạng thái trước
R8 được ghi trong [`C_STAGE_CLOSURE_20261129_01.md`](C_STAGE_CLOSURE_20261129_01.md),
`C_STAGE_REVIEW_20261129_01.md`, `SCENARIO_GATE_DECISION.md` và các tài liệu
trạng thái liên quan. Closure trước và mọi run cũ vẫn được giữ để truy vết.

## Quyết định ngắn

| Gate | Trạng thái | Căn cứ |
|---|---|---|
| C1 — formulation/prior art | **PARTIAL** | Rà lại formulation, code và fixture không phát hiện lỗi cụ thể trong phạm vi đã kiểm; tài liệu review hiện có ghi nhận second-agent review nhưng chưa có review toán chuyên môn bên ngoài. Bản rà lại này là self-review. Literature search còn bounded; không claim novelty. |
| C2 — prototype | **PASS, synthetic only** | Bộ test V3 hiện hành **30/30 PASS**; compile PASS. Không suy khả năng scale hoặc hiệu quả policy từ test synthetic. |
| C3a — scenario development | **PARTIAL** | Pipeline scenario R8 chạy trên 61 origin May/June và 3 seed; implementation audit riêng tính lại 9.120 interval comparisons. Diagnostics cho thấy trade-off theo mức tổng hợp và scale candidate làm kết quả xấu hơn trên các origin thử; chưa có tiêu chí adequacy thực hành có căn cứ, và replay không bao gồm energy score, correlation hay toàn bộ quá trình sinh scenario. Không kết luận calibrated. |
| C3b — policy pilot | **NO-GO cho pilot mở rộng; engineering smoke PASS** | Tám schedule/policy biến thể chạy tại một origin NYC (15/05) và được implementation audit riêng kiểm tra; không có hindsight oracle nên regret là `NA`. Expansion tới bảy origin dừng ở origin đầu do MIP gap `7.6487e-7` vượt tolerance `1e-8`. Đây không phải policy pilot hoàn tất. |
| Chặng D — holdout | **NO-GO** | May/June đã xem; chưa có kỳ mới chưa xem và protocol/input/method/config/metric/seed được freeze trước nhãn. |

**Kết luận khoa học:** development pipeline từ panel đến forecast, residual,
scenario, schedule smoke và audit đã chạy xuyên suốt dưới một giả định R8
thống nhất. Bằng chứng này đủ để tiếp tục công việc kỹ thuật/thăm dò có giới
hạn, nhưng **không** đủ để khẳng định scenario calibration, giá trị policy
risk-aware, hiệu quả vận hành, novelty hay superiority. Không mở rộng policy
pilot trên NYC trong run này. Giữ Coverage-CVaR như một prototype candidate
để nghiên cứu tiếp có điều kiện; không diễn giải smoke một ngày là bằng chứng
ủng hộ policy. Chặng C đóng ở mức nội bộ về các phép kiểm và quyết định dừng,
không phải hoàn tất validity/calibration/policy validation.

## 1. Information set cuối cùng

| Thành phần | Quy tắc trong run | Bằng chứng / giới hạn |
|---|---|---|
| Nhãn nguồn | Tất cả final label ngày địa phương `d` được giả định sẵn có tại `d + 8` ngày; chỉ dùng tại origin `D` nếu `d + 8 <= D`. | Simulated R8, không phải receipt timestamp, publication SLA hay xác nhận upstream completeness. |
| Panel và thời gian | Jan–May panel hash `26840f4489ad5cfaf6bb87d730c4a0fdce820fb344c1cc8a3d9800ed121d0ec6`; June panel hash `56ee9582f116298c410feb4c98864437c7ec242f9ebca1e27fd9653138344ff1`; local-naive được hiểu theo `America/New_York`. | Dữ liệu provider không xác minh timezone/feed receipt. Chỉ ngày đủ `24 local hours × 263 zones` được đưa vào; ngày DST 08/03 thiếu giờ bị loại. Missing không được đổi thành zero. |
| Forecast | F2-R8 là trung bình cùng local hour của D−14, D−21, D−28, D−35 trên zone IDs 1–263. Forecast cũ có D−7 không được tái sử dụng. | 142/181 potential origins, 896.304 zone-hour rows; mỗi dòng có 4 nguồn hợp lệ. 39 origins không có forecast vì source day(s) chưa đủ/đầy đủ, gồm đầu snapshot và lag đi qua ngày DST 08/03; không fill bằng zero. Independent replay sai số tuyệt đối tối đa `0`. Forecast artifact được ghi trước khi chấm target labels. |
| Residual history | Mỗi residual dùng forecast được tạo riêng tại origin của residual đó. Tại D, chỉ chọn 28 residual origins hoàn chỉnh thỏa `d + 8 <= D`; không áp embargo khác cho residual. | Code/test kiểm cutoff; eligible missing source làm fail thay vì impute. Quy tắc này nhất quán theo giả định, nhưng không xác minh thời điểm feed thật. |
| Scenario | Joint-day, independent-cell và zone-shift trên cùng history 28 ngày; 100 scenarios, equal weights, 3 seeds; 61 origin May/June × 3 method × 3 seed = 549 records. | May/June là development đã xem. Seeds đo sensitivity trên cùng origins, không phải ngày độc lập. |
| Policy và nhãn | Cùng forecast, universe, K=10, initialization, cap=2 và forecast-only daily budget cho constrained policies. Nhãn chỉ dùng hậu nghiệm để chấm actual coverage; hourly top-10 là baseline có feasible set khác. | Smoke 15/05 có 8 schedules; không chạy hindsight oracle. Actual pickups không phải unmet demand; churn là số zone thay đổi, không phải số xe. |
| Cold start / DST / cutoff | Không fill missing; chỉ dùng ngày đầy đủ. Ngày thiếu giờ bị loại và ghi vào artifact. Các nhãn không đủ tuổi R8 không vào history. | Bốn regression tests mới kiểm tra lags, poison nhãn chưa được phép biết, missing eligible source, cutoff residual và scale fit/calibration; suite V3 hiện hành 30/30 pass. Đây là test logic/provenance trong giả định mô phỏng, không xác minh source receipt. |

F2-R8 xử lý mâu thuẫn đã có: F2 cũ dùng D−7 trong khi R8 chỉ cho phép nhãn
D−7 sau origin một ngày. Run mới không dùng forecast cũ hoặc chỉ đổi residual
cutoff; forecast và residual đều được dựng lại theo cùng R8.

### C1 — formulation và solver implementation (self-review)

- Coverage objective là maximize `(1−lambda) E[C_s(x)] + lambda LCVaR_alpha(C(x))`;
  regret objective là minimize `(1−lambda) E[R_s(x)] + lambda UCVaR_alpha(R(x))`.
  Coverage dùng lower tail; regret dùng upper tail. `alpha` là tail probability,
  không phải confidence level; `lambda` nằm trong `[0,1]`.
- Scenario probabilities phải hữu hạn, dương và tổng bằng 1. Tail implementation
  cắt fractional probability mass ở ranh alpha; test có non-uniform weights,
  ties và alpha nhỏ. `C_s(x)` được chuẩn hóa bằng tổng demand `D_s`; scenario
  có `D_s=0` bị từ chối, không drop hoặc thay denominator.
- Feasible set `X` chung: 24 giờ, 263 zone IDs, K=10, S0 là forecast top-10
  với zone-ID tie break; tối đa 2 additions mỗi giờ và daily budget lấy từ
  forecast-only greedy Cap-2. Scenario oracle tối ưu cùng `X`; hindsight
  oracle dùng actual labels chỉ để hậu kiểm và không chạy trong smoke.
- Khi `lambda=0`, expected regret và expected coverage có cùng arg-optimal
  schedule nếu `C*_s` là hằng theo quyết định trên cùng `X`. Tail objectives
  không tương đương nói chung; fixture `A=(0.4,0.4)`, `B=(1,0)`,
  `p=(0.5,0.5)`, `alpha=0.5`, `lambda=1` minh họa việc lower-tail coverage và
  upper-tail regret có thể chọn khác nhau. Đây là kiểm tra formulation, không
  phải novelty claim.
- Solver chỉ được coi là proven theo gate khi status optimal, MIP gap hữu hạn
  và `gap <= 1e-8`; objective tie tolerance `1e-8`, time limit 30 giây mỗi
  solver stage. Tie-break tuần tự tối thiểu additions rồi zone rank; còn hòa
  thì schedule không canonical. Expansion status 0 nhưng gap `7.6487e-7` nên
  fail-closed. Đây là self-review của code/formulation, không phải review
  toán chuyên môn độc lập. Prior-art review vẫn bounded; không claim novelty.

## 2. Chẩn đoán uncertainty và scenario

Các số dưới đây là mô tả development trên các origin đã xem; không phải
ước lượng nhân quả, confidence interval hay calibration certification.

| Vấn đề | Evidence | Giả thuyết / cách kiểm | Kết luận và giới hạn |
|---|---|---|---|
| Bias theo giờ, zone và demand | Residual mean theo giờ nằm khoảng −2,17 đến +2,24; theo borough −0,38 đến +0,69; theo demand bin −3,86 đến +1,27. Theo từng zone, mean bias trải từ −6,92 đến +11,85. | Bias có thể thay đổi theo mức/nhóm nhu cầu. Đã phân tầng theo hour, borough, demand bin và zone trong `residual_diagnostics.csv`; không suy nguyên nhân từ phân tầng. | Không thấy một bias đồng nhất giải thích được interval miss; bias cần theo dõi theo origin, không đủ căn cứ chọn hiệu chỉnh bias. |
| Heteroscedasticity và asymmetry | Residual SD theo demand bin khoảng 5,82–56,62; theo zone 0–162,37. Skewness tối đa 27,41 theo demand bin và 15,99 theo borough/zone; median residual thường gần 0 và có nhiều zero residual. | Sai số scale có thể phụ thuộc demand/zone; skew lớn có thể bị khuếch đại khi phân tầng có nhiều giá trị zero. Đã báo cáo SD, quantiles, skew và negative fraction theo strata. | Có dị biệt mô tả; không đủ dữ liệu để chọn mô hình phân phối hay tuyên bố nguyên nhân. |
| Drift theo thời gian | Mean bias theo tháng −1,39 đến +2,09; MAE trung bình theo origin 14,09–20,75; rolling 14-origin bias từ −8,15 đến +16,93. | Thay đổi lịch sử hoặc composition có thể liên quan; kiểm tra theo month và rolling window. | Có biến động theo thời gian nhưng không có kiểm định hay kỳ độc lập để phân biệt drift thật với nhiễu/composition. |
| Marginal so với aggregate/dependence | Qua 61 × 3 origin-seed records, clipped cell q10–q90 coverage trung bình: joint 72,76%, independent 72,63%, zone-shift 72,69%. Joint daily coverage trung bình 69,95% với daily interval width trung bình 79.356; independent 8,74% / width 4.965; zone-shift 10,38% / width 8.957. Joint hourly/borough coverage lần lượt khoảng 67,92%/71,77%. | Joint-day tái lấy cả ngày có thể giữ shock chung tốt hơn resampling độc lập; so với controls trên cùng forecast/history. | Marginal coverage gần nhau nhưng aggregate/dependence khác mạnh; daily interval joint rộng. Đây không xác nhận joint scenarios calibrated hoặc hữu ích cho policy. |
| Proper score và dependence | Các CSV ghi clipped cell CRPS trung bình joint/independent/zone-shift lần lượt 11,453/11,454/11,447; daily CRPS 21.768/27.862/27.172; normalized energy score 20,716/20,403/20,700. Within-hour group correlation mô tả trung bình: joint 0,5765, independent xấp xỉ −0,0001, zone-shift −0,0288. | Scenario dependence có thể giữ cấu trúc ngày nhưng score/coverage phản ánh mục tiêu khác nhau. | Scores là output đã lưu, không được replay độc lập trong audit 9.120 interval checks. Không có phương pháp thắng đồng thời mọi metric; correlation không có CI và không dùng như bằng chứng calibration. |
| Clipping | Negative cell fraction trung bình khoảng 1,34%; clipped negative mass khoảng 0,09% forecast total. Với joint-day, clipping tăng mean daily total khoảng 624 pickups, giảm SD khoảng 254 và daily interval width từ 80.413 xuống 79.356; cell coverage trung bình không đổi ở độ chính xác báo cáo. | Truncation tại zero ảnh hưởng raw/clipped totals; các cột raw/clipped được so riêng. Dependence metrics được tính trên clipped scenarios, không có raw-vs-clipped dependence replay. | Replay 9.120 chỉ kiểm interval coverage/width raw/clipped; chưa audit energy score hay toàn pipeline clipping. Không kết luận clipping bảo toàn/cải thiện dependence. |
| Scale candidate | Trên 7 policy origins × 3 seeds (21 rows), scale21 giảm cell interval width trung bình 40,80 xuống 36,32 nhưng cell coverage giảm 74,32% xuống 66,34%; cell CRPS tăng 10,67 lên 11,20, normalized energy score tăng 19,53 lên 20,40. | Kiểm tra một hiệu chỉnh scale 21-fit/7-calibration được khóa trước; không chọn theo ngưỡng coverage hậu nghiệm. | Không ủng hộ scale21 như một calibration trong sample này. Đây là development sensitivity, không phải bằng chứng phương pháp tổng quát kém. |
| Replay interval | 9.120/9.120 so sánh khớp trong tolerance CSV `1e-6`, sai số tối đa `4.88e-8`. Bao gồm cell/hourly/borough/daily q10–q90 coverage và width raw/clipped, cho 549 scenario rows và 21 scale rows. | Audit độc lập tính lại từ inputs/outputs được lưu. | Không bao gồm energy score, CRPS, correlation/dependence hay toàn bộ scenario generation; không suy 624 hoặc 9.120 replay thành xác nhận toàn pipeline. |

Không dùng temporal bootstrap cũ làm CI xác nhận vì under-coverage trong
fixture AR(1). Không xem ba seed trên cùng origin là 183 ngày độc lập.

## 3. Policy smoke và solver gate

Engineering smoke tại `2026-05-15` hoàn tất trong **45,98 giây**, gồm 8
schedule/policy biến thể với 8 scenarios. Solver stages của smoke đạt status
optimal; implementation audit riêng replay constraints, actual metrics và scenario
metrics. Actual coverage nằm trong **13,410%–13,562%**; churn là **37–50**
zone additions. Chênh lệch này chỉ là mô tả của một origin; candidate không
được chọn theo nó. Hourly top-10 dùng feasible set khác. `constrained_regret`
để `NA` vì không chạy hindsight oracle.

Policy expansion tới bảy origin dừng ngay tại `2026-05-01`. Solver trả status
0 / thông báo HiGHS Optimal nhưng MIP gap `7.648696997588929e-7` lớn hơn
acceptance tolerance `1e-8`; code fail-closed và ghi `ScenarioSolveError`.
Main solve mất 3,36 giây; oracle calls = 0. Không có origin nào trong expansion
được hoàn tất, không có schedule pilot bảy origin và không nới tolerance hay
chạy lại để cứu candidate. Kết quả này là blocker solver cụ thể cho policy
pilot, không phải bằng chứng solver sai toán.

## 4. Issue matrix

| ID | Issue / ảnh hưởng | Evidence | Mức độ | Cách xử lý / trạng thái |
|---|---|---|---|---|
| IS-01 | F2 cũ dùng D−7, vi phạm simulated R8; có thể làm sai forecast-to-residual information set. | Protocol mới, `r8_development.py`, forecast replay 896.304 rows, 4 nguồn mỗi row, max error 0; poison/cutoff tests. | Cao cho validity | **Đã xử lý cho run mới** bằng F2-R8 D−14/21/28/35; forecast cũ không được tái sử dụng. R8 vẫn là giả định, không phải receipt. |
| C1-01 | Chưa có review toán chuyên môn độc lập; validity và novelty claim bị giới hạn. | `C1_FORMULATION.md`, `scenario_milp.py`, exhaustive reference, suite test; closure `_01` ghi second AI-agent review. | Cao | **Mở.** Bản rà lại hiện tại là self-review; cần reviewer chuyên môn trước claim toán/phương pháp đã được review độc lập. |
| C1-02 | Prior-art search còn bounded. | `LITERATURE_LEDGER.md`, `LITERATURE_COMPARISON.csv`; nguồn và read scope hiện có. | Cao cho novelty claim | **Mở với claim hạn chế.** Không claim novelty/“first”/superiority; chưa yêu cầu dừng mô phỏng. |
| C2-01 | Expansion candidate không qua configured MIP-gap gate dù solver status là Optimal. | `policy_expansion_failure.json`; gap `7.6487e-7` > `1e-8`; test failure handling pass. | Cao cho pilot | **Đã fail-closed; nguyên nhân kỹ thuật chưa khắc phục.** Không gọi nghiệm đạt gate/optimal theo protocol; mọi thay đổi cần protocol và run ID mới, lý do trước kết quả. |
| C3a-01 | Không có practical scenario-adequacy criterion có căn cứ được khóa trước; calibration chưa xác lập. | R8 run, 61 origins, controls, 9.120 interval replay; scenario metrics và energy/dependence differences. | Cao | **Mở; C3a PARTIAL.** Có thể tiếp tục mô tả/sensitivity, không dùng làm gate PASS cho policy. |
| C3a-02 | Audit không replay energy score/correlation/toàn pipeline; số ngày phát triển đã xem. | `independent_audit.json`, `independent_scenario_interval_replay.csv`, May/June development scope. | Cao cho claim calibrated | **Mở.** Không dùng các metric chưa replay để claim, không dùng temporal bootstrap cũ làm CI. |
| C3b-01 | Chỉ có một-origin smoke; không có constrained regret/hindsight oracle hay bảy-origin schedules. | `smoke_policy_metrics.csv`, `independent_audit.json`, `policy_expansion_failure.json`. | Cao cho policy result | **NO-GO pilot mở rộng.** Giữ smoke như feasibility check; regret NA, không claim policy improvement. |
| D-01 | Chưa có kỳ chưa xem và freeze trước nhãn. | Protocol/run scope và lịch xem May/June. | Cao | **NO-GO.** Chỉ mở D khi có kỳ đủ điều kiện và freeze đầy đủ trước nhãn. |

## 5. Correctness, artifacts và môi trường

Trong báo cáo này, “independent replay” nghĩa là tính lại bằng implementation
audit riêng với runner; implementation và review được thực hiện trong cùng
workflow, không phải external audit hoặc reviewer độc lập.

Lệnh kiểm thử chạy trong môi trường **Python 3.15.2, NumPy 2.5.5,
pandas 3.0.6, SciPy 1.18.0**:

```sh
python -m unittest discover -s scripts/chapter_05/alternative_paper/v3 -p 'test_*.py' -v
python -m py_compile scripts/chapter_05/alternative_paper/v3/r8_development.py scripts/chapter_05/alternative_paper/v3/audit_r8_development.py scripts/chapter_05/alternative_paper/v3/test_r8_development.py
```

Kết quả: **30 tests PASS**, compile PASS. Test bao gồm exhaustive comparison,
weighted/tied tails, alpha nhỏ, feasible set, timeout/gap/oracle failure,
missing/cold-start, no-lookahead và regression R8 mới. Các tests synthetic
không xác nhận NYC runtime/efficacy.

Artifact run mới:
`data/benchmarks/alternative_pickup_hotspots/v3/r8_development_20261129_01/`.
Manifest giữ `partial_policy_stop_gap_gate`; ghi input/code/config/output
hashes, Python/dependency versions, forecast provenance, solver diagnostics,
smoke, expansion failure và audit status. Các file chính gồm
`manifest.json`, `run_config.json`, `forecasts_no_labels.parquet`,
`residual_diagnostics.csv`, `residual_drift_by_origin.csv`,
`scenario_quality_by_origin_method_seed.csv`,
`scale_adjustment_sensitivity.csv`, `smoke_policy_metrics.csv`,
`policy_smoke_schedules.parquet`, `policy_smoke_solver.csv`,
`policy_expansion_failure.json`, `independent_audit.json` và
`independent_scenario_interval_replay.csv`. Artifact run cũ không bị ghi đè.

Code: [`r8_development.py`](../../../../scripts/chapter_05/alternative_paper/v3/r8_development.py),
[`audit_r8_development.py`](../../../../scripts/chapter_05/alternative_paper/v3/audit_r8_development.py),
[`test_r8_development.py`](../../../../scripts/chapter_05/alternative_paper/v3/test_r8_development.py).
Protocol/hash và rule details ở
[`C_STAGE_C_R8_DEVELOPMENT_PROTOCOL_20261129_01.md`](C_STAGE_C_R8_DEVELOPMENT_PROTOCOL_20261129_01.md).

## 6. Điều kiện trước chặng D

1. Có evaluation period chưa xem; xác nhận eligibility mà không đọc nhãn dùng
   để chọn/tune policy. May/June tiếp tục là development/exploratory.
2. Freeze protocol, inputs/hashes, availability assumption hoặc receipt evidence,
   forecast, residual/scenario method, policy set, constraints, metrics, seeds,
   practical decision criteria và failure rules trước khi đọc nhãn.
3. Có cơ sở trước kết quả cho scenario adequacy nếu muốn diễn giải risk metrics;
   nếu chưa có, chỉ báo sensitivity/stress, không gọi calibrated risk.
4. Giải quyết solver-gap blocker bằng thay đổi có lý do và test/synthetic
   comparison; nếu policy rerun, tạo protocol/run ID mới và không nới tolerance
   hậu nghiệm.
5. Reviewer toán chuyên môn độc lập và bounded prior-art update trước các
   claim tương ứng. Thiếu reviewer không chặn mô phỏng mô tả, nhưng chặn
   “independently reviewed” và novelty claim.
6. Audit độc lập schedule/labels, feasibility, metrics, hashes, solver status
   và các metric được dùng trong claim. Chỉ khi đủ điều kiện trên mới quyết
   định GO D; hiện tại giữ **NO-GO D**.
