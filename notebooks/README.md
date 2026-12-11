# Notebook theo nội dung đồ án

| Nội dung | Notebook hiện có | Mục đích |
|---|---|---|
| **1 — Môi trường/khảo sát** | Chưa có | Quy trình xử lý và khảo sát nằm trong `scripts/chapter_02/`. |
| **2 — Aggregation** | `chapter_03/02_benchmark_aggregation_salting.ipynb` | Đọc và giải thích ND2. |
| **3 — Join** | `chapter_03/03_benchmark_join_skew.ipynb` | Đọc và giải thích ND3. |
| **3 — Kiểm tra artifact** | `chapter_03/04_chapter3_artifact_checks.ipynb` | Kiểm tra artifacts Chương 3. |
| **4 — Đánh giá** | Chưa có | Tổng hợp và vẽ bằng scripts trong `scripts/chapter_04/`. |
| **Demo — Applied Scientist / ML** | `industry_demos/01_stable_topk_sla_and_roi.ipynb` | Smoke-test `stable_topk`, xem SLA (`WP-AS4`), matched-churn sensitivity (`WP-AS2`) và offline `R0` replay (`WP-AS1`). |
| **Demo — Data & Analytics Eng** | `industry_demos/02_nyc_crz_multimonth_analytics.ipynb` | Xem đối chiếu DuckDB vs Spark (`WP-AE2`) và truy vấn KPI CRZ 9 tháng (`WP-AE1`/`WP-AE3`). |

Notebook dùng runner và dữ liệu trong `scripts/chapter_03/` và `data/`. Mở/chạy từ môi trường project. `notebooks/logs/` giữ Spark event logs đã được cấu hình cho notebook; không phải notebook hoặc dữ liệu đầu vào.

Trong notebook `04`, mã thống kê và vẽ Hình 3.4 nằm trực tiếp ở ô tương ứng, có thể đọc và sửa từng bước. Đầu ra mặc định ở `data/benchmarks/notebook_runs/artifact_checks/`, tách khỏi hình/bảng của báo cáo; các ô còn lại vẫn gọi script riêng. Không chạy toàn bộ notebook khi chỉ muốn xem kết quả đã lưu.

Hai notebook benchmark đã được đặt mặc định ở chế độ pilot; các output đã lưu từ lần chạy cũ được xóa để tránh nhầm đường dẫn/kết quả local cũ với artifacts hiện tại. Khi chạy, notebook ghi riêng dưới `data/benchmarks/notebook_runs/`; runner CLI chính thức vẫn dùng các tệp tier ở `data/benchmarks/`.

Xem [bản đồ mã nguồn và artifact theo Nội dung 1–4](../docs/project_map_content_1_to_4.md) để biết trạng thái triển khai và đầu ra tương ứng.
