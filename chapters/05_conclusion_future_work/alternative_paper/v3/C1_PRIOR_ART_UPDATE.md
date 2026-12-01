# C1 — Prior-Art Update

**Scope:** bounded source review already available in the repository.  
**No systematic-review claim.**

| Area | Existing evidence in repository | Interpretation |
|---|---|---|
| Stable top-K | Cohen et al.; stable top-K and offline switching-budget formulation | Similar in selecting a set under switching constraints, but the DETOUR evaluation is hourly pickup coverage rather than vehicle dispatch flow. |
| Switching constraints | Cohen et al.; V2 P2/P4 | Well-matched to the stable set family. This does not establish novelty of combining switching limits with CVaR. |
| Stochastic subset selection | Common mean-risk and scenario subset optimization in energy scheduling and decision-focused learning | CVaR subset selection is established; novelty requires a source-level comparison of the exact formulation and switching feasibility set. |
| Dependent scenarios | Zhou et al. scenario dependence in power systems; Miao et al. spatial-temporal robust taxi demand | Supports dependence modeling in broader operations research, not evidence for a specific taxi Top-K method. |
| Decision-focused uncertainty | Mandi et al. and predict-then-optimize literature | A related line considers regret/risk in optimization, but the repository has not established exact equivalence or preference against the current design. |

No source below establishes a new method by combining CVaR, stable Top-K,
switching budget and dependent residual scenarios. The current matrix remains
bounded and should not support novelty, superiority or “first” claims.

**Gate C1 prior art:** **PARTIAL**.
