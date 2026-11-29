# V3 — gap decision sau chặng B

## Trạng thái hiện hành sau R8 development run — 29/11/2026

- **C1 PARTIAL:** bản rà lại hiện tại là self-review; review AI agent riêng được ghi trong báo cáo trước nhưng chưa có reviewer toán chuyên môn bên ngoài. Không claim novelty.
- **C2 PASS, synthetic only:** 30/30 tests pass và compile pass. Không suy hiệu quả hoặc runtime NYC từ tests.
- **C3a PARTIAL:** protocol R8 mới tạo forecast F2-R8 và 61 origin scenario diagnostics; 9.120 interval checks replay PASS. Chưa có practical adequacy criterion có căn cứ, scenario calibration chưa xác nhận, energy score/correlation/full pipeline chưa independent replay.
- **C3b NO-GO cho pilot mở rộng:** engineering smoke một origin NYC (15/05), 8 schedules, được audit; không chạy hindsight oracle. Expansion dừng tại 01/05 do MIP gap `7.6487e-7` vượt gate `1e-8`. Đây là solver gate, không phải evidence candidate thắng/thua.
- **Stage D NO-GO:** May/June đã xem, chưa có kỳ mới chưa xem và freeze trước nhãn. R8 là simulated availability, không phải verified feed receipt.

Báo cáo hiện hành: [`C_STAGE_CLOSURE_20261129_02.md`](C_STAGE_CLOSURE_20261129_02.md).
Manifest run:
`data/benchmarks/alternative_pickup_hotspots/v3/r8_development_20261129_01/manifest.json`.

**Quyết định:** tiếp tục theo hướng đánh giá có kiểm soát, chưa tuyên bố methodological novelty và chưa chạy DETOUR-R/UAS. B1 xác định được câu hỏi có thể bác bỏ; B2/B3 chỉ đạt điều kiện cho khám phá, chưa đạt production point-in-time và stability/scenario calibration.

Câu hỏi ứng viên: trong cùng forecast day-ahead và cùng K, init, hourly cap và daily budget, các scenario residual được xây dựng chỉ từ thông tin hợp lệ trước origin có cải thiện lower-tail realized coverage hoặc giảm constrained regret so với scenario independent và nominal MILP trên một kỳ đánh giá mới chưa xem không? Không giả định câu trả lời là có. Khác biệt dự kiến là bối cảnh lựa chọn danh sách theo dõi hotspot có ràng buộc ổn định, không phải phát minh uncertainty của taxi, correlated scenarios, CVaR hoặc switching constraints.

Điểm gần nhất cần đối chiếu: Miao et al. xây uncertainty set nhu cầu có cấu trúc không gian–thời gian cho taxi NYC và giải robust dispatch (mục II–III, author-hosted IEEE PDF). Biến quyết định là luồng xe với vị trí/số xe, không giống danh sách top-K theo dõi; điều này không tự chứng minh V3 mới. Li et al. dự báo bất định theo vùng–giờ; Zhou et al. sinh scenarios không gian–thời gian ở hệ điện; Cohen et al. xử lý stable top-K; Mandi et al. xử lý risk-sensitive decision-focused training; residual-block scenario đã xuất hiện trong energy scheduling. Xem matrix và read scope. Không khẳng định chưa ai kết hợp mọi thành phần khi chưa có tìm kiếm rộng hơn.

**Gate:**
- B1: PASS ở mức câu hỏi và bounded scoping; NO-GO novelty claim.
- B2: PASS retrospective join và audit keys; NO-GO thực tế point-in-time vì 0 dòng có verified receipt timestamp.
- B3: PASS mô tả F2 theo protocol; NO-GO coi dependence ước lượng đã ổn định hoặc calibrated. Chưa kiểm null/CI cho correlation, heteroscedasticity chính thức, ground-truth rank volatility và drift dài hạn.

Đường đi tiếp: (1) chốt giả định availability bảo thủ có cơ sở và kiểm residual ở từng forecast origin, hoặc lấy chứng cứ feed; (2) thiết kế validation ổn định/correlation và negative controls, so UAS với greedy; (3) nếu dữ liệu đủ, chốt formulation + scenario ablations, prototype nhỏ, brute force; (4) khóa protocol trước holdout mới chưa xem. Nếu không có evidence timing, chỉ nghiên cứu mô phỏng dưới assumption rõ ràng hoặc dừng claim vận hành; không tạo sự chắc chắn giả bằng cách điền timestamp.

## Cập nhật sau chặng C — 29/11/2026

- **C1 PARTIAL:** `C1_FORMULATION.md` khóa information set theo giả định R8, feasible set, bốn nhãn làm việc, objective và cách fail-closed. Coverage-CVaR là ứng viên duy nhất được giữ cho prototype; Regret-CVaR chỉ là comparator synthetic; UAS-SD/UAS-Q chưa được chọn. Algebra/counterexample có test, nhưng chưa có review toán độc lập và không có cơ sở claim novelty.
- **C2 PASS trong phạm vi synthetic:** 25/25 tests pass; pilot `_04` có code/input hashes, solver status/gap, oracle/main time và resource note. Review hiện tại là cùng agent, không phải review toán độc lập. Không chứng minh runtime/hiệu quả trên NYC.
- **C3 PARTIAL cho diagnostic, NO-GO cho policy pilot:** run `_02` trên 26 origin đủ lịch sử theo R8 và 35 cold starts. Interval metrics được replay độc lập 624/624; correlation cross-group của `_01` bị supersede do lỗi lọc giờ. Sau sửa, joint-day group correlation 0,6159–0,6271 so với history 0,5952; đây là diagnostic mô tả, không xác nhận calibration. Daily interval rộng (82.988–85.965), coverage/dependence metrics khác nhau, chưa có scenario acceptance threshold được khóa và May/June đã xem. Vì vậy không chạy risk-aware policy pilot dựa trên scenario ở NYC, kể cả exploratory theo R8.

May/June đã xem và receipt timestamp chưa xác minh; không đánh giá UAS/CVaR policies trên NYC, không dùng những tháng này làm holdout và không chuyển kết quả thành claim vận hành. C3 tiếp theo chỉ được mở sau reviewer toán độc lập, scenario criteria có thể bác bỏ được khóa trước, verified availability hoặc giả định mô phỏng được minh bạch, và một kỳ chưa xem với protocol/config/hash freeze trước khi đọc nhãn. Chi tiết gate và hash ở `CHANG_C_SCENARIO_QUALITY_REPORT.md`, `C_STAGE_REVIEW_20261129_01.md` cùng manifest run.

## Bổ sung 29/11/2026 — gate sau kiểm tra ổn định

`STABILITY_AVAILABILITY_REPORT.md` bổ sung bootstrap và đối chứng phá dependence; do temporal bootstrap có dấu hiệu lệch và chỉ hai tháng, NO-GO kết luận covariance đã ổn định. Giả định R8 đã được kiểm logic trên 61 origin F2; PASS cho inventory mô phỏng, NO-GO xác minh feed receipt. Không có bằng chứng production, không thể gọi B đã xác nhận hoàn toàn. Literature bổ sung vẫn chưa có full text Li/Zhou.

## Bổ sung — rolling R8 và bootstrap diagnosis

`ROLLING_BOOTSTRAP_REPORT.md` ghi phép kiểm AR(1) cho thấy bootstrap temporal cũ và biến thể fixed-center đều có coverage thấp trong fixture, không dùng làm CI xác nhận. Kiểm thử rolling F2 R8 không vi phạm cutoff trong manifest và đã qua fixture no-lookahead; coverage marginal q10–q90 mô tả thấp hơn 80% trong các origin đã xem. GO cho thiết kế validation mô phỏng có điều kiện; NO-GO claim scenario calibrated, feed thực tế, covariance ổn định hoặc novelty.

## Đóng nội bộ chặng C — 29/11/2026

- **C1 PARTIAL:** một AI agent khác đã rà source/code/test trong context riêng, báo cáo không thấy defect cụ thể trong dấu CVaR, weighted tails, normalization, feasible set/oracle và fail-closed. Đây là second-agent review, không phải reviewer toán chuyên môn bên ngoài. Đã thêm Mandi et al. vào `LITERATURE_COMPARISON.csv` theo đúng phạm vi đọc §§3.4–3.7; literature search vẫn bounded và novelty NO-GO.
- **C2 PASS, synthetic only:** suite hiện tại 26/26 pass; thêm regression test α=10⁻⁴ và 10⁻⁶ trên coverage/regret với probabilities không đều và reference vét cạn. Source hashes pilot `_04` khớp. Không có benchmark lớn hoặc NYC policy test.
- **C3a PARTIAL:** protocol `_03`/run `_02` và 624/624 interval replay được provenance-check lại; không có practical acceptance threshold có căn cứ được khóa trước. Không tạo run mới hoặc đặt ngưỡng hậu nghiệm. Decision: `v3/SCENARIO_GATE_DECISION.md`.
- **C3b NO-GO:** không chạy policy pilot vì C3a chưa GO; May/June đã xem và R8 không phải verified feed receipt.
- **Chặng D NO-GO:** chưa có kỳ dữ liệu chưa xem cùng protocol/input/method/config/metric/seed được freeze trước nhãn. Chặng C chỉ đóng nội bộ về các phép kiểm/decisions; xem `v3/C_STAGE_CLOSURE_20261129_01.md`.
