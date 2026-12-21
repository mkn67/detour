# PROTOCOL V8 — DRAFT (G0-Exp; chưa freeze)

**Trạng thái:** Bản nháp để reviewer/tác giả duyệt trước khi khóa. Chưa được dùng để diễn giải kết quả Benchmark. Mọi ngưỡng thực nghiệm phải được tính chỉ từ hai tập Tuning May–Jun 2026 (61 ngày mỗi dịch vụ); không đọc hay dùng Benchmark Jul–Sep 2026 hoặc NYC Q3/2025 để chọn ngưỡng.

## 1. Định nghĩa endpoint và mẫu

Với dịch vụ `srv`, ngày `d`, lịch Top-K `x` và actual pickups `y`, đặt

$$D_{d,srv}(x)=\frac1{23}\sum_{t=1}^{23}\max\{0,-y_{d,t}^\top(x_{d,t}-x_{d,t-1})\}.$$

Đây là downside thực hiện theo pickup-count reward proxy trên 23 transition giờ; không phải causal utility, unmet demand hay revenue. Giờ không swap có loss 0. Ngày 0-swap vẫn ở mẫu primary. Endpoint phụ `D_active` là trung bình trên giờ có swap; nếu không có giờ active ghi `NA`, không gán 0. `Downside/total swaps` cũng ghi `NA` khi tổng swaps bằng 0.

Coverage báo theo pickup-volume coverage, với cùng actual pickup denominator cho mọi policy trong cùng service/day. Churn chuẩn là additions = removals = swaps, không phải symmetric difference; `s_t=additions_t`, daily `B_sw=Σ_{t=1}^{23}s_t`. Nếu source cũ ghi symmetric-difference thì đổi về swaps bằng cách chia 2 trước khi so sánh.

## 2. Tuning-only thresholding (đóng số trước khi mở Benchmark)

Chạy/đọc Tuning riêng theo service: May 1–31 và June 1–30, mỗi ngày đủ 24 giờ. Không trộn mẫu hai dịch vụ khi chọn churn target hay ngưỡng.

- Coverage headroom: `H_srv = Cov_Tuning(Nominal full-horizon) − Cov_Tuning(Greedy Cap-2)` theo pp, cùng 61 ngày, cùng denominator.
- Coverage NI margin: `δ_srv = 0.20 × H_srv` pp. Nếu `H_srv ≤ 0`, dừng để reviewer duyệt lại định nghĩa/margin; không thay bằng một số Benchmark.
- Ngưỡng hiệu ứng thực tiễn downside: `τ_srv = 0.05 × mean_Tuning(D_d of the best-tuned full-horizon competitor)` trong tập candidate full-horizon đã ghi trước và chọn chỉ trên Tuning. Hiệu ứng OpLoss tối thiểu có ý nghĩa thực tiễn phải giảm D ít nhất `τ_srv` tương đối theo baseline; báo cả chênh tuyệt đối và %.
- MDE: dùng 8 weekly paired means `q_w = mean_{d in week w}(D_{A,d}−D_{B,d})` từ 8 tuần đủ ngày đầu (1–56). Plug-in MDE 80% power cho mỗi contrast: `MDE = (t_{1−α*/2,7}+t_{0.80,7}) s_q/√8`, với conservative `α*=0.05/8` do Holm-8; bổ sung paired MBB simulation. Năm ngày dư chỉ vào sensitivity, không vào weekly variance chính.
- Churn targets: `s_target,srv` được chọn bằng tuning grid/bisection trên Tuning. Ghi exact policy/config, mean swaps/day, coverage, D và hash input/output trước holdout. Candidate không đạt target thì không có nhãn matched-churn confirmatory.

**Tình trạng dữ liệu tại bản nháp:** file May/June legacy có 61 ngày nhưng không ghi service trong manifest, và chỉ có coverage/churn, không có D. `P4_matched−P2_c2` trên artefact gộp = `0.019911 pp`, 20% = `0.003982 pp`; các con số này **không được gán service hoặc dùng làm threshold freeze**. Chưa có Yellow Tuning policy schedules/metrics được xác nhận trong repo. Do đó các số `H_srv`, `δ_srv`, `τ_srv`, `MDE`, và churn target HVFHV/Yellow vẫn chờ tạo/đối soát từ output Tuning có provenance service và endpoint V8.

## 3. Chính sách σ-Hysteresis và NI downside (đề xuất reviewer duyệt)

Định nghĩa ứng viên sigma-adaptive trước khi tuning: quy tắc quyết swap dùng forecast gain chuẩn hóa bằng uncertainty scale, không có phí cố định theo pickup unit; tham số và mọi threshold được chọn chỉ từ Tuning. Mã V5–V7 hiện chưa có implementation `σ-Hysteresis`; baseline V6 Hysteresis hiện dùng absolute `τ`, nên không thể coi là implementation tương đương hay scale-invariant.

Đề xuất downside NI:

$$D_{OpLoss,srv}-D_{\sigma Hyst,srv}\le \delta^D_{srv},\qquad \delta^D_{srv}:=0.05\,\overline D_{bestFH,srv,Tuning}.$$

`δ^D_srv` là 5% mean daily downside của best-tuned full-horizon competitor trên Tuning. Để đặt contrast `σ-Hysteresis` nhất quán trong **một họ Holm-8 duy nhất** (Section 5), dùng kiểm định **Intersection-Union (IUT)**: `p_pair = max(p_Cov-sup, p_D-NI)` (trong đó `p_Cov-sup` là p-value một phía `Cov_OpLoss > Cov_σHyst` và `p_D-NI` là p-value một phía `D_OpLoss − D_σHyst ≤ δ^D_srv` từ MBB-7), rồi hiệu chỉnh cùng 7 contrast còn lại bằng Holm-8; báo riêng cả cận trên một phía 95% MBB-7 của `D_OpLoss − D_σHyst`. Cùng lúc, claim giảm downside thực tiễn cần Holm-adjusted significance và reduction ≥ `τ_srv`; nếu OpLoss chỉ thắng một chiều thì nêu đúng chiều đó. Giá trị số margin phải được điền từ Tuning và được reviewer duyệt trước khi freeze.

## 4. Matched-churn và định nghĩa biên

Cho cặp A,B, tính `s̄_{π,srv}=N^{-1}Σ_d swaps_{π,d}`. Confirmatory matched-churn chỉ khi đồng thời:

1. `|s̄_A−s_target,srv| ≤ 1.0 swaps/day`;
2. `|s̄_B−s_target,srv| ≤ 1.0 swaps/day`;
3. `|s̄_A−s̄_B| ≤ 1.0 swaps/day`.

Nếu không đạt bất kỳ điều kiện nào, giữ outcome quan sát, ghi “not matched-churn confirmatory”; không nội suy và không retune trên holdout. Báo target và từng realized mean.

## 5. Họ kiểm định và khung ngày

Một Holm family duy nhất, `α=.05`, có đúng 8 primary contrasts: bốn cho HVFHV và bốn cho Yellow, mỗi dịch vụ gồm OpLoss-DRO so với Error-DRO, MCF-ConstCost, MCF-PureDiagL1, σ-Hysteresis. Không tạo family riêng cho từng service để chọn claim.

- Cấu trúc chính `13×7+1`: ngày 1–91 là 13 tuần đầy đủ; ngày 92 được báo riêng.
- Sensitivity 1: ngày 1–92, gộp block cuối thành block 8 ngày (`12×7+8`).
- Sensitivity 2: ngày 2–92 (`13×7`).
- Inference chính: paired Moving Block Bootstrap với `b=7` ngày; `b∈{5,10,14}` sensitivity. Báo paired 95% CI và bootstrap p-value; điều chỉnh p bằng Holm-8. Sign-flip trên 13 weekly paired blocks là bổ trợ, không gọi exact nếu không nêu/biện minh giả định block-level sign symmetry.
- Các p-value/CI lịch sử từ partition cũ phải tính lại; không chép số cũ vào V8.

## 6. Quy tắc `metrics_v8.py`

- Tạo vector 24×Z theo thứ tự timestamp tăng dần; Top-K ties phá bằng `zone_id` tăng dần và dùng cùng tie rule ở mọi policy.
- Tính transitions từ giờ 1 đến 23; giờ 0 tính coverage, không tính transition loss/churn. Không tính overnight `23:00_(d−1)→00:00_d` trong daily churn; reset budget tại 00:00.
- `swaps_t = sum(add_t) = sum(remove_t)`; assert equality cho fixed K. `symmetric_difference_t=2*swaps_t` chỉ là diagnostic với tên/unit tường minh.
- Tính loss bằng `max(0,−dot(y_t, Δx_t))` nguyên trạng; exact zero là 0, không thêm epsilon. `negative_transition` iff loss strictly `>0`; tỷ lệ dùng fixed denominator 23.
- Lưu 0-swap day vào D endpoint; `D_active=NA` nếu active count=0; pooled loss/swaps `NA` nếu total swaps=0. Không drop ngày vì loss hoặc churn bằng 0.
- Kiểm tra churn matching cho cả hai policy riêng lẻ và cặp theo Section 4. Không nội suy operating point.
- Với DRO restricted support, trước solve ghi `ρ_min`, feasibility flag; đếm mọi hour-day có `ρ<ρ_min` riêng, không tính gap restricted cho trường hợp infeasible.

## 7. Scale check

Áp dụng đồng thời `(y,ŷ,e,σ̂)→s(y,ŷ,e,σ̂)` cho `s∈{0.05,0.2,1,5}`. Bất biến policy chỉ được claim cho objective/constraints homogeneous degree 1 và không chứa fixed absolute `γ`, `τ` hoặc penalty không scale. Lưu policy schedule equality, objective scaling ratio và solver tolerance. Nếu scale fixed costs cùng dữ liệu, gọi đó là consistency check, không phải invariance.

## 8. Điều kiện trước khi freeze

1. Bổ sung/đối soát Tuning May–Jun 2026 theo service, xác nhận 61×24h và provenance hash.
2. Sinh daily `D_d` trên candidate policies/forecast schedules từ Tuning và tạo đủ paired weekly differences.
3. Điền `H_srv`, `δ_srv`, `τ_srv`, MDE, churn targets cùng căn cứ Tuning; reviewer duyệt `δ^D_srv`.
4. Định nghĩa và implement σ-Hysteresis tường minh, kiểm tra không có fixed cost nếu muốn đưa vào homogeneous scale family.
5. Chỉ sau đó đóng protocol hash/version. Không đọc Benchmark/Q3/2025 để hoàn thiện các ngưỡng trong draft này.
