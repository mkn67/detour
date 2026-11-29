# V3 — kết quả characterization thăm dò F2

Ngày 29/11/2026. Protocol: `CHARACTERIZATION_PROTOCOL.md`; script `scripts/chapter_05/alternative_paper/v3/characterize_f2.py`. Output `data/benchmarks/alternative_pickup_hotspots/v3/characterization_20261129_01/`. May/June đã xem; final labels dùng hồi cứu và arrival không biết. Nghiên cứu này không xác nhận ổn định ngoài mẫu, không tính khoảng tương quan hay bằng chứng nhân quả.

| Chỉ số | May | June |
|---|---:|---:|
| Ngày / zone | 31 / 263 | 30 / 263 |
| Số zone–giờ khớp | 195.672 | 189.360 |
| Residual trung bình (chuyến/zone–giờ) | −1,0150 | −0,8493 |
| Block bootstrap CI 95% cho bias | [−3,8980; 1,1827] | [−3,0433; 1,1051] |
| MAE F2 (chuyến/zone–giờ) | 14,0945 | 14,4242 |
| Top-10 forecast overlap giữa hai giờ | 80,63% | 80,90% |
| Block bootstrap CI 95% overlap | [80,31%; 80,88%] | [80,35%; 81,36%] |
| Margin forecast trung bình hạng 10–11 (chuyến/giờ) | 9,93 | 9,09 |
| Pooled residual Pearson cùng zone–giờ ngày kế tiếp, đã trừ mean zone–giờ của chính tháng | 0,161 | 0,111 |
| Median tương quan residual của cặp zone cùng borough/cùng giờ theo ngày | 0,220 | 0,226 |
| Số ngày P4 realized coverage thấp hơn P2 | 5/31 | 12/30 |

Overlap tính theo forecast P1, không phải P2 hay sự ổn định ground truth; đo trung bình 23 chuyển tiếp trong ngày, không tính qua đêm. Bootstrap ghép theo ngày: 1.000 lần, block bảy ngày, không suy ra uncertainty toàn tập dân số/ngoài thành phố. Correlations được tính sau khử bias zone–giờ bằng chính tháng đang xem; như vậy có tính mô tả in-sample. Median của 177.012/177.362 cặp-zone-giờ có cùng borough là thống kê trên các cặp phụ thuộc nhau, không phải số mẫu độc lập; không có CI hoặc phép so với null, không suy ra tính láng giềng. P4/P2 là so sánh policy, không chỉ ra nguyên nhân của chênh lệch.

## Lợi ích chuyển vùng đã ghi

Phép kiểm `switch_gain_audit.py` so tổng lượt của tập zone được thêm và tập bị bỏ ở giờ mục tiêu trong schedule P2 đã lưu, không ghép cặp một–một. May có 672 giờ đổi vùng, forecast gain dương ở cả 672 giờ; realized gain âm ở 148 giờ và bằng 0 ở 3 giờ. June có 645 giờ đổi vùng, forecast gain dương ở cả 645 giờ; realized gain âm ở 153 giờ. Không tính các giờ không đổi và không suy đây là kết quả can thiệp hay chứng minh một ngưỡng UAS sẽ cải thiện coverage. Chi tiết `switch_gain_20261129_01/switch_gains.csv`; tổng số zone thêm 1.164 và 1.087 được kiểm lại với churn P2 V2.

## Bổ sung hậu kiểm: mức forecast và top-10 thực tế

Phân tích bổ sung được quyết định sau protocol ban đầu, do đó chỉ là hậu kiểm thăm dò. Bảng `distribution_rank_20261129_01/forecast_level_dispersion.csv` chia các ô thành bốn nhóm theo mức F2 trong từng tháng; độ lệch chuẩn residual tăng từ 8,27 lên 46,48 chuyến ở nhóm thấp nhất so với cao nhất của May, và từ 7,43 lên 48,09 ở June. Điều này mô tả dispersion khác nhau theo mức forecast, chưa là kiểm định heteroscedasticity sau khi điều kiện hóa thời gian và zone. Top-10 theo snapshot thực tế có overlap trung bình giữa hai giờ 76,37% May và 76,52% June; hòa được xử lý bằng zone ID, không tính qua đêm. Đây không phải forecast overlap và không phải kiểm định rank volatility ngoài mẫu.

## Gate B3

- **Persistence và mismatch gain:** có tín hiệu mô tả trong hai tháng F2 đã xem; chưa có bằng chứng ngoài mẫu hay theo model khác.
- **Spatial/temporal error dependence:** có thống kê tương quan dương trong định nghĩa trên, nhưng mẫu chỉ 30/31 ngày, chưa có null/block-CI cho tương quan hay kiểm drift/conditioning. Chưa đủ chứng minh covariance dùng được cho scenario ngoài mẫu.
- **Heteroscedasticity, rank volatility và nguồn feed:** bảng summary theo giờ/borough có sẵn để tiếp tục; chưa kiểm định heteroscedasticity hay tính ổn định rank theo ground truth, và receipt time chưa xác minh. Không tuyên bố các mục này đã xác nhận.
- **Kết luận:** GO cho nghiên cứu tiếp và thiết kế validation; NO-GO cho claim dependence ổn định, scenario calibration point-in-time thực tế và nghiệm phương pháp mới ở giai đoạn này. Không dùng May/June làm holdout V3.
