# Chặng C1/C2 — review formulation và solver

**Ngày:** 29/11/2026  
**Reviewer:** cùng agent đã rà code và artifacts trong phiên này; đây **không** phải review toán độc lập.  
**Gate:** C1 **PARTIAL**; C2 **PASS trong phạm vi fixture/synthetic đã kiểm**. Không có claim novelty, superiority, calibration hoặc hiệu quả trên NYC.

## Phạm vi và provenance

Đã rà `C1_FORMULATION.md`, `scripts/chapter_05/alternative_paper/v3/scenario_milp.py`, `tiny_scenario_reference.py`, `test_scenario_milp.py`, `test_tiny_scenario.py`, `test_rolling_r8.py`, `decision.py` và pilot synthetic mới `_04`. Các phiên đã khóa trước đó được giữ nguyên.

Pilot `_04`:

- Artifact: `data/benchmarks/alternative_pickup_hotspots/v3/chang_c_synthetic_20261129_04/`
- Input SHA-256: `c6b3fc1d4013f10f4fb170c3a8ae9e047af8fb0664bf9fadcbfa02b7e5625e3e`
- Code SHA-256: `scenario_milp.py` `6ac42bf4d0023c0de9fe2a8cb6f53b72523e57512e0b70584294e8ee6ce9ed28`; `decision.py` `3a5538791fafcd308717d1b4a6450a370a210b0c25a0e1e311fff5c5118d6d2b`; `tiny_scenario_reference.py` `9511a28dd5dbb61603d770da9397c6684a650390a98e129ea47d3079c6925896`.
- Môi trường: Python 3.12.16, NumPy 2.5.4, SciPy 1.18.1, HiGHS bundled 1.12.0. Đây là phiên bản ghi trong manifest, không phải cam kết lock môi trường của repository.
- Mỗi objective ở 3/8/16 scenario chạy main MILP 3 stage; regret gọi lần lượt 3/8/16 scenario-oracle, mỗi oracle 2 stage. Tất cả stage đều status `0`/optimal, gap `0.0`. Runtime của một fixture nhỏ chỉ là smoke test; không ngoại suy sang kích thước NYC.
- C2 test command: `.venv/bin/python -m unittest discover -s scripts/chapter_05/alternative_paper/v3 -p 'test_*.py' -v`; **25/25 PASS**. `py_compile` các solver/audit scripts cũng PASS.

## Kết quả review

| Chủ đề | Kết quả |
|---|---|
| Normalization | Mỗi scenario được chia cho tổng của chính scenario đó trước khi lập hệ số coverage. Mẫu số bằng 0 bị từ chối, không đổi thành 0/1 hay bỏ scenario. Mean-scenario coverage do đó không mặc định tương đương tối ưu tổng forecast của V2. |
| Sign và CVaR linearization | Coverage minimize-form dùng `slack >= eta - C_s`, objective âm hóa expected coverage và lower-tail CVaR để tối thiểu hóa; regret dùng `slack >= C*_s - C_s - eta`, objective tối thiểu expected regret và upper-tail CVaR. Dấu phù hợp với định nghĩa trong C1; brute-force đối chiếu kiểm tra objective cuối. |
| Discrete, non-uniform probabilities | Xác suất phải hữu hạn, dương và tổng bằng một. Hàm tail cắt fractional probability mass tại alpha, thay vì làm tròn số scenario. Bộ test dùng trọng số `[0.2, 0.3, 0.5]`, alpha `0.4` và `1`, cùng lambda `0`, `0.65`, `1`; MILP so với vét cạn trên 48 tổ hợp fixture/parameter/objective. |
| Alpha/lambda biên | Miền code là `0 < alpha <= 1`, `0 <= lambda <= 1`; alpha=1, lambda=0/1 được kiểm. Alpha ngoài miền bị từ chối. Alpha dương rất nhỏ được chấp nhận nhưng chưa có stress test riêng về điều kiện số khi `p_s/alpha` lớn; đây là giới hạn, không được suy rộng từ bộ test hiện tại. |
| Feasible set | Mỗi giờ đúng K; giờ đầu cố định theo init; biến thêm đúng biểu diễn `x_t AND NOT x_(t-1)`; hourly cap và tổng budget được áp dụng. Output được kiểm tra lại độc lập các ràng buộc và số addition. Có test K/init/cap/budget và tie cases. |
| Regret oracle | Oracle tối đa coverage đã chuẩn hóa cho từng scenario, gọi cùng solver V2 với cùng K/init/cap/budget. Đây là scenario oracle trong information set, không phải hindsight oracle trên nhãn thực. Objective oracle và coverage tính lại từ schedule phải khớp trong tolerance; primary và secondary solve đều phải proven optimal. |
| Timeout, infeasible, gap | Main/oracle yêu cầu status 0, nghiệm và finite gap không quá ngưỡng; nếu không thì fail closed cùng diagnostics, không báo incumbent là optimal. Test có timeout, infeasible, gap không đạt và lỗi solver; một số lỗi oracle được tiêm trực tiếp qua mock. |
| Tie-breaking | Primary objective được giữ trong absolute tolerance đã khai báo; tiếp theo minimize additions rồi aggregate zone rank. Nếu vẫn hòa, solver chọn một nghiệm; code đã sửa nhãn để không hứa schedule canonical/xuyên phiên bản. Tolerance là absolute trên normalized objective; không kiểm mọi mức scale tùy ý. |
| Zero-total / missing / cold start / lookahead | Scenario thiếu, không hữu hạn, âm hoặc zero-total bị từ chối; availability/no-lookahead có test riêng. Fallback cold-start được định nghĩa là không swap, không phải zero-fill nhãn. |
| Equivalence/counterexamples | Expected regret và expected coverage có cùng arg-optimal schedules khi oracle scenario cố định trên cùng feasible set. Tail coverage và tail regret có thể khác nghiệm; tổng forecast raw và mean normalized scenario cũng có thể khác khi tổng scenario thay đổi. Các kiểm tra là algebra và fixture hữu hạn, không phải định lý mới. |

### Sai lệch được sửa

Trường `remaining_exact_ties` trước đây ghi “HiGHS deterministic ordering for the pinned solver version”, trong khi không có cam kết pin solver xuyên môi trường trong repository. Nhãn đã đổi thành “solver-selected; not a canonical schedule across solver versions”. Chỉ sửa diễn giải tie còn dư; pilot mới `_04` ghi code hash sau sửa. Không ghi đè manifest `_01`–`_03`.

## Giới hạn C1/C2

- **C1 PARTIAL:** đây là review cùng agent, không độc lập. Cần reviewer toán độc lập kiểm tra sign/linearization, dung sai, weighted discrete CVaR và oracle trước khi freeze method hoặc mở holdout.
- **C2 PASS có điều kiện:** 25 test và pilot synthetic hiện tại pass; không chứng minh tính đúng cho mọi input, calibration, runtime ở quy mô NYC, hay lợi ích thực tế. Pilot đo RSS high-water của process, không phải cấp phát riêng cho từng solve; test không stress alpha cực nhỏ hay bài toán lớn.
- Prior art gần gồm Cohen et al. về stable top-K/offline switching budget trong `../LITERATURE_MATRIX.md`; Mandi et al. về CVaR regret được nêu trong `LITERATURE_LEDGER.md` (arXiv HTML §§3.4–3.7 theo ledger) và reference 11 của paper. Phạm vi đọc/search hữu hạn, không đủ kết luận novelty hoặc superiority.

## Quyết định tiếp theo

C3 diagnostic được tiếp tục ở mức mô tả sau khi sửa lỗi đo correlation và replay độc lập interval metrics; vẫn **NO-GO** cho policy validation trên NYC. Trước chặng D phải có review toán độc lập, availability/feed receipt được xác minh hoặc giả định mô phỏng được giữ minh bạch, cùng protocol/input/method/config/seed được freeze trước khi xem nhãn kỳ mới.
