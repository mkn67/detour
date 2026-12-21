# FCDS mock review — single-source manuscript

**Decision: NEEDS REVISION.** This is an internal hostile review, not an actual FCDS decision. The evidence and tables are materially stronger than a planning draft, but submission readiness is blocked by the missing compiled-PDF inspection, author/repository placeholders, and remaining source-level prior-art verification.

## Six FCDS criteria (score out of 10)

| Criterion | Score | Reviewer assessment |
|---|---:|---|
| Novelty / originality | 6 | The manuscript adopts the conservative known-reduction framing and makes a bounded integrality and regime claim. Table 1 is appropriately explicit about unverified assumptions. Full-text comparison with the closest stable Top-K, changing-bases, and time-varying-flow papers is still necessary before an editor can assess the exact gap. |
| Mathematical correctness | 7 | The sufficient DAG subclass, self-swap elimination, determinant-two budget certificate, and LP/IP gap are stated with boundaries. The Wasserstein result distinguishes equality of the supremum from attainment and restricted-support feasibility. The proof presentation and notation still require a compiled mathematical check, especially the compact LP matrix and typography. |
| Clarity | 7 | Swap count, symmetric-difference churn, daily budget, compute time, gap, pooled coverage, and evidence tier are separated. The paper consistently presents coverage and downside jointly. The data/protocol description is readable but several definitions rely on the frozen protocol and could be restated more fully for readers without repository access. |
| Compactness | 5 | The source has five numbered tables, one figure, and about 5,700 whitespace-delimited source tokens. The requested 18–22 page target is unverified because no TeX compiler is available. The appendix may exceed the intended length or need a supplementary split after compilation. |
| Presentation | 5 | Official `fcds.sty`, first-page address macro, keywords, alt-text comment, monochrome marker shapes, and required declarations are present. No PDF exists, so line breaks, table fit, the first-page footnote, image placement, and overfull boxes have not been inspected. |
| Completeness of references | 6 | All citation keys resolve, and the bibliography includes the five prior-art groups plus network-flow/TU and Wasserstein foundations. The bib style is configured for numeric citations and alphabetic ordering. Exact assumptions of the closest prior work and the journal’s final camera-ready bibliography layout have not been checked against full texts / compiled output. |

## Ten-point hostile form

1. **Is the question relevant to FCDS?** Yes: it combines finite-horizon selection, network optimization, and operational decision analysis.
2. **Is the title faithful to the contribution?** Mostly. It names integrality boundaries and regimes and avoids claiming a new generic flow reduction.
3. **Is the novelty claim defensible?** Conditionally. The text is careful, but exact prior-art formulation comparison remains open.
4. **Are assumptions explicit?** Yes for the exact flow proposition; the sufficient-subclass boundary is prominent.
5. **Is the proof complete and reproducible?** Algebraic objects and proof steps are present. Compilation and independent check of all displayed matrix formatting remain pending.
6. **Are the experiments reproducible?** Table audit passes 158 checks and project manifests are recorded. Reproduction still depends on the full repository, data access, software environment, and eventual public archive.
7. **Are comparisons fair?** The manuscript separates unbounded and finite daily-budget contrasts and states that finite-budget lookahead is a combined effect. C3 is not treated as a win.
8. **Are statistical claims calibrated?** Yes in the current wording: the one Holm-8 family and MBB window are named; OpLoss-DRO remains Exploratory / Post-hoc.
9. **Are figures/tables accessible and readable?** Accessibility metadata and grayscale marker shapes are included. Actual table width and legibility cannot be judged without a PDF.
10. **Are ethics and declarations complete?** Sections exist, but author identities, funding/COI, repository URL, prior submission status, and any required disclosure still need confirmation.

## Required revisions before submission

- **BLOCKER:** Compile the source with the journal style, inspect every page, confirm 18–22 pages (and below the 28-page ceiling), fix all overfull boxes, and archive the final PDF and source.
- **BLOCKER:** Replace author/address and repository placeholders; verify funding, COI, contributions, and prior-submission status with all authors.
- **MAJOR:** Read and cite the full closest prior-art sources, then refine Table 1 and the novelty paragraph without turning unverified differences into absence claims.
- **MAJOR:** Independently review the printed Appendix B matrix and its connection to the flow-plus-budget formulation, and check the Theorem/Corollary derivation in the final typeset version.
- **MINOR:** Check final bibliography ordering and punctuation from the compiled output and run a human English copyedit.

The manuscript is not ready to send to the editorial address until the two blockers and major revisions above are closed.
