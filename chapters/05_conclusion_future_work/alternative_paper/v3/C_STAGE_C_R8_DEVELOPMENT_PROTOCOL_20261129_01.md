# Chặng C — protocol development R8 thống nhất

**Đóng băng:** 2026-11-29, trước khi tạo forecast/scenario/policy output mới  
**Mục đích:** kiểm tra một pipeline development point-in-time nhất quán và
đánh giá độ nhạy policy dưới giả định mô phỏng; không phải holdout, production
feed test, calibration certification hay superiority test.

## 1. Information set chung

### Availability rule

R8 được áp dụng nhất quán cho **mọi final daily pickup label**: nhãn ngày
địa phương `d` được giả định sẵn có tại `00:00` local ngày `d + 8`. Tại origin
`D`, label `d` chỉ hợp lệ nếu `d + 8 days <= D`. Đây là simulational clock,
không phải receipt timestamp, publication SLA hay chứng cứ completeness.

Forecasting features và residual calibration không dùng hai embargo khác nhau:
residual `y_d - F2_R8_d` chỉ được dùng tại origin `D` theo cùng điều kiện
`d + 8 <= D`; forecast `F2_R8_d` của chính residual đó chỉ dùng labels sẵn có
theo R8 tại origin `d`.

### Forecast

`F2` lịch sử dùng trung bình lag cùng giờ D−7, D−14, D−21, D−28. Thành phần
D−7 vi phạm R8 vì `(D−7)+8 = D+1`. Không tái sử dụng forecast cũ cho scenario
hoặc policy run này.

Tạo forecast development mới, định danh **F2-R8**, là trung bình số đếm cùng
giờ của bốn ngày cùng thứ trong tuần gần nhất được phép:
`D−14`, `D−21`, `D−28`, `D−35`. Tất cả phải có dữ liệu rõ ràng. Không fit model,
không thêm forecasting model. Calendar features biết trước origin; universe
đóng băng gồm zone ID 1–263; target labels không được đọc trong hàm tạo
forecast. Output ghi các source dates và maximum source date; chỉ kiểm
`feature_max_timestamp < origin` là chưa đủ.

### Source panel, zero, missing và DST

- Jan–May: dùng
  `data/benchmarks/alternative_pickup_hotspots/panel_audit_20261129_03/panel_snapshot_classified.parquet`
  (panel hash `26840f4489ad5cfaf6bb87d730c4a0fdce820fb344c1cc8a3d9800ed121d0ec6`).
  Count zero chỉ hợp lệ khi được audit là không có record trong giờ nguồn đã
  quan sát; completeness upstream chưa xác minh.
- June: dùng
  `data/benchmarks/alternative_pickup_hotspots/june_panel_20261129_01/panel.parquet`
  (hash `56ee9582f116298c410feb4c98864437c7ec242f9ebca1e27fd9653138344ff1`).
  Zero chỉ trong snapshot đã audit; source-hour unobserved remains NULL.
- Không fill NULL, không loại zone dựa trên target. Origin/residual day chỉ đủ
  điều kiện nếu đủ 24 local hours × 263 zone labels; ngày DST thiếu giờ bị
  loại khỏi forecast/residual block và ghi lý do.
- Timestamp là local-naive được diễn giải theo `America/New_York`. 81
  nonexistent DST rows đã quarantined trong panel Jan–May. Provider timezone,
  feed receipt và upstream completeness vẫn unknown.

## 2. Rolling residual/scenario development

- Scoring origins: 2026-05-01 đến 2026-06-30. Đây là May/June đã xem,
  development/exploratory only.
- Từng residual origin `d` phải có forecast F2-R8 được tạo độc lập tại `d`;
  actual `y_d` chỉ được gắn sau khi forecast artifact đã ghi. Eligible residuals
  tại `D`: latest 28 complete origins `d` thỏa `d+8<=D`; không có imputation.
- Scenario diagnostic controls trên cùng eligible history: joint-day,
  independent-cell và zone-shift. 100 equally weighted scenarios, seeds
  `20261129`, `20261209`, `20261219`; seed replication sensitivity, không phải
  ngày độc lập.
- Adjustment candidates tối đa hai:
  1. Raw 21-day joint residual blocks (oldest 21 of eligible 28).
  2. Chronological 21-fit/7-calibration scale adjustment: fit cellwise mean and
     pooled centered scale on oldest 21; estimate one global scale ratio from
     newest 7 versus fit; apply it to centered fit residual blocks, retaining
     fit cellwise mean. No target-day label enters fitting/calibration. A
     non-finite/zero fit scale is an explicit failure, not a fallback to raw.
- Compare both to raw 28-day joint-day distribution where required; report
  scale ratios and all negative/ambiguous outcomes. No post-result candidate
  selection, no interval widening to reach nominal 80%, no confirmatory
  threshold.
- Report signed bias and error by hour, borough, and forecast-demand bins;
  interval lower/upper misses and width; residual asymmetry and scale by bins;
  month/rolling-window drift; day-total/common-shock diagnostics; energy score
  and marginal/aggregate/dependence metrics; clipping effects before/after
  truncation at zero. Correlation is descriptive, not causal.

## 3. Controlled policy development pilot

### Engineering smoke and expansion rule

First run only origin `2026-05-15` with 8 scenarios. Expand to the fixed
seven-origin set below only if every required constrained MILP stage is proven
optimal with accepted gap and the smoke completes within 5 minutes. Otherwise
stop and report the exact solver/runtime blocker; do not increase limits or
change the protocol to rescue a candidate.

Expanded origins, fixed before the run:
`2026-05-01`, `2026-05-11`, `2026-05-21`, `2026-05-31`, `2026-06-10`,
`2026-06-20`, `2026-06-30`.

### Policies and fairness

At each origin use the same F2-R8 forecast, universe, K=10, initialization
(forecast top-10 at hour 0, zone-ID tie break), hourly add cap 2, and daily
budget computed from the forecast-only greedy Cap-2 schedule:

- Greedy Cap-2.
- Three-hour lookahead, same cap/init/budget.
- Nominal MILP maximizing raw forecast totals.
- Mean-scenario MILP (`alpha=0.20`, `lambda=0`) on raw 28-day joint scenarios.
- Coverage-CVaR MILP (`alpha=0.20`, `lambda=0.50`) on the same scenarios.
- Mean-scenario and Coverage-CVaR on the same scale-adjusted 21-day scenarios,
  to distinguish scale adjustment from mean-versus-tail objective.
- Hourly top-10 is an unconstrained reference with a different feasible set.

Scenario probabilities are equal. Parameters are fixed once, not tuned on
May/June; regret-CVaR is not included in this NYC pilot because it adds one
oracle MILP per scenario and the current question can be tested with
Coverage-CVaR. Hindsight constrained oracle uses actual labels only after
forecast schedules are saved, for constrained-regret scoring; it never
selects a policy.

Report actual coverage, churn, constrained regret, scenario mean/lower-tail
coverage, minimum/day-tail summaries without inferential claims, runtime,
oracle calls, status/gap, failures, and metric recomputation. No candidate is
required to win. A small origin count is descriptive development evidence only.

## 4. Correctness, audit and stop rules

- Forecast, residual, scenario and schedule artifacts use a new run directory;
  save protocol/input/code/config hashes before scoring labels.
- Tests mutate all labels not eligible at an origin (including D−7 and target
  day); forecast, residual history selection, scenarios and schedules must
  remain invariant. Missing remains missing; eligible missing inputs fail.
- Recompute schedule feasibility, coverage, churn, constrained regret and
  scenario metrics in a separate audit implementation from saved schedules
  and labels. Keep solver status/gap and main/oracle time in the manifest.
- Stop the policy expansion on invalid input, no eligible residual history,
  non-optimal solver/gap, or audit mismatch. Keep NA for unavailable metrics.
- Temporal bootstrap from the prior fixture is not reused as confirmatory CI.
  No new holdout is opened; no causal, operational, calibrated, novelty or
  superiority claim is permitted from this development run.
