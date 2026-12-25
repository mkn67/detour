# FCDS mock review — single-source manuscript (post-repair)

**Decision: MINOR REVISION (author-only metadata remaining).** This is an internal hostile review, not an official FCDS decision. All technical, definitional (Section 3.1 all 8 policies, Section 5.1 F1/F2/F4, Table 2 `18` groups), notational (Table 6 no `g_{s,t}/g_s` clash), layout, typography, figure, matrix, frontmatter (ALL-CAPS title, 100-word non-technical Abstract, comma-separated Keywords), and table defects have been repaired. The rebuilt manuscript compiles to **26 A4 pages** (2 pages below FCDS's 28-page ceiling) with **0 LaTeX errors, 0 Overfull `\hbox`, 2 benign Underfull `\hbox` warnings, 0 unresolved citations/references**, **158/158 numeric checks PASS**, and **15/15 lint checks PASS**.

## Six FCDS criteria (score out of 10)

| Criterion | Score | Reviewer assessment |
|---|---:|---|
| Novelty / originality | 7 | Framed cleanly as a known reduction applied and delimited, plus an explicit determinant-two budget boundary and empirical lookahead/budget-protocol regimes. Table 1 accurately positions the work against all five closest research streams without overclaiming priority or general DRO duality. |
| Mathematical correctness | 8 | Proposition 1 (exact DAG-MCF subclass, self-swap elimination, TU, truncated Johnson potential update) and Proposition 2 (explicit witness rewards, compact LP, dual vector $y^\star$, explicit $B_5$ rows/columns, $|\det B_5|=2$, fractional DAG-MCF flow, and 4-case TU taxonomy) are self-contained and cleanly typeset. Appendix C cleanly separates unrestricted-support supremum equality, attainment iff condition, and $\rho_{\min}$ feasibility. |
| Clarity | 8 | Internal plan codes (`C1+C2`, `C3`) removed from main prose and tables; math subscripts/superscripts use upright `\mathrm{...}` typography; `\PoolCov` renders cleanly as $\mathrm{Cov}_{\mathrm{pool}}$. Units (`c`, `B_sw`, `2s_t`, `T_comp`, `g_opt`) and the `Exploratory / Post-hoc` risk tier are consistently separated. |
| Compactness | 8 | 26 A4 pages (2 pages below the 28-page limit), 5 main tables + 1 appendix taxonomy table, and 3 crisp monochrome vector figures. |
| Presentation | 9 | Official `fcds.sty` with first-page affiliation footnote, keywords, Arabic section numbering, alt-text metadata, and print-safe grayscale markers/line styles. Zero Overfull `\hbox`; two benign Underfull `\hbox` warnings remain; all 26 pages were rendered and seven key pages were visually reviewed; Tables 1–6 and all matrices fit comfortably within margins. |
| Completeness of references | 8 | 17 resolved references covering all five prior-art groups plus classical TU/polyhedral foundations (`HoffmanKruskal1956`, `NemhauserWolsey1988`), HiGHS (`HuangfuHall2018`), block resampling, and data archives, with proper diacritics and capitalization. |

## Ten-point hostile form

1. **Is the question relevant to FCDS?** Yes: combines finite-horizon combinatorial selection, network-flow integrality boundaries, and operational decision analysis.
2. **Is the title faithful to the contribution?** Yes: names switching-budget integrality boundaries and lookahead regimes without claiming a novel generic flow reduction.
3. **Is the novelty claim defensible?** Yes, under the conservative delimited framing; full-text reading of the cited papers remains good practice before responding to future reviewers.
4. **Are assumptions explicit?** Yes: Propositions 1 and 2 state every assumption explicitly, and Appendix B prevents borrowing the $\Bsw$ certificate for risk hinges.
5. **Is the proof complete and reproducible?** Yes: explicit reward vector, primal/dual LP certificates, $B_5$ row/column indexing, and truncated Johnson potential proof are all displayed and cleanly typeset.
6. **Are the experiments reproducible?** Yes: 158/158 automated checks against SHA-256-verified manifests pass with 0 failures; public archival deposit URL still needs to be added at submission.
7. **Are comparisons fair?** Yes: unbounded vs. finite daily-budget regimes are separated; E1/E2 match initial-state hashes across 552/552 pairs; exploratory OpLoss-DRO is reported strictly as a negative control with support-infeasibility counts separated.
8. **Are statistical claims calibrated?** Yes: single global Holm-8 family, primary $1\ldots 91$ MBB ($b=7$) with sensitivities, accurate description of small $p$-values vs. failed practical/matched-churn/IUT gates, and accurate `OpLoss-b0` timeout/incumbent gap reporting (`0.0159` / `0.0113`).
9. **Are figures/tables accessible and readable?** Yes: all three vector figures are print-safe monochrome with explicit alt-text comments, Figure 1 Yellow ticks no longer collide, Table 2 has two clean panels, Table 5 shows both coverage and $D_d$ CIs for `E2--E1, F1`, and all 26 pages were rendered and seven key pages were visually checked.
10. **Are ethics and declarations complete?** Structure complete; author name/address, funding/COI confirmations, verified author contributions, prior-submission status, and public repository URL await final author fill-in.

## Remaining items before submitting to `fcds@cs.put.poznan.pl`

- **AUTHOR-ONLY (mandatory):** Replace `[Author name]`, `[Affiliation, complete postal address, and corresponding-author e-mail]`, and `[Author initials]` placeholders; confirm Funding, Conflict of Interest, and Relationship to Previous Manuscripts (no parallel submission to another venue).
- **AUTHOR-ONLY (recommended):** Deposit the artifact bundle and insert the permanent public repository URL / DOI in *Data and Code Availability*.
- **MINOR:** Do one final human English read-through across pages 1–22 (and optionally note the `2`-reference tail `[16]–[17]` on page 22 if you prefer trimming bibliography spacing slightly to land cleanly on 21 full pages).
