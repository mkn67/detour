# WP5 — External Independent Review Brief & Response Matrix (`EXTERNAL_REVIEW_RESPONSE.md`)

**Status:** **PENDING EXTERNAL HUMAN REVIEWERS** (Target Window: `12/01 – 18/01/2027` per sprint roadmap).

---

## 1. Instructions for Independent Reviewers

We request review from **two independent readers** who did not author the formulation or code:
1. **Reviewer A (Operations Research / Mathematical Optimization):** Inspect [MATH_REVIEW.md](MATH_REVIEW.md), Section 3 of [manuscript_src/main.tex](manuscript_src/main.tex), [decision_certified.py](../../../../scripts/chapter_05/alternative_paper/v3/decision_certified.py), and [stage_d_runner.py](../../../../scripts/chapter_05/alternative_paper/v3/stage_d_runner.py).
2. **Reviewer B (Urban Mobility / Data Science):** Inspect [PRIOR_ART_MATRIX.md](PRIOR_ART_MATRIX.md), [RESEARCH_GAP.md](RESEARCH_GAP.md), [STATISTICAL_AUDIT.md](STATISTICAL_AUDIT.md), and Sections 1–2, 4–7 of [manuscript_src/main.tex](manuscript_src/main.tex).

---

## 2. Five Mandatory Review Questions

1. **Novelty Differentiation:** Does the paper's matched-budget empirical contribution clearly stand apart from Cohen et al. (2016/2017), Durable Top-$k$ (Gao et al., 2018), Huang et al. (2022), and Mandi et al. (2024/2026) without overlapping their claims?
2. **Mathematical Validity:** Are there any formulation, variable linearization ($a_{z,t}$), tie-break tolerance ($\epsilon_{\text{tol}} = 10^{-8}$), or oracle feasibility ($O_1 / O_2$) issues?
3. **Matched-Budget Fairness:** Does anchoring the daily budget $B$ to `Greedy Cap-c` create an unbiased, fair identical feasible region for evaluating `Nominal MILP`, and are the fixed-budget vs. policy-specific budget estimands in `3B` separated transparently?
4. **Evidence Sufficiency:** Do locked Stage D2 (`92` days) plus post-hoc V4 diagnostics (`13` weekly blocks, `3A`, `3B`) adequately support the central conclusions in `RQ1–RQ3`?
5. **Strongest Reject Trigger:** *If you were a critical IEEE MDM referee, what is the single strongest reason to reject this manuscript — and how should it be neutralized before submission?*

---

## 3. Response Matrix Template

| Reviewer | Question / Comment | Severity (`Reject-Trigger` / `Major` / `Minor`) | Planned Action / Manuscript Revision | Resolution Status |
| :--- | :--- | :--- | :--- | :---: |
| OR Reviewer | *(Pending external review)* | — | — | Pending |
| Mobility Reviewer | *(Pending external review)* | — | — | Pending |
