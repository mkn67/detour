# V3 — Nhật ký literature chặng B1

Ngày tìm 29/11/2026. Rà soát có phạm vi, một người, không phải systematic review; không đếm số bài screening hay khẳng định không tồn tại prior art. Kế thừa ledger V2 tại `../SEARCH_LEDGER.md`; đọc từng nguồn theo phạm vi ghi trong matrix. Không so trực tiếp hiệu năng giữa dataset hoặc bài toán khác nhau.

Truy vấn đã gửi:

- `stable top k switching budget dynamic selection optimization Cohen`
- `risk averse stochastic optimization correlated scenario forecast residual block bootstrap decision quality`
- `taxi hotspot prediction spatiotemporal uncertainty demand recommendation stochastic`
- `scenario generation forecast residual dependence spatial temporal stochastic optimization`
- `spatiotemporal scenario generation forecast error residual dependence stochastic programming energy correlated`
- `taxi ridesharing demand probabilistic forecasting uncertainty decision optimization hotspot spatial temporal scenario`
- `multistage top k switching cost budget stable selection optimization Cohen`
- `arxiv risk averse decision focused learning minimizing CVaR regret Mandi 2026`
- `"Data-Driven Robust Taxi Dispatch" Miao arxiv pdf`
- `"Demand forecasting and predictability identification" ride sourcing doi`
- `"Probabilistic spatiotemporal scenario generation" Zhou 109667 copula`
- `risk-averse stable top k selection cvar uncertainty switching set optimization`

Chọn bài có nội dung trực tiếp về stable selection, uncertainty taxi, spatiotemporal scenarios hoặc risk-aware forecast/optimization; loại lexical matches không có bài toán tương ứng. Các tìm kiếm không được export toàn bộ và không dedup có kiểm toán. Nguồn Miao đọc bản PDF tác giả §II–III, đặc biệt pp. 177–179 và mục uncertainty modeling; Cohen kế thừa phạm vi kiểm tra V2 §§3, 5.1, 6; Mandi đọc bản arXiv HTML §§3.4–3.7; nghiên cứu residual block đọc Springer §4.3. Li và Zhou chỉ xác minh abstract/metadata từ trang tổ chức; không suy ra chi tiết phương pháp không có trong abstract. Dữ liệu, điều kiện so sánh và giới hạn trong `PRIOR_ART_MATRIX.csv`.

Cần mở rộng citation chaining, tài liệu stochastic selection/risk-aware top-K trực tiếp, và đọc full text Li/Zhou trước khi phát biểu đóng góp phương pháp. Các kết quả liên quan đã tồn tại làm **NO-GO claim novelty rộng**; câu hỏi ứng dụng vẫn có thể kiểm tra.

## Bổ sung sau kiểm tra B — 29/11/2026

Tìm thêm `"taxi" "hotspot" "uncertainty" "selection" stability stochastic`, `"top-k" selection uncertainty switching cost stochastic optimization correlated`, `"spatiotemporal" demand uncertainty top k taxi hotspots robust decision selection`, `"10.1016/j.trc.2023.104427" "pdf" download` và các truy vấn DOI/PDF Li, Zhou. Miao author-hosted IEEE PDF đọc mục II–III và phần uncertainty modeling. Li và Zhou có abstract/metadata tại các trang đại học; publisher fetch trả HTTP 403, chưa đọc toàn văn. Không suy từ abstract rằng các bài không có một ràng buộc cụ thể. Full-text review và citation chaining tiếp tục là open item.

TLC Trip Record Data chính thức nêu công bố trip data theo tháng, thường trễ khoảng hai tháng. Nguồn này không xác minh feed vận hành hoặc giả định R8: https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page .
