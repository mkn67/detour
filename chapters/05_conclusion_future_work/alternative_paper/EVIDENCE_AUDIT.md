# Evidence cross-check — Final Research Sprint

Ngày 29/11/2026. Phạm vi kiểm tra là artifact và code hiện có trong workspace. Kết quả verified chỉ áp dụng cho phạm vi kiểm tra được nêu.

| Hạng mục | Bằng chứng và phép kiểm tra | Trạng thái |
|---|---|---|
| Hash protocol May và June | Tính lại hash các file mã trong freeze; đối chiếu hash freeze trong forecast manifest và hash forecast trong schedule manifest. | Verified khớp cho hai chuỗi. Thời điểm sửa tệp hỗ trợ thứ tự, không phải bằng chứng độc lập không thể thay đổi. |
| Forecast F0/F1/F2 June | `june_forecast_audit_20261129_01/manifest.json`, đối chiếu lag theo lịch sử trên 189.360 dòng. | Verified 0 sai lệch theo count đã chuẩn bị. |
| Forecast F3/F4 June | Chạy lại `fresh_forecast.py` theo freeze và input cũ sang `june_forecast_replay_sprint_20261129_01/`. | Hash model và forecast khớp phiên gốc. Không chứng minh thời điểm upstream đưa dữ liệu tới hệ thống. |
| June forecast scores | `final_sprint_audit_20261129_01/june_forecast_scores_recomputed.json`, tính lại độc lập bằng pandas trên cùng 189.360 zone–giờ. | Verified MAE, WAPE và coverage của 5 model khớp bảng. |
| May F2, June F2, June F4 | `final_sprint_audit_20261129_01/audit.json`: tính lại covered, total, churn theo từng policy và ngày từ schedule/labels. | Verified 91 ngày, 819 policy-day; không sai lệch count, K, cap, budget hoặc init trong các policy được kiểm tra. |
| Solver P4/O2 | Đối chiếu `solver_diagnostics.json` với từng phiên. | 182 record có primary/secondary status 0. Đây là log solver; ràng buộc P4 được tính lại từ schedule. |
| Oracle O2 | `oracle_replay_audit_20261129_01/`: giải lại O2 theo init, cap, budget và actual; so objective từng ngày với daily metrics gốc. | Verified objective và feasibility của 91 nghiệm replay; `oracle_independent_checks.json` tính lại tập, churn và covered count ngoài solver. Schedule O2 gốc không được lưu; không so được tập zone gốc với replay. |
| Bootstrap | `final_sprint_audit_20261129_01/bootstrap_recomputed.json`, tái tính 10.000 mẫu block 7 ngày bằng NumPy từ daily metrics. | Verified 3 phiên khớp các khoảng CI đã lưu. Đây là kiểm tra tính toán, không xác nhận mọi giả định thống kê. |
| D-1 completion | `completion_audit_20261129_01/manifest.json`, `june_completion_audit_20261129_01/manifest.json`, unit tests và `june_forecast_audit_20261129_01/`. | May F0/F3/F4 gốc có leakage đã ghi; June dùng count hoàn tất trước origin. Chưa xác minh thời điểm dữ liệu được hệ thống thu nhận. |
| 81 dòng DST | `panel_audit_20261129_03/quarantine_dst_20260308_02.parquet` và manifest. | Đã lưu count/hash và loại khỏi panel theo protocol. Local-naive là giả định và timestamp nguồn không có offset. |
| Chất lượng nguồn | QA tại `panel_audit_20261129_03/` và `june_panel_20261129_01/`. | Unavailable cho completeness upstream và khả năng có feed tại origin. TLC public feed thường có độ trễ theo tháng. |
| Literature và novelty | `LITERATURE_MATRIX.md`, `SEARCH_LEDGER.md`. | Needs review: Cohen và cộng sự là tiền lệ trực tiếp cho stable top-K, swap và offline total budget; chưa hoàn thành rà soát có hệ thống. |

Đã kiểm tra lại 54 giá trị trong các bảng chính sau chỉnh sửa tại `final_sprint_audit_20261129_03/manuscript_tables_check.json`; cả 54 khớp artifact đến bốn chữ số thập phân. Link Markdown nội bộ của các tài liệu chính và cấu trúc chín phần paper cũng đã được kiểm tra. Đây không phải kiểm chứng nguồn timezone hay đầy đủ upstream; các giới hạn đó vẫn còn. Các claim chính và trạng thái cụ thể nằm tại `CLAIM_EVIDENCE.md`.

TLC High Volume FHV Data Dictionary mô tả pickup/dropoff datetime nhưng trang được kiểm tra chưa ghi rõ timezone hoặc xử lý DST. America/New_York vẫn là giả định phân tích; cần xác minh thêm nếu có metadata nhà cung cấp. https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_hvfhs.pdf
