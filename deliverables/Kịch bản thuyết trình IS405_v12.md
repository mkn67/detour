# Kịch bản thuyết trình IS405 (v12)

Lời dẫn theo thứ tự slide, viết để giải thích ý nghĩa và mốc so sánh của các con số mà không đọc lại nguyên văn. Slides 1–19 là phần trình bày; B1–B8 là lời đáp khi mở phụ lục.

## Slide 1

Em kính chào thầy và hội đồng. Em là Nguyễn Mai Kỳ. Đồ án nối hai việc: xử lý dữ liệu chuyến đi hiệu quả trên Spark và chọn Top-10 vùng đón ổn định theo giờ. Trên trang đầu, 4,1 lần là mức nhanh hơn của Broadcast so với Sort-Merge Join; mức giảm 22,2% lượt thêm vùng được đo trên Yellow Taxi so với Greedy. Phần Spark dùng 101,26 triệu chuyến HVFHV sạch; phần điều phối kiểm chứng trên 10,72 triệu chuyến Yellow Taxi quý ba. Em sẽ trình bày dữ liệu, các phép thử và giới hạn của kết quả.

## Slide 2

Ở New York, nhu cầu tập trung theo vùng và thay đổi theo giờ. Điều đó tạo ra hai bài toán liên tiếp: Spark phải xử lý dữ liệu lệch tải và ghép bảng lớn; bộ điều phối phải chọn 10 trong 263 vùng mà không đổi danh sách chỉ vì nhiễu dự báo. Khoảng một phần tư khung chuyển tiếp của MILP bị hụt khách, trên nền Greedy đã ở mức 23%; slide 12 sẽ chỉ ra mẫu số, phép tính và độ hụt so kỳ vọng. Phần đầu trả lời cách xử lý dữ liệu, phần sau cân bằng độ phủ với độ ổn định.

## Slide 3

Sơ đồ cho thấy hai nhánh dữ liệu. HVFHV có 105,99 triệu chuyến trong năm tháng đầu năm; sau lọc còn 101,26 triệu trên 263 vùng. Yellow Taxi có 33,52 triệu chuyến từ tháng một đến tháng chín; riêng 10,72 triệu chuyến quý ba là kỳ kiểm chứng chuyển miền giữa hai loại hình dịch vụ trên cùng hệ 263 vùng NYC. Quy trình Airflow hoàn tất 6/6 tác vụ, còn DuckDB đối soát không phát hiện chênh lệch. Vì vậy các phần sau dùng cùng một nguồn sạch và có thể lần theo cách xử lý.

## Slide 4

Ở biểu đồ trái, 14 vùng nóng trong 261 vùng có hoạt động chiếm 16,02% lượt đón của năm tháng. Ở biểu đồ phải là phép đo riêng cho tháng một: tác vụ chậm nhất mất gấp 7,57 lần trung vị. Hai con số thuộc hai tập thời gian khác nhau. Điểm kỹ thuật là một tác vụ kéo dài có thể giữ cả giai đoạn xử lý chờ, nên ta cần kiểm tra liệu chia khóa có thật sự giúp tổng thời gian hay không.

## Slide 5

Thử nghiệm đầu cho thấy cân bằng tác vụ đẹp hơn chưa chắc chạy nhanh hơn. Salting giảm độ lệch từ 7,57 xuống 4,45 lần, nhưng tổng hợp theo vùng mất 4,40 giây thay vì 2,02 giây, tức chậm gấp 2,18 lần. Lý do là chỉ có 261 nhóm; Spark đã gộp dữ liệu cục bộ và chỉ phải xáo trộn 0,057 MiB. Thêm khóa phụ rồi gộp hai lần tạo thêm chi phí. Thứ tự thời gian này lặp lại trong cả năm tháng, mỗi tháng ba lượt đo.

## Slide 6

Tiếp theo là ghép bảng tuyến đi–đến gồm 63.572 dòng với 101,26 triệu chuyến. Khi Spark tự chọn Broadcast, thời gian trung vị là 6,79 giây, so với 27,88 giây của Sort-Merge Join: nhanh hơn khoảng 4,1 lần. Bảng nhỏ được gửi đến các worker để ghép tại chỗ, thay vì xáo trộn bảng chuyến lớn. Có 10 lượt đo ghép cặp và không ghi nhận spill. Khi tắt Broadcast, AQE và Sort-Merge Join không khác có ý nghĩa thống kê, p=0,160; phép thử chưa đủ bằng chứng kết luận một phương án nhanh hơn phương án kia. Salting làm bảng OD tăng 39,7% và thời gian tăng 16,1%.

## Slide 7

Ở dữ liệu NYC, AQE gộp phân vùng nhưng không tách khóa nóng: tháng một có 19,99 triệu chuyến và gộp từ 200 phân vùng xuống 5; trong 10/10 kế hoạch của tập 101,26 triệu chuyến có gộp và không có lần nào tách khóa. Điều kiện tách không được kích hoạt vì phân vùng không đồng thời vượt 16 MiB và hai lần trung vị. Phép thử mô phỏng 96 lượt gồm hai quy mô, 2 triệu và 10 triệu chuyến, với Zipf 2,0. Riêng ở 10 triệu, AQE tách khóa ở 8/8 block và độ lệch tác vụ giảm từ 1,81 xuống 1,21. Trong phép thử 96 lượt, Salting chậm hơn AQE-Skew 14,8%.

## Slide 8

Bộ chọn đọc metadata ở footer Parquet, mất trung vị 0,684 mili giây, nhanh hơn lấy mẫu khoảng 670 lần. Cả 6/6 ô kiểm chứng mới được đối soát; regret trung vị so với Oracle là 3,69%, dưới ngưỡng 5%. Với bảng 25 MiB, Broadcast mất 17,03 giây so với 35,27 giây của Sort-Merge Join. Ở 80 MiB, Broadcast bị GC làm chậm còn 4,07 giây, trong khi AQE mất 2,39 giây. Ở bảng 240 MiB, bộ chọn chặn BroadcastExchange cả hai lần do ước tính vượt ngưỡng an toàn. Vì thế Oracle đạt, nhưng tiêu chí so với phương án cố định an toàn chưa đạt ở ô 80 MiB; không nên nói toàn bộ G3 đã đạt.

## Slide 9

Từ các phép thử rút ra ba quy tắc. Với ít nhóm khóa như 261 vùng, đừng thêm Salting: mặc định nhanh hơn 2,18 lần. Với bảng tra cứu 10–25 MiB, ưu tiên Broadcast: ghép nhanh hơn 4,1 lần trong phép thử này. Với bảng lớn hoặc lệch, đọc metadata mất 0,684 mili giây và kiểm tra kế hoạch thực thi cùng giới hạn bộ nhớ. Mốc an toàn 244,8 MiB là 90% của trần 272 MiB trong cấu hình 2 core mỗi executor, heap 1.500 MiB; không áp dụng tự động cho cụm khác.

## Slide 10

Đây là đầu ra mô tả ở tầng Gold: bản đồ tô màu và độ cao theo mật độ lượt trả khách trên mỗi kilômét vuông, không phải tổng lượt tuyệt đối. Trong 19,99 triệu lượt trả khách tháng một, mật độ trung vị phía nam phố 60 cao gấp 2,91 lần ban ngày và 2,57 lần ban đêm so với phía bắc. Penn Station có 101 nghìn lượt, thấp hơn Times Square với 147 nghìn, nhưng mật độ lại cao hơn: 291 nghìn so với 280 nghìn lượt trên mỗi kilômét vuông. Đây là mô tả không gian, không phải kết luận nhân quả.

## Slide 11

Ở phần điều phối, độ phủ là phần trăm lượt đón quan sát nằm trong Top-10; lượt thêm vùng mỗi ngày là số vùng mới được đưa vào danh sách. Mỗi giờ chọn 10 trong 263 vùng; danh sách cố định ổn định nhưng dễ bỏ lỡ khi nhu cầu đổi. Greedy Cap-2 giới hạn tối đa hai vùng mới mỗi giờ, nhưng vẫn thêm trung bình 36,47 vùng mỗi ngày qua các khung chuyển tiếp. Mục tiêu tiếp theo là giữ độ phủ mà chỉ đổi danh sách khi lợi ích đủ chắc.

## Slide 12

Trong 92 ngày HVFHV, MILP chuẩn bao phủ thêm 13.314 lượt đón so với Greedy Cap-2. Tỷ lệ khung chuyển tiếp có lượt đón thực tế giảm là 25,61% với MILP và 23,02% với Greedy, chênh khoảng 2,59 điểm phần trăm; độ hụt lãi so với kỳ vọng đạt 19,3% ở Greedy và 20,1% ở MILP (41,68 xuống 33,30 lượt/lần đổi). Ví dụ trên slide minh họa một lần đổi dự báo +30 lượt nhưng thực tế làm hụt 50 lượt.

## Slide 13

Swap-Risk chỉ đổi khi lượt đón dự kiến tăng đủ bù cho phần hụt khách có thể phát sinh. Rủi ro được ước lượng từ sai số cặp vùng mới và vùng cũ trong 28 ngày gần đây; cú sốc cộng chung như mưa hoặc ngày lễ tự triệt tiêu, còn cú sốc theo tỷ lệ chỉ giảm gần đúng. Cùng λ=0,5, mẫu lịch sử thuần (β=0) cho CalRatio 0,59–0,73; thêm sàn L1 25% (β=0,25) đưa tỷ lệ lên 1,11–1,31. Con số 0,465 thuộc trường hợp λ=2,0, không phải phép so cùng λ này. Tham số được chọn trên 61 ngày phát triển. Kiểm toán hậu kiểm V6 (tag `v6-frontier-mechanism-frozen`) xác nhận thêm: qua toàn dải λ ∈ [0,1; 2,0], Swap-Risk giữ CalRatio ∈ [1,058; 1,331] với 92/92 chứng chỉ tối ưu, còn Pure SAA ở [0,427; 0,768] và timeout 31–82/92 ngày ở λ ≥ 1. Công thức và Proposition 2 bất biến quy mô ở backup B6/B8.

## Slide 14

Trên HVFHV, độ phủ Swap-Risk 14,0657% và MILP chuẩn 14,0587%, chênh +0,0070 điểm %. Chưa có kiểm định tương đương cho cặp này; chỉ nói kết quả quan sát không mất độ phủ. So MILP, lượt thêm vùng giảm 21,3%, khung hụt khách giảm 6,19 điểm %. So Greedy, lượt thêm vùng giảm 22,8%, từ 36,47 xuống 28,15/ngày. Ở K=10, c=1, chênh lệch độ phủ là +0,1767 điểm % theo trung bình ngày không trọng số và +0,1793 điểm % theo ước lượng gộp hiển thị trên biểu đồ. Kiểm toán hậu kiểm V6 tại ~28 lượt/ngày (MBB-7d) xác nhận Swap-Risk giữ độ phủ ngang ConstCost_g15, PropConstCost_k0.05 và Pure Diag L1 nhưng giảm neg-gain có ý nghĩa thống kê lần lượt −2,36 pp (p=0,00195), −1,89 pp (p=0,00781) và −1,89 pp (p=0,00049).

## Slide 15

Yellow Taxi là phép kiểm chứng chuyển miền đã khóa tham số trên 10,72 triệu lượt đón quý 3 (chỉ duy nhất điểm Swap-Risk λ=0,5 V5 giữ nhãn `pre-locked zero-shot`; toàn bộ lưới quét V6 mang nhãn `post-hoc`). Mức tăng độ phủ +0,156 điểm % so Greedy đến từ lookahead MILP nói chung, không phải riêng Swap-Risk. Swap-Risk giữ độ phủ gần MILP (37,7940% vs 37,7969%; p=0,744, không phải kiểm định tương đương), giảm lượt thêm vùng 22,2% so Greedy và giảm khung hụt khách 7,42 điểm % so MILP. CalRatio 1,232 nằm trong khoảng H3 [0,5;2,0]; H3 là ngưỡng chấp nhận rộng còn CalRatio ≥ 1 mới là mốc đọc chặt chống lạc quan. Kiểm toán hậu kiểm V6 tại cùng mức churn (~28,5/ngày) giải thích vì sao ConstCost_g15 ở V5 trông sát (−0,23 pp): do g=15 tụt churn về 26,64; khi ghép churn ở ConstCost_g10 (28,35), Swap-Risk giảm neg-gain −1,37 pp (p=0,02905) và thắng PropCost_k0.08 −2,88 pp (p=0,00049).

## Slide 16

Đây là bản mẫu, chưa triển khai thực tế. Mỗi giờ hệ thống tổng hợp dữ liệu 263 vùng, dự báo 24 giờ, lọc 30 vùng ứng viên rồi chọn Top-10. Trong tám lượt đo, p50 là 169,6 mili giây (max 249 ms) và cả tám lượt đều có chứng nhận tối ưu. So với giải đủ 263 vùng mất 1.592,2 mili giây, bước lọc nhanh hơn 9,4 lần. Khi đặt giới hạn cực thấp 0,05 mili giây, hệ thống chuyển sang phương án dự phòng hợp lệ thay vì trả về kết quả lỗi.

## Slide 17

Slide 17 mở rộng giá trị ứng dụng của nhánh Alt Paper sang bốn nhóm thực tiễn dựa trên lớp bài toán tổng quát *Predict-then-Optimize với ràng buộc churn và rủi ro*, đồng thời giữ đúng ranh giới khoa học: đồ án mới đo pickup quan sát và churn danh sách, chưa đo trực tiếp chi phí km rỗng, ROI hay dữ liệu thương mại điện tử. Thứ nhất, cho nền tảng gọi xe (Grab, Uber, Be, Gojek): giữ Top-10 điểm đón ổn định giúp tài xế tin gợi ý và hạn chế chạy đuổi theo các khung hụt khách (negative-gain), tập trung ngân sách thưởng ROI cao hơn và chỉ bật tăng giá (surge) tại vùng nhu cầu bền vững. Thứ hai, cho đội xe & logistics: nhìn trước 24 giờ đã lọc nhiễu để điều xe rỗng chờ sẵn trước giờ cao điểm, và chọn ứng viên ổn định dài hạn để quy hoạch trạm sạc EV hay điểm trung chuyển. Thứ ba, cho đô thị thông minh: bố trí sẵn cảnh sát giao thông/cứu hộ tại các stable hotspots và điều chỉnh tuyến buýt hoặc micro-transit theo khung giờ. Thứ tư, mở rộng sang lĩnh vực khác như chọn Top-10 sản phẩm trang chủ ổn định UX trong thương mại điện tử (tránh mã dự báo cao nhưng hoàn trả/doanh thu thực thấp) và ưu tiên bổ sung hàng ở 10 kho ổn định để giảm chi phí luân chuyển liên kho.

## Slide 18

Em xin chốt ba ý. Một, DETOUR: Baseline ND2 nhanh hơn Salting 2,18 lần, Broadcast ND3 nhanh hơn SMJ 4,1 lần. Hai, AQE coalescing xuất hiện trên NYC, skew split chỉ ở mô phỏng 10M; bộ chọn metadata mất 0,684 ms. Ba, Gold: mật độ Nam Manhattan cao hơn 2,91 lần ban ngày; Swap-Risk giảm lượt thêm vùng 21,3% so MILP trên HVFHV và 22,2% so Greedy trên Yellow Taxi, và kiểm toán V6 hậu kiểm khẳng định ưu thế riêng về giảm khung hụt khách trên đường biên 6 họ (Branch A, backup B8). Bốn giới hạn: thử nghiệm Spark trên một máy; ngưỡng theo trần BroadcastExchange và có ca 80 MiB bị GC; hai nguồn cùng NYC; lượt đón quan sát không phải nhu cầu chưa phục vụ và số vùng đổi không đo quãng đường xe rỗng. Zone 61 đóng góp 46,9% mức tăng độ phủ HVFHV.

Nếu được hỏi vì sao dùng Spark khi DuckDB nhanh hơn: trong WP-M3 GROUP BY high-cardinality tại 1,487/4,465/7,929 GiB, DuckDB 2/4 GiB đạt 3,16–3,17 / 11,86–12,39 / 32,21–34,99 giây; Spark 2×1.500 MiB mất 63,84 / 148,89 / 271,35 giây (gồm SparkSession). Trên một máy, DuckDB nhanh hơn Spark 8–20 lần ở mọi mốc đo, kể cả khi spill ra đĩa; không nên dùng Spark cho workload vừa RAM một máy. Mục tiêu của benchmark Spark là giải phẫu cơ chế lệch tải phân tán, còn lợi thế của Spark trên cụm nhiều nút chưa được kiểm chứng do Pha 2 đã hoãn.

## Slide 19

Em xin cảm ơn thầy và hội đồng. Nếu cần xem số liệu chi tiết, em đã chuẩn bị tám trang backup (B1–B8): dữ liệu và ghép tuyến, AQE và bộ chọn metadata, mật độ Manhattan, công thức/kiểm chứng và kiểm toán đường biên 6 họ V6. Em xin sẵn sàng trả lời câu hỏi.

## Backup B1

Backup B1 giải thích cách dữ liệu tháng một giảm từ 20,94 triệu xuống 19,99 triệu chuyến sau năm bước lọc: loại 848.775 dòng do mã vùng không hợp lệ, 2.749 do thời gian/quãng đường, 95.639 do cước ngoài ngưỡng và 113 do thời lượng/tốc độ; tổng cộng 947.276 dòng, tương đương 4,524%. DuckDB đối soát không lệch và Airflow hoàn tất 6/6 tác vụ, 36/36 dòng metadata hợp lệ. Ở dữ liệu năm tháng, 14 vùng vượt ngưỡng P95 chiếm 16,02% lượt đón trên 261 vùng có hoạt động. LaGuardia, Crown Heights North và JFK là ba vùng dẫn đầu.

## Backup B2

Backup B2 so sánh bốn cách ghép trên 101,26 triệu chuyến, mỗi cách 10 lượt. Broadcast tự chọn mất 6,788 giây, bằng 0,244 lần SMJ (khoảng 4,1 lần nhanh hơn; khoảng tin cậy 95% của tỷ số 0,221–0,254; p-Holm=0,0059). AQE Skew mất 28,189 giây so với 27,884 của SMJ; tỷ số 1,019 và p-Holm=0,1602 nên không có khác biệt có ý nghĩa. Salting mất 32,345 giây, chậm hơn SMJ 16,1% (p-Holm=0,0059). Salting cũng tăng bảng tuyến 39,7% và CPU 18,6%.

## Backup B3

Backup B3 tách hai thí nghiệm để tránh trộn tỷ lệ. Trong 96 lượt, Salting chậm hơn AQE-Skew 14,8%. Trong phép thử riêng 40 lượt, AQE-Skew mất 3,315 giây, còn chia dải mất 4,412 giây; AQE nhanh hơn 25,7%, và nhanh hơn Salting 20,0% trong chính phép thử đó. Đây là hai mẫu và phép so sánh riêng. Kế hoạch vật lý cho thấy Catalyst chuyển chia dải về hash partitioning ở cả 8/8 block.

## Backup B4

Backup B4 trình bày sáu ô kiểm chứng mới. G1 đạt: bộ chọn tránh cả 2/2 lần Broadcast bị từ chối ở 240 MiB. G2 đạt: đọc metadata mất 0,684 mili giây. Với G3, regret trung vị so Oracle là 3,69%, đạt ngưỡng dưới 5%, nhưng so với lựa chọn cố định an toàn thì chưa đạt vì ô 80 MiB chậm hơn 70,13% do GC. Mô hình ước tính bảng 80 MiB cần khoảng 177,5 MiB trong heap trước overhead, góp phần gây GC; mốc an toàn 108,29 MiB suy ra từ ngưỡng bộ nhớ và chỉ áp dụng cho cấu hình thử nghiệm.

## Backup B5

Backup B5 có chi tiết bản đồ. Manhattan gồm 69 vùng: 41 phía nam, 23 phía bắc và 5 vùng cắt qua ranh phố 60. Ban ngày, Penn Station có 101.155 lượt trả khách trên diện tích 0,3475 km², nên mật độ 291.115/km²; Times Square có 147.209 lượt trên 0,5256 km², mật độ 280.055/km². So sánh trung vị vùng Nam/Bắc cho tỷ lệ 2,91 lần ban ngày và 2,57 lần ban đêm.

## Backup B6

Backup B6 trình bày cận chứng minh giải tích Proposition 1 và numerical sanity check mã nguồn trên 92 ngày × bốn chế độ, tổng cộng 368 lượt kiểm tra với 0 vi phạm cận trên. Bốn hàng lần lượt cho thấy: 18,11 giờ nghẽn và không hết ngân sách; 7,22 giờ nghẽn, 0,03 giờ hết ngân sách; 13,62 giờ nghẽn, 2,63 giờ hết ngân sách; và 11,98 giờ nghẽn, không hết ngân sách. Độ chặt nằm từ 56,65% đến 82,74%. Bổ sung V6 Stage 2C: tương quan hạng Spearman giữa cận Proposition 1 và lợi thế thực tế MILP − Greedy đạt ρ=0,7767 gộp c=1..3 (n=276, p=6,26e-57) và ρ=0,6192 trong riêng c=1 (p=4,73e-11). Hệ số 2 căn 2 giải thích vì sao sai số L1 hai phía có thể lớn hơn hụt khách một phía; tỷ lệ hiệu chỉnh lý thuyết ở Pure Diag L1 xấp xỉ 2,83.

## Backup B7

Backup B7 đối chứng ở mức lượt thêm vùng/ngày gần nhau. Hysteresis (13,99%) và UAS-Q (11,48%) giảm khung hụt khách nhưng làm tụt độ phủ (14,0187% và 13,9469%). Ở kiểm toán V6 (~28/ngày, MBB-7d 13 khối): cả 4 họ MILP (Swap-Risk, Pure Diag L1, ConstCost, PropConstCost) đạt độ phủ tương đương (≤0,01 pp), còn Swap-Risk giảm neg-gain có ý nghĩa so với ConstCost (−2,36 pp HVFHV p=0,00195; −1,37 pp Yellow vs g=10 p=0,02905) và PropConstCost (−1,89 / −2,88 pp). Chi tiết đường biên 6 họ và cơ chế xem B8.

## Backup B8

Backup B8 tổng hợp kiểm toán hậu kiểm V6 (`v6-frontier-mechanism-frozen`, 45 cấu hình × 6 họ × 92 ngày trên HVFHV D2 và Yellow Taxi), chốt nhánh **Branch A — Method + Mechanism + Diagnostics** và hoãn/bỏ Chicago TNP theo cổng `OPTIONAL_2DAY_CAP`. Ba kết luận chính: (1) Tách 2 trục Pareto: các họ MILP ngang nhau về Coverage vs Churn (ConstCost giữ real gain/swap cao nhất 38,85 vs 36,74 HVFHV), còn Swap-Risk giảm mạnh Neg-Gain vs Churn ở ~28/ngày so với ConstCost (−2,36 pp HVFHV; −1,37 pp Yellow) và PropConstCost (−1,89 / −2,88 pp); (2) So với Pure Diag L1 chuẩn hóa $2\sqrt{2}$: Swap-Risk thắng trên HVFHV (−1,89 pp, p=0,00049) và Yellow sát churn λ=0,5 (−1,51 pp, p=0,03125; hòa ở λ=0,75 churn thấp hơn 27,04), giữ `CalRatio ∈ [1,058; 1,331]` với 92/92 chứng chỉ; (3) Ba cơ chế giải phẫu: chặn 48,1% swap lỗ ở tầng High-σ̂ (vs 32,2% ConstCost), bất biến quy mô Cao điểm/Thấp điểm (Prop. 2 — ConstCost_g10 phạt thừa Thấp điểm Yellow chỉ còn 636 vs 714 swap; PropCost hỏng Thấp điểm với 28,26% neg-gain > Nominal 27,17%), và tương quan Spearman Proposition 1 ρ=0,7767 gộp / 0,6192 tại c=1.
