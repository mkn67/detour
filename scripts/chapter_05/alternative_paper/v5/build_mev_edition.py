#!/usr/bin/env python3
"""Generate the standalone MEV LaTeX + Overleaf ZIP + DOCX edition from MDM main.tex.

Single source of truth:
  chapters/05_conclusion_future_work/alternative_paper/publication_mdm2027/manuscript_src/main.tex
Output directory:
  chapters/05_conclusion_future_work/alternative_paper/publication_mev/
"""
from __future__ import annotations

import re
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
MDM_SRC = ROOT / "chapters/05_conclusion_future_work/alternative_paper/publication_mdm2027/manuscript_src"
MEV_DIR = ROOT / "chapters/05_conclusion_future_work/alternative_paper/publication_mev"
MEV_TEX = MEV_DIR / "main_mev.tex"
MEV_ZIP = MEV_DIR / "manuscript_mev_overleaf.zip"
MEV_DOCX = MEV_DIR / "ALT_PAPER_MANUSCRIPT_MEV.docx"


MEV_PREAMBLE = r"""\documentclass[12pt,a4paper]{article}

\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage{mathptmx}
\usepackage[a4paper,margin=1in]{geometry}
\usepackage{setspace}
\onehalfspacing
\usepackage{cite}
\usepackage{amsmath,amssymb,amsfonts}
\usepackage{graphicx}
\usepackage{textcomp}
\usepackage{xcolor}
\usepackage{booktabs}
\usepackage{url}
\usepackage[hidelinks]{hyperref}

\renewcommand{\thesection}{\Roman{section}}
\renewcommand{\thesubsection}{\thesection-\Alph{subsection}}

\begin{document}

\title{When Does Lookahead Matter in Stable Top-$K$ Hotspot Selection? Cap Tightness, Budget Pitfalls, and Risk-Calibrated Switching Penalties}
\author{Anonymous Author(s) for Review}
\date{}
\maketitle
"""

MEV_ABSTRACT = r"""\begin{abstract}
Hourly Top-$K$ watchlists trade coverage against turnover (churn). On a 92-day NYC HVFHV benchmark ($59.4\text{M}$ pickups, $K{=}10$), \texttt{Nominal MILP} beats \texttt{Greedy Cap-1} by $+0.1793$~pp ($13/13$ weeks; $+0.0910$~pp ex-Zone~231), dropping $8.0\times$ at $c{=}2$ to $+0.02241$~pp (vanishing ex-231, $p{=}0.746$) with higher shortfall. Specializing normalized $1$-Wasserstein duality (Theorem~1), \texttt{Swap-Risk MILP} unifies \texttt{Pure SAA} and \texttt{Pure Diag} $L_1$ on $y{\ge}0$. Pre-locked Yellow Taxi transfer ($10.7\text{M}$ pickups) matches \texttt{Nominal} within $0.003$~pp (TOST $p{=}0.0248$), cuts churn $22.2\%$ vs.\ \texttt{Greedy Cap-2}, and passes $H_2$ on all-23 negative-gain hours largely mechanically via fewer swaps. Post-hoc, \texttt{ConstCost} and \texttt{Pure Diag} $L_1$ match coverage, the matched-churn Neg.\% edge survives Holm on HVFHV ($p{=}0.0137$) but not Yellow ($p{=}0.1162$), and multiplicative-shock ablations show no Holm-significant gain.
\end{abstract}
"""


def _extract_between(text: str, start_marker: str, end_marker: str) -> str:
    i = text.index(start_marker)
    j = text.index(end_marker, i + len(start_marker))
    return text[i:j].strip()


def _impersonalize(text: str) -> str:
    """Convert first-person academic phrasing to objective third-person voice for MEV."""
    replacements = [
        # Exact multi-word phrases first
        ("We investigated when exact combinatorial lookahead", "This study investigates when exact combinatorial lookahead"),
        ("We evaluate two nine-month NYC TLC datasets", "Two nine-month NYC TLC datasets are evaluated"),
        ("We evaluate the following policies", "The following policies are evaluated"),
        ("We formulate \\texttt{Swap-Risk MILP}", "This study formulates \\texttt{Swap-Risk MILP}"),
        ("We therefore shrink toward", "The penalty therefore shrinks toward"),
        ("we define $\\text{CalRatio}", "this study defines $\\text{CalRatio}"),
        ("we partition months 5--6", "months 5--6 are partitioned"),
        ("We partition months 5--6", "Months 5--6 are partitioned"),
        ("we froze a post-hoc audit protocol", "a post-hoc audit protocol was frozen"),
        ("we compared standard additive residuals", "standard additive residuals are compared"),
        ("our three tested forecasters", "the three tested forecasters"),
        ("our three forecasters", "the three forecasters"),
        ("our setting combines", "this setting combines"),
        ("our zone dimension", "the zone dimension"),
        ("Our forecasters", "The evaluated forecasters"),
        ("our pre-locked zero-shot cross-mode transfer", "the pre-locked zero-shot cross-mode transfer"),
        ("Serves as our \\textbf{pre-locked zero-shot cross-mode transfer", "Serves as the \\textbf{pre-locked zero-shot cross-mode transfer"),
        ("our selection of \\texttt{Swap-Risk MILP}", "the selection of \\texttt{Swap-Risk MILP}"),
        ("motivating our selection", "motivating the selection"),
        ("our empirical finding", "the empirical finding"),
        ("our post-hoc M1/M2 ablation", "the post-hoc M1/M2 ablation"),
        ("our primary", "the primary"),
        ("we also audited", "this study also audited"),
        ("we also compared", "this study also compared"),
        ("we report variant-relative calibration", "variant-relative calibration is reported"),
        ("We report variant-relative calibration", "Variant-relative calibration is reported"),
        ("we interpret", "this study interprets"),
        ("We interpret", "This study interprets"),
        ("We find", "The results indicate"),
        ("we find", "the results indicate"),
        ("we use", "this study uses"),
        ("We use", "This study uses"),
        ("we note", "it is noted"),
        ("We note", "It is noted"),
        ("we show", "the analysis shows"),
        ("We show", "The analysis shows"),
        ("we test", "this study tests"),
        ("We test", "This study tests"),
        ("we observe", "the evaluation observes"),
        ("We observe", "The evaluation observes"),
        ("we compare", "this study compares"),
        ("We compare", "This study compares"),
        ("we leave", "future work leaves"),
        ("we", "this study"),
        ("We", "This study"),
        ("our", "the"),
        ("Our", "The"),
    ]
    # Protect \texttt{...}, \cite{...}, \ref{...}, \eqref{...}, \label{...}
    protected: list[str] = []

    def _stash(m: re.Match[str]) -> str:
        protected.append(m.group(0))
        return f"@@PROT{len(protected) - 1}@@"

    out = re.sub(r"\\(?:cite|ref|eqref|label|url|texttt)\{[^}]*\}", _stash, text)
    for src, dst in replacements:
        if " " in src:
            out = out.replace(src, dst)
        else:
            out = re.sub(rf"\b{re.escape(src)}\b", dst, out)
    # Fix any double "the the" or awkward capitalization after replacement
    out = re.sub(r"\bthe the\b", "the", out)
    out = re.sub(r"\bThe the\b", "The", out)
    # Restore protected tokens
    for idx, tok in enumerate(protected):
        out = out.replace(f"@@PROT{idx}@@", tok)
    return out


def build_mev_tex() -> Path:
    src = (MDM_SRC / "main.tex").read_text(encoding="utf-8")

    # Extract keywords
    m_kw = re.search(r"\\begin\{IEEEkeywords\}(.*?)\\end\{IEEEkeywords\}", src, flags=re.S)
    kw_text = m_kw.group(1).strip() if m_kw else ""
    kw_block = rf"\noindent\textbf{{Keywords:}} {kw_text}" + "\n\n"

    # Split body before \appendices and bibliography
    m_body_start = re.search(r"\\section\{Introduction\}", src)
    m_app = re.search(r"\\appendices\b", src)
    assert m_body_start and m_app
    body = src[m_body_start.start():m_app.start()].strip()
    appendices = src[m_app.end():src.index(r"\bibliographystyle{IEEEtran}")].strip()

    # Extract Theorem 1 proof, Observation 1 proof, tab:prop1, tab:estimand, fig:weekly from appendices
    thm1_proof = _extract_between(
        appendices,
        r"\subsection*{Proof of Theorem 1",
        r"\subsection*{Proof of Observation 1",
    )
    obs1_proof = _extract_between(
        appendices,
        r"\subsection*{Proof of Observation 1",
        r"\section{Auxiliary Diagnostic Tables",
    )
    tab_prop1 = _extract_between(
        appendices,
        "% BEGIN AUTO-GEN: tab:prop1",
        "% END AUTO-GEN: tab:prop1",
    ) + "\n% END AUTO-GEN: tab:prop1"
    tab_estimand = _extract_between(
        appendices,
        "% BEGIN AUTO-GEN: tab:estimand",
        "% END AUTO-GEN: tab:estimand",
    ) + "\n% END AUTO-GEN: tab:estimand"
    fig_weekly = _extract_between(
        appendices,
        r"\begin{figure}[t]",
        r"\end{figure}",
    ) + "\n\\end{figure}"

    # Inline Theorem 1 proof right after Theorem 1 proof pointer in body
    body = body.replace(
        r"\emph{Proof:} Full elementary three-step proof (direct coupling upper bound on extended cost $c_t$, extremal sequence $\mathbb{Q}_\delta$, and linear identity) is given in Appendix~\ref{app:prop1_proof}. Note that Theorem~1 is a direct specialization of known $1$-Wasserstein duality~\cite{Esfahani2018} to a $\hat{\sigma}$-normalized linear hinge loss rather than a new general duality theorem; it carries no finite-sample out-of-sample performance guarantee under serially dependent forecast errors. $\blacksquare$",
        r"\emph{Remark:} Theorem~1 is a direct specialization of known $1$-Wasserstein duality~\cite{Esfahani2018} to a $\hat{\sigma}$-normalized linear hinge loss rather than a new general duality theorem; it carries no finite-sample out-of-sample performance guarantee under serially dependent forecast errors."
        + "\n\n"
        + thm1_proof,
    )

    # Inline Observation 1 proof right after Observation 1 proof sketch in body
    body = body.replace(
        r"\emph{Proof sketch:} Since $x^G \in \mathcal{X}(I,K,c,B)$ and $\sum_z x^M_{z,t} = K$, optimality gives $0 \le \hat{J}(x^M)-\hat{J}(x^G) \le \sum_{t=1}^{T-1}(\sum_{z \in S_t^{\text{unc}}}\hat{y}_{z,t} - \sum_{z \in S_t^G}\hat{y}_{z,t})$, and \texttt{Greedy Cap-$c$} leaves at most $\sum_{j=c_t^{\text{rem}}+1}^{d_t} g_t^{(j)} \le \max(0, d_t - c_t^{\text{rem}})g_t^{(c_t^{\text{rem}}+1)}$ (full steps in Appendix~\ref{app:prop1_proof}). $\blacksquare$",
        obs1_proof,
    )

    # Insert tab:prop1, fig:weekly, and tab:estimand directly into Section V-B (no appendices!)
    body = body.replace(
        r"Table~\ref{tab:kcap} and Fig.~\ref{fig:kcap} generalize this baseline",
        fig_weekly + "\n\n" + tab_prop1 + "\n\n" + r"Table~\ref{tab:kcap} and Fig.~\ref{fig:kcap} generalize this baseline",
    )
    body = body.replace(
        r"(full breakdown in Table~\ref{tab:estimand}, Appendix~\ref{app:diagnostics})",
        r"(full breakdown in Table~\ref{tab:estimand})",
    )
    body = body.replace(
        r"\subsection{\texttt{Swap-Risk MILP}, Ablations, and Zero-Shot Transfer}",
        tab_estimand + "\n\n" + r"\subsection{\texttt{Swap-Risk MILP}, Ablations, and Zero-Shot Transfer}",
    )

    # Clean remaining appendix references
    body = body.replace(r" (full proof in Appendix~\ref{app:prop1_proof};", " (full proof in Section~IV-B;")
    body = body.replace(r", full proof in Appendix~\ref{app:prop1_proof}", ", full proof in Section~IV-A")
    body = body.replace(r"in Appendix~\ref{app:diagnostics}", "")
    body = body.replace(r"; Fig.~\ref{fig:weekly} )", "; Fig.~\\ref{fig:weekly})")
    body = body.replace(r"; Fig.~\ref{fig:weekly} ", "; Fig.~\\ref{fig:weekly}")

    # Remove MDM-specific "Artifact Evaluation" phrasing
    body = body.replace(
        r"\textbf{Reproducibility and Artifact Evaluation.}",
        r"\textbf{Reproducibility Package.}",
    )

    # Convert two-column table*/figure* to single-column table/figure & widen figures cleanly
    body = body.replace(r"\begin{table*}[t]", r"\begin{table}[htbp]")
    body = body.replace(r"\end{table*}", r"\end{table}")
    body = body.replace(r"\begin{table}[t]", r"\begin{table}[htbp]")
    body = body.replace(r"\begin{figure*}[t]", r"\begin{figure}[htbp]")
    body = body.replace(r"\end{figure*}", r"\end{figure}")
    body = body.replace(r"\begin{figure}[t]", r"\begin{figure}[htbp]")
    body = body.replace(r"\resizebox{\columnwidth}{!}", r"\resizebox{\textwidth}{!}")

    # Keep only concise, non-MDM Reproducibility & AI Disclosure section before References
    repro_block = (
        "\n\n\\section*{Reproducibility and AI Assistance Disclosure}\n"
        "The MIT-licensed standalone reproducibility bundle includes \\texttt{Dockerfile.artifact}, "
        "pinned dependency lockfile \\texttt{requirements-artifact.lock.txt}, automated verification suite "
        "\\texttt{scripts/verify\\_all.py --artifact}, and SHA-256 frozen protocol ledgers anchored by four git tags "
        "(\\texttt{v4-robustness-protocol-frozen}, \\texttt{v5-wp-a2-a3-protocol-frozen}, "
        "\\texttt{v5-dataset2-confirmatory-frozen}, and \\texttt{v6-frontier-mechanism-frozen}) plus the "
        "SHA-256-hashed multiplicative-shock ablation protocol (\\texttt{9ee61fe6}) using \\texttt{SciPy 1.18.1} / HiGHS "
        "with fixed seeds. Large language model assistants were used for code scaffolding, automated consistency checks, "
        "and manuscript editing; the authors take full responsibility for all proofs, experimental designs, verification, "
        "and reported results.\n"
    )

    body = _impersonalize(body)

    full_tex = (
        MEV_PREAMBLE
        + "\n"
        + MEV_ABSTRACT
        + "\n"
        + kw_block
        + body
        + repro_block
        + "\n\\bibliographystyle{IEEEtran}\n\\bibliography{refs}\n\n\\end{document}\n"
    )

    MEV_DIR.mkdir(parents=True, exist_ok=True)
    fig_dst = MEV_DIR / "figures"
    fig_dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(MDM_SRC / "refs.bib", MEV_DIR / "refs.bib")
    for asset in sorted((MDM_SRC / "figures").glob("*")):
        if asset.suffix in (".pdf", ".png"):
            shutil.copy2(asset, fig_dst / asset.name)

    MEV_TEX.write_text(full_tex, encoding="utf-8")

    # Package Overleaf ZIP
    with zipfile.ZipFile(MEV_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.write(MEV_TEX, arcname="main_mev.tex")
        z.write(MEV_DIR / "refs.bib", arcname="refs.bib")
        for pdf in sorted(fig_dst.glob("*.pdf")):
            z.write(pdf, arcname=f"figures/{pdf.name}")

    print(f"Built MEV LaTeX: {MEV_TEX} ({MEV_TEX.stat().st_size:,} bytes)")
    print(f"Built MEV Overleaf ZIP: {MEV_ZIP} ({MEV_ZIP.stat().st_size:,} bytes)")
    return MEV_TEX


def main() -> int:
    build_mev_tex()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
