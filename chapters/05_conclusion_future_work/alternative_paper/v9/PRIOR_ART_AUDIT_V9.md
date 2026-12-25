# Prior-Art Audit & Phase 1 GO/NO-GO Decision (V9.5 — FCDS)

**Status:** LOCKED — **Branch A (with explicit honesty delta)**  
**Date:** 2026-12-23  
**Purpose:** Verify exact authorship, titles, publication details, and theorem-level overlap before locking `MATH_SPEC_V9.md` and writing any V9 solver or manuscript prose.

---

## 1. End-of-Phase-1 GO/NO-GO Verdict

**Decision: Branch A — Keep `Theorem 1` + `Algorithm 1` together as `C1`, with an explicit honesty delta.**

- **Why not fully subsumed (not Branch C):** None of the audited papers establishes the exact $K, Z, w_{\max}$-independent **dual-price additive bound** $\gamma^*(B - s(\hat{x})) \le \gamma^*(\max_j \Delta s(C_j) - 1) \le \gamma^*(m - 1)$ on the $0/1$ hub-arc time-expanded Top-$K$ network with simultaneous per-hour cap $c$ and total budget $B$, nor pairs it with Lift-Once Cycle Subset-Sum DP + Eisner–Severance full-frontier construction.
- **Honesty framing (avoiding overclaiming):** The proof of `Theorem 1` is elementary (conformal cycle decomposition of the difference of two integral Lagrangian-optimal flows), and its high-level skeleton (Lagrangian bracketing of two integer solutions + cycle/path patching) parallels Berger, Bonifaci, Grandoni, and Schäfer (2011). Accordingly, `C1` presents **Theorem 1** *together* with **Proposition 1** (explicit non-TU witness $B_5$ containing the budget row), **Corollary 1** (soft-budget bound $\lfloor m/2 \rfloor$), and **Algorithm 1** (Full-Frontier Eisner–Severance + Lift-Once Cycle Subset-Sum DP + weak-duality certificate), with a direct contrast paragraph against Berger et al. (2011), Doron-Arad et al. (2026), and Holzhauser et al. (2016/2017).

### Explicit Delta vs. Berger et al. (2011) (*gasoline puzzle*)

Berger, Bonifaci, Grandoni, and Schäfer (2011) obtain a PTAS for 1-budgeted matching and 1-budgeted matroid intersection by solving a Lagrangian relaxation to get two bracketing solutions, splitting alternating cycles/paths with the *Patching Lemma* (Lovász's gasoline puzzle) to yield an additive loss of at most $2 w_{\max}$, and then guessing heavy elements to turn the additive loss into $(1 - \varepsilon)\mathrm{OPT}$. On our time-expanded hub-arc DAG, budget weights are strictly $0/1$ on only the $m = T - 1$ hub arcs $(H_t \to H'_t)$. Therefore, every simple unit cycle $C_j$ in a conformal decomposition of $f^+ - f^-$ traverses each hub arc at most once, automatically giving $|\Delta s(C_j)| \le m$ **without** intra-cycle gasoline-puzzle splitting and **without** heavy-item guessing. The resulting bound $\gamma^*(B - s(\hat{x})) \le \gamma^*(m - 1)$ depends only on the optimal dual price $\gamma^*$ and horizon transitions $m$, independent of $K$, $Z$, and $w_{\max}$.

> **Verification status:** **[VERIFIED — full published PDF read directly]** via CWI repository (`https://ir.cwi.nl/pub/14736/14736.pdf`; *Math. Program., Ser. A*, Vol. 128, pp. 355–372, `doi:10.1007/s10107-009-0307-4`, prelim. *IPCO 2008* LNCS 5035 pp. 273–287). Confirmed exact theorem/lemma structure: **Lemma 3 (Gasoline Lemma, §2.3)**, **Lemma 4 (§3, budgeted matching `opt - 2w_max` via exchange phase + Gasoline-Lemma augmentation phase + heavy-edge guessing)**, and **Section 4 (budgeted matroid intersection, Lemmas 5–6, common basis polytope adjacency + auxiliary-graph Gasoline Lemma patching)**, also explicitly cross-checked via `arXiv:2302.05681` §1 & §4.

---

## 2. Verified Reference Registry (Zero Cross-Citations)

| Key / Reference | Exact Verified Details | Exact Scope & Key Facts | Verification Source |
|---|---|---|---|
| **Buchheim & Hügging (2026)** | C. Buchheim and M. Hügging, *OJMO*, Vol. 7, Art. 4, 18 pp., `doi:10.5802/ojmo.52`. | **Lemma 16 (p. 13):** uniform-$K$ `(BNDsel_tw)` $\to$ MCF via split nodes and hub arcs of capacity $\lfloor S_t/2\rfloor$. **Theorem 17 (pp. 14–15):** relaxes to stage-varying $K^{(t)}$. Transition-cost variant is LP-solvable. **Section 4 (p. 15):** remarks on fixed-$K$ DP and fixed-$T$ stage-partition enumeration ($\binom{B+T-2}{T-2} \approx 8.8\times 10^{13}$ at $T=24, B=28$); states *"the complexity of the problem is unknown if none of the parameters is fixed"*; suggests uncertain future costs via robust/stochastic optimization as future work. | Full PDF inspected (`scratch/buchheim_ojmo52.pdf`) |
| **Berger, Bonifaci, Grandoni, Schäfer (2011)** | A. Berger, V. Bonifaci, F. Grandoni, and G. Schäfer, *"Budgeted matching and budgeted matroid intersection via the gasoline puzzle"*, *Math. Program.*, Ser. A, 128:355–372, `doi:10.1007/s10107-009-0307-4` (prelim. *IPCO 2008*, LNCS 5035:273–287). | Lagrangian relaxation + two bracketing solutions + exchange phase + **Lemma 3 (Gasoline Lemma)** & **Lemma 4 (budgeted matching `opt - 2w_max`)** / **Section 4 (Lemmas 5–6, budgeted matroid intersection)** + heavy-item guessing → PTAS. | **VERIFIED** — full published PDF read directly (`https://ir.cwi.nl/pub/14736/14736.pdf`) |
| **Holzhauser, Krumke, Thielen (2016) — JOCO** | M. Holzhauser, S. O. Krumke, and C. Thielen, *"Budget-constrained minimum cost flows"*, *J. Comb. Optim.*, 31(4):1720–1745, `doi:10.1007/s10878-015-9865-y`. | Studies **all three** fee variants: (1) continuous linear-fee (first strongly poly algorithm), (2) integral step-fee (weakly NP-hard on series-parallel, pseudo-poly DP, PTAS/FPTAS on special graph classes), (3) binary fixed-fee (strongly NP-hard). | Springer/RePEc metadata & abstract |
| **Holzhauser, Krumke, Thielen (2016/2017) — arXiv/IPL** | M. Holzhauser, S. O. Krumke, and C. Thielen, *"On the Complexity and Approximability of Budget-Constrained Minimum Cost Flows"*, `arXiv:1607.02282` (8 Jul 2016; *Inf. Process. Lett.* 2017). | **Continuous `BCMCFPR` only:** weakly-poly exact algorithm $O(\log M \cdot \mathrm{MCF}(m,n,C,U))$ and two FPTAS (Pareto frontier + Garg–Koenemann/Megiddo), with improved acyclic-graph bound. Does NOT perform integral cycle rounding. | Full PDF inspected (`scratch/holzhauser_1607_02282.pdf`) |
| **Holzhauser, Krumke, Thielen (2017) — EJOR** | M. Holzhauser, S. O. Krumke, and C. Thielen, *"A network simplex method for the budget-constrained minimum cost flow problem"*, *Eur. J. Oper. Res.*, 259(3):864–872. | Specialized fully combinatorial Network Simplex for **continuous `BCMCFPR`** using two types of integral node potentials and three kinds of reduced costs. | EJOR/arXiv metadata & abstract |
| **Cohen, Cormode, Duffield, Lund (2016)** | E. Cohen, G. Cormode, N. G. Duffield, and C. Lund, *"On the Tradeoff between Stability and Fit"*, *ACM TALG*, 13(1):Art. 7 (`arXiv:1302.2137`). | Formulates stability–fit tradeoff for PPS sampling, stable Top-$K$, MST, and assignment; penalizes or caps step-wise changeout. Does not combine per-hour cap $c$ + total budget $B$ with certified flow rounding or forecast-noise evaluation. | arXiv metadata & text (`scratch/cohen_1302.txt`) |
| **Doron-Arad, Kulik, Shachnai (2026)** | I. Doron-Arad, A. Kulik, and H. Shachnai, *"An EPTAS for Budgeted Matching and Budgeted Matroid Intersection via Representative Sets"*, *Math. Program.* 2026 (`arXiv:2302.05681`, submitted 11 Feb 2023). | Constructs representative sets of size depending only on $\varepsilon$ to achieve an EPTAS for budgeted matching and budgeted matroid intersection (improving Berger et al. 2011). | arXiv API + PDF inspected (`scratch/doron_2302.txt`) |
| **Doron-Arad, Shachnai, Shmerler (2026)** | I. Doron-Arad, H. Shachnai, and G. Shmerler, *"Tight Approximation Results for Matroid Optimization with a Linear Constraint"*, `arXiv:2609.28708` (23 Sep 2026). | Unified EPTAS ($|E|^{O(1)} (1/\varepsilon^2)^{O(1/\varepsilon)}$) for $\mathcal{P}$-MOL (single matroid + one linear constraint) via bucketed exchanges generalizing Hassin & Levin (2004); separates single-matroid covering from matroid intersection cover. | arXiv API + PDF inspected (`scratch/doron_2609.txt`) |
| **Eisner & Severance (1976)** | M. J. Eisner and D. G. Severance, *"Mathematical Techniques for Efficient Record Segmentation in Large Shared Databases"*, *J. ACM*, 23(4):619–635. | Parametric chord-splitting algorithm tracing all breakpoints of a piecewise-linear concave/convex parametric optimum. Cited explicitly as the frontier-tracing engine inside `Algorithm 1`. | Standard canonical citation |
| **Smith & Winkler (2006)** | J. E. Smith and R. L. Winkler, *"The Optimizer's Curse: Skepticism and Postdecision Surprise in Decision Analysis"*, *Manage. Sci.*, 52(3):311–322. | Post-decision disappointment when optimizing under noisy point forecasts. Grounds `C2` (*Swap-Value Shortfall* & shadow-price calibration). | Standard canonical citation |
| **Olivares-Nadal & DeMiguel (2018)** | A. V. Olivares-Nadal and V. DeMiguel, *"A Robust Perspective on Transaction Costs in Portfolio Optimization"*, *Oper. Res.*, 66(3):733–739, `doi:10.1287/opre.2017.1699`. | Connects transaction costs / $L_1$ penalties to robust optimization formulations. | DOI verified via search |
| **Gao, Chen, Kleywegt (2024)** | R. Gao, X. Chen, and A. J. Kleywegt, *"Wasserstein Distributionally Robust Optimization and Variation Regularization"*, *Oper. Res.*, 72(3):1177–1191, `doi:10.1287/opre.2022.2383`. | Establishes equivalence between Wasserstein DRO and variation regularization for general (including non-smooth/non-convex) losses. Explains why `Joint κ + DiagL1` preserves TU while substituting for heavy hinge DRO. | DOI/RePEc/arXiv verified |
| **Mandi et al. (2024)** | J. Mandi et al., *"Decision-Focused Learning: Foundations, State of the Art, Benchmark and Future Opportunities"*, *JAIR*, Vol. 81, pp. 1623–1701, `doi:10.1613/jair.1.15320`. | Survey of predict-then-optimize / decision-focused learning. Corrected volume number (`Vol. 81`, not 80). | DOI verified |

---

## 3. Notes on Dropped / Unverified Items

- `D6` (*Wang et al. 2026* NeurIPS poster) remains permanently excluded (unverified).
- Do NOT cross-cite `Holzhauser et al. (2016 JOCO)` vs. `(2016/2017 arXiv:1607.02282 IPL)` vs. `(2017 EJOR)`.
- Do NOT merge `Doron-Arad, Kulik, Shachnai (MP 2026, arXiv:2302.05681)` with `Doron-Arad, Shachnai, Shmerler (Sep 2026, arXiv:2609.28708)`.

---

## 4. Package A + B Additions Verified (2026-12-25)

All 10 added references were verified directly via OpenAlex / Crossref DOIs:

| Key | Exact Verified Metadata | Role |
|---|---|---|
| `Ravi1996` | R. Ravi and M. X. Goemans, *The Constrained Minimum Spanning Tree Problem*, SWAT 1996, LNCS 1097:66–75, `doi:10.1007/3-540-61422-2_121` | Origin of Lagrangian bracketing + adjacency + bounded budget violation |
| `Kasperski2017` | A. Kasperski and P. Zieliński, *Robust Recoverable and Two-Stage Selection Problems*, DAM 233:52–64, 2017, `doi:10.1016/j.dam.2017.08.014` | Recoverable robust selection (Polish OR group) |
| `Chassein2018` | A. Chassein, M. Goerigk, A. Kasperski, and P. Zieliński, *On Recoverable and Two-Stage Robust Selection Problems with Budgeted Uncertainty*, EJOR 265(2):423–436, 2018, `doi:10.1016/j.ejor.2017.08.013` | Budgeted uncertainty recoverable selection |
| `Lachmann2021` | T. Lachmann, S. Lendl, and G. J. Woeginger, *A Linear Time Algorithm for the Robust Recoverable Selection Problem*, DAM 303:94–107, 2021, `doi:10.1016/j.dam.2020.08.012` | Linear-time recoverable selection |
| `Mulmuley1987` | K. D. Mulmuley, U. V. Vazirani, and V. V. Vazirani, *Matching Is as Easy as Matrix Inversion*, Combinatorica 7(1):105–113, 1987, `doi:10.1007/BF02579206` | Isolation Lemma / Exact Matching in **RNC** ⊆ **RP** (Theorem B1) |
| `Camerini1992` | P. M. Camerini, G. Galbiati, and F. Maffioli, *Random Pseudo-Polynomial Algorithms for Exact Matroid Problems*, J. Algorithms 13(2):258–273, 1992, `doi:10.1016/0196-6774(92)90018-8` | Random pseudopolynomial algebraic framework (Theorem B1) |
| `Artmann2017` | S. Artmann, R. Weismantel, and R. Zenklusen, *A Strongly Polynomial Algorithm for Bimodular Integer Linear Programming*, STOC 2017:1206–1219, `doi:10.1145/3055399.3055473` | Bimodular ($\Delta=2$) IP boundary (Theorem B2) |
| `Fiorini2025` | S. Fiorini, G. Joret, S. Weltge, and Y. Yuditsky, *Integer Programs with Bounded Subdeterminants and Two Nonzeros per Row*, JACM 72:1–50, 2025, `doi:10.1145/3695985` | Bounded-subdeterminant IP (Theorem B2) |
| `Aprile2026` | M. Aprile, S. Fiorini, G. Joret, S. Kober, M. T. Seweryn, S. Weltge, and Y. Yuditsky, *Integer Programs with Nearly Totally Unimodular Matrices: The Cographic Case*, Math. Oper. Res. 2301–2312, 2026, `doi:10.1287/moor.2024.0830` | Nearly-TU IP context (Theorem B2) |
| `Markou2019` | I. Markou, K. Kaiser, and F. C. Pereira, *Predicting Taxi Demand Hotspots Using Automated Internet Search Queries*, Transp. Res. Part C 102:73–86, 2019, `doi:10.1016/j.trc.2019.03.001` | Urban taxi hotspot watchlist motivation (§1) |
