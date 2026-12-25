# Gói review độc lập: formulation và chứng chỉ solver V3

**Trạng thái: CHỜ REVIEW ĐỘC LẬP.** Đây là gói chuẩn bị bởi tác giả/công cụ, không phải phản hồi của reviewer. Đề nghị rà toán và code; không yêu cầu reviewer kết luận về novelty hoặc hiệu quả vận hành. V2 là kết quả chính; V3 mô phỏng R8 là exploratory. May/June đã xem; không mở holdout từ gói này.

## Cập nhật sau sprint C3 focused — 30/11/2026

C3 focused đã hoàn tất sau khi một số artifact review trước đó được đóng gói. C3b hiện có so sánh development 61 origin May/June, 488 policy-origin rows; Nominal MILP là phương pháp development chính, UAS-Q là comparator giảm churn/negative-gain nhưng đánh đổi coverage. C3a không ủng hộ joint-day làm primary theo CRPS chính; Stage D2 đã khóa hoàn tất. Các origin May/June đã xem theo R8 mô phỏng, nên đây không phải holdout hay hiệu quả ngoài mẫu. Dùng [`../v3/C3B_FULL_DEVELOPMENT_REPORT.md`](../v3/C3B_FULL_DEVELOPMENT_REPORT.md), [`../v3/STAGE_D3_SYNTHESIS.md`](../v3/STAGE_D3_SYNTHESIS.md), [`../publication_fcds/main_fcds.tex`](../publication_fcds/main_fcds.tex) và [`ALT_PAPER_FULL_REPORT_V2_V5.docx`](../../../../docs/deliverables/ALT_PAPER_FULL_REPORT_V2_V5.docx) làm trạng thái hiện hành; các bản ZIP trong `releases/` là snapshot lịch sử, không bao gồm mặc định mọi cập nhật sau đóng gói.

## 1. Formulation cần review

Với lịch nhị phân `x[t,z]` trong cùng tập khả thi X, scenario s có xác suất `p_s>0`, tổng bằng 1, `D_s=sum y_s>0` và coverage `C_s(x)=sum y_s*x/D_s`. Các scenario có tổng 0 bị từ chối. Quy ước `alpha` là **khối lượng xác suất đuôi**, không phải mức tin cậy:

- Lower-tail coverage `L_alpha(x)=max_eta [eta - sum_s p_s max(eta-C_s(x),0)/alpha]`; maximize `(1-lambda) sum_s p_s C_s(x)+lambda L_alpha(x)`.
- Scenario oracle `C*_s=max_{u in X} C_s(u)`; regret `R_s(x)=C*_s-C_s(x)`; upper-tail regret `U_alpha=min_eta [eta+sum_s p_s max(R_s(x)-eta,0)/alpha]`; minimize `(1-lambda) sum_s p_s R_s(x)+lambda U_alpha(x)`.
- Đây là quyết định một lịch chung cho mọi scenario, không phải recourse. Khi lambda=0 và oracle là hằng theo x trong cùng X, expected regret và expected coverage có cùng arg-optimal; tail objectives không nhất thiết. Dữ liệu thực tế không tham gia scenario oracle.
- **Hindsight oracle** là bài giải hậu nghiệm tối đa pickup label thực theo X để đo regret đã quan sát. Phân biệt nó với `C*_s` mô phỏng trong objective. Xem `v3/C1_FORMULATION.md` và `PAPER_DRAFT.md` mục 3.6.

## 2. Checklist mathematical review

- [ ] Dấu maximize/minimize, tail coverage/regret và linearization slack/eta; alpha thuộc (0,1], lambda thuộc [0,1]; xác suất dương tổng 1, xử lý mass phân vị rời rạc.
- [ ] Chuẩn hóa theo `D_s`, từ chối `D_s=0`; oracle cùng X; expected-regret objective bỏ hằng oracle nhưng chuyển lại khi recompute; relative gap phụ thuộc cách biểu diễn objective.
- [ ] Mỗi giờ chọn đúng K=10 trong zone 1–263; giờ đầu cố định forecast top-K tie zone ID; additions `x_t AND NOT x_(t-1)`; cap 2/giờ; budget = churn greedy forecast trước nhãn; không tính thay qua nửa đêm. Cùng forecast/init/cap/budget cho các constrained methods và hindsight oracle; hourly top-K không cùng X.
- [ ] Primary được certificate trước tie-break. Scenario MILP tie-break tối thiểu additions rồi tổng rank; nominal/hindsight V3 tối thiểu additions. Exact ties còn lại do solver, không canonical. Kiểm tolerance primary 1e-8 trong thang objective và feasibility/integrality; primary nhân scale 1000 trong scenario code và bound được quy đổi. Nominal dùng objective pickup thô, không so absolute gap của nó với normalized coverage.
- [ ] Kiểm tra `status=0`, finite incumbent/dual/relative gap, abs và relative gap <= 1e-8 trước bước phụ; missing, timeout, infeasible hoặc không đạt certificate fail closed. HiGHS option `mip_abs_gap` qua SciPy passthrough có warning; không giả định solver bảo đảm tolerance chỉ từ status. Kiểm trường hợp near-zero, objective constant, tie tolerance, retry/NaN và numerical stability.
- [ ] Kiểm objective recomputation độc lập, integrality, constraint checks và tình huống per-scenario oracle lỗi; đảm bảo không gọi tie-break khi primary chưa chứng nhận. Lưu ý `decision_certified.optimize` thay `result.x` bằng nghiệm tie-break nhưng giữ `result.fun` của primary; người kiểm phải đối chiếu schedule riêng.

## 3. Tệp và tái hiện

Gói ZIP giữ cấu trúc đường dẫn repo; giải nén ra thư mục trống. Không ghi đè artifacts cũ; ví dụ dưới chỉ đọc và test synthetic. Python/SciPy có thể khác phiên cũ; xem `reviewer/requirements.txt` và manifest. Raw/Silver đầy đủ không nằm trong gói; bundle chứa residual đã chấm và schedules nhỏ cần đọc kết quả oracle hai ngày, không chứa feed receipt thực.

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r chapters/05_conclusion_future_work/alternative_paper/reviewer/requirements.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest discover -s scripts/chapter_05/alternative_paper/v3 -p 'test*.py'
python scripts/chapter_05/alternative_paper/v3/review_saved_oracle.py
```

- Formulation và review hiện có: `chapters/05_conclusion_future_work/alternative_paper/v3/C1_FORMULATION.md`, `FORMULATION_SOLVER_REVIEW_20261129_01.md`, `C_STAGE_CLOSURE_20261129_02.md`; scenario gate và protocol snapshot trong artifact.
- Code: `scripts/chapter_05/alternative_paper/v3/scenario_milp.py`, `decision_certified.py`, `tiny_scenario_reference.py`, `test_scenario_milp.py`, `test_decision_certified.py`, `audit_two_day_hindsight_oracle.py`; parent `decision.py` là V2 lịch sử, không sửa.
- Dữ liệu review: `data/benchmarks/alternative_pickup_hotspots/v3/r8_hindsight_oracle_20261130_01/` và hai `r8_exploratory_20261129_0{1,2}/`; input residual trong `r8_development_20261129_01/`. Băm và output hashes trong manifest. `review_saved_oracle.py` đối chiếu schedule/labels/constraints/coverage/certificate đã lưu, không giải lại solver và không phải external audit.
- Synthetic tests so MILP với vét cạn cho fixture nhỏ; không xác nhận correctness mọi trường hợp, scenario calibration, hiệu quả ngoài mẫu hay tính khả dụng feed. Muốn tự giải lại hai oracle, runner gốc dùng output ID cố định và từ chối overwrite; trước tiên tạo một bản copy runner đổi run ID hoặc chạy trên workspace tạm, không sửa artifacts gốc.

## 4. Form phản hồi

- Họ tên / vai trò reviewer (tùy chọn); ngày, version/hashes đã đọc:
- Phạm vi: [ ] formulation [ ] feasibility [ ] certificate [ ] fixtures [ ] artifacts.
- Vấn đề hoặc câu hỏi, vị trí file/dòng và ví dụ tái hiện:
- Mức ảnh hưởng: [ ] claim invalid [ ] kết quả cần chạy lại [ ] cách diễn đạt [ ] câu hỏi mở.
- Đề xuất cách kiểm lại / tiêu chí đóng issue:
- Kết luận có điều kiện và phần chưa rà:

## 5. Nháp lời nhờ review — tác giả tự gửi

Chào anh/chị, em đang làm nghiên cứu chọn Taxi Zone theo giờ với ràng buộc số vùng thay đổi. Em có prototype tối ưu coverage-CVaR và regret-CVaR trên scenario cùng một tập ràng buộc, và muốn nhờ anh/chị góp ý độc lập về formulation, dấu CVaR, chứng chỉ solver và các fixture vét cạn. Gói đính kèm có code, dữ liệu kiểm thử và checklist; em đặc biệt muốn biết có lỗi nào ảnh hưởng tính khả thi hoặc cách diễn giải nghiệm không. Đây là bản exploratory, không yêu cầu anh/chị đánh giá kết quả vận hành. Nếu anh/chị có thời gian, mong anh/chị ghi lại phạm vi đã xem và các vấn đề cần kiểm lại. Em cảm ơn anh/chị.
