# Kịch bản thuyết trình IS405

Lời dẫn theo thứ tự slide, viết để giải thích ý nghĩa và mốc so sánh của các con số mà không đọc lại nguyên văn. Slides 1–18 là phần trình bày; B1–B7 là lời đáp khi mở phụ lục.

## Slide 1

Em kính chào thầy và hội đồng. Em là Nguyễn Mai Kỳ. Đồ án nối hai việc: xử lý dữ liệu chuyến đi hiệu quả trên Spark và chọn Top-10 vùng đón ổn định theo giờ. Trên trang đầu, 4,1 lần là mức nhanh hơn của Broadcast so với Sort-Merge Join; mức giảm 22,2% lượt thêm vùng được đo trên Yellow Taxi so với Greedy. Phần Spark dùng 101,26 triệu chuyến HVFHV sạch; phần điều phối kiểm chứng trên 10,72 triệu chuyến Yellow Taxi quý ba. Em sẽ trình bày dữ liệu, các phép thử và giới hạn của kết quả.

## Slide 2

Ở New York, nhu cầu tập trung theo vùng và thay đổi theo giờ. Điều đó tạo ra hai bài toán liên tiếp: Spark phải xử lý dữ liệu lệch tải và ghép bảng lớn; bộ điều phối phải chọn 10 trong 263 vùng mà không đổi danh sách chỉ vì nhiễu dự báo. Số “1/4” là dấu hiệu ban đầu: khoảng một phần tư khung chuyển tiếp của MILP bị hụt khách; slide 12 sẽ chỉ ra mẫu số và phép tính. Phần đầu trả lời cách xử lý dữ liệu, phần sau cân bằng độ phủ với độ ổn định.

## Slide 3

Sơ đồ cho thấy hai nhánh dữ liệu. HVFHV có 105,99 triệu chuyến trong năm tháng đầu năm; sau lọc còn 101,26 triệu trên 263 vùng. Yellow Taxi có 33,52 triệu chuyến từ tháng một đến tháng chín; riêng 10,72 triệu chuyến quý ba là kỳ kiểm chứng độc lập. Quy trình Airflow hoàn tất 6/6 tác vụ, còn DuckDB đối soát không phát hiện chênh lệch. Vì vậy các phần sau dùng cùng một nguồn sạch và có thể lần theo cách xử lý.

## Slide 4

Ở biểu đồ trái, 14 vùng nóng trong 261 vùng có hoạt động chiếm 16,02% lượt đón của năm tháng. Ở biểu đồ phải là phép đo riêng cho tháng một: tác vụ chậm nhất mất gấp 7,57 lần trung vị. Hai con số thuộc hai tập thời gian khác nhau. Điểm kỹ thuật là một tác vụ kéo dài có thể giữ cả giai đoạn xử lý chờ, nên ta cần kiểm tra liệu chia khóa có thật sự giúp tổng thời gian hay không.

## Slide 5

Thử nghiệm đầu cho thấy cân bằng tác vụ đẹp hơn chưa chắc chạy nhanh hơn. Salting giảm độ lệch từ 7,57 xuống 4,45 lần, nhưng tổng hợp theo vùng mất 4,40 giây thay vì 2,02 giây, tức chậm gấp 2,18 lần. Lý do là chỉ có 261 nhóm; Spark đã gộp dữ liệu cục bộ và chỉ phải xáo trộn 0,057 MiB. Thêm khóa phụ rồi gộp hai lần tạo thêm chi phí. Thứ tự thời gian này lặp lại trong cả năm tháng, mỗi tháng ba lượt đo.

## Slide 6

Tiếp theo là ghép bảng tuyến đi–đến gồm 63.572 dòng với 101,26 triệu chuyến. Khi Spark tự chọn Broadcast, thời gian trung vị là 6,79 giây, so với 27,88 giây của Sort-Merge Join: nhanh hơn khoảng 4,1 lần. Bảng nhỏ được gửi đến các worker để ghép tại chỗ, thay vì xáo trộn bảng chuyến lớn. Có 10 lượt đo ghép cặp và không ghi nhận spill. Khi tắt Broadcast, AQE và Sort-Merge Join không khác có ý nghĩa thống kê, p=0,160; tức phép thử này chưa đủ bằng chứng kết luận một phương án nhanh hơn phương án kia.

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

Trong 92 ngày HVFHV, MILP chuẩn tăng 13.314 lượt đón so với Greedy Cap-2, nhưng 542 trong 2.116 khung chuyển tiếp, tương đương 25,61%, có lượt đón thực tế giảm sau khi đổi vùng. Ví dụ trên slide minh họa vì sao: dự báo cho rằng đổi vùng sẽ thêm 30 lượt, nhưng thực tế lượt ở vùng mới thấp hơn vùng cũ 50. Vì vậy điểm dự báo cao hơn chưa đủ để kết luận một lần đổi là có lợi.

## Slide 13

Swap-Risk chỉ đổi khi lượt đón dự kiến tăng đủ bù cho phần hụt khách có thể phát sinh. Rủi ro được ước lượng từ sai số cặp vùng mới và vùng cũ trong 28 ngày gần đây; cú sốc cộng chung như mưa hoặc ngày lễ tự triệt tiêu, còn cú sốc theo tỷ lệ chỉ giảm gần đúng. Cùng λ=0,5, mẫu lịch sử thuần (β=0) cho CalRatio 0,59–0,73; thêm sàn L1 25% (β=0,25) đưa tỷ lệ lên 1,11–1,31. Con số 0,465 thuộc trường hợp λ=2,0, không phải phép so cùng λ này. Tham số được chọn trên 61 ngày phát triển. Lọc Top-30 mất 169,6 mili giây; bài toán 263 vùng đầy đủ mất khoảng 1,59 giây mỗi ngày. Công thức ở backup B6.

## Slide 14

Trên HVFHV, độ phủ Swap-Risk là 14,0657%, so với 14,0587% của MILP chuẩn; p=0,744 không đủ kết luận có khác biệt, nhưng cũng không chứng minh tương đương. So với MILP, lượt thêm vùng giảm 21,3% và tỷ lệ khung hụt khách giảm 6,19 điểm phần trăm. So với Greedy, lượt thêm vùng giảm 22,8%, từ 36,47 xuống 28,15 mỗi ngày. c là giới hạn số vùng mới mỗi giờ: ở c=1, lợi thế độ phủ pooled là +0,1793 điểm phần trăm; ở c=2 là +0,0224, tức c=1 gần gấp 8 lần. Trung bình ngày không trọng số của c=1 là +0,1767; đây là cách tính khác pooled.

## Slide 15

Yellow Taxi là phép kiểm chứng chuyển miền trên 10,72 triệu lượt đón quý ba, dùng tham số đã khóa và không chỉnh lại. Nhiễu dự báo cao hơn khoảng 1,7 lần; WAPE là sai số phần trăm tuyệt đối có trọng số, ở đây 24,77%. Độ phủ tăng 0,156 điểm phần trăm so với Greedy; so với MILP chuẩn chênh −0,003 điểm, p=0,744 không đủ kết luận khác biệt và không phải kiểm định tương đương. Lượt thêm vùng giảm 22,2% so Greedy, còn khung hụt khách giảm 7,42 điểm so MILP. Tỷ số hiệu chỉnh rủi ro 1,232 nằm trong ngưỡng 0,5–2,0; cả ba tiêu chí chuyển miền đã đăng ký đều đạt.

## Slide 16

Đây là bản mẫu, chưa triển khai thực tế. Mỗi giờ hệ thống tổng hợp dữ liệu 263 vùng, dự báo 24 giờ, lọc 30 vùng ứng viên rồi chọn Top-10. Trong tám lượt đo, p50 là 169,6 mili giây và cả tám lượt đều có chứng nhận tối ưu. So với giải đủ 263 vùng mất 1.592,2 mili giây, bước lọc nhanh hơn 9,4 lần. Khi đặt giới hạn cực thấp 0,05 mili giây, hệ thống chuyển sang phương án dự phòng hợp lệ thay vì trả về kết quả lỗi.

## Slide 17

Em xin chốt bốn ý. Một, với tổng hợp theo vùng, cách mặc định nhanh hơn Salting 2,18 lần. Hai, ghép bảng tuyến bằng Broadcast nhanh hơn 4,1 lần trong bộ dữ liệu này và tránh 2/2 lần từ chối bộ nhớ ở bài kiểm tra bảng lớn. Ba, mật độ trả khách phía nam phố 60 cao hơn phía bắc; riêng Penn Station có mật độ cao hơn Times Square dù ít lượt hơn. Bốn, Swap-Risk giảm lượt thêm vùng và khung hụt khách theo đúng các mốc MILP hoặc Greedy trên slide. Giới hạn: thử nghiệm Spark trên cụm đơn máy; hai nguồn đều ở NYC; lượt đón quan sát không phải toàn bộ nhu cầu chưa phục vụ, và số vùng thay đổi không đo quãng đường xe chạy rỗng. Vùng 61 đóng góp 46,9% lợi ích độ phủ HVFHV, nên kết quả cũng nhạy với vùng này.

## Slide 18

Em xin cảm ơn thầy và hội đồng. Nếu cần xem số liệu chi tiết, em đã chuẩn bị bảy trang backup: dữ liệu và ghép tuyến, AQE và bộ chọn metadata, mật độ Manhattan, cùng công thức và đối chứng các quy tắc điều phối. Em xin sẵn sàng trả lời câu hỏi.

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

Backup B6 kiểm tra Proposition 1 trên 92 ngày và bốn chế độ, tổng cộng 368 lượt kiểm tra; không lượt nào vi phạm cận trên. Bốn hàng lần lượt cho thấy: 18,11 giờ nghẽn và không hết ngân sách; 7,22 giờ nghẽn, 0,03 giờ hết ngân sách; 13,62 giờ nghẽn, 2,63 giờ hết ngân sách; và 11,98 giờ nghẽn, không hết ngân sách. Độ chặt nằm từ 56,65% đến 82,74%. Hệ số 2 căn 2 giải thích vì sao sai số L1 hai phía có thể lớn hơn hụt khách một phía; tỷ lệ hiệu chỉnh lý thuyết ở Pure Diag L1 xấp xỉ 2,83.

## Backup B7

Backup B7 trả lời câu hỏi vì sao không dùng một quy tắc đơn giản hơn. Ở số lượt thêm vùng gần nhau, Hysteresis có 13,99% khung hụt khách so với 19,42% của Swap-Risk; UAS-Q còn 11,48%. Tuy nhiên độ phủ cũng giảm lần lượt 0,047 và 0,119 điểm phần trăm so Swap-Risk. Vì vậy Hysteresis và UAS-Q tốt hơn theo chỉ số hụt khách, còn Swap-Risk giữ độ phủ cao hơn. Kết luận là có đánh đổi; không khẳng định Swap-Risk thắng mọi thước đo.
