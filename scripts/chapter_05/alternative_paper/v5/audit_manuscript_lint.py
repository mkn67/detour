#!/usr/bin/env python3
"""Automated lint & hygiene audit for Alt Paper LaTeX manuscripts (MDM and MEV)."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


def strip_latex_for_wordcount(text: str) -> str:
    text = re.sub(r"%.*", " ", text)
    text = re.sub(r"\$[^$]*\$", " NUM ", text)
    text = re.sub(r"\\(?:texttt|emph|textbf|text|operatorname)\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\\cite\{[^}]*\}", "", text)
    text = re.sub(r"\\[a-zA-Z]+\*?", " ", text)
    text = re.sub(r"[{}~]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def audit_file(tex_path: Path, bib_path: Path, venue: str) -> int:
    tex = tex_path.read_text(encoding="utf-8")
    bib = bib_path.read_text(encoding="utf-8")
    errors: list[str] = []
    warnings: list[str] = []

    # 1. Abstract word count
    m_abs = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", tex, flags=re.S)
    if not m_abs:
        errors.append("Missing abstract environment.")
        abs_words = 0
    else:
        abs_words = len(strip_latex_for_wordcount(m_abs.group(1)).split())
        if venue == "mdm" and abs_words > 220:
            errors.append(f"MDM abstract too long: {abs_words} words (limit <= 220 target).")
        if venue == "mev" and abs_words > 150:
            errors.append(f"MEV abstract too long: {abs_words} words (strict checklist limit <= 150).")

    # 2. Labels, refs, cites
    labels = set(re.findall(r"\\label\{([^}]+)\}", tex))
    refs = set(re.findall(r"\\(?:eq)?ref\{([^}]+)\}", tex))
    missing_labels = sorted(refs - labels)
    if missing_labels:
        errors.append(f"Missing labels: {missing_labels}")

    cites = {c.strip() for grp in re.findall(r"\\cite(?:\[[^\]]*\])?\{([^}]+)\}", tex) for c in grp.split(",")}
    bib_keys = set(re.findall(r"@\w+\{([^,\s]+),", bib))
    missing_bib = sorted(cites - bib_keys)
    unused_bib = sorted(bib_keys - cites)
    if missing_bib:
        errors.append(f"Missing bib keys: {missing_bib}")
    if venue == "mev" and len(cites) < 25:
        errors.append(f"MEV requires >= 25 cited references, found {len(cites)}.")
    if unused_bib:
        warnings.append(f"Unused bib keys ({len(unused_bib)}): {unused_bib}")

    # 3. Balanced environments
    stack: list[str] = []
    for m in re.finditer(r"\\(begin|end)\{([^}]+)\}", tex):
        kind, env = m.group(1), m.group(2)
        if kind == "begin":
            stack.append(env)
        elif stack and stack[-1] == env:
            stack.pop()
        else:
            errors.append(f"Unbalanced env: \\{kind}{{{env}}} vs top={stack[-1] if stack else None}")
    if stack:
        errors.append(f"Unclosed environments: {stack}")

    # 4. Forbidden leaks & symbol overload checks (ignore comments and git tag literals)
    tex_nocomment = "\n".join(l for l in tex.splitlines() if not l.lstrip().startswith("%"))
    forbidden = {
        "Proposition 1 / Prop. 1": r"\b(?:Proposition|Prop\.)[~ ]1\b",
        "placeholder email": r"example\.org",
        "Spark DETOUR tag": r"v5-detour",
        "parallel gradient": r"parallel gradient",
        "tenfold empirical claim": r"\btenfold\b",
        "uncertainty targeting": r"uncertainty targeting",
        "rho used for Spearman": r"Spearman[^.\n]{0,20}\\rho\b",
        "rho used for oracle closure": r"\\rho\s*(?:\(Gap\)|=\s*\\Delta|\\in\s*\[?1[23]\.|:\s*\$?1[23]\.)",
    }
    for name, pat in forbidden.items():
        hits = re.findall(pat, tex_nocomment)
        if hits:
            errors.append(f"Forbidden pattern [{name}]: {hits[:3]}")

    # 5. Venue-specific checks
    if venue == "mev":
        if re.search(r"\\appendices\b|\\appendix\b", tex_nocomment):
            errors.append("MEV forbids appendices (\\appendices / \\appendix found).")
        if re.search(r"IEEE\s+MDM", tex_nocomment, flags=re.I):
            errors.append("MEV must not mention IEEE MDM.")
        if re.search(r"Artifact\s+Evaluation", tex_nocomment, flags=re.I):
            errors.append("MEV must not mention Artifact Evaluation.")
        # Check first-person pronouns in prose (outside math/cite/texttt/url/bib/preamble)
        body = tex_nocomment.split(r"\begin{document}", 1)[-1]
        body = re.sub(r"\\begin\{table\*?\}.*?\\end\{table\*?\}", " ", body, flags=re.S)
        body = re.sub(r"\\(?:cite|ref|eqref|label|url|texttt|bibliography|bibliographystyle)\{[^}]*\}", " ", body)
        body = re.sub(r"\$[^$]*\$", " ", body)
        body = re.sub(r"\\begin\{(?:equation|align|split)\}.*?\\end\{(?:equation|align|split)\}", " ", body, flags=re.S)
        fp_hits = re.findall(r"\b(?:[Ww]e|[Oo]ur|[Oo]urs|[Uu]s)\b", body)
        if fp_hits:
            errors.append(f"MEV prohibits first-person pronouns; found {len(fp_hits)}: {fp_hits[:10]}")

    print(f"=== LINT [{venue.upper()}] {tex_path.name} ===")
    print(f"  Abstract words : {abs_words}")
    print(f"  Cited refs     : {len(cites)} (bib entries: {len(bib_keys)})")
    if warnings:
        for w in warnings:
            print(f"  [WARN] {w}")
    if errors:
        for e in errors:
            print(f"  [FAIL] {e}")
        return 1
    print("  [PASS] All lint checks passed.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tex", type=Path, required=True)
    parser.add_argument("--bib", type=Path, required=True)
    parser.add_argument("--venue", choices=("mdm", "mev"), required=True)
    args = parser.parse_args()
    return audit_file(args.tex, args.bib, args.venue)


if __name__ == "__main__":
    raise SystemExit(main())
