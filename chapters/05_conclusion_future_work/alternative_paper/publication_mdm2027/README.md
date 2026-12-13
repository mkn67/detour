# publication_mdm2027 — IEEE MDM 2027 Publication Candidate Dossier (V5 Upgraded)

**Working Title:** *When Does Lookahead Matter in Stable Top-K Hotspot Selection? Bottleneck Theory, Estimand Bias, and Shrinkage Swap-Risk Optimization*  
**Primary Target Venue:** IEEE MDM 2027 — Research Track (Deadline: `2027-01-25`, 23:59 AoE; 10 pages excl. references)  
**Scope Fallback Venue:** IEEE ITSC 2027 (Deadline: `2027-03-01`; *non-simultaneous submission policy*)  
**Primary Source Report:** [ALT_PAPER_FULL_REPORT_V2_V5.docx](../../../../docs/deliverables/ALT_PAPER_FULL_REPORT_V2_V5.docx)  
**Pre-Registration Git Tags:** `v4-robustness-protocol-frozen` · `v5-wp-a2-a3-protocol-frozen` (`d9ea3ea`) · `v5-dataset2-confirmatory-frozen` (`31539ac`)

## Submission Gate Status (`5/6` Technical Artifacts Ready; `1` External Human Review Gate Pending)

| Gate | Description | Status | Artifact |
| :--- | :--- | :---: | :--- |
| **1. Research Gap & Novelty** | 4-pillar constructive + theoretical + empirical contribution: Proposition 1 bottleneck bound, Estimand 1 vs 2 budget-starvation discovery, Shrinkage `Swap-Risk MILP`, and continuous rolling horizon across 2 mobility modes | **READY (V5 Upgraded)** | [PRIOR_ART_MATRIX.md](PRIOR_ART_MATRIX.md), [RESEARCH_GAP.md](RESEARCH_GAP.md), [RELATED_WORK_MATRIX.xlsx](RELATED_WORK_MATRIX.xlsx) |
| **2. Mathematical Validity & Theory** | Proposition 1 exact proof in Appendix A (`0/368` day-instance violations across `4,685` bottleneck hours, `56.6%–82.7%` tightness), exact identity $a_{z,t}-r_{z,t}\equiv x_{z,t}-x_{z,t-1}$ for `Swap-Risk MILP` with L1 shrinkage floor ($\beta=0.25$) countering optimizer's curse (`CalRatio 1.11–1.31`), `100%` certified MILP/O2 solves | **CODE-VERIFIED; EXTERNAL OR REVIEW PENDING** | [MATH_REVIEW.md](MATH_REVIEW.md), [PROPOSITION_GREEDY_MILP_BOUND.md](../v5/PROPOSITION_GREEDY_MILP_BOUND.md) |
| **3. Experimental Integrity & Multi-Dataset Validation** | Locked HVFHV D2 (`59.4M`) + post-hoc V4/V5 (`WP-A2` Estimand 2, `WP-A3` 48-config calibration, `WP-A4a` rolling) + **pre-locked zero-shot Dataset #2 NYC Yellow Taxi (`33.5M` panel / `10.72M` holdout, `H1–H3` `3/3` PASS, `SCENARIO_B` replicated)** | **COMPLETE (PRE-LOCKED ZERO-SHOT PASS)** | [FINAL_RESULTS_LEDGER.csv](FINAL_RESULTS_LEDGER.csv), [STATISTICAL_AUDIT.md](STATISTICAL_AUDIT.md) |
| **4. Claim–Evidence Consistency** | Non-blind `+0.050 pp` origin disclosed; Estimand 2 within-model DiD rules enforced; additive vs multiplicative shock scope exact; post-hoc vs confirmatory strictly separated | **COMPLETE** | [CLAIM_EVIDENCE_MATRIX.md](CLAIM_EVIDENCE_MATRIX.md) |
| **5. Independent Human Review** | Two external independent readers (OR/Optimization + Urban Mobility/Data Science) | **PENDING HUMAN REVIEWERS** | [EXTERNAL_REVIEW_RESPONSE.md](EXTERNAL_REVIEW_RESPONSE.md) |
| **6. Venue Compliance** | 10-page `IEEEtran` LaTeX manuscript updated with V5 results + synced `ALT_PAPER_MANUSCRIPT_MDM2027_V5.docx` + `reproducibility_package/` | **MANUSCRIPT READY; LIVE PDF COMPILE PENDING** | [manuscript_src/main.tex](manuscript_src/main.tex), [ALT_PAPER_MANUSCRIPT_MDM2027_V5.docx](ALT_PAPER_MANUSCRIPT_MDM2027_V5.docx), [reproducibility_package/](reproducibility_package/README.md) |
