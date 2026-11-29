# Chặng C1 — formulation và lựa chọn ứng viên

**Ngày:** 29/11/2026  
**Trạng thái:** formulation đủ nhất quán để tiếp tục kiểm thử synthetic; **chưa có review toán chuyên môn độc lập và chưa xác lập novelty**. Một engineering policy smoke đã chạy trên NYC dưới protocol R8, nhưng không phải policy pilot hay validation nhiều origin. V2, May/June và các artifact V3 trước đây được giữ nguyên.

## 1. Information set và feasible set

- **Forecast origin:** đầu ngày địa phương; target là các pickup quan sát được theo giờ trong ngày đó. Tập ngày DST không đủ 24 giờ dân sự bị loại theo quy tắc V2. Múi giờ local-naive vẫn là giả định, chưa được provider xác nhận.
- **Information set:** forecast được tạo theo protocol đã lưu và các residual out-of-sample chỉ có nhãn ngày `d` thỏa `d + 8 ngày <= origin`, theo giả định mô phỏng R8. R8 không phải timestamp receipt/feed đã đo. Không đọc nhãn ngày target hay residual chưa đủ tuổi trước khi tạo scenario/schedule. Thiếu feed provenance ngăn diễn giải vận hành.
- **Universe:** cùng 263 Taxi Zone ID hợp lệ cho mọi giờ và mọi policy; ID thiếu/ngoài universe hoặc ô forecast thiếu không được điền 0 mà làm input lỗi. Không loại zone dựa trên nhãn tương lai.
- **Horizon và lựa chọn:** `T=24`, `K=10`, đúng K zone mỗi giờ. `S0` là top-10 forecast tại giờ đầu, hòa điểm ưu tiên zone ID nhỏ hơn. `x[t,z]` chỉ phụ thuộc input được phép tại origin.
- **Stability constraints:** mỗi giờ sau giờ đầu có tối đa `cap=2` zone mới; daily budget `B` là số lần thêm do baseline P2/greedy tạo ra từ cùng forecast, `S0`, cap và giờ trong ngày. B được tính trước khi đọc actual. Churn là số lần thêm zone, không phải số xe.
- **Scenario distribution:** `p_s > 0`, hữu hạn, `sum(p)=1`; equal probabilities là cấu hình diagnostic hiện có, còn test hỗ trợ trọng số không đều. `y_s[t,z] >= 0` là số pickup scenario; `D_s=sum(y_s)` phải dương. Nếu bất kỳ scenario nào có `D_s=0`, từ chối cả input với lỗi rõ ràng; không thay mẫu số bằng 1, không bỏ scenario âm thầm và không đổi NA thành 0.
- **Solver/tie rule:** MILP phải chứng minh status optimal với MIP gap phù hợp cấu hình. Trước hết tối ưu objective chính; trong dung sai objective khai báo, lần lượt tối thiểu tổng additions/churn rồi tối thiểu tổng rank zone được chọn (zone ID nhỏ hơn có rank thấp hơn). Nếu vẫn đồng hạng, solver chọn một lịch còn hòa; lịch đó không phải nghiệm canonical và có thể phụ thuộc phiên bản solver.

## 2. Bốn nhãn làm việc

### UAS-SD — standardized gain

Với cặp swap `i in S`, `j not in S`, dự báo chênh lệch pickup là `d[i,j,t] = mu[j,t] - mu[i,t]`. Residual là `e[z,t]=y[z,t]-mu[z,t]`; độ lệch chuẩn của residual difference `e[j,t]-e[i,t]` ước lượng chỉ từ residual OOS/R8 đủ điều kiện. Điểm sàng lọc là `d / max(sd(e[j]-e[i]), scale_floor)`. Floor và ngưỡng phải được khóa trên development; standardized score không tự là xác suất.

### UAS-Q — gain cộng quantile residual difference

`q[i,j,t] = d[i,j,t] + Q_alpha(e[j,t]-e[i,t])`, với empirical quantile convention, alpha, pooling và sample minimum được khóa trước validation. Chỉ xem cặp có `q>0`; điều đó không bảo đảm realized gain dương hay calibration.

### Quy tắc cặp, nhiều swap, ties và cold start cho cả UAS

Không suy kết quả từng swap từ gain gộp theo giờ. Tại mỗi giờ, liệt kê mọi cặp remove/add hợp lệ từ set hiện tại; xếp điểm giảm dần, hòa điểm theo `(add_zone_id, remove_zone_id)` tăng dần; nhận greedy các cặp không dùng lại zone, điểm dương, tối đa `min(cap, remaining_B)`. Đây là heuristic ghép cặp, không phải nghiệm tối ưu matching. Nếu chưa đủ residual history hoặc residual difference cần thiết bị thiếu, fallback giữ nguyên set (0 swap), ghi cờ cold-start; forecast thiếu/không hữu hạn vẫn là input error. Không học ngưỡng trên May/June để gọi đó là validation độc lập.

**Lựa chọn C1:** không chọn UAS-SD/UAS-Q để triển khai tiếp ở chặng này. Cặp swap và quantile/scale chưa có đánh giá ổn định; V2 thống kê gain gộp không cung cấp nhãn swap. Định nghĩa ở trên chỉ đóng phạm vi cho nghiên cứu sau, không là code/result.

## 3. Scenario-CVaR

Mọi policy scenario dùng cùng feasible set `X` gồm `T,K,S0,cap,B` ở trên. Với decision schedule `x`:

`C_s(x) = sum[t,z] y_s[t,z] x[t,z] / D_s`.

`alpha` là **xác suất phần đuôi**, `0 < alpha <= 1` (ví dụ `alpha=.25` là 25% mass coverage thấp nhất / regret cao nhất), không phải confidence level. `lambda in [0,1]` là trọng số risk; `lambda=0` risk-neutral, `lambda=1` chỉ tối ưu tail criterion. Với discrete, non-uniform `p_s`, CVaR cắt fractional probability mass tại ngưỡng; không lấy trung bình nguyên số scenario khi alpha không trùng cumulative mass.

**Coverage-CVaR:**

`maximize (1-lambda) sum_s p_s C_s(x) + lambda * LCVaR_alpha(C(x))`,

`LCVaR_alpha(C) = max_eta [ eta - (1/alpha) sum_s p_s max(eta-C_s,0) ]`.

**Regret-CVaR:**

`C*_s = max_{u in X} C_s(u)`, `R_s(x)=C*_s-C_s(x)`, rồi

`minimize (1-lambda) sum_s p_s R_s(x) + lambda * UCVaR_alpha(R(x))`,

`UCVaR_alpha(R) = min_eta [ eta + (1/alpha) sum_s p_s max(R_s-eta,0) ]`.

Mỗi oracle scenario giải cùng X và cùng initialization/cap/budget; realized-label hindsight oracle không được dùng làm scenario oracle tại origin. Nếu main/oracle timeout, infeasible, không optimal hoặc gap vượt gate, ghi status/gap/time và dừng claim; không gọi incumbent là optimal. Báo riêng số scenario-oracle calls, số solver subproblem calls, oracle time và main time.

### Các kiểm tra formulation

- Khi `lambda=0`, `sum p_s R_s(x) = sum p_s C*_s - sum p_s C_s(x)`. Vì `C*_s` không phụ thuộc x trên cùng X, minimizing expected regret và maximizing expected scenario coverage có cùng arg-optimal schedules (cho phép ties).
- Tail objectives không tương đương nói chung. Counterexample fixed-feasible-set: hai schedule có coverages `A=(0.4,0.4)`, `B=(1.0,0.0)`, xác suất `(0.5,0.5)`, `alpha=.5`, `lambda=1`; lower-tail coverage chọn A, còn scenario oracles `(1.0,0.4)` tạo regret `A=(0.6,0.0)`, `B=(0.0,0.4)`, upper-tail regret chọn B. C2 kiểm fixture bằng vét cạn và MILP.
- V2 nominal MILP tối đa raw `sum forecast * x`. Mean-scenario coverage tối đa `sum_s p_s [sum forecast/scenario counts covered / D_s]`; do `D_s` thay đổi, ngay cả `lambda=0` hai bài toán có thể khác nghiệm. C2 có fixture counterexample.
- Các đẳng thức trên là đại số cho formulation đã nêu, không phải định lý mới. Stable top-K/switching budget được đối chiếu trong `../LITERATURE_MATRIX.md`; risk-averse decision-focused learning với CVaR regret được ghi trong `LITERATURE_LEDGER.md` và reference 11 của paper. Đây là đối chiếu scoping hữu hạn, không xác lập tương đương đầy đủ với formulation hiện tại. Không claim novelty/superiority.

## 4. Chọn ứng viên và falsifiable hypotheses

**Chỉ chọn Coverage-CVaR** làm ứng viên risk-aware duy nhất có thể tiếp tục prototype; nó không cần một MILP oracle cho mỗi scenario. Regret-CVaR giữ ở vai trò comparator synthetic/formulation vì chi phí tối thiểu là một oracle optimization cho mỗi scenario (thực tế V2 oracle có hai solve-stage) cộng main solve. Pilot 16 scenario cũ đo oracle khoảng 0,204 s và main khoảng 0,413 s cho bài toán tổng hợp nhỏ 6×8, một phiên; không ngoại suy sang NYC hay 100 scenarios. UAS-SD/Q không được chọn do missing per-swap evidence/threshold.

Các giả thuyết để bác bỏ, chưa khóa holdout:

1. Trên scenarios hợp lệ và cùng X, Coverage-CVaR có thể tăng realized lower-tail coverage so với mean-scenario, đổi lại có thể giảm mean coverage hoặc tăng runtime. Bị bác bỏ/không phân định nếu paired evaluation không cho thấy cải thiện ổn định; không chọn alpha/lambda theo May/June.
2. Joint-day resampling có thể bảo toàn phụ thuộc tổng ngày tốt hơn independent sampling. Bị bác bỏ hoặc không xác lập nếu grouped dependence/aggregate diagnostics không nhất quán; đạt một coverage metric không xác nhận calibration.
3. Regret-CVaR có thể chọn lịch khác Coverage-CVaR và giảm upper-tail regret; đó là so sánh exploratory, không mặc định tốt hơn.
4. UAS-SD/Q chỉ có thể so sau khi có per-swap, OOS residual differences, predeclared threshold/matching và cold-start protocol; chưa là giả thuyết đã được thực nghiệm.

## 5. Gate C1

**PARTIAL.** Information set, X, normalization, zero-total, probability, alpha/lambda, objectives, ties, cold-start and failure semantics được đặc tả; weighted CVaR, risk-neutral equivalence, tail-objective counterexample và raw-count/mean-coverage counterexample có fixture kiểm tra được. Chọn một ứng viên cho prototype nhỏ, không mở rộng thành claim phương pháp.

**Còn cần:** review toán chuyên môn độc lập của sign/linearization và gap/tolerance; review literature rộng hơn. C2 code/test đã được rà trong `FORMULATION_SOLVER_REVIEW_20261129_01.md`, nhưng review cùng agent không thay thế external review. Scenario adequacy chưa được chấp nhận, feed receipt chưa xác minh và expansion bị dừng do MIP-gap gate; vì vậy chưa có policy validation nhiều origin trên NYC. Không đánh dấu novelty.
