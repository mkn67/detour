# Literature search ledger — Alternative Paper 5.4

**Search date:** 2026-11-29. **Scope:** bounded scoping search for stable top-K and switching budgets, multistage selection, taxi/ride-hailing demand and hotspot recommendation, and decision-focused evaluation. This is not a systematic review: the sources and result sets are not exhaustive, deduplicated, or independently screened by multiple reviewers.

## Sources and queries

| Source and date | Exact query / action | Screening and retained evidence |
|---|---|---|
| OpenAlex Works API, 2026-11-29 | `stable top-k selection switching budget` | Searched full text; inspected the returned results for stable subset selection. Cohen et al. was retained as the direct formulation precedent. Returned results also included unrelated uses of the word “budget”; these were excluded as lexical matches. |
| OpenAlex Works API, 2026-11-29 | `multistage selection churn switching cost optimization` | Searched full text; retained Gupta, Talwar, and Wieder for multistage combinatorial maintenance. General customer churn prediction and unrelated selection results were not treated as switching-constrained subset optimization. |
| OpenAlex Works API, 2026-11-29 | `taxi hotspot demand forecast ride-hailing` | Searched full text; retained Huang et al. as a directly adjacent NYC hotspot prediction/recommendation study. Demand forecasts without a location decision and vehicle rebalancing studies without comparable selected-set constraints were treated as adjacent, not direct baselines. |
| OpenAlex Works API, 2026-11-29 | `decision-focused learning evaluation predict then optimize` | Searched full text; retained Elmachtoub and Grigas to distinguish decision-focused model training from this paper's predict-then-optimize evaluation. Shah et al. was noted as an adjacent preprint, not needed to support a central claim. |
| OpenAlex Works API, 2026-11-29 | `Hotspots Recommender Spatio-temporal Prediction Ride-hailing Taxicab` | Exact-title follow-up used to identify the publisher record and University of Surrey repository copy. |
| Crossref API, 2026-11-29 | `query.title=Hotspots Recommender Spatio-temporal Prediction of Ride-Hailing and Taxicab Services` | Used for bibliographic metadata (authors, 2022 publication, DOI, pages 81–94); not used as evidence for method claims. |
| Crossref API, 2026-11-29 | `10.1145/2963103`; `10.1287/mnsc.2020.3922`; title query for `Changing Bases Multistage Optimization for Matroids and Matchings` | Verified publication metadata and stable identifiers. Cohen's accepted manuscript/arXiv v1 and the Huang accepted manuscript were read for method comparisons; Gupta and Elmachtoub–Grigas arXiv HTML versions were read in the relevant sections. |
| arXiv, 2026-11-29 | Opened `1302.2137v1`, `1404.3768v1`, and `1710.08005v5` HTML and abstract records | Cohen: §§3, 5–6, especially §5.1 and §6. Gupta et al.: abstract, §§1–3. Elmachtoub–Grigas: abstract and §1. The cited versions are recorded in the matrix and references. |
| University of Surrey Open Research, 2026-11-29 | Retrieved and read Huang et al.'s accepted manuscript (15-page repository PDF); publisher DOI page returned HTTP 406 in the browser fetch | Read §3 and Algorithms 1–2, plus §§4.1–4.4. This supports the stated target, horizon, recommendation rule, data and evaluation; the method does not encode a temporal switching budget in Algorithm 2. |
| DuckDuckGo HTML, 2026-11-29 | `"stable top-k" switching budget temporal selection` | Automated request was blocked by a bot challenge. No result or screening claim is derived from this attempt. |

Earlier exploratory searches preserved in the prior ledger used terms including `dynamic top k selection bounded switching budget churn recommendations optimization`, `taxi pickup hotspot recommendation temporal stability switching decision forecast`, and `predict then optimize decision focused learning forecasting evaluation regret`. The engine/result snapshots for those searches were not retained, so they are not counted as reproducible searches here.

## Eligibility and exclusions

Retain a source when its primary text directly informs at least one of: (a) fixed-cardinality/stable top-K selection or changeout budgets; (b) multistage decisions with transition costs; (c) taxi/ride-hailing demand forecasts used for hotspot or location recommendations; or (d) predict-then-optimize / decision-focused loss and evaluation. Use peer-reviewed versions where their metadata and text are available; identify arXiv/preprint versions explicitly when those are the versions inspected.

Exclude lexical matches without a related decision model (for example customer churn prediction), unrelated Spark/join-skew studies as method comparators, and general mobility forecasting papers that cannot support a claim about selected-set stability. Adjacent works may be cited for context but are not compared numerically unless data, horizon, targets, and protocol are commensurate.

## Version and coverage limits

- Cohen et al.: arXiv v1 (2013) was inspected for the exact formulation; the published ACM record is *ACM Transactions on Algorithms*, 13(1), Article 7, DOI `10.1145/2963103` (online 2016; print 2017). Do not merge wording or page numbers across versions without identifying them.
- Gupta et al.: arXiv v1 (2014) was inspected; the published ICALP chapter is DOI `10.1007/978-3-662-43948-7_47`, pp. 563–575. The matrix cites sections rather than transferring arXiv pagination to the proceedings version.
- Huang et al.: the University of Surrey accepted manuscript and the 2022 Springer chapter DOI `10.1007/978-3-031-20891-1_7` were identified. The accepted version is the text checked for section/algorithm claims.
- Elmachtoub and Grigas: the published *Management Science* article, 68(1), 9–26 (2022), DOI `10.1287/mnsc.2020.3922`; arXiv v5 (2020) was used for readable full text.
- The search was a targeted, single-reviewer scoping exercise across OpenAlex, Crossref, arXiv, DOI records and one institutional repository. It did not define a publication-year cutoff, search all disciplinary indexes, retain a complete export, perform auditable duplicate removal, or conduct exhaustive forward/backward citation chasing. Search result counts are therefore not presented as screened-study counts.
- This search supports a cautious comparison with the sources read, not a claim that no prior work combines similar components. The project-specific novelty and any “first” claim remain unverified.

## Stage A follow-up after V2–V3 merge (2026-11-29)

A supplementary targeted web search used the exact queries `site:arxiv.org stable top k switching budget temporal selection optimization`, `site:arxiv.org ride hailing hotspot recommendation switching cost forecast uncertainty cvar`, and `site:arxiv.org decision focused uncertainty cvar regret top k`. The result set was not saved as an exhaustive export; unrelated lexical matches were excluded. Mandi et al. arXiv:2611.19575 was retained as a related risk-sensitive DFL preprint, not a direct V2 comparator; the source abstract describes training a forecast model via a CVaR-of-regret surrogate. This does not establish novelty or performance for the proposed V3.

The 2026-11-29 follow-up reopened the official arXiv abstract of Elmachtoub & Grigas (v5) and University of Surrey record for Huang et al.; these support respectively SPO training and NYC 10-minute hotspot recommendations using distance. The publisher abstract of Rockafellar–Uryasev identifies scenario-based CVaR optimization. Direct requests for arXiv HTML pages of Cohen and Mandi failed in this follow-up session; earlier full-text coverage for Cohen is documented above, and the Mandi follow-up here is abstract-level only. The lower-tail formula in the merged draft remains an independently unreviewed proposed mathematical expression; full-text/theory review belongs to V3. This follow-up is a bounded scoping search, not a systematic or exhaustive review.
