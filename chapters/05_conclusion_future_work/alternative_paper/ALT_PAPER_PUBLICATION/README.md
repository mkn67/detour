# ALT_PAPER_PUBLICATION — IEEE MDM 2027 Publication Candidate Dossier

**Working Title:** *Stable Top-K Hotspot Selection under Switching Budgets: A Matched-Budget Empirical Evaluation under Forecast Uncertainty*  
**Primary Target Venue:** IEEE MDM 2027 — Research Track (Deadline: `2027-01-25`, 23:59 AoE; 10 pages excl. references)  
**Scope Fallback Venue:** IEEE ITSC 2027 (Deadline: `2027-03-01`; *cannot be used simultaneously with MDM 2027 due to non-simultaneous submission policy and MDM notification date `2027-03-25`*)  
**Primary Source Report:** [ALT_PAPER_V2_V3_FULL_REPORT.docx](../../../../docs/deliverables/ALT_PAPER_V2_V3_FULL_REPORT.docx)

## Submission Gate Status (`4/6` Technical Artifacts Ready; `2` External Human Gates Pending)

| Gate | Description | Status | Artifact |
| :--- | :--- | :---: | :--- |
| **1. Research Gap** | 4-group prior-art audit (Stability–Fit, Durable Top-K, Predict-then-Optimize, Mobility Hotspots) & non-overlapping Contribution Statement | **READY (Internal Audit Complete)** | [PRIOR_ART_MATRIX.md](PRIOR_ART_MATRIX.md), [RESEARCH_GAP.md](RESEARCH_GAP.md), [RELATED_WORK_MATRIX.xlsx](RELATED_WORK_MATRIX.xlsx) |
| **2. Mathematical Validity** | Formulation, `a_{z,t}` transition accounting, matched feasible set `B`, 2-stage Nominal MILP, `O1/O2` oracle, `UAS-Q` PIT safety, and `92/92 + 828/828` certificate verification | **CODE-VERIFIED; EXTERNAL OR REVIEW PENDING** | [MATH_REVIEW.md](MATH_REVIEW.md) |
| **3. Experimental Integrity** | Locked D2 vs. post-hoc V4 separation, 13-block temporal dependence, `3A`/`3B` paired uncertainty checks, and fixed-budget vs. policy-specific budget estimand separation | **COMPLETE** | [FINAL_RESULTS_LEDGER.csv](FINAL_RESULTS_LEDGER.csv), [STATISTICAL_AUDIT.md](STATISTICAL_AUDIT.md) |
| **4. Claim–Evidence Consistency** | Explicit claim–evidence–limitation mapping (proxy caveats, midnight reset `00:00`, `R8` lag, post-hoc V4 labels) | **COMPLETE** | [CLAIM_EVIDENCE_MATRIX.md](CLAIM_EVIDENCE_MATRIX.md) |
| **5. Independent Review** | Two external independent readers (OR/Optimization + Urban Mobility/Data Science) answering the 5 reject-risk questions | **PENDING HUMAN REVIEWERS** | [EXTERNAL_REVIEW_RESPONSE.md](EXTERNAL_REVIEW_RESPONSE.md) |
| **6. Venue Compliance** | 10-page `IEEEtran` LaTeX draft, verified refs/DOIs, reproducibility package index, AI disclosure in Acknowledgments, Scopus source check | **MANUSCRIPT & PACKAGE READY; LIVE SCOPUS CHECK & PDF COMPILE PENDING** | [manuscript_src/main.tex](manuscript_src/main.tex), [REPRODUCIBILITY_PACKAGE/README.md](REPRODUCIBILITY_PACKAGE/README.md) |
