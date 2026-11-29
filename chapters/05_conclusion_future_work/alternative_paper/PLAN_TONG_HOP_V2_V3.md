# DETOUR — Kế hoạch thống nhất Alternative Paper V2 → V3

**Cập nhật:** 29/11/2026 · **Phạm vi:** hướng nghiên cứu độc lập từ mục 5.4; không thay thế Chương 3–4 hoặc các hướng phát triển hệ thống khác.

**Mục tiêu chung:** dự báo lượt đón ghi nhận theo Taxi Zone và giờ, rồi chọn danh sách top-K cho ngày kế tiếp dưới giới hạn thay đổi. Dùng V2 làm nền thực nghiệm và đối chứng; khảo sát V3 để xác định liệu đặc điểm sai số dự báo có thể dẫn tới một phương pháp ra quyết định có cơ sở toán học và đóng góp rõ ràng hay không. Không mặc định V3 mới hơn hay hiệu quả hơn.

## 1. Vai trò của V2 và V3

| Nội dung | V2 — nền thực nghiệm | V3 — hướng nghiên cứu phương pháp |
|---|---|---|
| Câu hỏi | Đánh đổi coverage và số lần thay vùng; so sánh dự báo và chính sách chọn. | Có thể cải thiện quyết định khi xét cấu trúc sai số và bất định dự báo hay không? Tính khác biệt về phương pháp là gì? |
| Tình trạng | Đã xây dựng và kiểm toán trong phạm vi artifact; bản thảo ở mức review nội bộ. | Mới là đề xuất; chưa có kết quả hay phương pháp được chứng minh. |
| Phương án | Forecast F0–F4; hourly top-K, greedy, lookahead, MILP, hindsight oracle. | Kế thừa đối chứng V2; khảo sát UAS và DETOUR-R nếu dữ liệu và literature ủng hộ. |
| Đánh giá | Coverage, churn, regret/oracle, bootstrap, chẩn đoán solver, audit. | Thêm kiểm tra residual, calibration scenario, lower-tail coverage, downside regret và chi phí tính toán. |
| Sử dụng May/June | Phiên V2 cần đọc đúng lịch sử protocol. | Đều đã xem, chỉ dùng phát triển hoặc khám phá, không phải holdout mới. |

Một storyline: **dữ liệu → dự báo → chọn vùng ổn định → phân tích hạn chế của quyết định → xây dựng và kiểm chứng phương pháp ứng viên**. Forecast F0–F4 đo nhu cầu ghi nhận chứ không đo nhu cầu bị bỏ lỡ. Churn là số vùng thêm vào danh sách giữa giờ, không phải số xe điều động.

## 2. Nền tảng V2 được kế thừa

- Panel zone–giờ, quy tắc zero/missing, audit dữ liệu và quarantine 81 dòng DST. Timezone local-naive là giả định cần xác minh theo nguồn; không điền thiếu thành 0 vô điều kiện.
- Forecast mùa vụ, Poisson GLR và gradient boosting; các phương án greedy, lookahead, nominal MILP và oracle. So constrained policies với cùng tập ứng viên, K, initialization, hourly cap và budget xác định trước từ thông tin có ở forecast origin.
- Giới hạn completion-time: bản May F0/F3/F4 gốc có leakage lag D-1; giữ để truy vết, không dùng như forecast hợp lệ để calibrate V3. Kiểm tra F1/F2 và các phiên khác riêng. June được bổ sung sau khi xem May và chỉnh protocol; không mô tả May và June là hai holdout độc lập được đăng ký trước.
- V2 đã được soát chéo schedule, metric, solver, bootstrap, tài liệu và package ở mức review nội bộ. Lịch oracle gốc không được lưu; oracle replay là bằng chứng tái dựng sau đó. Chưa xác minh completeness upstream hoặc feed sẵn có tại forecast origin. Xem [trạng thái sprint](SPRINT_STATUS.md), [kiểm toán](EVIDENCE_AUDIT.md) và [lịch sử protocol](PROTOCOL_HISTORY.md).
- Không tự chạy lại V2 hoặc ghi đè artifacts khi phát triển V3. Đối chiếu hash và protocol trước khi tái sử dụng.

## 3. Câu hỏi nghiên cứu thống nhất

Các câu hỏi V2 đã được xem dữ liệu và vẫn thuộc phạm vi bản thảo V2; các câu hỏi V3 dưới đây là **dự kiến**, chưa được freeze thành protocol xác nhận.

1. **Forecast–decision:** Khi giữ chính sách và điều kiện đánh giá, sai số dự báo thay đổi liên quan thế nào tới coverage và regret của quyết định?
2. **Stability trade-off:** Giới hạn thay vùng đánh đổi coverage và churn ra sao trên cùng forecast và tập thời gian?
3. **Scheduling:** Với cùng forecast, initialization, cap và budget, lịch cả ngày so với greedy đạt objective dự báo và coverage thực tế như thế nào?
4. **V3 ứng viên:** Nếu residual đủ đáng tin và sẵn có đúng thời điểm, mô hình hóa bất định có cấu trúc có thay đổi lower-tail coverage hay regret so với các baseline tương đương không?

Các câu hỏi đặt ra để có thể nhận cả kết quả âm. Tổng sai số thấp hơn không mặc định dẫn tới coverage tốt hơn; optimum trên forecast không đảm bảo optimum trên dữ liệu thực tế.

## 4. V3: khảo sát dữ liệu trước khi quyết định công thức

Dựng bảng residual mới từ forecast out-of-sample và nhãn tương ứng, có `forecast_id`, hash model, origin, target, zone, prediction, label, label_available_at hoặc giả định tương ứng, residual và quality flag. Chỉ dùng residual có nhãn **thực sự hoặc giả định rõ là đã sẵn có trước origin**; kiểm uniqueness, missing, DST và completion-time. Không dùng in-sample residual để giả làm lỗi forecast độc lập.

Phân tích các đặc tính: bias và heteroscedasticity; tương quan sai số theo không gian và thời gian; persistence của hotspot; margin và rank volatility quanh top-K; predicted gain so với realized gain khi thay vùng; các ngày nominal MILP không cải thiện coverage. Báo số mẫu hữu hiệu, khoảng bất định, phân tích theo block thời gian và hạn chế do nhiều phép so sánh. Nếu residual point-in-time không đủ hoặc dependence không ổn định, dừng hoặc thu hẹp hướng dependence; không ép công thức.

## 5. Hai phương pháp ứng viên

### UAS — Uncertainty-Adaptive Switching

Khảo sát chuẩn hóa độ chênh dự báo bằng độ bất định của chênh lệch trước khi thay vùng. Với sai số cùng thời điểm, `Var(e_j−e_i)=Var(e_j)+Var(e_i)−2Cov(e_i,e_j)`. So với greedy và threshold theo forecast gain, dùng cùng cap/budget/init. Phải quy định cách ghép nhiều swap, tie-break, threshold, fallback và ước lượng covariance từ lịch sử hợp lệ; điểm chuẩn hóa không tự động là xác suất. Đây là heuristic ứng viên.

### DETOUR-R — Spatiotemporal Error-Aware Optimization

Tạo scenario từ forecast và residual lịch sử có nguồn gốc rõ ràng, kiểm tra calibration và mức bảo toàn phụ thuộc không gian–thời gian; phân tích ảnh hưởng của clipping. So phương án tối đa coverage trung bình và phương án có thêm lower-tail CVaR dưới cùng ràng buộc V2. CVaR và stochastic optimization vốn đã tồn tại; đóng góp phương pháp, nếu có, cần xác định sau đối chiếu literature và chứng minh phần thực sự khác biệt.

Với `p_s` tổng bằng 1, `D_s=∑y_s>0` và `C_s(x)=∑y_s x/D_s`, dùng quy ước tail probability `0<α≤1`: `lower_tail_CVaR= max_η {η−(1/α)∑p_s max(η−C_s(x),0)}`. Chỉ là công thức ứng viên; scenario zero-total cần quy tắc đã chốt. Mean coverage theo scenario có thể khác nominal MILP V2 vốn tối đa tổng số chuyến, kể cả khi trọng số risk bằng 0, vì mẫu số scenario khác nhau. Cần tách đối chứng normalization, scenario và risk objective. Quyết định day-ahead chung cho mọi scenario không phải multistage recourse.

Chi tiết assumptions, kiểm toán đầu vào, formulation, so sánh prior art và các điều kiện dừng: [plan nghiên cứu V3](PLAN_V3_METHODOLOGICAL_RESEARCH.md).

## 5.1 Khóa không gian ứng viên

Bốn nhãn làm việc để nhận diện: **UAS-SD** (gain chuẩn hóa theo độ lệch chuẩn), **UAS-Q** (gain cộng quantile residual difference), **DETOUR-RC** (coverage lower-tail CVaR) và **DETOUR-RR** (upper-tail regret CVaR). Đây là các ứng viên chưa xác nhận novelty/hiệu quả; không thêm công thức thứ năm hoặc model forecasting, không mở V4. Chặng C chọn tối đa hai ứng viên dựa trên gate, dữ liệu và chi phí; không buộc tất cả là đóng góp. Bảo toàn V2, hoàn thiện B theo giới hạn feed và calibration, prototype nhỏ và chỉ mở holdout mới sau freeze.

Chi phí DETOUR-RR gồm các lần giải oracle cho từng scenario cộng với solve chính. Pilot cần ghi số scenario, số solve, thời gian riêng oracle và main, trạng thái/gap, cache/trùng lặp và tài nguyên; 100 scenario có thể cần tới 100 oracle nhưng không mặc định số solve thực tế. Benchmark runtime chỉ sau gate synthetic và với quy mô nhỏ; không suy performance từ độ phức tạp lý thuyết.

## 5.2 Bổ sung theo nhận xét — giả thuyết, không phải kết quả

Câu hỏi cụ thể hơn cho V3 là nhận diện trước nguy cơ một **thay đổi danh sách** không có lợi thực tế và kiểm tra lợi ích/rủi ro dưới cùng ngân sách. Hai con số 148/672 và 153/645 là **giờ có gain gộp âm**, không phải từng swap thất bại; không suy trực tiếp precision/recall của UAS. Việc định danh các cặp nhiều swap phải được định nghĩa độc lập nhãn trước, và phân tích ở cả mức tập/giờ lẫn mức cặp nếu khả thi.

**UAS quantile ứng viên:** $G^*_{ij,t}=\hat y_{j,t}-\hat y_{i,t}+Q_\alpha(e_{j,t}-e_{i,t})$, xét đổi khi $G^*>0$ trong giới hạn cho phép. So với standard score, gain-only threshold và greedy; ước lượng phân phối chênh từ residual OOS hợp lệ, báo coverage, sample size, horizon, pooling/shrinkage và selection bias. Chốt cách định nghĩa empirical quantile, α, tie-breaking, multi-swap, cold start, budget và xử lý dữ liệu thiếu trên validation trước khi freeze. Không suy phân vị có bảo đảm nếu chưa kiểm định.

**Regret-CVaR ứng viên:** dùng $R_s(x)=C_s^*-C_s(x)$, $C_s^*=\max_{u\in\mathcal X}C_s(u)$, $\mathcal X$ cố định trước origin, cùng initialization/cap/budget cho mọi scenario; $\alpha$ là xác suất đuôi xấu. Tối thiểu $(1-\lambda)\mathbb E[R]+\lambda\operatorname{CVaR}^{upper}_{\alpha}(R)$. Scenario oracle chỉ dùng dữ liệu scenario được sinh hợp lệ; oracle hindsight dùng nhãn thực tế chỉ cho đánh giá. Báo solver gap của từng oracle, fallback nếu timeout; không coi upper bound chưa chứng minh là optimum. Khi $\lambda=0$ và $C_s^*$ độc lập $x$, expected regret và expected coverage tương đương; xây fixture xác nhận. Với tail risk, dùng counterexample nhỏ để kiểm tra hai mục tiêu không nhất thiết có cùng nghiệm, không tuyên bố luôn khác nhau.

**Gate trước optimizer:** rolling marginal dưới giả định R8 đã được khảo sát nhưng coverage chưa bằng danh nghĩa trong kỳ đã xem; temporal bootstrap có undercoverage trong fixture AR(1). Cần đánh giá joint scenario, ảnh hưởng clipping, leakage, prior art và nguồn theo origin. Không chuyển các ứng viên thành phương pháp hoàn chỉnh hoặc công bố thắng baseline chỉ vì có công thức; uncertainty/CVaR đã có tiền lệ. Review Mandi và nguồn sát hơn, kể cả điều kiện discrete CVaR và ties.

**C1–C3 bổ sung:** (1) tài liệu hóa phân vị, calibration, bias và mẫu hợp lệ theo horizon/zone; (2) tiny fixtures cho đẳng thức gain, quantile, multi-swap, constant forecast, feasible set, risk-neutral equivalence, counterexample tail, α/λ biên, tied scenarios và solver fail; (3) so nominal count, mean scenario coverage, coverage CVaR, regret CVaR và risk-aware baseline trên cùng data/constraints, ước lượng trade-off, runtime, tail regret, uncertainty/calibration; (4) khóa primary metric, practical threshold và multiple-comparison handling trên validation; output mới, không tune holdout. Không triển khai ngay từ plan này.

**Biên tập khi có kết quả:** phân biệt V2 empirical findings, V3 characterization và V3 experimental results; RQ4, abstract và contribution chính thức chỉ cập nhật sau gate C và evidence phù hợp. Nếu V3 không qua gate, giữ empirical paper với kết quả âm hoặc đề xuất, không gắn nhãn methodological contribution.

## 6. Các giai đoạn và cổng quyết định

| Giai đoạn | Công việc | Đầu ra | Điều kiện đi tiếp / dừng |
|---|---|---|---|
| 0. V2 review | Bảo toàn bản thảo, package, audit và blocker. | `SPRINT_STATUS.md`, `FINAL_REVIEW.md`, package V2. | Review nội bộ không đồng nghĩa sẵn sàng nộp. Cập nhật trạng thái nếu phát hiện lỗi có căn cứ. |
| 1. Literature | Đọc stable top-K, switching budget, scenario generation, CVaR, mobility và decision-focused learning; đối chiếu Cohen và các nguồn gần. | Search ledger, prior-art matrix, gap decision cho V3. | Không tìm thấy đóng góp phương pháp cụ thể: dừng claim novelty; vẫn có thể làm empirical study. |
| 2. Data characterization | Kiểm residual PIT và đặc tính dữ liệu ở §4, sử dụng May/June như development/exploratory. | Data contract, manifest, bảng và báo cáo characterization. | Không đủ residual hợp lệ hoặc tín hiệu dependence không ổn định: không tiếp tục DETOUR-R theo giả thuyết hiện tại. |
| 3. Formulation | Chốt bài toán, assumptions, hypotheses có thể bác bỏ, đối chứng và tính chất toán học. | Formulation, hypotheses, protocol. | Không chứng minh được tính chất hoặc không phân biệt được prior art: thu hẹp claim, sửa hoặc bỏ công thức. |
| 4. Prototype/validation | Chỉ sau gate: test synthetic nhỏ, brute force, validation lịch sử, matched baselines, ablations. | Code/test và validation report V3 riêng. | Dừng nếu leakage, sai ràng buộc, solver lỗi hoặc không có calibration; kết quả không thắng vẫn là kết quả hợp lệ. |
| 5. Holdout mới | Freeze protocol, hashes và cấu hình trước khi xem một giai đoạn dữ liệu mới khả dụng, chưa sử dụng. | Forecast, schedules, manifests và báo cáo holdout. | Chưa có dữ liệu chưa xem/đủ chất lượng: báo exploratory; không gắn lại nhãn holdout cho May/June. |
| 6. Paper | Cập nhật claim–evidence, phương pháp, kết quả, limitations, references và reproducibility. | Bản paper và package riêng, có review. | Chỉ kết luận theo evidence; không freeze nộp khi blocker quan trọng còn mở. |

## 7. Thiết kế so sánh khi được phép triển khai

Các constrained policies dùng chung forecast, candidate universe, K, origin, initialization, hourly cap và daily budget khả dụng tại origin. Hourly top-K là đối chứng không hạn chế, ghi rõ khác feasible set. Oracle là hindsight bound cùng constraints; không được dùng label tương lai để ra quyết định.

Baseline tối thiểu: greedy cap, lookahead, nominal MILP V2, mean-scenario MILP và risk-aware chuẩn; thêm UAS và DETOUR-R nếu qua gate. Ablation tách independent/spatial/temporal residual, uncertainty và objective risk; giữ số scenario, seed và budget tương đương. Đánh giá actual coverage, churn, paired regret, lower-tail coverage, downside regret, runtime và solver status/gap. Thử nghiệm trên bài toán nhỏ phải được so brute force; không gọi nghiệm chưa chứng minh là tối ưu.

Trước holdout khóa nguồn forecast, residual window, threshold, α, λ, số scenario, seed, primary comparison và ngưỡng ý nghĩa thực hành. Tính CI ghép cặp theo block thời gian và báo số ngày thực tế cho tail; điều chỉnh hoặc phân biệt phân tích phụ khi có nhiều phép so sánh.

## 8. Nguyên tắc quản lý và đầu ra cuối

- V2 là artifact nền có version; V3 tạo file và run ID riêng, không xóa hay viết đè. Dùng code V2 như baseline sau kiểm tra.
- Các dữ liệu thuộc Silver/HVFHV là các lượt đón ghi nhận; không suy ra unmet demand, điều xe, tác động chính sách hay feed vận hành theo thời gian thực.
- Literature hiện chỉ ở mức tìm kiếm có giới hạn; stable top-K/switching budget đã có nghiên cứu trước. Không claim first/novel hoặc kết quả vượt trội khi chưa có bằng chứng.
- Giữ DST quarantine, không đổi missing thành zero, không dùng future labels/residual và không tuning trên holdout.
- Chỉ chuyển báo cáo chính mục 5.4 từ đề xuất sang kết quả sau khi V3 qua audit; ghi changelog và đường dẫn evidence.

**Đầu ra dự kiến:** một bản tổng quan mục 5.4 thống nhất, bản thảo V2 có thể review, bộ tài liệu V3 gồm gap/data contract/formulation/validation và, nếu có holdout hợp lệ, báo cáo kết quả cùng gói tái lập. Tên paper và mức đóng góp cuối cùng phụ thuộc literature và evidence.

---

# 9. Kế hoạch hoàn thiện có thể thực hiện

**Trạng thái tại ngày cập nhật:** V2 đã có kết quả và review nội bộ, chưa đóng bản nộp; V3 mới là thiết kế; paper chung hiện gồm kết quả V2 và đề xuất V3 chưa kiểm chứng. Không suy ra phần trăm hoàn thành từ số lượng đầu việc: gate phương pháp và dữ liệu có thể làm thay đổi phạm vi cuối.

**Hai điểm kết thúc độc lập:** (A) hoàn tất một bản V2 có thể review/nộp như nghiên cứu thực nghiệm sau khi đáp ứng yêu cầu venue và nêu mọi hạn chế; (B) hoàn tất paper thống nhất có kết quả V3 nếu V3 qua gate và có kỳ đánh giá mới hợp lệ. Nếu V3 không qua gate, đầu ra B là bản V2 kèm hướng phát triển có chứng cứ, không giả lập kết quả V3. Không để tiến độ V3 buộc phải sửa hoặc trì hoãn vô hạn kết luận V2.

Thời lượng dưới đây là **ước lượng ngày công thực làm việc**, không gồm thời gian chờ phát hành dữ liệu mới, phản biện hoặc truy cập full text; một người thực hiện, không cam kết lịch. Có thể thay đổi khi biết số ngày residual hợp lệ, runtime solver và yêu cầu venue.

## 9.1 Chặng A — Đóng nền V2 (ước tính 2–4 ngày công)

### A1. Kiểm tra snapshot và tài liệu sau hợp nhất — 0,5–1 ngày

- Đối chiếu `SPRINT_STATUS.md`, `FINAL_REVIEW.md`, `PROTOCOL_HISTORY.md`, `CLAIM_EVIDENCE.md`, `PAPER_DRAFT.md` với manifest và kết quả lưu; kiểm tra đặc biệt các chỉnh sửa sau package v10.
- Chạy lại table checker, kiểm link, test hiện có và đối chiếu figure/source; lưu lệnh, thời điểm, output và hash dưới một run ID mới. Soát một lượt narrative, caption và abstract, không chỉ bảng số.
- Ghi rõ v10 là snapshot trước hợp nhất, không đại diện paper hiện tại. Không sửa file audit cũ; tạo review record mới khi xác nhận xong.
- **Hoàn thành khi:** mọi lỗi ảnh hưởng claim đã sửa hoặc đánh dấu unavailable; các kiểm tra có output truy được. Nếu số liệu lệch, dừng claim liên quan và truy nguyên trước khi tiếp tục.

### A2. Hoàn thiện phạm vi nghiên cứu và paper V2 — 1–2 ngày

- Duy trì bảng so sánh prior art và search ledger; đọc các nguồn chính có thể truy cập, rà Cohen, stable top-K, hotspot và forecast-to-decision. Ghi phiên bản, trang/mục, query, phạm vi và tiêu chí chọn nguồn.
- Chỉnh contribution về empirical case study theo evidence. Không coi systematic review hoặc thuật toán mới là điều kiện bắt buộc của bản empirical nếu venue không yêu cầu; nếu thiếu nguồn để phân biệt contribution, ghi blocker và thu hẹp claim.
- Rà wording May/June, May F0/F3/F4 leakage, protocol completion, O2 replay, 81 dòng DST, timezone giả định và upstream completeness; không đổi kết quả V2.
- Chọn venue/loại đầu ra nếu đã biết; nếu chưa, tạo bản venue-neutral và checklist yêu cầu còn thiếu. UAS/DETOUR-R được đánh dấu đề xuất, không đưa thành kết quả.
- **Hoàn thành khi:** bản V2 mạch lạc, các claim chính truy được evidence, citations khớp nguồn, giới hạn được trình bày và người review độc lập có thể xem.

### A3. Package V2/review và điểm dừng — 0,5–1 ngày

- Giữ nguyên package v10; tạo package mới có nhãn chính xác là bản nào, ghi SHA-256, danh mục file, version code/input, dependencies và giới hạn thiếu Raw/Silver.
- Giải nén sang thư mục mới, đối chiếu checksum và chạy checks được tài liệu hóa; nếu không làm được, đánh dấu partial kèm nguyên nhân.
- **Gate A:** có thể đóng V2 ở mức nội bộ khi các phép kiểm qua; chỉ gọi sẵn sàng nộp khi venue xác định, requirements và các blocker thiết yếu của venue đã được xử lý. Tính sẵn có feed/timezone có thể giữ là giới hạn rõ ràng nếu phạm vi claim không phụ thuộc vào việc chứng minh chúng.

## 9.2 Chặng B — Literature và residual hợp lệ cho V3 (ước tính 3–6 ngày công)

### B1. Xác định research gap — 1–2 ngày

- Mở rộng tìm kiếm stable selection với switching budget, stochastic/CVaR subset selection, dependent scenarios, demand forecasting và risk-aware decisions; lập ledger có ngày, nguồn, query, lọc, dedup và kết quả.
- Với paper gần, ghi dataset/horizon, objective, dependence, constraints, phương pháp, lý thuyết, baseline và phần đọc trực tiếp. Đối chiếu Cohen, Rockafellar–Uryasev và Mandi; phân biệt training decision-focused với tối ưu scenario sau dự báo.
- Viết `v3/GAP_DECISION.md`: vấn đề đang tìm, điều đã có, khác biệt ứng viên, claim được phép và phần chưa xác minh. Nếu chỉ khác dataset hoặc kết hợp kỹ thuật quen thuộc, giữ nhãn ứng dụng thực nghiệm.
- **Gate B1:** có một câu hỏi cụ thể, có thể bác bỏ và không khẳng định điều prior art đã giải. Không chứng minh được novelty không ngăn phân tích thực nghiệm, nhưng chặn claim methodological novelty.

### B2. Kiểm kê và dựng residual point-in-time — 1–3 ngày

- Lập danh mục forecast theo model/phiên, giai đoạn, origin/target, hash, feature cutoff, nhãn và quy tắc nguồn. Không dùng May F0/F3/F4 có leakage để ước lượng uncertainty hợp lệ; kiểm F1/F2, April và June theo protocol tương ứng.
- Chỉ ghép forecast OOS với nhãn cùng zone–giờ đã đối soát; ghi `label_available_at` khi biết, nếu không ghi giả định và cờ chưa xác minh. Không coi completion time là bằng chứng feed arrival.
- Phân biệt dùng final snapshot để **chấm hồi cứu** và dùng residual cho **quyết định tại origin**: nhãn/residual chỉ được dùng trong scenario nếu sẵn có theo quy tắc đã chốt trước origin đó. Test duplicate key, feature cutoff, ngày thiếu, zone ngoài tập và DST.
- Xuất bảng V3 mới, manifest, số quan sát và số ngày đủ điều kiện theo model; không ghi đè bảng V2. Nếu lịch sử OOS không đủ, đề xuất backtest forecast rolling mới kèm chi phí và sự phụ thuộc; chưa tự chạy huấn luyện lớn.
- **Gate B2:** quyết định “đủ dữ liệu / đủ theo giả định / không đủ” có counts và bằng chứng; nếu không xác định được nguồn/availability thì không calibrate scenario như production-valid.

### B3. Characterization định hướng phương pháp — 1–2 ngày

- Công bố trước phân nhóm, residual window và thống kê dự kiến; phân tích bias, phân tán, tương quan không gian/giờ, persistence, margin quanh top-K, rank volatility và predicted/realized switching gain.
- Đánh giá độ bất định theo block thời gian, số mẫu hữu hiệu, drift và độ ổn định ngoài mẫu; shrink/pool covariance nếu cần, so independent reference. Không chọn cặp zone hay phân nhóm chỉ vì hiệu ứng lớn.
- **Gate B3:** bảng evidence cho từng giả thuyết: ủng hộ / không rõ / không ủng hộ, kèm sai số ước lượng. Nếu dữ liệu không hỗ trợ dependence thì sửa hoặc dừng DETOUR-R; vẫn giữ kết quả âm.

## 9.3 Chặng C — Công thức và kiểm chứng V3 (ước tính 4–9 ngày công, sau gate B)

### C1. Chọn phương pháp và chốt toán học — 1–3 ngày

- Chọn DETOUR-R, UAS, cả hai hoặc không tiếp tục dựa trên B1–B3; mỗi lựa chọn phải ghi lý do và phạm vi đóng góp. UAS là heuristic chuẩn hóa gain; không coi điểm là xác suất khi chưa hiệu chuẩn.
- Đặc tả information set, feasible set, constraints, objective, scenario probabilities, tail-probability α, risk-weight λ, tie-break, zero-total và solver tolerance. Xem riêng normalization mean coverage so với nominal raw-count; λ=0 không mặc định bằng objective V2.
- Rà/kiểm chứng reformulation finite-scenario CVaR, các trường hợp biên và khả thi; chỉ ghi định lý, độ phức tạp hoặc guarantee nếu chứng minh được và phân biệt với tài liệu trước.
- **Gate C1:** formulation và test cases được review độc lập; novelty claim chỉ được mở nếu prior-art matrix và chứng minh cụ thể hỗ trợ. Nếu không, dùng framing thực nghiệm.

### C2. Prototype và test nhỏ — 1–3 ngày

- Thực hiện trong namespace V3 riêng, giữ V2 như reference. Tạo tests enumerating tiny schedules để so objective/brute force, feasibility, K/cap/budget/init, CVaR tails, zero-total, ties, nonnegative scenarios và solver failure.
- Test no-lookahead bằng thay/che nhãn tương lai; residual cutoffs và available-time assumptions; lưu code/input/config hash và seed. Kiểm rằng P2 là feasible khi dùng matched budget và common init.
- **Gate C2:** mọi test logic, thời gian và feasibility bắt buộc PASS; lỗi dừng thí nghiệm, không được gán optimal cho incumbent/time-out. Không yêu cầu phương pháp mới thắng baseline để PASS.

### C3. Validation và ablation — 2–3 ngày

- Khóa trước primary outcome, baselines và số scenario; so greedy, lookahead, nominal MILP, mean-scenario, standard risk-aware và ứng viên khả thi. Tất cả constrained policies cùng K, input forecast, init, cap, budget và giờ đánh giá.
- Cô lập: independent so với spatial/temporal residual; mean so với risk objective cùng scenarios; normalized coverage so với raw counts; UAS với greedy/gain-threshold. Báo clipping, calibration, seed sensitivity và solver diagnostics/runtime.
- Đánh giá paired daily coverage/churn, constrained regret và lower-tail outcome; định nghĩa chính xác cách tính, block CI và xử lý multiple comparisons. Đây là validation/exploratory, không lấy làm holdout.
- **Gate C3:** đầy đủ artifact, baselines và diagnostic, không leakage, CI/tail sample size được báo. Nếu hiệu ứng không rõ hoặc không ổn định, báo không phân định; không tuning theo kỳ test để cứu kết quả.

## 9.4 Chặng D — Đánh giá ngoài mẫu và paper chung (ước tính 2–5 ngày công, chưa tính chờ dữ liệu)

### D1. Chọn và khóa holdout mới — 0,5–1 ngày

- Tìm kỳ chưa xem và đủ dữ liệu; chỉ kiểm tra metadata/tính sẵn có trước freeze, không xem label/outcome để chọn kỳ, feature hay phương pháp. Không mặc định tháng 07 đã có hoặc dùng được.
- Freeze forecast/model, thông tin nguồn và cutoff, hypotheses, comparator, target, primary comparison, α/λ, seed, công thức, xử lý missing, CI và kế hoạch thống kê. Lưu bản protocol và hash trước khi đọc nhãn holdout.
- **Gate D1:** có kỳ mới, chronology và nguồn dữ liệu hợp lệ. Nếu thiếu, ghi `NO-GO independent holdout`; hoàn tất review exploratory mà không đợi vô hạn hoặc trình bày June là holdout V3.

### D2. Đánh giá và audit — 1–2 ngày

- Chỉ chạy sau D1: xuất forecast trước labels; sinh schedule, lưu manifest, scenario provenance, solver status/gap và thời gian; ghép nhãn chấm sau. Không điều chỉnh protocol theo kết quả.
- Đối chiếu schedule/coverage/churn/oracle, tái tính paired CI và claim matrix; báo số observation trong tail, điểm ước lượng, khoảng bất định, mọi thất bại và giới hạn.
- **Gate D2:** checks PASS và bằng chứng traceable; không yêu cầu V3 thắng mới được công bố nội bộ. Sai lệch hoặc missing quan trọng làm dừng claim liên quan.

### D3. Paper thống nhất và release — 1–2 ngày

- Sửa bản thảo theo kết quả thực: V2 empirical results riêng; V3 methodology, tests, results và limits chỉ chuyển từ đề xuất sang đã thực hiện khi có artifact tương ứng. Nếu V3 dừng, giữ đề xuất hoặc nêu kết quả âm; không khẳng định novelty/superiority tự động.
- Cập nhật claim–evidence matrix, references, figures, protocol history, status, changelog, reproducibility và mục 5.4 liên quan; venue format khi biết. Mỗi câu kết luận chính có nguồn và phạm vi.
- Tạo package mới không ghi đè v10, checksum, kiểm giải nén và chạy lại các checks phù hợp. Ghi rõ raw/Silver có được kèm hay không và phần nào không tái lập được.
- **Gate D3:** review độc lập, checklist, test và nguồn đạt mức venue yêu cầu; blocker được xử lý hoặc giới hạn claim tương ứng. Nếu chưa đạt, đánh dấu bản review, không đóng băng bản nộp.

## 9.5 Ưu tiên ngay và phân công gợi ý

| Ưu tiên | Việc | Người/máy phù hợp | Đầu ra |
|---|---|---|---|
| P0 | A1: xác minh bản paper sau hợp nhất và trạng thái v10 | Codex/Copilot trên repo | Audit record mới, danh sách sai lệch nếu có |
| P0 | B1: đối chiếu prior art, xác định gap có thể kiểm chứng | AI hỗ trợ tìm/đọc; người nghiên cứu kiểm tra nguồn | Ledger và gap decision |
| P0 | B2: kiểm forecast, label và availability theo origin | Codex trên artifacts sẵn có | Inventory, PIT data contract, counts và gate |
| P1 | B3: characterization có CI và kết luận âm/dương/không rõ | Codex, sau B2 | Báo cáo dataset |
| P1 | C1–C3: formulation, prototype nhỏ, validation | Người nghiên cứu + Codex, sau gates | Proof/test/validation artifacts |
| P2 | D1–D3: holdout mới, viết paper và release | Khi dữ liệu mới và protocol đủ điều kiện | Paper/package được audit |

Không chạy benchmark Spark lớn, không thay Chương 1–4, không dùng dữ liệu mới làm holdout nếu đã xem, không chỉnh sửa kết quả May/June. Chạy thử hoặc huấn luyện V3 chỉ sau gate liên quan; mọi phiên ghi thư mục/run ID riêng. Kế hoạch này không tự tuyên bố các phase đã hoàn thành.

---

# 10. Lộ trình tiếp theo sau chặng C — cập nhật 29/11/2026

**Cập nhật sau R8 development run `r8_development_20261129_01`:** information set F2-R8, residual history, scenario, one-origin policy smoke và implementation replay riêng đã được thực thi xuyên suốt; đây không phải external audit. C1 vẫn PARTIAL; C2 PASS synthetic với 30/30 tests; C3a PARTIAL; C3b NO-GO cho pilot mở rộng sau khi MIP gap vượt tolerance ở origin đầu. May/June đã xem; R8 là giả định mô phỏng, không phải feed receipt; Stage D vẫn NO-GO. Báo cáo hiện hành: `v3/C_STAGE_CLOSURE_20261129_02.md`. Chi tiết artifact và giới hạn tại run manifest mới.

**Snapshot trước follow-up:** correlation cross-group của run `_01` bị superseded; run `_02` theo protocol `_03` vẫn là evidence cũ hợp lệ trong phạm vi của nó. Không mặc định một kỳ mới hoặc feed vận hành đã tồn tại.

## P0 — Chuẩn hóa và review implementation (0,5–2 ngày công)

1. Đối chiếu protocol `_03`, code `_02`, manifest, hash, metric và paper; giữ run `_01` nguyên vẹn, đánh dấu superseded rõ ở tất cả nơi trích correlation sai. Audit độc lập hiện tại 624/624 phép tính interval; không kéo kết luận này sang correlation hoặc energy score chưa replay.
2. Rà formulation và implementation coverage/regret CVaR: dấu, alpha tail, zero-total, xác suất, normalization, ties, tolerance, solver gap, oracle và feasible set. Đọc `FORMULATION_SOLVER_REVIEW_20261129_01.md`; chỉ gọi review **độc lập** khi có người kiểm tra khác hoặc quy trình thực sự độc lập được nêu rõ, không tự đổi tên self-review.
3. Đối chiếu exhaustive fixtures, no-lookahead và failure handling trên phạm vi cần thiết; lưu mã, lệnh, môi trường và output mới. Không gán tối ưu cho incumbent chưa đạt tiêu chí.

**Đầu ra:** bảng issue/impact/status và audit record mới. **Gate:** lỗi ảnh hưởng validity → dừng claim liên quan, sửa và kiểm lại; nếu chưa có reviewer độc lập, tiếp tục mô phỏng có điều kiện nhưng giữ C1 PARTIAL.

## P1 — Chốt mục đích và kiểm định scenario (1–3 ngày công)

1. Dựa trên `_02`, định nghĩa trước metric và tiêu chí bằng văn bản: marginal coverage, tổng ngày/giờ/nhóm, độ rộng, clipping, energy score, dependence và cold start; dùng cùng forecast/history cho joint-day, independent-cell và zone-shift. Ghi rõ số origin thực và ba seed chỉ là sensitivity, không tạo 78 ngày độc lập.
2. Thiết kế sensitivity có kiểm soát cho residual window, clipping, seed và điều kiện hóa; đánh giá trade-off coverage–width và các controls, không lựa chọn chỉ vì một metric. Chốt ngưỡng thực hành hoặc quy tắc đánh giá trước lần validation phù hợp; chưa có ngưỡng hợp lệ thì báo mô tả, không tự đặt PASS sau khi thấy dữ liệu.
3. Thiết kế đánh giá bất định với phụ thuộc theo ngày và kiểm bằng mô phỏng phù hợp; bootstrap temporal cũ đã under-cover, không dùng lại như CI xác nhận. Mẫu 26 origin có thể không đủ tail; ghi rõ mức bất định, kiểm được hay không và kết quả âm.
4. Quyết định **đạt cho mục đích mô phỏng**, **chỉ thăm dò** hoặc **không đủ**, kèm artifact và lý do. Ngay cả khi mô phỏng đạt cũng chưa chứng minh feed thực hay external validity.

**Đầu ra:** protocol trước chạy, audit table, metrics/manifest mới, `v3/SCENARIO_GATE_DECISION.md`. **Gate:** nếu scenario quality không đủ cho objective, không kết luận V3 hiệu quả; có thể tiếp tục kiểm thử tổng hợp và mô tả V2.

## P2 — Pilot policy thăm dò có ràng buộc (1–3 ngày công nếu P0/P1 cho phép)

- Chọn tối đa hai ứng viên đã khóa; baseline tối thiểu greedy P2, lookahead, nominal MILP và mean-scenario; coverage-CVaR nếu scenario được chấp nhận cho mục đích thăm dò. Regret-CVaR chỉ thử nếu chi phí oracle hợp lý; UAS chỉ khi có định nghĩa ghép cặp, quantile và lịch sử đủ điều kiện. Không thêm model forecasting hoặc công thức mới.
- Các constrained policies dùng cùng forecast, candidate universe, origin, K, init, hourly cap và budget tính từ thông tin hợp lệ tại origin. Hourly top-K là baseline không hạn chế, oracle thực chỉ dùng hậu kiểm. Chốt primary outcome, thời điểm, objective, alpha/lambda, seeds, timeout và failure policy trước từng phiên.
- Chạy pilot nhỏ theo protocol và giữ May/June là exploratory; không biến chúng thành bằng chứng xác nhận. Đo coverage, churn, constrained regret, tail outcomes, calibration, solver status/gap và thời gian main/oracle; lưu lịch, forecast, provenance scenario và output trong run mới.
- Tính lại metrics độc lập từ lịch và nhãn, kiểm feasibility, R8 history, khóa keys; mọi tham số dựa trên dữ liệu đã xem phải được ghi là lựa chọn phát triển. Nếu calibration chưa đạt hoặc input sai, dừng pilot liên quan và ghi nguyên nhân.

**Đầu ra:** protocol pilot, schedule/metrics/solver logs, audit và báo cáo explorer. **Gate:** kết quả thăm dò không phải điều kiện “phải thắng”; nếu kết quả âm hoặc bất định, giữ lại và quyết định thu hẹp nghiên cứu.

## P3 — Đóng protocol cho kỳ chưa xem (1–2 ngày công, chưa gồm thời gian chờ dữ liệu)

- Xác định kỳ dữ liệu thực sự khả dụng và chưa dùng để lựa chọn phương pháp. Có thể kiểm metadata nguồn trước khi freeze; không đọc nhãn hoặc kết quả để lựa chọn kỳ. Không tự mặc định tháng 07 hoặc tháng bất kỳ đã có.
- Ghi phương pháp, input/version, availability, cutoff, K/cap/budget/init, model/scenario, α/λ, seed, primary metric, practical threshold, CI hoặc phương án khi inference không đáng tin, số phép so sánh và failure handling. Freeze protocol/config/code hash trước khi truy cập nhãn để đánh giá.
- **Nhánh mô phỏng:** R8 chỉ là assumption, phải mô tả thời điểm D+8 giả định và kiểm no-lookahead từng origin. **Nhánh vận hành:** cần evidence thực về thời điểm receipt và completeness; completion-time không thay thế receipt.
- Không có kỳ mới đủ điều kiện → NO-GO holdout; bàn giao bản empirical/exploratory, không đổi nhãn May/June.

**Đầu ra:** protocol, freeze manifest và danh sách input/hashes. Chỉ chạy holdout sau khi gate scenario/solver/protocol đạt.

## P4 — Audit, paper và package (1–3 ngày công sau khi có kết quả đủ điều kiện)

- Tính lại kết quả từ schedule/labels, kiểm solver, CI, multiple comparisons và nguồn của từng kết luận; cập nhật `CLAIM_EVIDENCE.md`, `SPRINT_STATUS.md`, changelog và `PAPER_DRAFT.md` theo evidence. Phân biệt V2, V3 exploratory và V3 holdout; không nhận novelty khi chưa được kiểm chứng.
- Đồng bộ mục 5.4 theo kết quả đã audit; các mục khác giữ nguyên. Nếu không đạt gate, paper vẫn có thể trình bày V2 và V3 như hướng nghiên cứu chưa xác nhận.
- Tạo package review mới, giữ v11 như snapshot lịch sử; ghi hash, dependencies, raw/Silver có/không và các giới hạn. Kiểm checksums, links và lệnh phù hợp từ bản giải nén. Chọn venue và review độc lập trước khi nói sẵn sàng nộp.

## Ưu tiên thực hiện ngay

| Thứ tự | Công việc | Có thể làm ngay? |
|---|---|---|
| 1 | P0: rà implementation và provenance của run đã sửa | Có |
| 2 | P1: định nghĩa và kiểm scenario quality theo protocol | Có, trên development đã xem và nhãn exploratory |
| 3 | P2: pilot policy có cùng ràng buộc | Sau gate P0/P1; chỉ mô phỏng nếu dùng R8 |
| 4 | P3: freeze trước kỳ chưa xem | Sau khi xác định được kỳ và protocol; có thể chuẩn bị khung trước |
| 5 | P4: audit, paper, package | Theo evidence có được; không chờ giả định rằng V3 thắng |

Ước lượng là ngày công, không tính chờ dữ liệu, reviewer hoặc full text. Không mở V4, không thêm model forecasting, không chạy benchmark Spark lớn và không ghi đè artifacts đã lưu.

# 11. Kế hoạch đóng chặng C — checklist triển khai

**Cập nhật 29/11/2026.** Đây là checklist chi tiết cho mục 10, không tạo thêm hướng nghiên cứu. Chặng C hoàn tất về quy trình khi các công việc và gate dưới đây có kết quả truy vết, kể cả kết quả âm. C hoàn tất **không mặc định** phương pháp tốt hơn, có novelty hay đủ điều kiện sang holdout.

| Hạng mục | Đã có | Việc còn lại |
|---|---|---|
| C1 | Formulation, self-review, second-agent review đã ghi và đối chiếu prior art bounded. | Reviewer toán chuyên môn độc lập; xử lý bất đồng và giữ giới hạn novelty. |
| C2 | Prototype, synthetic pilot `_04`, 30/30 tests PASS và R8 no-lookahead regressions. | Nếu code đổi, tái chạy suite và lưu run mới; chưa có blocker validity test đã xác nhận. |
| C3 scenario | Protocol `_03`/run `_02`; protocol R8 development mới, 61 origin, 549 rows, 9.120 interval comparisons replayed. | C3a PARTIAL: practical adequacy criterion có căn cứ, replay score/dependence liên quan và data/inference đủ; chưa claim calibrated. |
| C3 policy | Engineering smoke NYC một origin (8 schedules) audit PASS; expansion dừng ở solver gap vượt tolerance. | C3b NO-GO cho pilot mở rộng; giải quyết solver gate bằng protocol có lý do trước kết quả, không nới tolerance hậu nghiệm. |

## C1 — Review độc lập và khóa đối chứng

1. Người review khác tác giả hoặc một quy trình kiểm tra thực sự độc lập đọc `C1_FORMULATION.md`, `scenario_milp.py`, `decision.py`, `FORMULATION_SOLVER_REVIEW_20261129_01.md` và kết quả brute-force. Ghi người/quy trình, phiên bản, input hash, phạm vi đọc và mọi câu hỏi chưa trả lời; self-review tiếp tục ghi là self-review.
2. Kiểm dấu và tuyến tính hóa CVaR, định nghĩa α là tail probability, λ, probabilities, zero-total, cùng feasible set và scenario oracle. Kiểm expected-regret equivalence khi oracle cố định, normalization và counterexample tail; chỉ tuyên bố đúng phạm vi đã chứng minh.
3. Kiểm solver status/gap, absolute tolerance, ties, điều kiện oracle optimal và fallback khi timeout. Issue phải có mức ảnh hưởng đến lịch/kết luận, cách sửa, version và kiểm lại. Không sửa hoặc ghi đè manifest/phiên V2–V3 đã lưu.
4. Đối chiếu Cohen, Miao, Mandi và các nguồn liên quan theo phạm vi đã đọc; full text chưa có thì ghi unknown. Mục tiêu là xác định claim được phép, không bắt buộc phải chứng minh novelty để tiếp tục một nghiên cứu thực nghiệm.

**Đầu ra:** review log và issue matrix có link đến code/protocol/fixture. **PASS:** review độc lập đã thực hiện, lỗi ảnh hưởng claim được xử lý, assumptions được thống nhất. **PARTIAL:** thiếu reviewer hoặc chưa đủ evidence; công việc mô phỏng độc lập vẫn có thể tiếp tục, nhưng không gọi review độc lập là xong. **NO-GO:** phát hiện sai toán/solver làm nghiệm hoặc claim không đáng tin và chưa sửa.

## C2 — Củng cố prototype và reproducibility

1. Chốt phiên bản code, dependencies, seed và config. Đối chiếu 25 tests trong report với bộ test hiện tại; chạy lại khi phiên bản thay đổi hoặc cần xác nhận sau review, lưu log vào run ID mới.
2. Kiểm brute-force với các fixture nhỏ gồm probabilities không đều, tie, α/λ biên, zero-total, thiếu history và các ràng buộc feasible. Kiểm failure injection timeout, non-optimal, oracle gap, no-lookahead và xử lý dữ liệu thiếu; nếu đã có test phù hợp thì dẫn test thay vì viết trùng.
3. Ghi riêng thời gian oracle/main, số scenario, số lần giải, status/gap và tài nguyên ở synthetic pilot. Một lần chạy nhỏ chỉ đo tính khả thi kỹ thuật, không dự đoán runtime NYC hoặc khi scale lên.

**Đầu ra:** test log + synthetic manifest + ma trận test ↔ yêu cầu. **PASS synthetic:** checks phù hợp qua và provenance đủ; test pass không thay review C1 hay xác nhận C3. **NO-GO:** solver/feasibility/no-lookahead sai hoặc không xử lý được failure.

## C3a — Protocol và gate chất lượng scenario

1. Trước lần phân tích mới, tạo protocol version riêng: mục đích, tập development, origin, forecast, history, R8 hoặc evidence receipt, scenario count, seed, controls, metric, xử lý cold start/missing/clipping, và quy tắc quyết định. May/June đã xem chỉ dùng phát triển/thăm dò. Ba seed trên cùng origin là sensitivity, không phải mẫu ngày độc lập.
2. Chọn tiêu chí **trước khi xem kết quả của phiên mới** cùng lý do và mức chịu sai lệch thực hành; bao gồm marginal coverage, coverage + độ rộng tổng ngày/giờ/nhóm, energy score, dependence, clipping và cold start. Không có ngưỡng vận hành đáng tin thì dùng đánh giá mô tả và báo PARTIAL; không tự đặt ngưỡng sau khi xem output để biến NO-GO thành PASS.
3. So joint-day, independent-cell, zone-shift trên cùng input/history/forecast và đối chứng phù hợp; kiểm seed, residual window, clipping và drift. Kiểm replay độc lập correlation/energy nếu cần dùng chúng làm claim; 624/624 hiện tại chỉ áp dụng cho 8 interval metrics đã replay.
4. Dùng đơn vị thống kê là ngày/origin; temporal bootstrap cũ under-cover trong fixture nên không trình bày là CI xác nhận. Đề xuất phương án bất định và kiểm trong simulation phù hợp; nếu 26 origin không đủ cho tail, báo không phân định.
5. Phân biệt **đủ cho pilot mô phỏng exploratory** với **calibration đã xác nhận**. Một metric coverage đẹp hoặc khoảng quá rộng không tự chứng minh scenario hữu ích. Lưu protocol hash, input/code hashes, seeds, manifest, metric, số ngày và negative results.

**Đầu ra:** protocol mới, `SCENARIO_GATE_DECISION.md`, run/audit mới. **GO pilot có điều kiện:** tiêu chí pilot định trước được đáp ứng, tính đúng/no-lookahead/feasibility được kiểm, R8 ghi rõ, chi phí giới hạn. **PARTIAL:** tính được metrics nhưng thiếu tiêu chí hoặc lực mẫu. **NO-GO:** leakage, input lỗi hoặc scenario không phù hợp mục đích đã khóa. Không thay đổi nhãn GO sau khi thấy kết quả.

## C3b — Pilot policy exploratory, chỉ sau C3a

1. Khóa trước tối đa hai ứng viên, baselines, split, origin, metrics và tiêu chí thực hành. So greedy cap, lookahead, nominal MILP và mean-scenario; thêm coverage-CVaR nếu được gate. Nếu dùng UAS cần gain-only threshold, pairing và residual eligibility được chốt. Hourly top-K khác feasible set, oracle dùng nhãn chỉ để chấm hậu kiểm.
2. Tất cả policy constrained dùng cùng forecast, zone universe, K, init, cap, budget có sẵn trước origin và cùng giờ. Sử dụng data May/June dưới R8 chỉ là exploratory; không coi đó là holdout mới hoặc evidence production.
3. Chạy pilot nhỏ, dừng ở timeout/validation failure theo protocol; lưu forecast, scenario provenance, lịch, solver status/gap, số oracle solves, runtime main/oracle, coverage, churn, regret và tail metrics. Không yêu cầu ứng viên thắng.
4. Tái tính độc lập từ schedule/labels; kiểm no-lookahead, same feasible set, rounding, missing, hashes và status. Báo số ngày, sự phụ thuộc, bất định và giới hạn multiple comparisons. Không chọn phương án dựa trên pilot rồi gọi cùng kỳ là xác nhận.

**Đầu ra:** protocol, metrics, schedules, solver logs, audit và `POLICY_PILOT_REPORT.md`. Nếu C3a chưa GO, giữ C3b NO-GO, không ép chạy policy để tạo kết quả.

## Đóng chặng C và bàn giao sang D

- Tạo một bảng tổng hợp C1, C2, C3a, C3b: PASS/PARTIAL/NO-GO; nguồn bằng chứng, ai kiểm, thay đổi và blocker. Cập nhật `SPRINT_STATUS.md`, `GAP_DECISION.md`, `CLAIM_EVIDENCE.md`, `CHANGELOG_SPRINT.md` và paper chỉ khi kết quả đã audit.
- **Đóng C ở mức nội bộ** khi mọi hạng mục được kiểm tra hoặc có quyết định dừng được tài liệu hóa; báo riêng phần PARTIAL/NO-GO. Không gọi policy đã được xác nhận nếu chỉ có pilot hoặc synthetic.
- **GO D:** protocol, code/config/input hashes, nguồn dữ liệu, policy, primary outcome, seed và assumptions được khóa trước khi xem nhãn của kỳ mới; có kỳ dữ liệu đủ điều kiện, solver và scenario phù hợp mục đích, no-lookahead và review cần thiết hoàn thành.
- **NO-GO D:** không có kỳ chưa xem, thiếu validity cần thiết hoặc chưa khóa protocol. Vẫn có thể hoàn thiện V2 empirical paper và báo V3 như nghiên cứu thăm dò. Nếu nghiên cứu theo R8 thì mô tả rõ giả định; receipt/completeness cần bằng chứng riêng cho claim vận hành.

**Trạng thái thực hiện:** protocol và run R8 development mới đã tạo; issue matrix, scenario diagnostics, one-origin smoke và implementation replay riêng được tổng hợp trong `v3/C_STAGE_CLOSURE_20261129_02.md` (không phải external audit). Expansion đã dừng theo solver gate, không có pilot C3b nhiều origin. Việc tiếp theo là giải quyết blocker solver theo protocol mới nếu có căn cứ, giữ C1/C3a PARTIAL và không mở Stage D trước khi có kỳ chưa xem. Không chạy benchmark Spark lớn, không mở V4, không bổ sung forecasting model hoặc công thức thứ năm.

### Trạng thái kỹ thuật bổ sung C3b (29/11)
Origin 01/05 đã được replay với objective scale 1000 và có 8 schedule; audit khả thi đạt cho 7 policy constrained. Chưa coi gate mở rộng đạt: thiếu lưu đủ certificate các stage thành công và nominal/oracle V2 có tie-break trước kiểm gap của caller. Cần wrapper V3 riêng, test và replay có diagnostics đầy đủ; giữ calibration và holdout NO-GO. Xem `v3/C_STAGE_CLOSURE_20261129_02.md`.

**Trạng thái C3b mới hơn:** Replay 03 cùng hai origin 11/05 và 21/05 đã hoàn tất sau khi bổ sung kiểm certificate trước tie-break trong mã riêng V3; 21/21 constrained schedules khả thi. Báo exploratory, regret NA và C3a chưa calibrated; C3b PARTIAL, không mở D. Chi tiết và artifact ở cuối `v3/C_STAGE_CLOSURE_20261129_02.md`.

**Bước tiếp theo sau chẩn đoán C3a (30/11):** [Run chấm chênh lệch quanh Top-K](v3/SCENARIO_GATE_DECISION.md#protocol-chấm-chênh-lệch-nhu-cầu-quanh-top-k--30112026) chưa cho lý do ưu tiên joint-day theo điểm chính. Giữ independent-cell làm đối chứng; trước kỳ chưa xem, chốt mức cải thiện có ý nghĩa cho CRPS chênh lệch, giới hạn bao phủ/độ rộng của tổng ngày và phương án bất định theo ngày. Không mở thêm pilot policy để giải quyết câu hỏi scenario. Nếu giữ regret trong phạm vi nghiên cứu, hindsight oracle có thể được kiểm riêng trên hai lịch pilot đã có; vẫn cần cùng feasible set và certificate.

### 30/11 — draft scenario decision và hindsight oracle hai ngày

Protocol hiện hành ở `v3/SCENARIO_GATE_DECISION.md`: independent-cell đối chứng, joint-day ứng viên, CRPS chênh hạng 8–10/11–13 theo ngày; coverage và width tổng ngày báo riêng. Chưa có cơ sở ngưỡng thực hành/width, nên DRAFT; không đọc holdout. Hindsight oracle trên hai lịch 11/05, 21/05 có certificate và regret của 7 policy constrained, lưu `r8_hindsight_oracle_20261130_01`; hourly top-K khác feasible set được loại. Hai ngày chỉ mô tả, không chọn policy; C3a/C3b PARTIAL, D NO-GO.

## 12. Chặng D — inventory và protocol trước nhãn, DRAFT 30/11

**Quyết định: NO-GO.** Không có kỳ mới được xác minh chưa xem, chưa có ngưỡng scenario có căn cứ hoặc review toán độc lập. Không tạo freeze manifest chính thức và không mở/chấm nhãn kỳ mới trong lượt này. Bảng dưới chỉ dựa trên tên file trong `data/raw/`, manifest và [lịch sử protocol](PROTOCOL_HISTORY.md), không đọc nhãn kỳ ứng viên.

| Kỳ | Metadata nguồn trong repo | Lịch sử sử dụng được ghi | Điều kiện kỳ chưa xem cho V3 |
|---|---|---|---|
| 01/2026 | Raw tháng 01, Silver/panel Jan–May | Pilot V2 và dữ liệu phát triển/training | Không đủ: đã dùng. |
| 02–03/2026 | Raw tháng 02–03, Silver/panel Jan–May | Phát triển/training V2, history R8 V3 | Không đủ: đã dùng; 08/03 thiếu giờ DST theo quy tắc panel. |
| 04/2026 | Raw tháng 04, Silver/panel Jan–May | Validation chọn forecast; ablation hậu kiểm sau June | Không đủ: nhãn đã dùng. |
| 05/2026 | Raw tháng 05, Silver/panel Jan–May | V2 đánh giá đầu; V3 development/diagnostics/policy | Không đủ: đã xem. |
| 06/2026 | Raw tháng 06, June panel/manifest | V2 đánh giá sau sửa D−1 và sau xem May; V3 development | Không đủ cho holdout V3; không phải protocol đăng ký trước toàn nghiên cứu. |
| Sau 06/2026 | Không thấy file `fhvhv_tripdata_2026-07` đến `2026-12` trong `data/raw/` khi liệt kê tên | Chưa có manifest sử dụng trong hồ sơ đã rà; tính khả dụng, provenance và lịch sử xem ở ngoài repo **chưa xác minh** | Không kỳ nào được xác nhận; cần metadata nguồn, kiểm tra lịch sử thực tế với tác giả trước khi chọn. Không khẳng định dữ liệu không tồn tại ở nơi khác. |

### Khung protocol trước nhãn — chưa freeze

1. **Kỳ/origin:** chọn kỳ thật sự sẵn có và xác minh chưa xem theo lịch sử tác giả; chỉ dùng metadata trước freeze. Ghi danh sách ngày đủ 24 giờ × 263 zone và quy trình xác định eligibility không dùng nhãn kỳ đánh giá. Đối với ngày target, chỉ phát hiện thiếu target sau khi freeze và ghi loại theo rule; không chọn ngày theo outcome. DST, ngày thiếu giờ, cold start, thiếu forecast/residual, duplicate hoặc input không hợp lệ được ghi lý do; không điền zero thay missing, không impute bí mật.
2. **Availability:** trên nhánh mô phỏng R8, forecast F2-R8 dùng D−14/21/28/35 và residual history chỉ dùng nhãn d với d+8≤D; giả định này không phải receipt feed. Mọi feature/snapshot, kể cả OD, init/budget, phải có trước origin. Nếu muốn claim vận hành, cần timestamp receipt/completeness được xác minh riêng; chưa có thì chỉ báo mô phỏng.
3. **Scenario:** candidate joint-day và baseline independent-cell, cùng F2-R8, 28 residual days, 100 scenario và 3 seed root 20261129/20261209/20261219 cộng index origin được cố định trước; clip âm về zero, log clipping, history và failures. Chọn 9 cặp forecast-ranked 8–10 × 11–13 theo giờ với tie ID trước nhãn. Primary là CRPS chênh pickup/cặp-giờ, trung bình các cặp–giờ và seed trong ngày, paired joint-minus-independent theo ngày. Secondary là daily-total q10–q90 coverage và width, báo riêng.
4. **Policy:** đây là gate khác, không suy từ scenario CRPS. Trước kỳ mới phải khóa có chạy hay không; ứng viên coverage-CVaR và baseline mean-scenario/greedy/nominal, `K=10`, init forecast top-10 giờ đầu, hourly additions cap=2, budget số additions của greedy từ forecast, horizon 24; alpha=0,2, lambda=0,5 là cấu hình development **đề xuất chưa freeze**, cần quyết định trước. Scenario count/seed của policy và các đối chứng cần được xác định trước; 20 trong pilot không tự áp thành protocol xác nhận. Hourly top-10 và hindsight oracle chỉ làm mốc tách biệt, không gộp feasible set.
5. **Solver và lỗi:** version/code hash và options, absolute/relative bound acceptance, objective scale, tie-break, tối đa runtime, số origin và failure/stop rules phải khóa trước; feasibility và objective recompute độc lập sau giải. Timeout, infeasible, missing/nonfinite certificate hoặc vi phạm ràng buộc để NA và báo failure rate, không tự retry hoặc nới tolerance theo kết quả. Không gán oracle regret nếu không có chứng chỉ cùng feasible set.
6. **Đơn vị bất định và threshold:** ngày là đơn vị so sánh paired; seed, zone và task không độc lập. Báo số ngày đủ/thiếu, phân bố paired; một CI temporal phải được kiểm bằng simulation phù hợp trước khi freeze, bootstrap cũ under-cover không dùng làm bằng chứng xác nhận. Cần người ra quyết định xác định mức pickup/cặp-giờ quan trọng, giới hạn daily coverage/width, policy improvement và churn/cost tolerance; các giá trị này chưa có, không suy từ +0,139 của May/June. Không tuyên bố PASS nếu thiếu ngưỡng/độ bất định hoặc quá ít ngày.
7. **Điều kiện freeze chính thức:** kỳ đủ điều kiện được xác minh và chưa đọc nhãn; nhận diện source/inputs và hashes, code/config/solver/version hashes, time, eligibility, methods, seeds, primary/secondary metrics, thresholds/CI/failure rules, lưu manifest trước khi chấm. Đồng thời review toán chuyên môn và scenario gate phù hợp mục tiêu; hiện các mục này chưa đạt, nên không tạo manifest.
