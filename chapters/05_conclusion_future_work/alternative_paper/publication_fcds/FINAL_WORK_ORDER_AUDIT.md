# Final work-order audit: FCDS manuscript

## STEP 0 — Classification before edits

| Search item | Status | Finding |
|---|---|---|
| `upper-bounds objective bound` | ALREADY-OK | Appendix D.2 already states that the bound upper-bounds predicted lookahead advantage over Greedy and does not bound realized forecast error. |
| `connects four streams` | ALREADY-OK | Section 2 already says `connects five streams`. |
| `five closest research groups` | ALREADY-OK | Table 1 caption already names five groups. |
| `top five absolute zone-level contributors` | ALREADY-OK | Section 7.1 already has the top-five rule and forces Zones 231/61 where present. |
| `All 24 deletion/cap runs` | ALREADY-OK | The following sentence says all 24 runs covered 92 days and passed LP-TU. |
| `send one unit across selection arc` | ALREADY-OK | Appendix A contains the full schedule-to-flow sentence and its remaining routing proof. |
| `tradeoffbetween` / `tradeoffrather` | ALREADY-OK | Neither fused spelling occurs; lowercase-to-uppercase scan found no candidates. |
| repeated `Hourly counts are...` | BROKEN | Section 5.1 had two adjacent sentences with the same opening; merged into one sentence. |
| `[[AUTHOR-SUPPLY...]]` | ALREADY-OK | Exactly two markers remain: affiliation/postal address/email and repository URL/archive DOI. |

The referenced LOZO CSV exists and has 24 rows. It verifies HVFHV zones `{61, 68, 129, 170, 231}` and Yellow zones `{48, 61, 142, 170, 231, 239, 263}`, each at `c=1,2`. No new experiment or number was generated.

## Packages A–H

- **A–C:** already correct; no edits. Appendix D.2, Section 2, Table 1 caption, and Section 7.1 contain the requested wording and verified zone lists.
- **D:** merged the two Section 5.1 sentences (source line 211).
- **E1:** already complete; Appendix A schedule-to-flow sentence is intact. **E2:** source uses `\\prec`, `\\preceq`, and `\\succeq`; `amssymb` is loaded. All three symbols render on PNG page 20.
- **F:** no fused `tradeoff` tokens or suspicious lowercase-to-uppercase terms.
- **G:** all 26 pages rendered to `visual_audit/fcds_check-*.png`. Inspected pages 1, 14, 15, 16, 19, 20, and 21. Page 1 affiliation placeholder is in its footnote; Figure 3 legend is intact; Schedule-to-flow is complete; A rows 8–9 are `(-1,0,0,0)` and `(0,-1,0,0)`; `B_5` renders five rows and columns with the intended signs.
- **H1:** official FCDS `Warp.zip` sample uses `article` plus `fcds.sty`, matching this manuscript. The FCDS guide accepts LaTeX `.tex` submissions and identifies `FCDS.sty` for camera-ready layout.
- **H2:** all three graphics have `\\Description{}` text via `accsupp` ActualText. The official sample's `accessibility` package fails with Tectonic/XeTeX (`\\pdfobj` undefined); `pdfcomment` failed while processing this FCDS `\\maketitle`. The compatible wrapper compiles and its descriptions occur in the PDF text layer.

## Validation

- Tectonic with `--reruns 2`: PASS, 26-page PDF; no LaTeX errors, undefined citations/references, or overfull boxes. Two benign underfull-box warnings remain.
- `v5/regen_manuscript_tables.py --check`: PASS (368 instances, 0 violations, 4,685 bottleneck hours).
- `v5/audit_manuscript_lint.py --venue fcds`: unsupported by the V5 script; it accepts only `mdm` and `mev`. FCDS-specific V8 lint passes (15/15).
- V8 table verifier: PASS (158/158).
- `scripts/verify_all.py`: FAIL for unrelated missing Spark event log `logs/spark-events/app-20261204081031-0020` and two absolute `file://` links in frozen `PROTOCOL_V8.md`. Neither was changed.

## Metadata and packaging

The source retains exactly two `[[AUTHOR-SUPPLY: ...]]` markers. The official local style hash is `5b76281d0f1a31c5263a0a342d684cba04ab25ec52e929cd8fe5841dcf863a25`. The Overleaf ZIP contains the TeX source, bibliography, style, and all three referenced PDF figures.
