# Chặng C — prototype scenario MILP và gate

29/11/2026. C1–C2 đã có prototype kỹ thuật; C3 chưa hoàn thành. Hai baseline được chọn thử là coverage-CVaR và regret-CVaR. Đây là các công cụ đã có, không phải phương pháp mới đã xác lập. Chưa triển khai UAS, chưa chọn đóng góp cuối.

`scenario_milp.py` dùng SciPy/HiGHS, binary selection/addition, cùng K, init, cap, budget cho mọi scenario; objective expected coverage + lower-tail CVaR hoặc expected regret + upper-tail CVaR. Scenario total phải dương; α là xác suất đuôi, xác suất scenario tổng bằng một. Regret scenario oracle được giải bằng solver V2 và yêu cầu cả hai giai đoạn optimal; main không optimal hoặc nghiệm infeasible thì báo lỗi. Thời gian oracle và main được ghi riêng. Reference vét cạn `tiny_scenario_reference.py` chỉ cho bài toán nhỏ.

25 unit tests V3 pass. Riêng MILP được so với vét cạn trên bốn tập synthetic ngẫu nhiên, hai α, ba λ và hai objective (48 phép so sánh); bao gồm α=1, λ=0/1, weights khác nhau và đầu vào sai. Thêm test failure injection cho timeout, infeasible, non-optimal/gap và no-lookahead. Kiểm tra này chưa chứng minh đúng với mọi input hoặc các trường hợp suy biến/lớn.

Pilot cũ `_01` giữ nguyên. Pilot mới sau khi sửa nhãn tie còn dư là `data/benchmarks/alternative_pickup_hotspots/v3/chang_c_synthetic_20261129_04/manifest.json`; seed 20261129, 6 giờ, 8 zone, K=2, cap=1, budget=3, 3/8/16 scenario. Tất cả stage solver đều status optimal, gap 0 theo SciPy 1.18.1 / HiGHS 1.12.0. Regret gọi 3/8/16 scenario-oracle (mỗi oracle 2 stage); oracle time lần lượt 0,042/0,102/0,199 giây. Một fixture/phiên không phải benchmark có ý nghĩa thống kê; không ngoại suy runtime NYC hoặc 100 scenario. Hashes và tài nguyên ghi manifest.

Review formulation/solver cùng agent (không phải review độc lập) tại `FORMULATION_SOLVER_REVIEW_20261129_01.md`. Sign, normalization, discrete tail và feasible set không phát hiện lỗi trong phạm vi test; tie label đã được sửa để không hứa canonical schedule xuyên phiên bản. C1 vẫn PARTIAL tới khi có review toán độc lập.

**Gate C:** C1 còn thiếu review toán độc lập và không có cơ sở novelty; C2 test/failure injection pass trong phạm vi synthetic nhưng không thay thế reviewer độc lập; C3 scenario adequacy chưa được chấp nhận và policy pilot NO-GO. Không dùng synthetic pilot để tuyên bố phương pháp cải thiện coverage/regret thực tế. Không freeze holdout.
