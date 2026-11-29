# C3a scenario gate decision

> **Lịch sử quyết định:** phần dưới ghi trạng thái trước R8 development run. Follow-up ở cuối file supersedes quyết định vận hành “chưa có policy run”; run mới chỉ hoàn thành engineering smoke một origin và không vượt gate expansion.

**Decision date:** 2026-11-29
**Status:** **PARTIAL — no GO for a policy pilot**

## Decision

Do not run C3b policy optimization on NYC in the current state. The existing
scenario results are useful as retrospective diagnostics under simulated R8,
but the project has no predeclared, practically justified acceptance criteria
for deciding that these scenarios are adequate for a policy pilot. The
available 26 scored origins are already viewed, and the 35 cold-start origins
are not evaluated scenarios. Defining a numerical threshold from these
outcomes would be post-hoc; this decision therefore does not invent one.

No new scenario run was started. Protocol
[`SCENARIO_QUALITY_PROTOCOL_20261129_03.md`](SCENARIO_QUALITY_PROTOCOL_20261129_03.md)
and run `_02` remain the current audited evidence; the protocol fixes the
diagnostic procedure but does not establish a practical scenario-adequacy
threshold for policy use.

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

## Gate outcome

| Gate | Status | Reason |
|---|---|---|
| C3a — scenario diagnostics | **PARTIAL** | Inputs, cutoff logic and selected interval metrics have provenance/replay checks; practical pilot-adequacy criteria and adequate independent evaluation data are missing. No calibration claim. |
| C3b — policy pilot | **NO-GO** | C3a has not passed; May/June are viewed, and R8 is an assumption rather than verified feed availability. No policy run was performed. |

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
[`C_STAGE_CLOSURE_20261129_02.md`](C_STAGE_CLOSURE_20261129_02.md) và
manifest trong
`data/benchmarks/alternative_pickup_hotspots/v3/r8_development_20261129_01/`.
