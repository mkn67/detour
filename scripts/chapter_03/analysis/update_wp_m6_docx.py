#!/usr/bin/env python3
"""Apply controlled, idempotent WP-M6 updates and remediation fixes to thesis and alt-paper DOCX."""
from __future__ import annotations

import argparse
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.text.paragraph import Paragraph


ROOT = Path(__file__).resolve().parents[3]
THESIS = ROOT / "docs/deliverables/BigData_thesis_final.docx"
ALT_REPORT = ROOT / "docs/deliverables/ALT_PAPER_FULL_REPORT_V2_V5.docx"

P640_TEXT = (
    "WP-M1 dùng process-affinity fallback trên rootless Podman: Cpus_allowed_list xác nhận "
    "worker 0–3/4–7, master 8–9, driver 10–11 và Airflow 12–13; cpu.stat ghi nhận CFS throttling "
    "ở worker. Trong 8 block cùng plan, median noise 2,55% và max 9,07% so với unpinned "
    "6,18%/19,20%; đây là một lượt replay, không phải noise floor phổ quát (Bảng A.5)."
)

P641_TEXT = (
    "WP-M2 trích Event Log để mô hình lưu lượng rời mỗi nút "
    "(P−1)/P²·Vshuffle/Bnet + Vmax/Bnet và TorrentBroadcast "
    "Vbc/Bnet·c(P), c(P)=1+log₂(P)/P trong kịch bản mô phỏng P = 4 nút. Mô hình dùng dung lượng "
    "BroadcastExchange thực đo và Bnet ∈ {1; 2,5; 10} Gbps; Tlocal + Tnet là cận trên cộng không gối "
    "chồng, không phải dự báo wall-time đa nút. WP-M3 dùng GROUP BY high-cardinality ở ba mốc "
    "1,487/4,465/7,929 GiB trên NVMe (mở rộng dung lượng 1×/3×/6× với group_count giữ nguyên "
    "101.126.268): lượt đo cô lập lại trên OS page cache ấm cho thấy DuckDB 2/4 GiB hoàn tất trong "
    "3,166/3,163; 12,391/11,858 và 32,206/34,994 giây với peak spill tạm trên NVMe đạt 478,8/0; "
    "5.127,5/2.396,3 và 12.603,8/8.762,5 MiB (peak RSS cô lập 2.045,8–2.517,7 MiB ở 2 GiB và "
    "2.230,4–4.373,3 MiB ở 4 GiB; lượt chạy đầu trước đó đạt 7,459/6,444; 24,548/21,935; "
    "53,586/50,795 giây), còn Spark 2×1.500 MiB hoàn tất trong 63,844; 148,893; 271,351 giây "
    "(gồm khởi tạo SparkSession; spark_app = 62,861/148,530/271,149 giây) với Memory Spill "
    "8.048,0/24.720,0/49.824,0 MiB và Disk Spill 1.150,6/3.525,4/7.012,8 MiB trên Event Log. "
    "Kết quả cho thấy cả hai engine đều kích hoạt spill ra đĩa dưới giới hạn RAM và không chốt "
    "công cụ nào thắng ở mọi quy mô (Bảng A.5)."
)

LIMITATIONS_TEXT = (
    "Về hạ tầng, kết quả được tách thành hai nhóm: (a) bất biến cấu trúc trên một host "
    "— physical plan, skew_split_count = 0, +25.256 dòng OD, memory guard 272,0 MiB, "
    "0,684 ms zero-scan và 0 sai lệch DuckDB; (b) nhạy hạ tầng đơn máy — wall-time loopback, "
    "P/E-core, SSD dùng chung và mô hình mạng. WP-M1 kiểm tra process affinity/cpu.stat; "
    "WP-M2 mô hình mạng kịch bản P = 4 nút chỉ là cận trên cộng tính không gối chồng theo Bnet; "
    "WP-M3 đo trên ba mốc 1,487/4,465/7,929 GiB (NVMe, group_count cố định 101.126.268, ghi nhận "
    "cả DuckDB 2 GiB lẫn Spark 2×1.500 MiB đều xả spill thật ra đĩa) và không chốt một công cụ "
    "thắng ở mọi quy mô (Bảng A.5). Pha 2 đa nút chưa chạy."
)

DEVELOPMENT_TEXT = (
    "Pha 1 đã hoàn tất bằng chứng đơn máy (Bảng A.5): WP-M1 cô lập P/E-core bằng process affinity, "
    "WP-M2 đưa mô hình mạng kịch bản P = 4 nút theo (P−1)/P²·Vshuffle/Bnet + Vmax/Bnet và "
    "BroadcastExchange thực đo, WP-M3 đo out-of-core DuckDB/Spark ở 1,487/4,465/7,929 GiB trên NVMe. "
    "Pha 2 3–4 nút thật đã được hoãn sau 18/12; trước khi chạy phải xác nhận nguồn máy, iperf3 "
    "và MAPE mô hình mạng."
)

A1_NEW_ROWS = [
    (
        "WP-M1 — cô lập P/E-core",
        "pinned_cpuset_audit_v2_20261213T100300Z_0olxVU",
        "8 block cùng plan; rootless Podman cpuset bị từ chối, dùng process-affinity fallback, Cpus_allowed_list/cpu.stat và CFS throttle",
        "data/benchmarks/phase_c/pinned_cpuset_audit/report/",
    ),
    (
        "WP-M2 — mô hình mạng Bnet",
        "wp_d3_network_aware.json",
        "438 lượt Event Log; 15 summary rows; kịch bản P = 4 nút, Bnet ∈ {1; 2,5; 10} Gbps; (P−1)/P²·Vshuffle/Bnet + Vmax/Bnet và c(P)",
        "data/benchmarks/phase_c/track1_v4_20261204T073741Z/wp_d3_network_aware.json",
    ),
    (
        "WP-M3 — out-of-core 1,487/4,465/7,929 GiB",
        "wp_m3_out_of_core_report.json",
        "GROUP BY high-cardinality (group_count cố định 101.126.268); DuckDB 2/4 GiB spill tối đa 12.603,8/8.762,5 MiB vs Spark 2×1.500 MiB Disk Spill 1.150,6–7.012,8 MiB",
        "data/benchmarks/phase_c/wp_m3_out_of_core/",
    ),
    (
        "WP-D2/WP-D3 — Zero-Scan & break-even",
        "v5-detour-wp-d2-protocol-frozen",
        "Zero-Scan Advisor + mô hình chi phí hòa vốn đóng; 6 ô held-out và 12 ô phát triển",
        "data/benchmarks/phase_c/track1_v5_zero_scan_20261210/",
    ),
    (
        "Lớp mở rộng 5.4.3 — Analytics & Applied ML",
        "WP-AE1/AE2/AE3 + WP-AS1/AS2/AS4",
        "DuckDB/Spark, Star Schema, stable_topk và replay R0/R8 trên NYC 01–09/2026",
        "data/market_layer/",
    ),
]

A5_CAPTION = (
    "Bảng A.5. Tổng hợp kiểm chứng cô lập đơn máy: cpuset P/E-core, "
    "độ nhạy băng thông mạng và điểm gãy out-of-core"
)

A5_ROWS = [
    (
        "WP-M1",
        "Process-affinity fallback; Cpus_allowed_list; cpu.stat",
        "8 block cùng plan",
        "Median noise 2,55% vs unpinned 6,18%; max 9,07% vs 19,20%",
        "Một lần replay; rootless Podman không nhận container cpuset; không phải noise floor phổ quát",
    ),
    (
        "WP-M2",
        "Event Log CPU/shuffle/spill; Bnet ∈ {1; 2,5; 10} Gbps",
        "438 lượt; 15 rows; kịch bản P = 4 nút",
        "(P−1)/P²·Vshuffle/Bnet + Vmax/Bnet; c(P)=1+log₂(P)/P",
        "Cận trên cộng không gối chồng; tc chưa chạy trên rootless",
    ),
    (
        "WP-M3",
        "GROUP BY high-cardinality (group_count = 101.126.268); DuckDB 2/4 GiB (cô lập) vs Spark 2×1.500 MiB; NVMe temp",
        "1,487; 4,465; 7,929 GiB",
        "DuckDB 2/4 GiB: 3,166/3,163; 12,391/11,858; 32,206/34,994 s (cache ấm; đầu 7,459–53,586 s), "
        "peak spill 478,8/0; 5.127,5/2.396,3; 12.603,8/8.762,5 MiB; "
        "Spark: 63,844/148,893/271,351 s (gồm startup), Mem/Disk Spill 8.048–49.824 / 1.150,6–7.012,8 MiB",
        "Không chốt một công cụ thắng mọi quy mô; một host; mở rộng lặp 1×/3×/6× không tăng số nhóm phân biệt",
    ),
]


def _replace_in_paragraph(paragraph: Paragraph, old: str, new: str) -> bool:
    if old not in paragraph.text:
        return False
    text = paragraph.text.replace(old, new)
    if paragraph.runs:
        paragraph.runs[0].text = text
        for run in paragraph.runs[1:]:
            run.text = ""
    else:
        paragraph.add_run(text)
    return True


def _replace_all(document: Document, old: str, new: str) -> int:
    count = 0
    for paragraph in document.paragraphs:
        count += int(_replace_in_paragraph(paragraph, old, new))
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    count += int(_replace_in_paragraph(paragraph, old, new))
    return count


def _find_optional_paragraph(document: Document, prefix: str) -> Paragraph | None:
    matches = [p for p in document.paragraphs if p.text.startswith(prefix)]
    if len(matches) > 1:
        raise ValueError(f"expected at most one paragraph starting {prefix!r}, found {len(matches)}")
    return matches[0] if matches else None


def _find_paragraph(document: Document, prefix: str) -> Paragraph:
    found = _find_optional_paragraph(document, prefix)
    if found is None:
        raise ValueError(f"expected one paragraph starting {prefix!r}, found 0")
    return found


def _insert_paragraph_after(document: Document, target: Paragraph, text: str) -> Paragraph:
    paragraph = document.add_paragraph()
    paragraph.style = document.styles["Normal"]
    paragraph.add_run(text)
    target._p.addnext(paragraph._p)
    return paragraph


def _set_table_cell_text(cell, text: str, *, bold: bool = False) -> None:
    cell.text = text
    for paragraph in cell.paragraphs:
        paragraph.style = "Normal"
        if bold:
            for run in paragraph.runs:
                run.bold = True


def _set_repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    existing = tr_pr.findall(qn("w:tblHeader"))
    if not existing:
        tbl_header = OxmlElement("w:tblHeader")
        tbl_header.set(qn("w:val"), "true")
        tr_pr.append(tbl_header)


def _format_a5_caption(document: Document, paragraph: Paragraph, text: str) -> None:
    paragraph.style = document.styles["DETOUR Table Caption"]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = 63500
    paragraph.paragraph_format.space_after = 50800
    if paragraph.runs:
        paragraph.runs[0].text = text
        for r in paragraph.runs[1:]:
            r.text = ""
        run = paragraph.runs[0]
    else:
        run = paragraph.add_run(text)
    run.bold = True
    run.font.name = "Times New Roman"
    run.font.size = Pt(10.5)


def _upsert_a1_rows(document: Document) -> None:
    table = document.tables[37]
    prefix_map = {
        "WP-M1": A1_NEW_ROWS[0],
        "WP-M2": A1_NEW_ROWS[1],
        "WP-M3": A1_NEW_ROWS[2],
        "WP-D2/WP-D3": A1_NEW_ROWS[3],
        "Lớp mở rộng 5.4.3": A1_NEW_ROWS[4],
    }
    matched_prefixes: set[str] = set()
    for row in table.rows[1:]:
        first_cell = row.cells[0].text.strip()
        for key, values in prefix_map.items():
            if first_cell.startswith(key):
                for cell, value in zip(row.cells, values, strict=True):
                    _set_table_cell_text(cell, value)
                matched_prefixes.add(key)
                break
    for values in A1_NEW_ROWS:
        key = next(k for k in prefix_map if values[0].startswith(k))
        if key not in matched_prefixes:
            row = table.add_row()
            for cell, value in zip(row.cells, values, strict=True):
                _set_table_cell_text(cell, value)


def _upsert_a5(document: Document) -> None:
    caption = _find_optional_paragraph(document, "Bảng A.5.")
    if caption is None:
        target = document.tables[40]
        caption = document.add_paragraph()
        target._tbl.addnext(caption._p)
        table = document.add_table(rows=1 + len(A5_ROWS), cols=5)
        table.style = "Table Grid"
        caption._p.addnext(table._tbl)
    else:
        table = document.tables[41]
        while len(table.rows) < 1 + len(A5_ROWS):
            table.add_row()

    _format_a5_caption(document, caption, A5_CAPTION)
    headers = ("Hạng mục", "Cấu hình / bằng chứng", "Mốc", "Kết quả", "Hạn chế")
    for cell, value in zip(table.rows[0].cells, headers, strict=True):
        _set_table_cell_text(cell, value, bold=True)
    _set_repeat_table_header(table.rows[0])
    for idx, values in enumerate(A5_ROWS, start=1):
        for cell, value in zip(table.rows[idx].cells, values, strict=True):
            _set_table_cell_text(cell, value)


def _ensure_reljoin_reference(document: Document) -> None:
    if _find_optional_paragraph(document, "[13] ") is not None:
        return
    target = _find_paragraph(document, "[12] ")
    text = (
        "[13] F. Liang, F. C. M. Lau, H. Cui, Y. Li, B. Lin, C. Li và X. Hu, "
        "“RelJoin: Relative-cost-based selection of distributed join methods for query plan optimization”, "
        "Information Sciences, 658, article 120022, 2024. "
        "https://doi.org/10.1016/j.ins.2023.120022"
    )
    _insert_paragraph_after(document, target, text)


def update_thesis() -> None:
    document = Document(THESIS)

    _replace_all(document, "365 KiB", "~356 KiB")
    _replace_all(document, "xấp xỉ ~356 KiB", "xấp xỉ 356 KiB")
    _replace_all(document, "26,45%", "26,4%")
    _replace_all(document, "82,6%", "82,7%")
    _replace_all(document, "40–80 MiB", "0–2,1 MiB (5M), 41,1–50,0 MiB (8M) và 73,0–81,9 MiB (10M)")

    limitations = _find_optional_paragraph(document, "Về hạ tầng, cụm Spark") or _find_paragraph(
        document, "Về hạ tầng, kết quả được tách thành hai nhóm"
    )
    limitations.text = LIMITATIONS_TEXT

    development = (
        _find_optional_paragraph(document, "Về hạ tầng thực nghiệm")
        or _find_optional_paragraph(document, "Pha 1 đã đóng gói bằng chứng đơn máy")
        or _find_paragraph(document, "Pha 1 đã hoàn tất bằng chứng đơn máy")
    )
    development.text = DEVELOPMENT_TEXT

    p_m1 = _find_optional_paragraph(document, "WP-M1 dùng process-affinity fallback")
    p_m2 = _find_optional_paragraph(document, "WP-M2 trích Event Log")
    if p_m1 is not None and p_m2 is not None:
        p_m1.text = P640_TEXT
        p_m2.text = P641_TEXT
    else:
        target = _find_paragraph(document, "Giới hạn tổng thể của bằng chứng thực nghiệm Spark")
        inserted = _insert_paragraph_after(document, target, P640_TEXT)
        _insert_paragraph_after(document, inserted, P641_TEXT)

    _upsert_a1_rows(document)
    _upsert_a5(document)
    _ensure_reljoin_reference(document)

    document.save(THESIS)


def update_alt_report() -> None:
    document = Document(ALT_REPORT)
    _replace_all(document, "82,6%", "82,7%")
    document.save(ALT_REPORT)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--thesis", action="store_true")
    parser.add_argument("--alt-report", action="store_true")
    args = parser.parse_args()
    if not args.thesis and not args.alt_report:
        parser.error("select --thesis and/or --alt-report")
    if args.thesis:
        update_thesis()
    if args.alt_report:
        update_alt_report()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
