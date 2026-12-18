# Alternative Paper — Stable Top-$K$ Urban Pickup Hotspot Selection (`V2 → V7`)

> **Tách biệt phạm vi với DETOUR:** Đây là nhánh nghiên cứu hạ nguồn độc lập về bài toán chọn danh sách Top-$K$ Taxi Zone ổn định theo giờ trên nền dữ liệu sạch (NYC HVFHV & NYC Yellow Taxi), tách khỏi trục đóng góp chính về xử lý lệch tải phân tán Spark của đồ án DETOUR. Toàn bộ kết quả V2–V5 được tổng hợp tại [ALT_PAPER_FULL_REPORT_V2_V5.docx](../../../docs/deliverables/ALT_PAPER_FULL_REPORT_V2_V5.docx).

## Cấu trúc thư mục (sau chuẩn hóa)

| Thư mục / Tài liệu | Vai trò | Điểm bắt đầu |
| --- | --- | --- |
| `publication_mdm2027/` | **Hồ sơ bài báo chính thức V5** (mục tiêu IEEE MDM 2027): bản thảo LaTeX, bản Word đồng bộ, bảng kết quả, đối soát lý thuyết & thống kê | [publication_mdm2027/README.md](publication_mdm2027/README.md) · [main.tex](publication_mdm2027/manuscript_src/main.tex) · [ALT_PAPER_MANUSCRIPT_MDM2027_V5.docx](publication_mdm2027/ALT_PAPER_MANUSCRIPT_MDM2027_V5.docx) |
| `v5/` | **Giao thức khóa trước V5 & chứng minh lý thuyết**: Proposition 1, Estimand 2 (`WP-A2`), Shrinkage `Swap-Risk MILP` (`WP-A3`), Confirmatory Dataset #2 Yellow Taxi (`WP-A4`) | [PROPOSITION_GREEDY_MILP_BOUND.md](v5/PROPOSITION_GREEDY_MILP_BOUND.md) · [PROTOCOL_WP_A2_A3_FROZEN.md](v5/PROTOCOL_WP_A2_A3_FROZEN.md) · [PROTOCOL_DATASET2_YELLOW_CONFIRMATORY_FROZEN.md](v5/PROTOCOL_DATASET2_YELLOW_CONFIRMATORY_FROZEN.md) |
| `v6/` | **Post-hoc V6 Pareto/mechanism audit**: 6-family frontier, high-$\hat{\sigma}$ targeting, peak/off-peak scale break, and decision-gate memo | [PROTOCOL_V6_FRONTIER_FROZEN.md](v6/PROTOCOL_V6_FRONTIER_FROZEN.md) · [V6_DECISION_GATE_MEMO.md](v6/V6_DECISION_GATE_MEMO.md) |
| `v7/` | **Post-hoc V7 exact $W_1$-DRO dual & multiplicative-shock ablation**: Theorem 1, M1/M2 residual ablation, and Branch 2 decision gate | [PROTOCOL_V7_WDRO_MULT.md](v7/PROTOCOL_V7_WDRO_MULT.md) · [V7_DECISION_GATE_MEMO.md](v7/V7_DECISION_GATE_MEMO.md) |
| `v4/` | **Giao thức V4 (post-hoc trên HVFHV)**: chẩn đoán 13 khối tuần D2 và lưới độ nhạy `3A K×Cap` / `3B Fixed-Budget` | [D2_DIAGNOSTICS_PROTOCOL_20261207_01.md](v4/D2_DIAGNOSTICS_PROTOCOL_20261207_01.md) · [ROBUSTNESS_PROTOCOL_20261207_01.md](v4/ROBUSTNESS_PROTOCOL_20261207_01.md) · [V4_FULL_GRID_RESULTS_20261207_01.md](v4/V4_FULL_GRID_RESULTS_20261207_01.md) |
| `v3/` | **Giao thức & biên bản V3 (khóa đường dẫn SHA-256)**: Stage C R8, C3b 61-day ablation và Stage D2 92-day (`D-EXEC-001`) | [STAGE_D_PROTOCOL.md](v3/STAGE_D_PROTOCOL.md) · [STAGE_D2_RESULTS.md](v3/STAGE_D2_RESULTS.md) · [STAGE_D3_SYNTHESIS.md](v3/STAGE_D3_SYNTHESIS.md) |
| `v2/` | **Hồ sơ lịch sử V2**: bản thảo May/June ban đầu, data contract, implementation status, ma trận claim–evidence, literature ledger và hướng dẫn tái lập V2 | [PAPER_DRAFT.md](v2/PAPER_DRAFT.md) · [DATA_CONTRACT.md](v2/DATA_CONTRACT.md) · [IMPLEMENTATION_STATUS.md](v2/IMPLEMENTATION_STATUS.md) · [CLAIM_EVIDENCE.md](v2/CLAIM_EVIDENCE.md) · [REPRODUCIBILITY.md](v2/REPRODUCIBILITY.md) |
| `review/` | **Tài liệu phản biện độc lập & gói ZIP đóng gói lịch sử** (`v9`–`v11`, V3 Toan review) | [review/README.md](review/README.md) · [`review/releases/`](review/releases/) |

## Mã nguồn & Kiểm thử tương ứng

- **Chỉ mục mã nguồn:** [scripts/chapter_05/alternative_paper/README.md](../../../scripts/chapter_05/alternative_paper/README.md) (module khóa SHA-256 ở gốc, kiểm toán chủ động ở `audits/`, Stage D/C ở `v3/` + chẩn đoán ở `v3/diagnostics/`, V4 ở `v4/`, V5 & bộ tạo DOCX ở `v5/`, công cụ lịch sử V2 ở `legacy_v2/`)
- **Kiểm tra nhanh toàn repo:** `.venv/bin/python scripts/verify_all.py`
