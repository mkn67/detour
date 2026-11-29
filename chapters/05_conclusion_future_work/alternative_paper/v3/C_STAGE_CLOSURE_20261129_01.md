# Chặng C — đóng nội bộ và quyết định gate

> **Bản trạng thái cũ:** closure này phản ánh evidence trước pipeline R8 development run. Trạng thái hiện hành và tổng hợp sau run nằm trong [`C_STAGE_CLOSURE_20261129_02.md`](C_STAGE_CLOSURE_20261129_02.md); phần nội dung lịch sử được giữ để truy vết.

**Ngày:** 29/11/2026
**Phạm vi:** Alternative Paper 5.4, C1 formulation, C2 synthetic prototype,
C3a scenario quality, C3b policy pilot.
**Kết luận:** chặng C được **đóng ở mức nội bộ về kiểm tra và quyết định dừng**,
không phải hoàn tất nghiên cứu, xác nhận calibration/policy, hay cho phép
chuyển sang holdout.

## Trạng thái cuối

| Gate | Trạng thái | Evidence và giới hạn |
|---|---|---|
| C1 — formulation/prior art | **PARTIAL** | Không thấy defect cụ thể trong self-review và separate AI-agent review trên source/code/test; review agent không phải chuyên gia toán độc lập bên ngoài. CVaR regret và stable top-K có prior art; literature scope còn giới hạn, không claim novelty. |
| C2 — prototype/solver | **PASS, synthetic only** | 26/26 unit tests hiện tại pass; bao gồm 48 brute-force comparisons trong fixture hiện có và regression mới cho α=10⁻⁴, 10⁻⁶ trên cả hai objective. Pilot `_04` source hashes còn khớp. Không ngoại suy runtime hoặc hiệu quả sang NYC. |
| C3a — scenario quality | **PARTIAL** | Run `_02` theo protocol `_03`; provenance và replay 624/624 interval comparisons đã kiểm lại. Không có ngưỡng pilot-adequacy có cơ sở được khóa trước; chỉ 26 origin đã chấm, dependence/energy chưa replay độc lập, R8 là giả định. |
| C3b — policy pilot | **NO-GO** | Không chạy policy trên NYC hay tạo policy run. C3a chưa GO; May/June đã xem và receipt chưa xác minh. |
| Chặng D — kỳ chưa xem | **NO-GO** | Không có kỳ holdout mới đủ điều kiện và chưa khóa protocol/input/method/config/metric/seed cùng nguồn receipt trước khi xem nhãn. |

Việc đóng nội bộ nghĩa là mọi hạng mục đã được kiểm tra trong phạm vi khả thi
hoặc có quyết định dừng và blocker được ghi ở báo cáo này cùng
[`SCENARIO_GATE_DECISION.md`](SCENARIO_GATE_DECISION.md). C1, C3a và C3b không
được nâng trạng thái dựa trên việc code chạy thành công.

## C1 — review và issue matrix

### Phạm vi review

Self-review trước đó được giữ đúng nhãn. Một general-purpose AI agent khác,
trong context riêng và không đọc các báo cáo review cũ lúc bắt đầu, đã rà
[`C1_FORMULATION.md`](C1_FORMULATION.md),
[`scenario_milp.py`](../../../../scripts/chapter_05/alternative_paper/v3/scenario_milp.py),
reference vét cạn, `decision.py` và test liên quan. Agent báo cáo không thấy
defect cụ thể về dấu/linearization, weighted tail, normalization, feasible set
hoặc fail-closed; agent chạy 19 focused tests. Đây là second AI-agent review,
không phải review của chuyên gia toán độc lập bên ngoài và không phải xác minh
toán chính thức.

Coverage CVaR là lower-tail; regret CVaR là upper-tail. α là tail probability,
λ∈[0,1], probabilities phải dương và tổng bằng một, zero-total scenario bị từ
chối. Weighted tail dùng fractional probability mass tại ranh α. Expected
regret và expected coverage cùng arg-optimal chỉ khi scenario oracle là hằng
số theo quyết định trên cùng feasible set; điều đó không áp dụng mặc định cho
hindsight oracle. Scenario oracle chỉ dùng scenario forecast; hindsight
reference dùng nhãn thực tế và chỉ phục vụ hậu kiểm. Tie stages không cam kết
lịch canonical khi còn hòa. Không có novelty claim.

| ID | Issue/ảnh hưởng | File hoặc evidence | Mức độ | Cách xử lý / kiểm tra | Trạng thái |
|---|---|---|---|---|---|
| C1-01 | Thiếu xác nhận toán từ reviewer chuyên môn bên ngoài; validity claim vẫn có giới hạn. | `C1_FORMULATION.md`, `FORMULATION_SOLVER_REVIEW_20261129_01.md`, source solver; second-agent review được ghi ở trên. | Cao | Giữ C1 PARTIAL; xin reviewer chuyên môn trước claim phương pháp/holdout. Không gọi separate AI review là external review. | Mở |
| C1-02 | Prior-art search chưa đủ để kết luận novelty; CVaR-regret có tiền lệ trực tiếp. | `LITERATURE_LEDGER.md`, `PAPER_DRAFT.md` ref. 11, `LITERATURE_COMPARISON.csv`. | Cao cho novelty claim | Thêm Mandi et al. vào comparison với scope arXiv HTML §§3.4–3.7; không suy rộng chi tiết ngoài phần đã đọc; không claim novelty/superiority. | Đã xử lý ở mức bounded review; novelty vẫn NO-GO |
| C1-03 | Không phát hiện sai dấu/normalization/oracle/feasible set trong review hiện có; vẫn không phải chứng minh tổng quát. | Source solver, exhaustive reference, 19 focused tests của agent và 26 test suite chạy lại. | Vừa | Giữ assumptions/giới hạn và status PARTIAL; không sửa code solver vì không thấy defect. | Không có lỗi được xác nhận |
| C2-01 | Điều kiện α rất nhỏ trước đây chưa được kiểm trực tiếp. | `scenario_milp.py`, `tiny_scenario_reference.py`, `test_scenario_milp.py`. | Vừa | Thêm test α=10⁻⁴, 10⁻⁶ với probabilities không đều, coverage/regret và reference vét cạn; cả bốn cases cho status optimal, gap 0, objective khớp. | Đã xử lý |
| C2-02 | Quy mô synthetic nhỏ không xác nhận runtime/scale trên NYC; time limit là per MILP. | Pilot `_04` manifest; `scenario_milp.py`. | Vừa | Không chạy benchmark lớn; ghi giới hạn, không suy runtime ngoài pilot. | Mở ngoài phạm vi PASS |
| C3a-01 | Chưa có practical scenario-adequacy threshold được khóa trước với căn cứ ứng dụng. | Protocol `_03`, run `_02`, `SCENARIO_GATE_DECISION.md`. | Cao — chặn C3b | Không đặt ngưỡng hậu nghiệm, không chạy scenario session mới chỉ để tối ưu kết luận. Giữ C3a PARTIAL và dừng policy. | Mở |
| C3a-02 | Số origin nhỏ/đã xem; 624 replay không bao gồm correlation/energy/toàn pipeline; 3 seed cùng origin không độc lập. | Run `_02` manifest, independent audit, scenario quality report. | Cao cho calibration | Báo 26 scored/35 cold-start, seed sensitivity riêng, chỉ interval metrics được replay; không gọi calibrated. | Mở |
| C3a-03 | Receipt timing và completeness chưa xác minh; R8 chỉ là simulated availability. | Run `_02` manifest, R8 audit, receipt fields unavailable. | Cao cho operational claim | Giữ R8 là giả định; không đưa claim feed thực hoặc availability vận hành. | Mở |
| C3b/D-01 | Không có kỳ mới chưa xem; May/June đã được dùng và không phải holdout. | Sprint status, protocol history, scenario gate decision. | Cao — chặn pilot/holdout | Không chạy policy, giữ NO-GO; freeze protocol/input/method/config/metric/seed trước một kỳ đủ điều kiện trong tương lai. | Mở |

## C2 — lệnh và kiểm tra thực tế

Lệnh chạy lại:

```sh
.venv/bin/python -m unittest discover -s scripts/chapter_05/alternative_paper/v3 -p 'test_*.py' -v
.venv/bin/python -m py_compile scripts/chapter_05/alternative_paper/v3/scenario_milp.py scripts/chapter_05/alternative_paper/v3/tiny_scenario_reference.py scripts/chapter_05/alternative_paper/v3/test_scenario_milp.py
```

Kết quả: **26 tests PASS**, compile PASS. Môi trường lệnh kiểm tra: Python
3.12.16, NumPy 2.5.4, SciPy 1.18.1, pandas 3.0.6; manifest pilot `_04`
ghi HiGHS 1.12.0 bundled with SciPy 1.18.1. Pilot manifest source hashes cho
`run_synthetic_scenario_pilot.py`, `scenario_milp.py`, `decision.py` và
`tiny_scenario_reference.py` được tính lại và khớp. Test mới chỉ sửa test
source, không sửa solver source đã freeze; manifest `_04` không được ghi lại.

Run `_04` vẫn là smoke/resource run synthetic nhỏ (3/8/16 scenarios); status
và gap trong manifest không phải bằng chứng runtime quy mô lớn. Regret có
scenario-oracle solves riêng; `time_limit` áp theo từng MILP.

## C3a — scenario gate

Không khởi động lại run `_02` và không tạo run scenario mới. Recheck hiện tại
xác nhận manifest/protocol/hash và independent replay đã lưu khớp; history
cutoff theo R8 có 26 origin đủ 28 ngày và 35 cold-start. Run `_02` có 3
methods × 3 seeds trên cùng 26 origins. Ba seed không phải 78 ngày độc lập.

Các kết quả chỉ hỗ trợ diễn giải exploratory: cell q10–q90 coverage khoảng
74,7–75,0%; joint daily totals nằm trong khoảng 20, 20 và 21/26 theo seed với
daily interval rộng; các aggregate/dependence metrics khác nhau giữa joint,
independent-cell và zone-shift. Replay 624/624 bao phủ 8 interval metrics,
không correlation/energy score/clipping/toàn pipeline. R8 là giả định D+8,
không phải verified feed receipt. Bootstrap temporal cũ không được dùng làm
CI vì under-coverage trong fixture AR(1).

Vì không có acceptance threshold có căn cứ được khóa trước, kết luận là
**C3a PARTIAL**. Chi tiết decision và điều kiện mở lại ở
[`SCENARIO_GATE_DECISION.md`](SCENARIO_GATE_DECISION.md).

## C3b, diễn giải và sang chặng D

Không chạy policy pilot trên NYC; không chạy trên May/June dưới nhãn
exploratory; không sinh schedule, policy metrics hay oracle timings mới.
Không chọn candidate hoặc ngưỡng từ kết quả đã xem. Vì C3a chưa GO, C3b là
**NO-GO**. Churn vẫn là số zone thay đổi, không phải số xe điều động; observed
pickups không phải unmet demand.

**D chỉ có thể mở** sau khi có kỳ dữ liệu đủ điều kiện chưa xem và đã khóa
trước nhãn: nguồn/input manifest, availability/receipt rule, forecast/method,
universe/K/init/cap/budget, metrics, seed, solver/failure rules và protocol.
R8 không đáp ứng yêu cầu verified receipt cho operational claim. Paper V2 có
thể tiếp tục được biên tập riêng trong giới hạn hiện tại; không sửa
`PAPER_DRAFT.md` vì không có kết quả mới đã audit để thêm.

## File/artifact của lần đóng nội bộ này

- Báo cáo này: `v3/C_STAGE_CLOSURE_20261129_01.md`.
- Quyết định gate scenario: `v3/SCENARIO_GATE_DECISION.md`.
- Regression test α nhỏ: `scripts/chapter_05/alternative_paper/v3/test_scenario_milp.py`.
- Prior-art row Mandi với read-scope giới hạn: `LITERATURE_COMPARISON.csv`.
- Notebook navigator được cập nhật để trỏ tới hai báo cáo mới.
- Không có policy run, scenario run, NYC benchmark hoặc holdout mới.
