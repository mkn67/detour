#!/usr/bin/env python3
"""Build ALT_PAPER_MANUSCRIPT_MDM2027_V5.docx from manuscript_src/main.tex and verify deliverables."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
PUB_DIR = ROOT / "chapters/05_conclusion_future_work/alternative_paper/publication_mdm2027"
TEX_SOURCE = PUB_DIR / "manuscript_src/main.tex"
BIB_SOURCE = PUB_DIR / "manuscript_src/refs.bib"
DOCX_OUTPUT = PUB_DIR / "ALT_PAPER_MANUSCRIPT_MDM2027_V5.docx"
DELIVERABLES = (
    ROOT / "docs/deliverables/BigData_thesis_final.docx",
    ROOT / "docs/deliverables/ALT_PAPER_FULL_REPORT_V2_V5.docx",
    DOCX_OUTPUT,
)

LATEX_SYMBOLS = {
    r"\mathbb{Z}_{\ge 0}": "ℤ≥0",
    r"\mathbb{I}": "𝟙",
    r"\mathbb{E}": "𝔼",
    r"\sim": "~",
    r"\arg\max": "arg max",
    r"\argmax": "argmax",
    r"\Delta\hat{J}": "ΔĴ",
    r"\DeltaJ": "ΔJ",
    r"\le": "≤",
    r"\leq": "≤",
    r"\ge": "≥",
    r"\geq": "≥",
    r"\neq": "≠",
    r"\equiv": "≡",
    r"\setminus": "\\",
    r"\to": "→",
    r"\rightarrow": "→",
    r"\times": "×",
    r"\cdot": "·",
    r"\dots": "…",
    r"\ldots": "…",
    r"\sum": "∑",
    r"\max": "max",
    r"\min": "min",
    r"\arg": "arg",
    r"\in": "∈",
    r"\forall": "∀",
    r"\exists": "∃",
    r"\wedge": "∧",
    r"\neg": "¬",
    r"\gg": "≫",
    r"\infty": "∞",
    r"\blacksquare": "∎",
    r"\sigma": "σ",
    r"\lambda": "λ",
    r"\beta": "β",
    r"\alpha": "α",
    r"\gamma": "γ",
    r"\kappa": "κ",
    r"\tau": "τ",
    r"\epsilon": "ε",
    r"\mu": "μ",
    r"\eta": "η",
    r"\xi": "ξ",
    r"\rho": "ρ",
    r"\Delta": "Δ",
    r"\pm": "±",
    r"\approx": "≈",
}


def _extract_braced(text: str, open_pos: int) -> tuple[str, int]:
    """Extract balanced `{...}` substring starting at `open_pos`."""
    if open_pos >= len(text) or text[open_pos] != "{":
        return "", open_pos
    depth = 0
    for idx in range(open_pos, len(text)):
        ch = text[idx]
        if ch == "{" and (idx == 0 or text[idx - 1] != "\\"):
            depth += 1
        elif ch == "}" and (idx == 0 or text[idx - 1] != "\\"):
            depth -= 1
            if depth == 0:
                return text[open_pos + 1 : idx], idx + 1
    return text[open_pos + 1 :], len(text)


def _parse_bib(bib_path: Path) -> dict[str, str]:
    """Parse minimal BibTeX entries into IEEE-style strings."""
    if not bib_path.is_file():
        return {}
    raw = bib_path.read_text(encoding="utf-8")
    entries: dict[str, str] = {}
    for m in re.finditer(r"@\w+\{([^,\s]+)\s*,", raw):
        key = m.group(1).strip()
        pos = m.end()
        # Scan until matching closing brace of entry
        depth = 1
        end = pos
        while end < len(raw) and depth > 0:
            if raw[end] == "{":
                depth += 1
            elif raw[end] == "}":
                depth -= 1
            end += 1
        body = raw[pos : end - 1]
        fields: dict[str, str] = {}
        for fm in re.finditer(r"(\w+)\s*=\s*", body):
            fkey = fm.group(1).lower()
            vstart = fm.end()
            if vstart < len(body) and body[vstart] == "{":
                val, _ = _extract_braced(body, vstart)
            elif vstart < len(body) and body[vstart] == '"':
                qm = re.search(r'"(.*?)"', body[vstart:], re.DOTALL)
                val = qm.group(1) if qm else ""
            else:
                cm = re.match(r"([^,\n]+)", body[vstart:])
                val = cm.group(1) if cm else ""
            val = re.sub(r"[{}]", "", val)
            val = re.sub(r"\s+", " ", val).strip()
            fields[fkey] = val
        author = fields.get("author", "").replace(" and ", ", ")
        title = _clean_latex(fields.get("title", "").replace("``", "“").replace("''", "”").replace("$", "").replace("--", "–"))
        venue = _clean_latex((fields.get("journal") or fields.get("booktitle") or fields.get("note") or "").replace("--", "–"))
        year = fields.get("year", "")
        vol = fields.get("volume", "")
        pages = fields.get("pages", "").replace("--", "–")
        doi = fields.get("doi", "")
        parts = [p for p in [author, f"“{title}”" if title else "", venue, f"vol. {vol}" if vol else "", f"pp. {pages}" if pages else "", year] if p]
        formatted = ", ".join(parts) + "."
        if doi:
            formatted += f" DOI: {doi}."
        elif fields.get("howpublished"):
            url = fields["howpublished"].replace(r"\url", "").strip()
            formatted += f" {url}"
        entries[key] = formatted
    return entries


def _clean_latex(
    text: str,
    *,
    ref_map: dict[str, str] | None = None,
    cite_order: list[str] | None = None,
) -> str:
    text = re.sub(r"\\label\{[^}]+\}", "", text)

    def _replace_cite(match: re.Match[str]) -> str:
        keys = [k.strip() for k in match.group(1).split(",") if k.strip()]
        if cite_order is None:
            return "[" + ", ".join(keys) + "]"
        nums = []
        for k in keys:
            if k not in cite_order:
                cite_order.append(k)
            nums.append(str(cite_order.index(k) + 1))
        return "[" + ", ".join(nums) + "]"

    text = re.sub(r"\\cite\{([^}]+)\}", _replace_cite, text)

    def _replace_ref(match: re.Match[str]) -> str:
        lbl = match.group(1).strip()
        if ref_map and lbl in ref_map:
            return ref_map[lbl]
        return lbl

    text = re.sub(r"\\ref\{([^}]+)\}", _replace_ref, text)
    text = re.sub(r"\\eqref\{([^}]+)\}", lambda m: f"({ref_map.get(m.group(1).strip(), m.group(1).strip())})" if ref_map else f"({m.group(1)})", text)

    # Strip split environment wrappers & sizing delimiters before symbol substitution
    text = re.sub(r"\\(begin|end)\{split\}", "", text)
    text = re.sub(r"\\(left|right|big|Big|bigg|Bigg|bigl|bigr|Bigl|Bigr)(?![A-Za-z])", "", text)
    text = text.replace(r"\|", "‖")

    # Convert \frac{A}{B} -> (A)/(B) or A/B
    while True:
        idx = text.find(r"\frac{")
        if idx < 0:
            break
        num, end1 = _extract_braced(text, idx + 5)
        if end1 < len(text) and text[end1] == "{":
            den, end2 = _extract_braced(text, end1)
            n_str = num if len(num) <= 3 and " " not in num else f"({num})"
            d_str = den if len(den) <= 3 and " " not in den else f"({den})"
            text = text[:idx] + f"{n_str}/{d_str}" + text[end2:]
        else:
            break

    # Convert \sqrt{X} -> √X and \hat{X} -> accented symbol
    while True:
        idx = text.find(r"\sqrt{")
        if idx < 0:
            break
        inner, end_idx = _extract_braced(text, idx + 5)
        text = text[:idx] + (f"√{inner}" if len(inner) <= 2 else f"√({inner})") + text[end_idx:]

    hat_map = {"J": "Ĵ", "y": "ŷ", "R": "R̂", r"\sigma": "σ̂"}
    while True:
        idx = text.find(r"\hat{")
        if idx < 0:
            break
        inner, end_idx = _extract_braced(text, idx + 4)
        rep = hat_map.get(inner.strip(), f"{inner.strip()}\u0302")
        text = text[:idx] + rep + text[end_idx:]

    for macro in ("texttt", "textbf", "emph", "textit", "text", "mathrm", "operatorname", "mathbf", "mathcal", "mathbb"):
        while True:
            idx = text.find(f"\\{macro}{{")
            if idx < 0:
                break
            inner, end_idx = _extract_braced(text, idx + len(macro) + 1)
            if macro == "mathbb":
                inner = {"I": "𝟙", "E": "𝔼", "Z": "ℤ", "R": "ℝ"}.get(inner.strip(), inner)
            text = text[:idx] + inner + text[end_idx:]
    while True:
        idx = text.find(r"\footnote{")
        if idx < 0:
            break
        inner, end_idx = _extract_braced(text, idx + len(r"\footnote"))
        text = text[:idx] + f" [Note: {inner}]" + text[end_idx:]

    for k, v in LATEX_SYMBOLS.items():
        if k.startswith("\\") and k[-1].isalpha():
            text = re.sub(re.escape(k) + r"(?![A-Za-z])", lambda _, repl=v: repl, text)
        else:
            text = text.replace(k, v)

    text = re.sub(r"\\(quad|qquad|;|!|,)\s*", " ", text)
    text = text.replace(r"\\", "; ")
    text = text.replace(r"\%", "%").replace(r"\&", "&").replace(r"\_", "_").replace(r"\{", "{").replace(r"\}", "}")
    text = text.replace("---", "—").replace("--", "–").replace("``", "“").replace("''", "”").replace("`", "")
    text = text.replace("$", "").replace(r"\ ", " ").replace("~", " ")
    # Remove alignment ampersands left from split/align equations
    text = re.sub(r"\s*&\s*([=≤≥+−-])", r" \1", text)
    # Collapse braced groups repeatedly (e.g. K{=}10, c_t^{rem}, {s ∈ S_D})
    for _ in range(3):
        text = re.sub(r"\{([^{}]{1,28})\}", r"\1", text)
    text = re.sub(r"\s*([=<>≤≥≡])\s*", r" \1 ", text)
    text = re.sub(r"\s+", " ", text).strip()
    # Clean unary +/- spacing after punctuation/whitespace while keeping tight +/- before numbers
    text = re.sub(r"([(\[–—,\s])([+\-])\s+(?=\d)", r"\1\2", text)
    text = re.sub(r"^([+\-])\s+(?=\d)", r"\1", text)
    text = re.sub(r"\bby([+\-])(?=\d)", r"by \1", text)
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


def _roman(n: int) -> str:
    vals = [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = []
    for v, s in vals:
        while n >= v:
            out.append(s)
            n -= v
    return "".join(out)


def _build_ref_map(raw: str) -> dict[str, str]:
    ref_map: dict[str, str] = {}
    t_num = 0
    for block in re.finditer(r"\\begin\{table\*?\}.*?\\end\{table\*?\}", raw, re.DOTALL):
        t_num += 1
        for lm in re.finditer(r"\\label\{([^}]+)\}", block.group(0)):
            ref_map[lm.group(1)] = _roman(t_num)
    f_num = 0
    for block in re.finditer(r"\\begin\{figure\*?\}.*?\\end\{figure\*?\}", raw, re.DOTALL):
        f_num += 1
        for lm in re.finditer(r"\\label\{([^}]+)\}", block.group(0)):
            ref_map[lm.group(1)] = str(f_num)
    e_num = 0
    for block in re.finditer(r"\\begin\{(equation|align)\}.*?\\end\{\1\}", raw, re.DOTALL):
        e_num += 1
        for lm in re.finditer(r"\\label\{([^}]+)\}", block.group(0)):
            ref_map[lm.group(1)] = str(e_num)
    app_pos = raw.find(r"\appendices")
    s_num = 0
    a_num = 0
    for m in re.finditer(r"\\section\*?\{([^}]+)\}(?:\s*\\label\{([^}]+)\})?", raw):
        if app_pos >= 0 and m.start() > app_pos:
            a_num += 1
            if m.group(2):
                ref_map[m.group(2)] = chr(ord("A") + a_num - 1)
        else:
            s_num += 1
            if m.group(2):
                ref_map[m.group(2)] = f"Section {_roman(s_num)}"
    return ref_map


def _parse_tex(source: Path, bib_path: Path) -> tuple[str, str, list[dict]]:
    raw = source.read_text(encoding="utf-8")
    ref_map = _build_ref_map(raw)
    bib_entries = _parse_bib(bib_path)
    cite_order: list[str] = []

    title_m = re.search(r"\\title\{", raw)
    if title_m:
        title_raw, _ = _extract_braced(raw, title_m.end() - 1)
        title = _clean_latex(title_raw, ref_map=ref_map, cite_order=cite_order)
    else:
        title = "Alternative Paper V5 Manuscript"

    abs_m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", raw, re.DOTALL)
    abstract = _clean_latex(abs_m.group(1), ref_map=ref_map, cite_order=cite_order) if abs_m else ""

    kw_m = re.search(r"\\begin\{IEEEkeywords\}(.*?)\\end\{IEEEkeywords\}", raw, re.DOTALL)
    keywords = _clean_latex(kw_m.group(1), ref_map=ref_map, cite_order=cite_order) if kw_m else ""

    blocks: list[dict] = []
    if abstract:
        blocks.append({"type": "heading1", "text": "Abstract"})
        blocks.append({"type": "para", "text": abstract})
    if keywords:
        blocks.append({"type": "para", "text": f"Index Terms — {keywords}"})

    body = raw[kw_m.end():] if kw_m else raw
    lines = body.splitlines()
    i = 0
    table_counter = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line or line.startswith(("%", r"\label", r"\bibliographystyle", r"\bibliography", r"\end{document}", r"\appendices")):
            i += 1
            continue
        m_sec = re.match(r"\\section\*?\{", line)
        if m_sec:
            sec_raw, _ = _extract_braced(line, line.find("{"))
            blocks.append({"type": "heading1", "text": _clean_latex(sec_raw, ref_map=ref_map, cite_order=cite_order)})
            i += 1
            continue
        m_sub = re.match(r"\\subsection\*?\{", line)
        if m_sub:
            sub_raw, _ = _extract_braced(line, line.find("{"))
            blocks.append({"type": "heading2", "text": _clean_latex(sub_raw, ref_map=ref_map, cite_order=cite_order)})
            i += 1
            continue
        if line.startswith((r"\begin{table}", r"\begin{table*}")):
            table_counter += 1
            tbl_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith((r"\end{table}", r"\end{table*}")):
                tbl_lines.append(lines[i])
                i += 1
            i += 1
            tbl_raw = "\n".join(tbl_lines)
            cap_idx = tbl_raw.find(r"\caption{")
            caption = ""
            if cap_idx >= 0:
                cap_raw, _ = _extract_braced(tbl_raw, cap_idx + len(r"\caption"))
                caption = _clean_latex(cap_raw, ref_map=ref_map, cite_order=cite_order)
            rows = []
            tbl_note = ""
            for rline in tbl_lines:
                s = rline.strip()
                if not s or s.startswith((r"\centering", r"\caption", r"\label", r"\scriptsize", r"\resizebox", r"\begin{tabular}", r"\end{tabular}", r"\toprule", r"\midrule", r"\bottomrule", "}")):
                    continue
                if s.startswith(r"\par"):
                    note_body = re.sub(r"^\\par\\smallskip\\raggedright\\footnotesize\s*", "", s)
                    tbl_note = _clean_latex(note_body, ref_map=ref_map, cite_order=cite_order)
                    continue
                if "&" in s and s.endswith(r"\\"):
                    raw_cells = s[:-2].split("&")
                    expanded: list[tuple[str, int]] = []
                    for c in raw_cells:
                        c_str = c.strip()
                        mc = re.match(r"\\multicolumn\s*(?:\{(\d+)\}|(\d))\s*(?:\{[^}]*\}|[lcr|]+)\{(.*)\}$", c_str)
                        if mc:
                            span = int(mc.group(1) or mc.group(2))
                            txt = _clean_latex(mc.group(3), ref_map=ref_map, cite_order=cite_order)
                            expanded.append((txt, span))
                        else:
                            expanded.append((_clean_latex(c_str, ref_map=ref_map, cite_order=cite_order), 1))
                    rows.append(expanded)
                elif s.startswith(r"\multicolumn") and s.endswith(r"\\"):
                    mc = re.match(r"\\multicolumn\s*(?:\{(\d+)\}|(\d))\s*(?:\{[^}]*\}|[lcr|]+)\{(.*)\}\s*\\\\$", s)
                    if mc:
                        span = int(mc.group(1) or mc.group(2))
                        txt = _clean_latex(mc.group(3), ref_map=ref_map, cite_order=cite_order)
                        rows.append([(txt, span)])
            if caption:
                blocks.append({"type": "caption", "text": f"Table {_roman(table_counter)}. {caption}"})
            if rows:
                blocks.append({"type": "table", "rows": rows})
            if tbl_note:
                blocks.append({"type": "note", "text": tbl_note})
            continue
        if line.startswith((r"\begin{figure}", r"\begin{figure*}")):
            fig_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith((r"\end{figure}", r"\end{figure*}")):
                fig_lines.append(lines[i].strip())
                i += 1
            i += 1
            fig_raw = "\n".join(fig_lines)
            img_m = re.search(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", fig_raw)
            cap_idx = fig_raw.find(r"\caption{")
            caption = ""
            if cap_idx >= 0:
                cap_raw, _ = _extract_braced(fig_raw, cap_idx + len(r"\caption"))
                caption = _clean_latex(cap_raw, ref_map=ref_map, cite_order=cite_order)
            if img_m:
                img_rel = img_m.group(1)
                img_path = (source.parent / img_rel).with_suffix(".png")
                if img_path.is_file():
                    blocks.append({"type": "figure", "path": str(img_path), "caption": caption})
            continue
        if line.startswith(r"\begin{itemize}"):
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(r"\end{itemize}"):
                item = lines[i].strip()
                if item.startswith(r"\item "):
                    blocks.append({"type": "bullet", "text": f"• {_clean_latex(item[6:], ref_map=ref_map, cite_order=cite_order)}"})
                i += 1
            i += 1
            continue
        if line.startswith(r"\begin{enumerate}"):
            i += 1
            idx = 1
            while i < len(lines) and not lines[i].strip().startswith(r"\end{enumerate}"):
                item = lines[i].strip()
                if item.startswith(r"\item "):
                    blocks.append({"type": "bullet", "text": f"{idx}. {_clean_latex(item[6:], ref_map=ref_map, cite_order=cite_order)}"})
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
            blocks.append({"type": "equation", "text": _clean_latex(" ".join(eq_lines), ref_map=ref_map, cite_order=cite_order)})
            continue
        para_chunk = [line]
        i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if not nxt or nxt.startswith((r"\section", r"\subsection", r"\begin{", r"\end{", "%", r"\bibliographystyle")):
                break
            para_chunk.append(nxt)
            i += 1
        cleaned = _clean_latex(" ".join(para_chunk), ref_map=ref_map, cite_order=cite_order)
        if cleaned:
            blocks.append({"type": "para", "text": cleaned})

    if cite_order and bib_entries:
        blocks.append({"type": "heading1", "text": "References"})
        for num_idx, key in enumerate(cite_order, start=1):
            entry_str = bib_entries.get(key, key)
            blocks.append({"type": "bullet", "text": f"[{num_idx}] {entry_str}"})

    return title, "IEEE MDM 2027 — Research Track (V5 Synced with manuscript_src/main.tex)", blocks


def build_manuscript_docx(
    output_path: Path,
    *,
    tex_source: Path | None = None,
    bib_source: Path | None = None,
    subtitle_override: str | None = None,
    font_size_pt: float = 11.0,
    line_spacing: float = 1.15,
    margins_cm: tuple[float, float, float, float] = (2.0, 2.0, 2.2, 2.2),
) -> Path:
    from docx import Document
    from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt

    tex_path = tex_source or TEX_SOURCE
    bib_path = bib_source or BIB_SOURCE
    if not tex_path.is_file():
        raise FileNotFoundError(tex_path)
    title, subtitle, blocks = _parse_tex(tex_path, bib_path)
    if subtitle_override is not None:
        subtitle = subtitle_override
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(margins_cm[0])
    sec.bottom_margin = Cm(margins_cm[1])
    sec.left_margin = Cm(margins_cm[2])
    sec.right_margin = Cm(margins_cm[3])

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    normal.font.size = Pt(font_size_pt)
    normal.paragraph_format.line_spacing = line_spacing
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
        elif kind == "figure":
            p_img = doc.add_paragraph()
            p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_img.add_run().add_picture(b["path"], width=Cm(16.0))
            if b.get("caption"):
                p_cap = doc.add_paragraph()
                p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                rc = p_cap.add_run(b["caption"])
                rc.italic = True
                rc.font.size = Pt(9.0)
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
            ncols = max(sum(span for _, span in r) for r in rows)
            tbl = doc.add_table(rows=len(rows), cols=ncols)
            tbl.style = "Table Grid"
            for r_idx, row_vals in enumerate(rows):
                row = tbl.rows[r_idx]
                c_cursor = 0
                is_hdr = r_idx == 0 or (len(rows) > 1 and any(sp > 1 for _, sp in rows[0]) and r_idx == 1)
                for txt_val, span in row_vals:
                    if c_cursor >= ncols:
                        break
                    cell = row.cells[c_cursor]
                    if span > 1 and c_cursor + span - 1 < ncols:
                        cell.merge(row.cells[c_cursor + span - 1])
                    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                    cell.text = txt_val
                    for cp in cell.paragraphs:
                        cp.paragraph_format.space_after = Pt(0)
                        if span > 1:
                            cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
                        for cr in cp.runs:
                            cr.font.name = "Times New Roman"
                            cr.font.size = Pt(8.5)
                            cr.bold = is_hdr
                    if is_hdr:
                        for c_off in range(span):
                            if c_cursor + c_off < ncols:
                                tc_pr = row.cells[c_cursor + c_off]._tc.get_or_add_tcPr()
                                shd = OxmlElement("w:shd")
                                shd.set(qn("w:fill"), "DCE6F1")
                                tc_pr.append(shd)
                    c_cursor += span
            doc.add_paragraph().paragraph_format.space_after = Pt(2)
        elif kind == "note":
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(4)
            rn = p.add_run(b["text"])
            rn.italic = True
            rn.font.name = "Times New Roman"
            rn.font.size = Pt(8.5)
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
            results.append({"path": str(path), "exists": False, "testzip": "MISSING"})
            continue
        with zipfile.ZipFile(path) as zf:
            corrupt = zf.testzip()
        results.append(
            {
                "path": str(path),
                "exists": True,
                "size_bytes": path.stat().st_size,
                "testzip": corrupt,
            }
        )
    return {"deliverables": results}


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    _ensure_python_docx_subprocess(raw_argv)

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true", help="Only verify deliverable DOCX ZIP integrity.")
    parser.add_argument("--output", type=Path, default=DOCX_OUTPUT, help="Target DOCX output path.")
    args = parser.parse_args(raw_argv)

    if not args.verify_only:
        built = build_manuscript_docx(args.output)
        print(f"Built DOCX manuscript: {built} ({built.stat().st_size:,} bytes)")
    summary = verify_deliverables()
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    if any((not r["exists"]) or (r["testzip"] is not None) for r in summary["deliverables"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
