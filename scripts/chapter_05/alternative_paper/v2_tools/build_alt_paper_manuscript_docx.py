#!/usr/bin/env python3
"""Build ALT_PAPER_MANUSCRIPT_MDM2027_V5.docx from manuscript_src/main.tex and verify deliverables."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
PUB_DIR = ROOT / "chapters/05_conclusion_future_work/alternative_paper/publication_mdm2027"
TEX_SOURCE = PUB_DIR / "manuscript_src/main.tex"
DOCX_OUTPUT = PUB_DIR / "ALT_PAPER_MANUSCRIPT_MDM2027_V5.docx"
DELIVERABLES = (
    ROOT / "docs/deliverables/BigData_thesis_final.docx",
    ROOT / "docs/deliverables/ALT_PAPER_FULL_REPORT_V2_V5.docx",
    DOCX_OUTPUT,
)


def _clean_latex(text: str) -> str:
    text = re.sub(r"\\cite\{([^}]+)\}", r"[\1]", text)
    text = re.sub(r"\\ref\{([^}]+)\}", r"Section/Table", text)
    text = re.sub(r"\\eqref\{([^}]+)\}", r"(Eq.)", text)
    text = re.sub(r"\\texttt\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\\textbf\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\\emph\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\\text\{([^}]*)\}", r"\1", text)
    text = text.replace(r"\%", "%").replace(r"\&", "&").replace(r"\_", "_").replace("--", "–")
    text = text.replace("$", "").replace(r"\ ", " ").replace("~", " ")
    text = re.sub(r"\\(quad|qquad|;|\!|,)\s*", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _ensure_python_docx_subprocess(args: list[str]) -> bool:
    """Re-exec with system python3 if current interpreter lacks python-docx."""
    try:
        import docx  # noqa: F401
        return False
    except ImportError:
        py3 = Path("/usr/bin/python3")
        if py3.is_file() and Path(sys.executable).resolve() != py3.resolve():
            proc = subprocess.run([str(py3), str(Path(__file__).resolve()), *args], check=False)
            raise SystemExit(proc.returncode)
        raise RuntimeError(
            "python-docx is required to build DOCX outputs and /usr/bin/python3 fallback was unavailable."
        )


def _parse_tex(source: Path) -> tuple[str, str, list[dict]]:
    raw = source.read_text(encoding="utf-8")
    title_m = re.search(r"\\title\{(.*?)\}\s*\n", raw, re.DOTALL)
    title = _clean_latex(title_m.group(1)) if title_m else "Alternative Paper V5 Manuscript"

    abs_m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", raw, re.DOTALL)
    abstract = _clean_latex(abs_m.group(1)) if abs_m else ""

    kw_m = re.search(r"\\begin\{IEEEkeywords\}(.*?)\\end\{IEEEkeywords\}", raw, re.DOTALL)
    keywords = _clean_latex(kw_m.group(1)) if kw_m else ""

    blocks: list[dict] = []
    if abstract:
        blocks.append({"type": "heading1", "text": "Abstract"})
        blocks.append({"type": "para", "text": abstract})
    if keywords:
        blocks.append({"type": "para", "text": f"Index Terms — {keywords}"})

    body = raw[kw_m.end():] if kw_m else raw
    lines = body.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line or line.startswith(("%", r"\label", r"\bibliographystyle", r"\bibliography", r"\end{document}")):
            i += 1
            continue
        m_sec = re.match(r"\\section\*?\{(.+?)\}$", line)
        if m_sec:
            blocks.append({"type": "heading1", "text": _clean_latex(m_sec.group(1))})
            i += 1
            continue
        m_sub = re.match(r"\\subsection\*?\{(.+?)\}$", line)
        if m_sub:
            blocks.append({"type": "heading2", "text": _clean_latex(m_sub.group(1))})
            i += 1
            continue
        if line.startswith(r"\begin{table}"):
            tbl_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(r"\end{table}"):
                tbl_lines.append(lines[i])
                i += 1
            i += 1
            tbl_raw = "\n".join(tbl_lines)
            cap_m = re.search(r"\\caption\{(.*?)\}", tbl_raw, re.DOTALL)
            caption = _clean_latex(cap_m.group(1)) if cap_m else ""
            rows = []
            for rline in tbl_lines:
                s = rline.strip()
                if not s or s.startswith((r"\centering", r"\caption", r"\label", r"\scriptsize", r"\begin{tabular}", r"\end{tabular}", r"\toprule", r"\midrule", r"\bottomrule")):
                    continue
                if "&" in s and s.endswith(r"\\"):
                    cells = [_clean_latex(c) for c in s[:-2].split("&")]
                    rows.append(cells)
            if caption:
                blocks.append({"type": "caption", "text": f"Table: {caption}"})
            if rows:
                blocks.append({"type": "table", "rows": rows})
            continue
        if line.startswith(r"\begin{enumerate}"):
            i += 1
            idx = 1
            while i < len(lines) and not lines[i].strip().startswith(r"\end{enumerate}"):
                item = lines[i].strip()
                if item.startswith(r"\item "):
                    blocks.append({"type": "bullet", "text": f"{idx}. {_clean_latex(item[6:])}"})
                    idx += 1
                i += 1
            i += 1
            continue
        if line.startswith((r"\begin{align}", r"\begin{equation}")):
            eq_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith((r"\end{align}", r"\end{equation}")):
                eq_lines.append(lines[i].strip().replace("&", " "))
                i += 1
            i += 1
            blocks.append({"type": "equation", "text": _clean_latex(" ".join(eq_lines))})
            continue
        para_chunk = [line]
        i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if not nxt or nxt.startswith((r"\section", r"\subsection", r"\begin{", r"\end{", "%", r"\bibliographystyle")):
                break
            para_chunk.append(nxt)
            i += 1
        cleaned = _clean_latex(" ".join(para_chunk))
        if cleaned:
            blocks.append({"type": "para", "text": cleaned})
    return title, "IEEE MDM 2027 — Research Track (V5 Synced with manuscript_src/main.tex)", blocks


def build_manuscript_docx(output_path: Path) -> Path:
    from docx import Document
    from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt

    if not TEX_SOURCE.is_file():
        raise FileNotFoundError(TEX_SOURCE)
    title, subtitle, blocks = _parse_tex(TEX_SOURCE)
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(2.0)
    sec.left_margin = Cm(2.2)
    sec.right_margin = Cm(2.2)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    normal.font.size = Pt(11)
    normal.paragraph_format.line_spacing = 1.15
    normal.paragraph_format.space_after = Pt(5)

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p_title.add_run(title)
    r.bold = True
    r.font.name = "Times New Roman"
    r.font.size = Pt(15)

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_sub = p_sub.add_run(subtitle)
    r_sub.italic = True
    r_sub.font.name = "Times New Roman"
    r_sub.font.size = Pt(9.5)

    for b in blocks:
        kind = b["type"]
        if kind == "heading1":
            p = doc.add_paragraph(style="Heading 1")
            run = p.add_run(b["text"])
            run.font.name = "Times New Roman"
        elif kind == "heading2":
            p = doc.add_paragraph(style="Heading 2")
            run = p.add_run(b["text"])
            run.font.name = "Times New Roman"
        elif kind == "caption":
            p = doc.add_paragraph()
            run = p.add_run(b["text"])
            run.bold = True
            run.font.size = Pt(9.5)
        elif kind == "equation":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(b["text"])
            run.italic = True
            run.font.size = Pt(10)
        elif kind == "bullet":
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.5)
            p.add_run(b["text"])
        elif kind == "table":
            rows = b["rows"]
            ncols = max(len(r) for r in rows)
            tbl = doc.add_table(rows=len(rows), cols=ncols)
            tbl.style = "Table Grid"
            for r_idx, row_vals in enumerate(rows):
                row = tbl.rows[r_idx]
                for c_idx in range(ncols):
                    cell = row.cells[c_idx]
                    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                    cell.text = row_vals[c_idx] if c_idx < len(row_vals) else ""
                    for cp in cell.paragraphs:
                        cp.paragraph_format.space_after = Pt(0)
                        for cr in cp.runs:
                            cr.font.name = "Times New Roman"
                            cr.font.size = Pt(8.5)
                            cr.bold = r_idx == 0
                    if r_idx == 0:
                        tc_pr = cell._tc.get_or_add_tcPr()
                        shd = OxmlElement("w:shd")
                        shd.set(qn("w:fill"), "DCE6F1")
                        tc_pr.append(shd)
            doc.add_paragraph().paragraph_format.space_after = Pt(2)
        else:
            doc.add_paragraph(b["text"])

    doc.core_properties.title = title
    doc.core_properties.subject = subtitle
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)
    return output_path


def verify_deliverables() -> dict:
    results = []
    for path in DELIVERABLES:
        if not path.is_file():
            raise FileNotFoundError(f"Missing deliverable DOCX: {path}")
        with zipfile.ZipFile(path) as zf:
            corrupt = zf.testzip()
            if corrupt is not None:
                raise AssertionError(f"Corrupt ZIP member {corrupt} in {path}")
        results.append({"file": str(path.relative_to(ROOT)), "bytes": path.stat().st_size, "testzip": "OK"})
    return {"deliverables": results, "result": "PASS"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true", help="Verify ZIP/DOCX deliverables without rebuilding.")
    parser.add_argument("--output", type=Path, default=DOCX_OUTPUT, help="Output DOCX path.")
    args = parser.parse_args(argv)
    if args.verify_only:
        print(json.dumps(verify_deliverables(), indent=2))
        return 0
    _ensure_python_docx_subprocess(sys.argv[1:])
    built = build_manuscript_docx(args.output.resolve())
    info = verify_deliverables() if built == DOCX_OUTPUT else {"built": str(built)}
    print(json.dumps({"built": str(built), **info}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
