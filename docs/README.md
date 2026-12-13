# Trung tâm Tài liệu Dự án (docs/)

Thư mục này gom toàn bộ tài liệu nộp chính thức, hình ảnh minh họa, sổ thực nghiệm và hồ sơ truy nguyên của đồ án.

## 1. Bản nộp chính thức (`deliverables/`)

| Tài liệu | Vai trò | Trạng thái |
| --- | --- | --- |
| [BigData_thesis_final.docx](deliverables/BigData_thesis_final.docx) | **Báo cáo đồ án chính thức** (Chương 1–5, Tài liệu tham khảo, Phụ lục A–B) | Đã chuẩn hóa A4, đồng bộ DETOUR V5 (Zero-Scan Advisor, Break-Even Cost Model), Phụ lục A–B |
| [ALT_PAPER_FULL_REPORT_V2_V5.docx](deliverables/ALT_PAPER_FULL_REPORT_V2_V5.docx) | **Báo cáo nghiên cứu mở rộng (V2–V5)** (HVFHV tháng 01–09/2026 & Yellow Taxi 2026) | Đã rà soát toàn diện 35 mục + C2 Ablations (`Pure SAA`, `Pure Diag L1`, `ConstCost`), đối chứng full comparator (`UAS-Q`, `Fixed-Gain`, `Hysteresis`), 32 tài liệu tham khảo kiểm chứng và phụ lục C5/V2–V4 |
| [ALT_PAPER_MANUSCRIPT_MDM2027_V5.docx](../chapters/05_conclusion_future_work/alternative_paper/publication_mdm2027/ALT_PAPER_MANUSCRIPT_MDM2027_V5.docx) | **Bản thảo Word đồng bộ IEEE MDM 2027** từ `manuscript_src/main.tex` | Đồng bộ bản thảo V5 (xây dựng bằng `scripts/chapter_05/alternative_paper/v2_tools/build_alt_paper_manuscript_docx.py`) |

> **Lưu ý khi xuất PDF từ `.docx`:** Mở [BigData_thesis_final.docx](deliverables/BigData_thesis_final.docx) trong LibreOffice Writer (**Tools → Update → Update All**) hoặc Microsoft Word (`Ctrl + A` → `F9`) để cập nhật toàn bộ số trang của Mục lục, Danh mục Hình và Danh mục Bảng trước khi xuất PDF.

## 2. Cấu trúc các thư mục tài liệu khác

| Đường dẫn | Nội dung |
| --- | --- |
| [assets/](assets/README.md) | Hình ảnh bản thảo và sơ đồ kiến trúc theo từng chương (`chapter2/`–`chapter5/`, `readme/`) |
| [project_map_content_1_to_4.md](project_map_content_1_to_4.md) | Bản đồ ánh xạ Nội dung 1–4 với mã nguồn, notebook và artifact đầu ra |
| [refactor/](refactor/README.md) | Chỉ mục sổ thực nghiệm, audit bằng chứng, bảng đối chiếu và `evidence/` tổng hợp |
| [Kế hoạch nâng cấp Gói 3 (v3)](refactor/20_package3_upgrade_plan_v3.md) | Lộ trình sau phản biện kỹ thuật: Track 0 đóng băng bản bảo vệ, Track 1 lõi thực nghiệm Paper (18 ô, Forced Broadcast/OOM, PRPD, Advisor delta-regret), Track 2 Portfolio |
| [detour-consolidation/experiment_registry.md](detour-consolidation/experiment_registry.md) | Sổ đăng ký hợp nhất các lượt thực nghiệm DETOUR |
| [Báo cáo kỹ thuật Chương 3](../chapters/03_pipeline_skew_benchmarks/docs/) | Biên bản chi tiết Phase A/B/C và audit artifact Chương 3 |
| [Tài liệu Alt Paper nguồn](../chapters/05_conclusion_future_work/alternative_paper/README.md) | Cấu trúc phân tầng rõ ràng: `publication_mdm2027/`, giao thức đóng băng `v3/`–`v5/`, lưu trữ `v2/`, gói review `review/` |
| Lớp mở rộng sản phẩm & thị trường (`stable_topk/`, `analytics/`, `scripts/market_layer/`) | Đóng gói thư viện `stable-topk` (`WP-AS4`), Star Schema SQL 9 tháng (`WP-AE1`/`WP-AE3`), so sánh DuckDB vs Spark (`WP-AE2`), phân tích kinh tế matched-churn (`WP-AS2`) và replay `R0` (`WP-AS1`) tách biệt hoàn toàn với tag học thuật đã khóa |
