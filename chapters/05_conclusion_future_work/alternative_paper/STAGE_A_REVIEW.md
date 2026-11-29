# Stage A — review nền V2 sau hợp nhất V2–V3

**Ngày:** 29/11/2026 · **Kết quả:** hoàn tất review kỹ thuật nội bộ trong phạm vi nêu dưới đây; chưa phải review độc lập hoặc bản sẵn sàng nộp. V3 là đề xuất chưa triển khai, không phải kết quả V2.

## Phạm vi và kết quả

| Kiểm tra | Kết quả và giới hạn |
|---|---|
| Provenance | 75/75 đường dẫn/hash trong `experiment_manifest.json` khớp với file hiện tại; `stage_a_review_20261129_01/manifest_hash_check.json`. Hash không chứng minh thời điểm đã xem nhãn hay feed đến đúng lúc. |
| Kết quả paper | `audit_manuscript_tables.py`: 54 giá trị trong bảng forecast và policy khớp artifact đến bốn chữ số thập phân; `manuscript_tables_check.json`. Đây không phải kiểm chứng mọi câu prose/caption. |
| Tests | 8 unit tests PASS; `check_decision.py` PASS brute-force lexicographic trên hai bài toán nhỏ và ràng buộc; `check_features.py` PASS causal cutoff, seasonal, calendar lag, DST. Log đầy đủ trong thư mục audit. |
| Links | 17 liên kết Markdown tương đối của năm tài liệu đã chọn được kiểm tra, không thiếu tại thời điểm chạy; `document_link_check.json`. Check không xác minh mọi URI hoặc sự hiện diện trong bản package. |
| Dữ liệu/quy trình | Lưu nguyên 81 dòng quarantine DST; 41.225 zero chỉ mô tả snapshot được audit. May F0/F3/F4 D−1 có leakage, June sau sửa đã được thiết kế khi May đã xem. Timezone, upstream completeness và feed arrival vẫn chưa được nguồn xác nhận. |
| Lý thuyết đề xuất | Công thức UAS/CVaR trong mục 3.6 là thiết kế chưa triển khai, chưa chứng minh novelty hay được review toán độc lập. Không đưa thành kết quả hoặc đóng góp đã xác nhận. |
| Literature | Scoping bổ sung, giới hạn và phiên bản được ghi trong `SEARCH_LEDGER.md`. Cohen đã nghiên cứu stable top-K/switching budget; forecasting-to-decision và CVaR có tiền lệ. Không claim “first” hoặc systematic review. |

## Audit narrative và số liệu

V2 là backtest lịch sử quan sát, không chứng minh unmet demand, dispatch, thời gian chờ, doanh thu hoặc tác động nhân quả. Tỷ lệ giảm churn V2 May/June là kết quả mô tả theo phiên và protocol riêng; khoảng bootstrap của June F2 P4–P2 chứa 0. F4 June là phân tích phụ chưa hiệu chỉnh nhiều phép so sánh. P4 tối ưu objective forecast theo solver và ràng buộc; không suy ra tối ưu realized. O2 original schedule không lưu, replay hậu kiểm được định danh riêng.

Tài liệu tham khảo 5–8 trong paper là bối cảnh, không phải baseline có thể so trực tiếp. Tài liệu 10–11 bổ sung về CVaR và risk-sensitive decision-focused learning cho hướng đề xuất; v11 không tuyên bố đã tái lập các phương pháp này. Chưa có venue, chưa kiểm định tương thích template hay yêu cầu nộp.

## Lệnh chạy trong repo

```bash
.venv/bin/python -m unittest discover -s scripts/chapter_05/alternative_paper -p 'test_*.py' -v
.venv/bin/python scripts/chapter_05/alternative_paper/check_decision.py
.venv/bin/python scripts/chapter_05/alternative_paper/check_features.py
.venv/bin/python scripts/chapter_05/alternative_paper/audit_manuscript_tables.py --output data/benchmarks/alternative_pickup_hotspots/stage_a_review_20261129_01/manuscript_tables_check.json
```

Output audit đã tồn tại: audit script sẽ từ chối ghi đè; dùng output mới khi chạy lại. Logs được lưu dưới `data/benchmarks/alternative_pickup_hotspots/stage_a_review_20261129_01/`. 75 manifest hashes được tính lại từ file bằng SHA-256; đối chiếu link là phép kiểm đường dẫn tĩnh, không xác nhận nội dung bên ngoài.

## Release và điều kiện hoàn thành

`release/DETOUR_5_4_REVIEW_20261129_v10.zip` là snapshot V2 trước hợp nhất; giữ nguyên. `release/DETOUR_5_4_REVIEW_20261129_v11.zip` là bản review mới gồm paper V2 + đề xuất V3 và log Stage A. Bản v11 được kiểm ZIP và embedded SHA-256; record kiểm tra giải nén nằm cạnh release sau khi chạy, không tự nhận xác nhận trước khi chạy. Raw TLC và toàn bộ Silver không đi kèm; lookup và shapefile được đóng gói. Tái lập end-to-end và clean-install vẫn chưa được kiểm tra.

**Chưa chốt nộp:** cần chọn venue, rà formatting và yêu cầu venue, review độc lập nội dung/kết luận, tiếp tục literature theo phạm vi đóng góp; nguồn upstream, timezone và data availability phải được xác minh hoặc giữ dưới dạng giả định/giới hạn. V3 cần chặng B–D của plan; không có benchmark hay training V3 trong Stage A.
