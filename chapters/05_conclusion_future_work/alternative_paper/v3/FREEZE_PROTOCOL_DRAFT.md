# Chặng D — kế hoạch đánh giá ngoài mẫu

**Trạng thái 30/11/2026 · DRAFT / NO-GO.** Kỳ đánh giá, cấu hình cuối và phạm vi suy luận chờ khóa trước khi mở nhãn. Xem [quyết định gate hiện hành](GAP_DECISION.md).

## 1. Câu hỏi và ma trận đề xuất

Với cùng dự báo F2-R8 và cùng ngân sách thay đổi danh sách, Nominal MILP có giữ được lợi thế coverage so với Greedy Cap-2 trên một kỳ chưa xem không? Mức coverage đó đi cùng bao nhiêu lượt thêm zone? Thiết kế đề xuất đánh giá trên dữ liệu lịch sử với availability R8 mô phỏng.

| Vai trò | Phép so sánh | Căn cứ |
|---|---|---|
| Chính | **Nominal MILP/P4 − Greedy Cap-2/P2** | Cùng dự báo và tập lịch khả thi. Chênh coverage trung bình theo ngày trong C3b là +0,021345 điểm phần trăm trên 61 ngày development. |
| Phụ | **UAS-Q q20 − Nominal MILP** | Đo đánh đổi giữa coverage, churn và negative-gain. |
| Phụ | **Fixed gain10 − Greedy Cap-2** | Giữ ngưỡng forecast gain 10 pickup từ development. |
| Hậu kiểm | **Hindsight oracle có ràng buộc** | Đo regret với cùng K, khởi tạo, cap và ngân sách ngày. |

Hourly Top-K có thể dùng làm mốc coverage/churn ngoài tập lịch khả thi chung và không đưa vào bảng constrained regret. Các phép so sánh phụ mang tính mô tả. Xem [quyết định phương pháp](METHOD_SELECTION_FINAL.md) và [báo cáo C3b](C3B_FULL_DEVELOPMENT_REPORT.md).

Đề xuất Chặng D tập trung vào policy với forecast điểm. Joint-day, mean-scenario và CVaR tiếp tục ở phạm vi thăm dò. Nếu mở nhánh scenario sau này, dùng protocol hiện có cho so sánh joint-day với independent-cell: cùng forecast và seed, CRPS chênh pickup quanh Top-10 theo ngày là điểm chính, độ bao phủ và độ rộng q10–q90 tổng ngày báo riêng. Quyết định dùng scenario cho policy cần bằng chứng hiệu quả policy riêng. Xem [scenario gate](SCENARIO_GATE_DECISION.md).

## 2. D1 — xác minh kỳ và khóa protocol

1. **Xác minh kỳ qua metadata và lịch sử sử dụng.** Tháng 01–06/2026 đã dùng cho phát triển, validation hoặc đánh giá. Tệp Raw tháng 07–09/2026 xuất hiện trong repo và các tháng này là ứng viên. Kiểm tra notebook, báo cáo và bản xuất ngoài repo với tác giả. Nếu cả ba tháng đủ nguồn và được xác nhận chưa xem, ưu tiên đăng ký trọn kỳ 01/07–30/09. Nếu chỉ xác minh được một phần, chốt kỳ liên tục đủ điều kiện từ metadata và kiểm tra lại số ngày cần thiết trước nhãn. Ghi riêng các tháng dùng làm lịch sử cho forecast/residual. Xem [kiểm toán kỳ ứng viên](HOLDOUT_ELIGIBILITY_AUDIT.md).
2. **Khóa tập ngày và quy tắc loại.** Ghi ngày bắt đầu/kết thúc, múi giờ hoặc quy ước timestamp, LocationID 1–263, horizon 24 giờ và danh sách ngày dự kiến. Khóa cách xử lý DST, duplicate, thiếu giờ/zone/forecast, nhãn không hữu hạn và tổng pickup ngày bằng 0. Phát hiện thiếu nhãn ngày đích sau freeze theo rule đã ghi. Phân biệt ô pickup bằng 0 hợp lệ theo quy tắc dựng panel với ô thiếu do lỗi nguồn.
3. **Khóa cutoff R8.** Tại origin D, F2-R8 lấy trung bình cùng zone và giờ trên đúng D−14, D−21, D−28 và D−35. Thiếu một trong bốn ngày nguồn thì ngày đó thiếu forecast F2-R8. UAS-Q dùng 28 ngày residual hợp lệ gần nhất thỏa d+8 ≤ D. Residual lịch sử được tính bằng forecast cùng giao thức. UAS-Q ghi `NA: cold_start` khi thiếu lịch sử và phép so sánh chính vẫn giữ ngày hợp lệ của Nominal và Greedy. Lưu ID các ngày nguồn theo origin. Claim về feed vận hành cần receipt timestamp được xác minh.
4. **Khóa tập lịch khả thi và solver.** K=10, init top-10 theo forecast giờ đầu (hòa theo zone ID), cap 2 zone thêm mỗi giờ, ngân sách ngày bằng churn của Greedy Cap-2 chạy trên forecast. Churn reset mỗi ngày. Nominal tối đa tổng forecast rồi tối thiểu churn trong dung sai mục tiêu. Khóa SciPy/HiGHS, options, thread, tie-break, tolerance mục tiêu, feasibility/integrality và quy tắc certificate của từng bước. Cấu hình C3 để đối chiếu khi freeze là 30 giây mỗi bước, gap tuyệt đối và tương đối tối đa 1e−8, dung sai mục tiêu 1e−8. Ghi quy ước dấu objective/bound và đơn vị objective. Các nghiệm hòa còn lại phụ thuộc solver.
5. **Khóa metric và kế hoạch phân tích** theo mục 3. Ghi số ngày ghép cặp tối thiểu và mức lỗi dữ liệu/solver tối đa trước nhãn, dựa trên lịch dự kiến, chạy thử kỹ thuật và mục tiêu đánh giá.
6. **Rà toán và chạy thử trên dữ liệu đã xem.** Dùng fixture hoặc May/June để kiểm luồng tạo lịch trước nhãn, kiểm cutoff và đối soát kết quả độc lập. Dùng [gói reviewer](../reviewer/README.md) để rà feasible set, certificate và phép chấm. Ghi phản hồi thực tế và xử lý lỗi ảnh hưởng đến claim dự kiến.
7. **Freeze trước nhãn.** Ghi ID chạy, thời điểm, biên bản xác minh kỳ, origin, nguồn và fingerprint, Git commit hoặc hash code, config, solver/dependencies, phương án phân tích, seed nếu có, cách xử lý lỗi và quy tắc dừng. Khóa quyền đọc nhãn ở bước chấm. Để định danh Raw trước freeze, dùng checksum nguồn hoặc checksum byte từ quy trình niêm phong tệp. Lưu hash forecast, schedule, audit và kết quả khi tạo từng đầu ra.

**Cổng D1.** Kỳ đủ điều kiện và đã xác minh chưa xem, các quyết định ảnh hưởng đến phép so sánh được khóa trước nhãn, quy trình chạy thử truy vết được và review phù hợp phạm vi claim. Nếu căn cứ về mức cải thiện thực tế hoặc CI chưa đủ, có thể khóa phạm vi **chỉ mô tả** trước nhãn sau khi đáp ứng các điều kiện còn lại. Nếu kỳ chưa được xác minh hoặc protocol chưa khóa, giữ NO-GO.

## 3. Chỉ số và cách diễn giải

- **Chỉ số chính đề xuất.** Trên tập ngày có cả Nominal và Greedy hợp lệ, gọi Y(d) là tổng pickup thực ngày d và A(d,p) là pickup mà lịch p bao phủ. Chênh coverage gộp = 100 × Σ[A(d,Nominal) − A(d,Greedy)] / ΣY(d), đơn vị **điểm phần trăm**. Báo số ngày ghép cặp, tổng pickup, coverage gộp từng policy và chênh từng ngày. Báo thêm trung bình chênh coverage theo ngày để đối chiếu đúng chỉ số C3b.
- **Chỉ số phụ.** Churn theo ngày, constrained regret, phân vị thấp coverage ngày, runtime và tỷ lệ lỗi. Negative-gain theo C3b là số giờ mà pickup thực trong tập zone mới thấp hơn khi giữ tập zone của giờ trước, chia cho 23 lần chuyển giờ. Báo mẫu số và số ngày ghép cặp của từng đối chứng.
- **Regret có ràng buộc.** Regret(d,p) = 100 × [A(d,oracle) − A(d,p)] / Y(d). Chỉ chấm khi oracle có certificate và cùng feasible set. Thiếu certificate thì ghi NA cho regret ngày đó. Policy vượt oracle ngoài sai số đã khóa thì dừng và đối soát.
- **Mức chênh thực tế.** Hỏi tác giả hoặc người dùng công cụ số pickup bao phủ thêm tối thiểu đáng quan tâm trên quy mô tham chiếu độc lập. Quy đổi δ = 100 × số pickup tăng tối thiểu / tổng pickup tham chiếu. Cùng lúc chốt số lượt thêm zone có thể chấp nhận. Có thể dùng development để ước lượng mức nhiễu và độ chính xác của phép đo. Ngưỡng δ phải có căn cứ từ quyết định sử dụng.
- **Bất định.** Ghép cặp theo ngày. Nếu dùng CI xác nhận, kiểm nghiệm cách lấy mẫu lại theo block trên dữ liệu mô phỏng có phụ thuộc liên ngày, chu kỳ tuần và số ngày tương ứng. Lấy lại đồng thời tử số và mẫu số rồi tính tỷ số gộp. Khóa cách tạo block, số lần lặp, seed, mức CI và tiêu chí chấp nhận từ mô phỏng. Bootstrap cũ under-cover trong fixture. Nếu CI chưa được kiểm, báo điểm ước lượng và phân bố chênh theo ngày/tháng dưới dạng mô tả. Xem [đánh giá bootstrap](ROLLING_BOOTSTRAP_REPORT.md).
- **Quy tắc kết luận.** Với thiết kế xác nhận, chỉ kết luận đạt mức cải thiện thực tế khi cận dưới CI đã kiểm vượt δ, cổng chất lượng đạt và churn nằm trong giới hạn đã khóa. Nếu CI cắt ngưỡng, kết luận chưa phân định. Với thiết kế mô tả, báo chiều và độ lớn quan sát được kèm giới hạn.

## 4. D2 — chạy, chấm và kiểm toán

1. Chạy theo thứ tự thời gian trong thư mục run mới. Mỗi origin lưu forecast, lịch sử, init, ngân sách và lịch chính sách trước khi truy cập nhãn ngày đích. Trong rolling replay, dữ liệu từ ngày trước chỉ vào forecast hoặc residual sau khi đủ tuổi R8.
2. Chấm lịch đã lưu sau khi ghi hash. Giải hindsight oracle bằng nhãn thực với cùng feasible set. Lưu status, incumbent, bound, absolute/relative gap và runtime của cả hai bước MILP. Tính lại độc lập feasibility, pickup được phủ, churn và regret từ lịch gốc, đồng thời kiểm khóa origin–zone–giờ.
3. Ghi trạng thái của mọi origin dự kiến. Timeout, infeasible, gap vượt ngưỡng và certificate thiếu nhận NA theo phương pháp. Nếu lỗi hạ tầng, giữ attempt và thực hiện quy tắc tiếp tục đã freeze với cùng mã và config. Nếu phát hiện leakage, sai tập lịch khả thi hoặc sửa phương pháp sau khi xem nhãn, dừng claim xác nhận cho kỳ và ghi sự cố.
4. Xuất bảng kết quả chính, đối chứng phụ, bảng thiếu/lỗi và đồ thị chênh coverage–churn theo ngày. Đính kèm manifest run, provenance theo origin, forecast/lịch, certificate, feasibility audit và bảng metric ghép cặp.

**Cổng D2.** Audit đạt và số ngày đạt điều kiện D1. Kết quả âm hoặc chưa phân định vẫn qua cổng chất lượng nếu dữ liệu và phép đo hợp lệ. Nếu số lỗi vượt mức cho phép, báo rõ phần nào còn dùng được và lý do.

## 5. D3 — báo cáo và bàn giao

- Cập nhật paper, claim–evidence, sprint status, gate và mục 5.4 theo evidence. Gắn mỗi claim với kỳ, protocol, số ngày ghép cặp và audit. Ghi rõ availability R8 mô phỏng.
- Đóng gói config, lệnh tái lập, phiên bản/hash, dữ liệu nhỏ có thể chia sẻ và hướng dẫn tải nguồn. Kiểm tra giải nén và tái lập trong thư mục riêng, ghi rõ phụ thuộc Raw/Silver.
- Nếu D1 còn NO-GO, bàn giao bản review V2/C3 cùng danh sách điều kiện mở kỳ trong [Stage D Readiness](STAGE_D_READINESS.md).
