# C3a scenario gate decision

> **Cập nhật:** phần dưới là hồ sơ quyết định C3a và protocol scenario; không phải trạng thái D hiện hành. C3a vẫn **NO-GO cho joint-day làm primary; PARTIAL tổng thể**. C3b là **CONDITIONAL development validation** sau 61 origin. D1 hiện FROZEN, D2 July–September COMPLETE ở chế độ descriptive, D3 synthesis COMPLETE. Xem [`../v7/V7_DECISION_GATE_MEMO.md`](../v7/V7_DECISION_GATE_MEMO.md), [`STAGE_D_STATUS.md`](STAGE_D_STATUS.md), [`STAGE_D2_RESULTS.md`](STAGE_D2_RESULTS.md) và [`STAGE_D3_SYNTHESIS.md`](STAGE_D3_SYNTHESIS.md).

**Decision date:** 2026-11-29 (snapshot before C3 focused development run)
**Historical status at that decision:** **PARTIAL — no GO for a policy pilot**

## Decision

Do not run C3b policy optimization on NYC in the current state. The existing
scenario results are useful as retrospective diagnostics under simulated R8,
but the project has no predeclared, practically justified acceptance criteria
for deciding that these scenarios are adequate for a policy pilot. The
available 26 scored origins are already viewed, and the 35 cold-start origins
are not evaluated scenarios. Defining a numerical threshold from these
outcomes would be post-hoc; this decision therefore does not invent one.

No new scenario run was started. The diagnostic procedure is retained in this
record and run `_02` remains the associated audited evidence; neither
establishes a practical scenario-adequacy threshold for policy use. The current
gate status is recorded in the [V7 decision memo](../v7/V7_DECISION_GATE_MEMO.md).

## Evidence and limits

- Run:
  `data/benchmarks/alternative_pickup_hotspots/v3/scenario_quality_audit_20261129_02/`
  with the above protocol. Manifest, code/input/output hashes and the
  independent interval-audit provenance were rechecked.
- The run covers 61 origins: 26 scored origins with 28 eligible history days
  under simulated R8, and 35 cold starts. Each scored origin is repeated over
  three seeds; this is seed sensitivity, not 78 independent days.
- For nominal q10–q90 intervals, cell coverage is about 74.7–75.0%. Joint-day
  daily totals fall inside the interval on 20, 20 and 21 of 26 origins across
  the three seeds, with mean daily interval width 82.988–85.965. Independent
  cell and zone-shift controls have substantially different aggregate
  behavior. These are descriptive diagnostics; they do not establish which
  method is calibrated or useful for policy.
- The independent replay matched 624/624 comparisons across eight interval
  metrics. It did not replay correlation, energy score, clipping, or the
  complete scenario pipeline.
- Correlation results in run `_01` remain superseded. The corrected run `_02`
  metrics are descriptive and have no confirmatory uncertainty interval.
- R8 models an assumed D+8 availability delay. It is not a verified feed
  receipt timestamp or proof of source completeness. May and June have been
  viewed and are not holdout periods.
- The prior temporal bootstrap under-covered in an AR(1) fixture; its
  intervals are not used as confirmatory evidence here.

## Historical gate outcome at the 29/11 snapshot

| Gate | Status | Reason |
|---|---|---|
| C3a — scenario diagnostics | **PARTIAL at that snapshot** | Inputs, cutoff logic and selected interval metrics have provenance/replay checks; practical pilot-adequacy criteria and adequate independent evaluation data are missing. No calibration claim. Current C3a status is in `../v7/V7_DECISION_GATE_MEMO.md`. |
| C3b — policy pilot | **NO-GO at that snapshot** | C3a had not passed; May/June were viewed, and R8 was an assumption rather than verified feed availability. The full-development run was performed later; current C3b status is in `../v7/V7_DECISION_GATE_MEMO.md`. |

## Reopening conditions

Before any new scenario evaluation, document the intended policy question and
obtain a defensible, pre-result basis for scenario acceptance tolerances or
explicitly keep the evaluation descriptive. Freeze the eligible origins and
history, forecast, R8/receipt rule, scenario methods, seed plan, metrics,
controls, missing/clipping/cold-start handling, and stop rules before examining
new labels. If that gate allows a strictly exploratory policy pilot, use the
same forecast, universe, K, initialization, cap and budget for constrained
policies, and retain hourly top-K only as a different-feasible-set reference.
This would not make May/June a holdout or establish general calibration.

## Follow-up sau R8 development run

Run `r8_development_20261129_01` tạo F2-R8 theo cùng quy tắc R8 cho forecast,
residual và scenario. Trên 61 origin May/June, ba method × ba seed tạo 549
scenario records; audit replay độc lập khớp 9.120 interval comparisons.
Kết quả vẫn **PARTIAL**: joint-day có daily coverage trung bình 69,95% nhưng
daily interval width trung bình 79.356; controls có aggregate behavior khác
đáng kể. Không có practical adequacy threshold được khóa với căn cứ ứng dụng,
và audit không replay energy score, correlation hoặc toàn bộ scenario
generation. Không kết luận calibration.

Một engineering smoke chạy trên NYC tại 2026-05-15 gồm 8 schedules; một
implementation audit riêng replay constraints và metrics, không phải external
audit. Đây không phải policy pilot nhiều origin. Expansion bảy origin
dừng tại 2026-05-01 vì main-solver gap `7.6487e-7` vượt tolerance `1e-8`;
không nới ngưỡng hoặc chạy lại. Vì vậy C3b vẫn **NO-GO cho pilot mở rộng**,
nhưng lý do hiện hành gồm cả solver gate, ngoài các giới hạn scenario và
May/June đã xem. Actual metrics smoke chỉ là mô tả một ngày; constrained regret
`NA` do không chạy hindsight oracle. Xem
[báo cáo C3b full-development](C3B_FULL_DEVELOPMENT_REPORT.md),
[V7 decision memo](../v7/V7_DECISION_GATE_MEMO.md) và manifest trong
`data/benchmarks/alternative_pickup_hotspots/v3/r8_development_20261129_01/`.

## Protocol chấm chênh lệch nhu cầu quanh Top-K — 30/11/2026

Tại thời điểm protocol snapshot này được soạn, replay 03 và pilot 11/05,
21/05 đã giải quyết gate kỹ thuật cho phạm vi nhỏ; C3b khi đó được ghi
**PARTIAL, exploratory** và chưa có full-development comparison. Trạng thái
đó đã được supersede bởi sprint C3 focused; hiện dùng banner đầu file và
[`../v7/V7_DECISION_GATE_MEMO.md`](../v7/V7_DECISION_GATE_MEMO.md). Phần protocol dưới đây vẫn mô tả cách
chấm scenario, không phải policy gate hiện hành.

- **Câu hỏi:** Lấy mẫu residual theo cả ngày có mô tả được nhu cầu chênh
  lệch giữa các zone cạnh tranh tốt hơn đối chứng lấy mẫu từng ô không?
- **Tập chấm và dữ liệu:** Tất cả origin May/June trong run
  `r8_development_20261129_01`, kể cả status loại; đọc forecast và labeled
  residual đã lưu, đối chiếu SHA-256. Giữ F2-R8 và 28 ngày residual đủ dữ liệu
  gần nhất với `d + 8 ≤ origin`. Ngày thiếu dữ liệu đủ điều kiện ghi rõ, không bù.
- **Điểm chính:** Mỗi giờ xếp zone theo forecast F2-R8 giảm dần, hòa thì zone ID
  nhỏ đứng trước. So cả 9 cặp giữa hạng 8–10 và 11–13. Với từng cặp, dùng
  phân phối chênh lệch pickup có dấu giữa zone phía trong và phía ngoài.
  Chấm CRPS thực nghiệm (đơn vị pickup, thấp hơn tốt hơn), lấy trung bình qua
  216 cặp-giờ rồi trung bình qua ba seed trên mỗi origin. So `joint_day` với
  `independent_cell` bằng hiệu CRPS cùng ngày. Báo cả số ngày tốt hơn, bằng
  hoặc kém hơn; ngày là đơn vị báo cáo, không dùng seed hoặc cặp-giờ làm mẫu độc lập.
- **Chẩn đoán phụ:** Độ bao phủ và độ rộng q10–q90 của chênh lệch cặp và tổng
  ngày; Brier cho sự kiện zone phía ngoài vượt nghiêm ngặt zone phía trong
  (actual tie không phải vượt). Báo `zone_shift_control` và `scale21` như so
  sánh phụ. `scale21` dùng 21 ngày fit và 7 ngày cuối để hiệu chỉnh scale theo
  công thức cũ; so với raw28 không cô lập riêng tác động của rescaling.
- **Lấy mẫu:** 100 scenario mỗi phương pháp/seed; ba seed root 20261129,
  20261209, 20261219 cộng chỉ số origin như run cũ. Dùng generator cũ cho
  ba phương pháp của run cũ và generator scale21 của policy với count 100.
  Clip demand âm về 0 trước chấm; hiệu giữa hai zone vẫn có thể âm.
  Count 100 dùng để chấm phân phối; pilot policy đã chạy với 20 scenario.
- **Quy tắc quyết định:** Run này chỉ để chẩn đoán, không đặt PASS/FAIL về
  calibration hoặc chọn policy theo điểm trên May/June. Trước kỳ chưa xem,
  định trước một mức cải thiện CRPS có ý nghĩa thực hành (pickup/cặp-giờ)
  và giới hạn chấp nhận cho độ bao phủ/độ rộng tổng ngày, có căn cứ từ mục
  tiêu quyết định hoặc yêu cầu của bên sử dụng. Khóa candidate, baseline,
  kỳ đủ điều kiện và phương pháp bất định theo ngày trước khi đọc nhãn. Nếu
  thiếu căn cứ hoặc chưa đủ ngày để phân định, giữ **PARTIAL**; không biến
  chẩn đoán development thành gate PASS. R8 chỉ là availability mô phỏng.

### Kết quả trên development

Run `r8_boundary_20261130_01`: đủ 61/61 origin, 732 dòng method × seed ×
origin. 1.098/1.098 so sánh độ bao phủ và độ rộng tổng ngày khớp run R8 trước
cho ba phương pháp dùng lại generator; phép đối chiếu này không xác nhận
CRPS hoặc calibration. Manifest băm đầu vào, code, protocol snapshot và CSV.

| Phương pháp | CRPS chênh lệch ↓ | Bao phủ chênh lệch (80% danh nghĩa) | Độ rộng chênh lệch | Brier ↓ | Bao phủ tổng ngày (80% danh nghĩa) | Độ rộng tổng ngày |
|---|---:|---:|---:|---:|---:|---:|
| Independent-cell | 34,95 | 80,48% | 156,5 | 0,2179 | 8,74% | 4.965 |
| Joint-day | 35,09 | 70,48% | 123,3 | 0,2228 | 69,95% | 79.356 |
| Zone-shift control | 35,38 | 79,72% | 158,0 | 0,2194 | 10,38% | 8.957 |
| Scale21 | 36,16 | 65,44% | 114,5 | 0,2327 | 61,75% | 69.176 |

Joint-day trừ independent-cell có CRPS trung bình **+0,139 pickup/cặp-giờ**;
joint-day thấp hơn ở **26/61** ngày, cao hơn ở **35/61** ngày. Joint-day bao
phủ tổng ngày thường xuyên hơn, với khoảng rộng hơn khoảng 16 lần; tại ranh
giới Top-K, khoảng joint-day hẹp hơn và bỏ sót nhiều hơn. Kết quả mô tả sự
đánh đổi giữa hai đại lượng chấm, không kết luận chênh lệch có ý nghĩa thống
kê hoặc phương pháp nào đủ cho policy. Chưa chạy thêm policy hay hindsight
oracle. Giữ C3a/C3b **PARTIAL**, D **NO-GO**.

Chạy lại từ repo root với ID mới:

```sh
python scripts/chapter_05/alternative_paper/v3/score_topk_scenarios.py --run-id r8_boundary_replay_01
```

Đầu ra: `data/benchmarks/alternative_pickup_hotspots/v3/r8_boundary_20261130_01/`.

## Protocol quyết định scenario và oracle — DRAFT 30/11/2026

**Trạng thái protocol:** DRAFT; May/June đã xem chỉ dùng development. C3a/C3b và Stage D hiện hành được ghi tại [`../v7/V7_DECISION_GATE_MEMO.md`](../v7/V7_DECISION_GATE_MEMO.md); nhãn C3b PARTIAL exploratory trong snapshot protocol đã cũ. Candidate `joint_day`, baseline `independent_cell`; cùng forecast F2-R8, 263 zone, 28 residual days đủ điều kiện d+8≤D, 100 scenario và 3 seed root 20261129/20261209/20261219 + origin index. Trước khi nhìn nhãn, mỗi giờ xếp forecast giảm dần, hòa theo zone ID; chọn đủ 9 cặp giữa hạng 8–10 và 11–13. CRPS thực nghiệm cho chênh pickup có dấu: trung bình 9 cặp × 24 giờ × 3 seed trong từng ngày; so candidate trừ baseline theo cùng ngày, đơn vị pickup/cặp-giờ. Ba seed và 216 cặp-giờ không phải ngày độc lập. Kiểm phụ: coverage q10–q90 của tổng ngày và độ rộng tương ứng, báo hai giá trị riêng. CRPS scenario và hiệu quả policy coverage/churn là hai quyết định độc lập: CRPS tốt hơn không chứng minh policy tốt hơn.

**Căn cứ thực hành còn thiếu:** cần yêu cầu của người ra quyết định về mức pickup/cặp-giờ đáng quan tâm và mức sai lệch, độ rộng forecast có thể sử dụng, cùng giới hạn chi phí chuyển vùng; có thể xây dựng bảng loss do chọn nhầm zone theo chênh pickup thực và churn cho các kịch bản được thống nhất trước. Chưa có đối tác/chi phí đo được; không lấy chênh 0,139 của May/June làm threshold. Không gán ngưỡng numeric hoặc GO. Về bất định, báo phân bố hiệu từng ngày, số ngày và sensitivity theo seed; thiết kế mô phỏng kiểm hiệu lực block/bootstrap theo phụ thuộc ngày trước khi khóa CI cho kỳ tương lai. Bootstrap cũ under-cover không là bằng chứng xác nhận. Nếu thiếu số ngày độc lập hoặc phương án CI chưa kiểm chứng, chỉ báo mô tả và không phân định.

**Missing và failures:** Chỉ ngày đủ 24 giờ × 263 zones, forecast hợp lệ và đủ 28 ngày history R8 mới chấm; cold start, missing source/label, duplicate hoặc thiếu giờ được ghi riêng với lý do, không điền 0, không âm thầm loại. Không đưa nhãn ngày mục tiêu vào forecast, chọn cặp, history hoặc seed. Clip giá trị scenario âm về 0 trước chấm như generator; ghi tỷ lệ/mass clipping, phân biệt chênh lệch zone có thể âm; clipping không chứng minh calibration. Thiếu output/seed, nonfinite, mismatch hash hoặc failure ghi từng ngày/phương pháp và dừng claim so sánh, không thay NA bằng 0 hay chỉ báo ngày thành công. Trước khi đọc nhãn kỳ mới phải freeze kỳ đủ điều kiện, availability assumption hoặc receipt evidence, input/code/config hashes, universe, candidate/baseline, cutoff, seeds, count, metrics, practical thresholds, width limits, missing/failure rule và cách đánh giá bất định; giữ manifest timestamp. Chưa xác định kỳ và ngưỡng, không mở holdout.

**Oracle retrospective, khóa trước chạy:** chỉ 11/05 và 21/05, dùng schedule đã lưu tại hai `r8_exploratory_20261129_0{1,2}` và nhãn đã chấm ở `scored_residuals.parquet`; không chạy lại policy. Optimize tổng pickup thực 24×263, K=10, initial/cap=2/daily budget lấy từ context mỗi origin, 30 s/stage, `mip_rel_gap=0`, certificate status 0, bound/incumbent finite, absolute gap <=1e-8 pickup và relative gap <=1e-8 cho primary và tie-break. Đối chiếu riêng số pickup lịch và dual bound; primary tolerance 1e-8 pickup, numeric validation 1e-6 pickup, kiểm integrality và mọi constraints. Regret phần trăm điểm = 100 × (oracle pickups − policy pickups) / total pickups. Loại hourly top-K khỏi regret vì khác feasible set. Nếu certificate thiếu, timeout, infeasible, kiểm toán sai hoặc policy vượt bound ngoài 1e-6 pickup, ngày đó regret NA, giữ lỗi và không nới ngưỡng. Chỉ là phép đo hậu nghiệm trên hai ngày development, không chọn policy hay chứng minh superiority.

### Kết quả oracle hậu nghiệm — development 30/11

Run `r8_hindsight_oracle_20261130_01` đọc nguyên hai lịch pilot đã lưu, không chạy lại policy. Cả hai oracle và tie-break có status 0, finite incumbent/bound và relative/absolute gap 0 theo HiGHS. Lịch được kiểm lại K, initialization, hourly cap và budget; tổng pickup được tính lại trực tiếp từ label. Ngày 11/05: 88.416 / 586.257 pickup, coverage 0,1508144, budget 37, solve 0,916 giây. Ngày 21/05: 96.320 / 690.424, coverage 0,1395085, budget 39, solve 1,064 giây. Coverage của 7 policy mỗi ngày đối chiếu đúng audit cũ, sai khác tối đa 0. Không policy nào vượt oracle ngoài tolerance.

| Policy | 11/05 regret (điểm %) | 21/05 regret (điểm %) |
|---|---:|---:|
| Greedy cap-2 | 0,3908 | 0,5683 |
| Lookahead-3 | 0,4246 | 0,5492 |
| Nominal MILP | 0,3691 | 0,5752 |
| Mean scenario raw28 | 0,2917 | 0,5563 |
| Coverage-CVaR raw28 | 0,2779 | 0,5668 |
| Mean scenario scale21 | 0,2965 | 0,5410 |
| Coverage-CVaR scale21 | 0,2978 | 0,5518 |

Hourly top-K không thuộc bảng do feasible set khác. Bound, schedule, 14 dòng regret và hashes trong `data/benchmarks/alternative_pickup_hotspots/v3/r8_hindsight_oracle_20261130_01/`; script `scripts/chapter_05/alternative_paper/v3/audit_two_day_hindsight_oracle.py`. Solver certificate là chứng chỉ số trong tolerance đã khóa, không phải review toán bên ngoài. Đây chỉ là hai ngày đã xem; không dùng chọn policy cho holdout hoặc claim hơn hẳn. Protocol scenario vẫn DRAFT vì thiếu ngưỡng thực hành và width limits; trạng thái gate C3a/C3b/D hiện hành ở [`../v7/V7_DECISION_GATE_MEMO.md`](../v7/V7_DECISION_GATE_MEMO.md).
