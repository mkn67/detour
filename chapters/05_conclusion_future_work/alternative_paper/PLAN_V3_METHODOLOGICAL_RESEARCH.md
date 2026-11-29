# DETOUR Alternative Paper V3 — Kế hoạch nghiên cứu phương pháp

**Ngày rà:** 29/11/2026 · **Trạng thái:** thiết kế, chưa chạy V3. Kế thừa V2, không tuyên bố phương pháp mới hoặc ưu việt. Bài toán chính là chọn K vùng pickup cho 24 giờ ngày kế tiếp, kiểm soát thay đổi danh sách; không suy diễn thành điều xe, giảm thời gian chờ hoặc tiết kiệm chi phí.

## 0. Quyết định phạm vi và trạng thái V2

V2 đã đến mức **review nội bộ**, chưa freeze nộp: xem `SPRINT_STATUS.md`, `FINAL_REVIEW.md`, `release/DETOUR_5_4_REVIEW_20261129_v10.zip`. Copilot đã ghi lại các kiểm tra và blocker. Literature là scoping có giới hạn, timezone/độ đầy đủ upstream và feed theo origin chưa xác minh; original oracle schedules không lưu, hiện chỉ có replay. June được đánh giá sau khi xem May và sửa protocol; không gọi May/June là hai holdout độc lập. Không sửa lại hay chạy lại V2 chỉ để đóng V3.

V3 tiếp tục lộ trình dataset characterization → xác định hạn chế toán học → formulation → kiểm chứng → đánh giá. UAS và DETOUR-R chỉ là ứng viên; kết quả phase trước quyết định có tiếp tục hay không. Mọi file V3 mới trong `alternative_paper/v3/` và `data/benchmarks/alternative_pickup_hotspots/v3/<run_id>/`, không sửa V2, artifacts hay benchmark Spark. Plan này không phê duyệt việc thay mô hình hoặc chạy thí nghiệm; các phase cần được thực hiện có gate.

## 1. Kiểm kê artifact và tính khả thi

Đường dẫn dữ liệu bên dưới tương đối với `data/benchmarks/alternative_pickup_hotspots/`; cần đối chiếu hash với `scripts/chapter_05/alternative_paper/experiment_manifest.json` trước khi sử dụng.

| Thành phần | Artifact/code đã thấy | Tái dùng và giới hạn |
|---|---|---|
| Panel & QA | `panel_audit_20261129_03/panel_snapshot_classified.parquet`, `june_panel_20261129_01/panel.parquet` | Nhãn snapshot để phân tích hồi cứu; kiểm quality flag, zone, calendar và completeness. Bảo toàn quarantine 81 dòng DST. |
| Forecast April | `validation_20261129_02/april_predictions_no_labels.parquet` | Có origin, target time, zone, feature_max_timestamp và F0–F4; phải kiểm protocol/availability theo từng forecast trước khi dùng làm residual history. |
| Forecast May | `may_forecast_20261129_01/may_forecasts_no_labels.parquet` | F0/F3/F4 bản gốc có leakage completion-time; chỉ dùng lịch sử đã gắn nhãn lỗi, không làm calibration point-in-time hay bằng chứng chính. Kiểm riêng F1/F2 trước dùng. |
| Forecast June | `june_forecast_20261129_01/forecasts_no_labels.parquet`, `june_f4_forecast_20261129_01/forecasts_no_labels.parquet`; audit `june_forecast_audit_20261129_01/` | Có forecast + origin/target/zone. Tháng 06 dùng exploratory V3; khớp labels chưa tự chứng minh nhãn được nhận tại origin. |
| Availability | `completion_audit_20261129_01/available_previous_day_counts.parquet`, `june_panel_20261129_01/availability.parquet`; `features_available.py` | Completion correction giải quyết một phần leakage; thời điểm feed đến upstream vẫn là giả định. |
| Lịch và đánh giá | `may_backtest_20261129_01/`, `june_evaluation_20261129_01/`, `june_f4_evaluation_20261129_01/` gồm schedules, daily metrics, solver diagnostics | Có thể phân tích theo ngày/chính sách; O2 lịch gốc thiếu, replay `oracle_replay_audit_20261129_01/` là artifact mới. Phải dùng cùng feasible set. |
| Tối ưu và test | `scripts/chapter_05/alternative_paper/decision.py`, `test_alternative.py` | SciPy MILP dùng ma trận điểm time×zone, K/cap/budget/init và lexicographic solve; objective scenario/CVaR chưa có, không sửa trực tiếp V2. |
| Residual | Không xác nhận có bảng residual point-in-time riêng. Forecast và label có thể ghép theo origin/target/zone | Dựng mới trong V3 kèm provenance, model/version, thời điểm label available; không dùng sai số in-sample làm sai số out-of-sample. Chỉ calibration khi mỗi residual khả dụng trước origin. |

Kiểm kê trên là đọc schema, danh mục và audit hiện có; chưa xác nhận tất cả hash lại hoặc xác minh tất cả residual khả dụng. Kích thước mẫu và tính ổn định của covariance chưa được đo. Không kết luận khả thi thống kê chỉ vì dữ liệu tồn tại.

## 2. Phân tích tiền lệ và ranh giới novelty

- Cohen, Cormode, Duffield, Lund, *On the Tradeoff between Stability and Fit*: stable top-K và total switching budget đã được nghiên cứu. https://arxiv.org/abs/1302.2137
- Rockafellar & Uryasev, *Optimization of Conditional Value-at-Risk*: CVaR và biến đổi tối ưu là nền tảng đã có. https://doi.org/10.21314/JOR.2000.038
- Mandi et al., *Risk-Averse Decision-Focused Learning: Minimizing CVaR of Regret* (preprint 2026): CVaR của regret và decision-focused learning đã có; tác giả huấn luyện predictor với risk-sensitive loss, khác ứng viên stochastic optimization lúc ra quyết định. Cần đọc toàn văn và cập nhật so sánh, không suy ra novelty vì khác dataset. https://arxiv.org/abs/2611.19575
- Elmachtoub & Grigas, *Smart Predict-then-Optimize*: https://doi.org/10.1287/mnsc.2020.3922 . V3 dùng dự báo rồi tối ưu, không phải decision-focused training nếu không thật sự huấn luyện predictor theo decision loss.

Đây là rà soát định hướng, không phải systematic review. Phase 0 phải bổ sung stochastic stable top-K, scenario generation có phụ thuộc không gian/thời gian, mobility và uncertainty-aware switching; tìm các công trình kết hợp gần nhất. Chỉ cho phép claim toán học cụ thể sau khi nêu được định lý/thuật toán/điều kiện và so sánh văn bản gốc. Nếu chỉ kết hợp CVaR với residual blocks thông thường, định vị là empirical application, chưa gọi methodological novelty.

## 3. Đánh giá ứng viên và giả định cần sửa

### 3.1 UAS — mức khả thi: prototype có điều kiện

`G=(μ_j−μ_i)/(σ_Δ+ε)` là standardized forecast difference, không phải xác suất thắng nếu chưa có giả định phân phối/calibration. Với residual e=y−μ, `Var(e_j−e_i)=Var(e_j)+Var(e_i)−2Cov(e_i,e_j)` theo cùng target, forecast horizon và information set; μ bias, mẫu ít, sai số không stationary hoặc variance gần 0 làm G không đáng tin. Ước lượng full covariance 263×263 từ vài chục ngày dễ không ổn định; thử shrinkage/pooled conditioning theo nhóm đã định trước và so independent baseline. Ước lượng chỉ từ residual OOS có label hoàn tất và sẵn có trước origin; τ/ε chọn trên validation V3, không dùng holdout. Cần định nghĩa rõ pairing nhiều swap, tie-break, budget theo thời gian và common init. So cả greedy đơn giản, threshold dựa gain thuần và uncertainty-aware với cùng feasible set. UAS có thể bỏ nếu uncertainty không calibrated hoặc không làm rõ vấn đề.

### 3.2 DETOUR-R — mức khả thi: MILP có thể biểu diễn; chất lượng kịch bản chưa xác định

Scenario `max(0, μ+e)` có thể lệch kỳ vọng, méo variance/covariance và tạo mass ở 0; cần kiểm tra tỷ lệ clipping, calibration, dependence và so alternative không clipping bừa. Residual block vector toàn zone/ngày bảo toàn cấu trúc đồng thời bên trong block nhưng không tự bảo toàn phụ thuộc giữa các block; mẫu ít và drift là rủi ro. Scenario chỉ lấy từ ngày đã có nhãn trước origin; dùng rolling/expanding OOS và quy tắc availability bảo thủ. Một bài toán **day-ahead quyết định chung cho mọi scenario** là stochastic single-decision, không phải multistage recourse.

Với scenario s có trọng số `p_s≥0`, tổng 1 và `D_s=∑_{t,z} y_szt>0` cố định theo scenario, `C_s(x)=∑y_szt x_zt/D_s` tuyến tính theo x. Scenario zero total phải có quy tắc xử lý báo cáo từ trước, không chia 0. Khi `α` là xác suất phần đuôi thấp, `0<α≤1`, lower-tail CVaR reward có dạng `max_η [η − (1/α)∑p_s max(η−C_s(x),0)]`. Đưa `u_s≥η−C_s(x), u_s≥0` vào MILP với objective `(1−λ)∑p_s C_s(x)+λ[η−(1/α)∑p_s u_s]`, `0≤λ≤1`. Nếu α là confidence level thì dùng `1/(1−α)` và quy ước khác; không trộn. Baseline nominal V2 tối đa tổng counts, trong khi mean scenario coverage cân theo `1/D_s`; ngay cả λ=0 hai objective có thể khác. Vì vậy thêm đối chứng mean-coverage scenario và mean-count nominal, báo riêng hiệu ứng normalization, risk và scenario. Có thể thêm lexicographic churn như V2 sau khi giải primary chứng minh tối ưu và ghi tolerance.

Tối ưu predicted CVaR không đảm bảo realized coverage/tail tốt hơn. Lower-tail coverage nhạy tổng demand; cân nhắc downside regret với oracle cùng cap/budget/init và cùng mẫu, đo từng ngày, không dùng oracle để đưa ra quyết định. Benchmark thực nghiệm không có guarantee tổng quát. Solver time limit/gap, trạng thái optimal, bound, infeasible, số scenarios, seed phải lưu; incumbent không gọi optimal.

### 3.3 Công bằng và đóng góp

Các phương án constrained cùng forecast, K, tập zone, giờ, initialization, cap và **budget cố định trước từ thông tin trước origin** hoặc budget của cùng một greedy tham chiếu được tính từ forecast trước khi so sánh. Nếu cho mỗi phương án tự chọn budget sẽ không còn matched. Hourly Top-K là đối chứng unconstrained và phải ghi khác feasible set. Oracle hindsight dùng actual nhưng cùng init/cap/budget, chỉ là upper bound hồi cứu. Không gọi improvement là nguyên nhân riêng của spatial dependence nếu các yếu tố khác thay đổi.

## 4. Roadmap, deliverables và gates

### Phase 0 — Literature & research-gap audit

Công việc: lập search ledger có ngày, nguồn, query, điều kiện chọn/loại, version; đọc primary papers về stable top-K, risk-aware subset/multiperiod optimization, residual-dependent scenarios, CVaR và mobility. Tạo matrix thiết kế, assumptions, proofs, baselines, experiment, khác biệt; điều tra đặc biệt Cohen và công trình 2026 về risk-sensitive DFL.

Đầu ra: `v3/LITERATURE_LEDGER.md`, `v3/PRIOR_ART_MATRIX.csv`, `v3/GAP_DECISION.md`. PASS khi có nguồn gốc cho claim và nêu ≥1 câu hỏi falsifiable; không yêu cầu chứng minh novelty toàn cầu. **NO-GO novelty** nếu chưa phân biệt được với tiền lệ; có thể tiếp tục empirical study với nhãn phù hợp.

### Phase 1 — Characterization, không tuning holdout

Trước chạy: chốt dates/folds, forecast sources và nhãn available, ước lượng mẫu, exclusions. May/June exploratory, không dùng holdout V3. Dựng residual table có `forecast_id, model_hash, origin, target, zone, prediction, final_label, label_available_at/assumption, residual, quality_flag`; test uniqueness, join completeness, no lookahead và availability. Không dùng May F0/F3/F4 gốc làm valid residual history. Nếu không có nhãn/forecast PIT đủ thì dừng nhánh uncertainty cho đến khi tạo lịch sử OOS hợp lệ; không lấp bằng in-sample.

Phân tích bằng paired daily blocks và CI, báo mẫu hữu hiệu: bias, dispersion theo horizon/zone/giờ; tương quan residual theo không gian và lag giờ, với shrinkage và so null/permutation theo block; hotspot persistence, rank boundary margins/volatility; predicted switching gain đối chiếu realized gain; P4–P2 ngày nominal thất bại, kèm temporal/borough strata chỉ mang tính exploratory. Phân biệt tương quan residual với tương quan volume và loại xu hướng lịch; không kiểm hàng chục nghìn cặp rồi chọn p-value đẹp.

Đầu ra: `v3/DATA_CONTRACT.md`, `v3/CHARACTERIZATION.md`, manifest/hashes và bảng tổng hợp V3. PASS khi nguồn và cutoff kiểm được, các ước lượng đủ dữ liệu và uncertainty được báo. **NO-GO** nếu residual không PIT, spatial/temporal signals quá bất ổn, hoặc kết quả không ủng hộ dependence theo tiêu chí đã công bố; chọn UAS, empirical V2 hoặc dừng, không ép DETOUR-R.

### Phase 2 — Formulation và lý thuyết

Định nghĩa instance, information set, X, constraints, metric và objective; xác định chính xác hạn chế nominal mà phase 1 hỗ trợ. Viết CVaR convention, scenario zero-total, normalization, stochastic objective và tie-breaking. Chứng minh reformulation tương đương với lower-tail CVaR trên hữu hạn scenarios, feasibility, trường hợp λ=0 và trường hợp tất cả scenarios giống nhau; nêu điều kiện để suy về nominal count (ví dụ cùng denominator/đồng nhất). Không khẳng định complexity NP-hard hay bound mới khi chưa chứng minh; tách fact từ conjecture. Chọn giả thuyết phân biệt data-aware scenario với independent scenario trong cùng objective, và risk objective với cùng scenarios. Định trước chi phí sai lệch, CI và mức ý nghĩa thực hành thay vì chọn theo holdout.

Đầu ra: `v3/FORMULATION.md`, `v3/HYPOTHESES.md`, `v3/EXPERIMENT_PROTOCOL.md`. PASS khi có khả năng bác bỏ, toán học và đối chứng được peer review; **NO-GO methodological claim** nếu không tìm được novelty cụ thể, vẫn có thể giữ hướng đánh giá thực nghiệm.

### Phase 3 — Prototype và validation có kiểm soát

Chỉ sau gate: code mới riêng V3, reuse V2 qua import read-only. Synthetic tiny: enumerate lịch feasible xác nhận optimality, CVaR phân phối rời rạc/ties, α/λ endpoints, scenario zero, no lookahead, common init/cap/budget, matched oracle và solver failure; kiểm invariance/monotonicity chỉ khi đúng giả định. So IID residual vs block spatial-temporal cùng scenario count/probability/generator; so λ=0 và λ>0 cùng scenarios; so normalized mean coverage với nominal raw count. Tách ablation spatial, temporal, uncertainty, objective; bootstrap seeds ngoài lựa chọn. Cấu hình threshold, confidence convention, S, residual window và thời hạn tính toán freeze bằng validation trước holdout. Không so phương pháp bằng số lần thay khác budget rồi kết luận fairness.

Đầu ra: V3 code/test, `v3/VALIDATION_REPORT.md`, run manifest, seed, hash input/code, time/gap/status, bảng daily outcomes. PASS: test logic/causal toàn bộ, feasibility, đủ baseline, CI/uncertainty, CVaR scenario calibration và runtime được báo; **NO-GO** nếu failure, thiếu nhãn PIT, performance phụ thuộc seed hoặc chỉ có gain trên chính scenario optimizer. Kết quả âm vẫn hợp lệ; không yêu cầu thắng làm điều kiện ghi báo cáo.

### Phase 4 — Holdout độc lập

May/June đã xem nên chỉ exploratory. Một giai đoạn sau June chỉ dùng làm holdout nếu có nguồn dữ liệu thực sự khả dụng, chất lượng đủ, chưa xem nhãn hay phân tích, freeze protocol/hash/time trước khi truy cập kết quả; không mặc định tháng 07 sẵn có. Chọn interval sau khi xác nhận điều kiện sẵn có, ghi riêng giả định feed và timezone. Freeze thứ tự metrics, baseline, selection, inference, ablations, missing-data, early stop và bounded exploratory phân tích. Dùng paired daily/contiguous block resampling với độ dài khai báo, báo sensitivity, số ngày và multiple comparisons; tail metrics có ít ngày nên kèm số observation và khoảng bất định, không tạo ấn tượng chính xác giả.

Đầu ra: freeze manifest, forecast/schedule/hashes riêng, diagnostics, holdout report. PASS khi niên đại và integrity được ghi, không sửa cấu hình sau khi xem; nếu không có giai đoạn chưa xem, **NO-GO independent holdout** và chỉ báo exploratory, không đổi tên June thành holdout mới.

### Phase 5 — Paper consolidation

Claim–evidence matrix tách định lý được chứng minh, empirics và giả định. Đối chiếu trực tiếp prior art; điều chỉnh tên contribution theo evidence. Viết phương pháp, giới hạn observed pickups, feed availability, solver và generalization; công bố cả negative results. Đóng gói script, tests, config, forecasts, scenario provenance, versioned manifests và hướng dẫn; raw data theo điều kiện sử dụng. PASS khi mọi claim chính truy được evidence, phương pháp có thể tái lập trong phạm vi cho phép, review độc lập xong và blockers được ghi; nếu chưa, bản review không phải paper sẵn nộp.

## 5. Thứ tự bước tiếp theo

1. Giữ nguyên package V2 và đối chiếu tình trạng Copilot với `FINAL_REVIEW.md`; chưa gọi paper sẵn nộp.
2. Sau khi thống nhất triển khai, thực hiện Phase 0 và kiểm kê PIT của Phase 1; chỉ tạo artifact V3 mới.
3. Quyết định tiếp DETOUR-R, thử UAS hoặc giữ empirical study sau kết quả characterization. Không xem holdout mới để chọn công thức.

V3 có thể đem lại kết quả nghiên cứu đáng giá ngay cả khi không tìm được phương pháp mới hoặc phương pháp risk-aware không vượt baseline. Mục tiêu là kết luận đúng với thiết kế và bằng chứng, không đảm bảo publication.
