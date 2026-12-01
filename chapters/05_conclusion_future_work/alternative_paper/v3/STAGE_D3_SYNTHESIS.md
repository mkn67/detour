# Stage D3 — tổng hợp kết quả và quyết định diễn giải

**Trạng thái:** tổng hợp hoàn tất sau D2 locked descriptive evaluation. D1 freeze và protocol không đổi. D2 run `stage_d_d2_20261130_01` gồm 92 ngày, 4 phương án/ngày và chung mẫu số 59.409.097 lượt pickup.

## Kết luận theo câu hỏi đã freeze

1. **Primary comparison:** Nominal MILP đạt pooled coverage **14,0587%**, Greedy Cap-2 đạt **14,0363%**. Chênh lệch Nominal − Greedy là **+0,02241 điểm phần trăm** (+13.314 lượt pickup quan sát được bao phủ). Chênh lệch từng ngày không đồng nhất: Nominal cao hơn 71/92 ngày, thấp hơn 21/92. Protocol chọn descriptive mode; không tuyên bố statistical superiority.
2. **Coverage–churn trade-off:** Nominal có churn trung vị 37 additions/ngày; Greedy 38. Nominal có 542 giờ negative-gain trên 2.116 chuyển giờ, Greedy 487/2.116. Hiệu coverage gộp nhỏ, và các metric không cho thấy một phương án trội trên mọi tiêu chí.
3. **Secondary comparators:** Fixed gain10 có coverage gần Greedy (−0,00078 pp), median churn 33. UAS-Q giảm churn (median 27) và negative-gain (243/2.116), nhưng coverage thấp hơn Greedy 0,08938 pp. Đây là trade-off trên kỳ đã khóa, không phải khuyến nghị triển khai.
4. **Hindsight regret:** cả 92 oracle đều có certificate dưới cùng ràng buộc. Median regret là Nominal 0,3743 pp, Greedy 0,3833 pp, Fixed gain10 0,3832 pp và UAS-Q 0,4563 pp. Đây là khoảng cách retrospective tới oracle biết target thực tế; không thể đạt như dự báo trước kỳ.
5. **Chi phí tính toán:** median thời gian sinh lịch/ngày là 0,002 s với Greedy, 0,009 s với Fixed gain10, 0,860 s với UAS-Q và 0,904 s với Nominal MILP. Runtime phụ thuộc môi trường và không phải SLA.

## Diễn giải khoa học được phép

Kết quả D2 **không mâu thuẫn với lựa chọn đã freeze** Nominal MILP làm primary và Greedy Cap-2 làm comparator trong nghĩa mô tả hẹp: pooled realized coverage của Nominal nhỉnh hơn trên kỳ đã khóa và median hindsight regret thấp nhất trong bốn policy, nhưng khác biệt nhỏ, dấu chênh theo ngày không đồng nhất, và Nominal có nhiều giờ negative-gain hơn Greedy. Đây không chứng minh ưu thế tổng quát hay lợi ích vận hành. UAS-Q và Fixed gain10 cho thấy giảm churn hoặc negative-gain có thể đi kèm coverage tương đương/thấp hơn. Không phương án nào là winner trên tất cả metric.

D2 không kiểm định forecast calibration, không xác nhận giả định availability R8 với hệ thống phát hành thực tế, không đánh giá quyết định đội xe, và không suy ra tác động đến congestion hay pricing. Kết quả chỉ áp dụng cho snapshot, tập zone, lịch và ràng buộc đã freeze. External expert review vẫn PENDING.

## Kiểm tra toàn vẹn sau chạy

- Schedule commitment hash: `6fdf8a096b2551e7324b1368994ec117e412201d32dff8886f40086cc0bc6818`; cả 92 schedule NPZ khớp checksum từng file.
- Raw Jul/Aug/Sep SHA-256 khớp D1; panel SHA `e2f4cddf95ed3c48f4f02b03b3cc3cfbc69cfe406958bc7a2b463b535af9d407`; protocol SHA `ab1fcfdbb168979368d56800e5b5122c30c6297dc6a7d126745f4d195a3696d3`; configuration SHA `249967f0e559f53c09f63f38b13c4ea72860f75ca4942cd2389f89de2ed51af7`.
- 368/368 schedule feasibility checks, 92/92 nominal schedule certificates và 92/92 hindsight oracle certificates pass. Hourly cap ≤2; daily budget được tôn trọng; không có target exclusions.
- SHA-256 kết quả gốc: `470357bec81b2b038e50e1724c121643437d352467004ba194b9549ff3cf5836`. Bản canonical chỉ đổi metadata nhãn run, metric content không đổi; xem `STAGE_D2_RESULT_MANIFEST.json` để lấy checksum hiện hành.

## D3 disposition

D2 complete; D3 synthesis complete. Giữ nguyên frozen scientific protocol; không chạy tuning hoặc đổi policy sau khi xem nhãn. Mọi claim D2 trong paper phải trỏ về `STAGE_D2_RESULTS.md`, giữ cách diễn đạt descriptive và nêu các giới hạn trên.
