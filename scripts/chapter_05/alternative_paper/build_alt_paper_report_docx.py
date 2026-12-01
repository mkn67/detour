#!/usr/bin/env python3
"""Build the standalone Alternative Paper review report DOCX from its Markdown."""
from __future__ import annotations

import re
import shutil
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "chapters/05_conclusion_future_work/alternative_paper"
SOURCE = BASE / "ALT_PAPER_REPORT_FOR_REVIEW.md"
OUTPUT = BASE / "ALT_PAPER_REPORT_FOR_REVIEW.docx"


def clean_inline(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = text.replace("**", "").replace("*", "")
    return text.replace("$", "").strip()


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def set_cell_margins(cell, top=70, start=90, bottom=70, end=90) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for side, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{side}"))
        if node is None:
            node = OxmlElement(f"w:{side}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def add_page_number(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    display = OxmlElement("w:t")
    display.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for element in (begin, instr, separate, display, end):
        run._r.append(element)


def set_run_font(run, *, size=12, bold=None, color=None) -> None:
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if color:
        run.font.color.rgb = color


def add_markdown_table(doc: Document, lines: list[str]) -> None:
    rows = []
    for line in lines:
        values = [clean_inline(v.strip()) for v in line.strip().strip("|").split("|")]
        if values and all(re.fullmatch(r":?-{3,}:?", v.replace(" ", "")) for v in values):
            continue
        rows.append(values)
    if not rows:
        return
    ncols = max(map(len, rows))
    table = doc.add_table(rows=1, cols=ncols)
    table.style = "Table Grid"
    table.autofit = True
    for row_idx, values in enumerate(rows):
        row = table.rows[0] if row_idx == 0 else table.add_row()
        if row_idx == 0:
            set_repeat_table_header(row)
        for col in range(ncols):
            cell = row.cells[col]
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell)
            cell.text = values[col] if col < len(values) else ""
            for p in cell.paragraphs:
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.0
                for run in p.runs:
                    set_run_font(run, size=8.4, bold=(row_idx == 0))
            if row_idx == 0:
                set_cell_shading(cell, "DCE6F1")
        tr_pr = row._tr.get_or_add_trPr()
        cant_split = OxmlElement("w:cantSplit")
        tr_pr.append(cant_split)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def build() -> Path:
    if not SOURCE.is_file():
        raise FileNotFoundError(SOURCE)
    text = SOURCE.read_text(encoding="utf-8")
    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.3)
    section.bottom_margin = Cm(2.2)
    section.left_margin = Cm(3.0)
    section.right_margin = Cm(2.0)
    section.header_distance = Cm(1.1)
    section.footer_distance = Cm(1.1)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    normal.font.size = Pt(12)
    normal.paragraph_format.line_spacing = 1.25
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.first_line_indent = Cm(0.5)
    for style_name, size in (("Heading 1", 16), ("Heading 2", 13.5), ("Heading 3", 12.5)):
        style = doc.styles[style_name]
        style.font.name = "Times New Roman"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        style.font.size = Pt(size)
        style.font.bold = True
        style.paragraph_format.keep_with_next = True
        style.paragraph_format.space_before = Pt(12)
        style.paragraph_format.space_after = Pt(6)

    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    header.add_run("ALTERNATIVE PAPER • BẢN BÁO CÁO REVIEW NỘI BỘ")
    for run in header.runs:
        set_run_font(run, size=8, color=RGBColor(95, 105, 115))
    add_page_number(section.footer.paragraphs[0])

    lines = text.splitlines()
    i = 0
    first_h1 = True
    while i < len(lines):
        raw = lines[i].strip()
        if not raw or raw == "---":
            i += 1
            continue
        if raw.startswith("|"):
            table_lines = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                table_lines.append(lines[i].strip())
                i += 1
            add_markdown_table(doc, table_lines)
            continue
        if raw == "$$":
            equation_lines = []
            i += 1
            while i < len(lines) and lines[i].strip() != "$$":
                if lines[i].strip():
                    equation_lines.append(clean_inline(lines[i].strip()))
                i += 1
            if i < len(lines) and lines[i].strip() == "$$":
                i += 1
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(7)
            p.paragraph_format.keep_together = True
            for line_idx, equation in enumerate(equation_lines):
                if line_idx:
                    p.add_run().add_break()
                run = p.add_run(equation)
                set_run_font(run, size=10.5)
            continue
        if raw.startswith("### "):
            p = doc.add_paragraph(style="Heading 3")
            p.add_run(clean_inline(raw[4:]))
            i += 1
            continue
        if raw.startswith("## "):
            p = doc.add_paragraph(style="Heading 2")
            p.add_run(clean_inline(raw[3:]))
            i += 1
            continue
        if raw.startswith("# "):
            if first_h1:
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(8)
                p.paragraph_format.space_after = Pt(14)
                run = p.add_run(clean_inline(raw[2:]))
                set_run_font(run, size=18, bold=True)
                first_h1 = False
            else:
                p = doc.add_paragraph(style="Heading 1")
                p.add_run(clean_inline(raw[2:]))
            i += 1
            continue
        if raw.startswith("> "):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.6)
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_after = Pt(5)
            run = p.add_run(clean_inline(raw[2:]))
            run.italic = True
            i += 1
            continue
        if raw.startswith("- "):
            p = doc.add_paragraph(style="List Bullet")
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_after = Pt(3)
            p.add_run(clean_inline(raw[2:]))
            i += 1
            continue
        if re.match(r"^\d+\.\s", raw):
            p = doc.add_paragraph(style="List Number")
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_after = Pt(3)
            p.add_run(clean_inline(re.sub(r"^\d+\.\s", "", raw)))
            i += 1
            continue
        # Merge wrapped Markdown source lines into one prose paragraph.
        chunk = [raw]
        i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if (not nxt or nxt == "---" or nxt.startswith(("#", "> ", "- ", "|"))
                    or re.match(r"^\d+\.\s", nxt)):
                break
            chunk.append(nxt)
            i += 1
        paragraph_text = clean_inline(" ".join(chunk))
        p = doc.add_paragraph()
        if paragraph_text.startswith("**"):
            p.paragraph_format.first_line_indent = Cm(0)
        p.add_run(paragraph_text)

    doc.core_properties.title = "Báo cáo tổng hợp Alternative Paper V2–V3"
    doc.core_properties.subject = "Kết quả, bằng chứng C3 focused và giới hạn nghiên cứu"
    doc.core_properties.author = ""
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    if OUTPUT.exists():
        stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
        backup = OUTPUT.with_name(f"{OUTPUT.stem}.before_c3_{stamp}{OUTPUT.suffix}")
        shutil.copy2(OUTPUT, backup)
    doc.save(OUTPUT)
    return OUTPUT


if __name__ == "__main__":
    print(build())
