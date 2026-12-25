# Mathematical Specification — V9/V10 Upgrade (FCDS, Package B Main Axis)

**Status:** VERIFIED (B1: 61/61 exact matches vs MILP; B2: $\det(B_{4m-3})=m$ for $m=2..24$ + 185,591 submatrix checks; B3: exact tightness for $m=2,3,4,5,6,8,12,23$ + zero-charge separation)  
**Date:** 2026-12-25  

---

## 1. Notation Cleanup (Package A5)

- Hold arc flow: $h_{t,z} := f(v^{\mathrm{out}}_{t-1,z} \to v^{\mathrm{in}}_{t,z})$.
- Hub arc flow: **$u_t := f(H_t \to H'_t) \in [0, c]$** (replaces old $h_t$ in `Prop. 1` / `B_5` so zero symbol collision occurs).
- Total swaps: $s(x) := \sum_{t=1}^{m} s_t(x) = \sum_{t=1}^{m} u_t$.
- Condition (A1): $\gamma^+_{t,z} + \gamma^-_{t,z} + \gamma_t \ge 0$ for all $t \in \{1,\dots,m\},\; z \in [Z]$.

---

## 2. Theorem B2 — Exact Subdeterminant Growth $\Delta([A_{\mathrm{inc}}; A_B]) = m$

Let $A_{\mathrm{inc}}$ be the node-arc incidence matrix of the hub-arc DAG $G$, and let $A_B$ be the single aggregate budget row $\sum_{t=1}^{m} u_t \le B$ (entries $+1$ on the $m$ hub-arc columns $u_1,\dots,u_m$, $0$ elsewhere).

- **Upper bound $|\det(M)| \le m$:** Take any square submatrix $M$ of $[A_{\mathrm{inc}}; A_B]$. If $M$ omits row $A_B$, then $M$ is a submatrix of the TU matrix $A_{\mathrm{inc}}$, so $\det(M) \in \{-1, 0, +1\}$. If $M$ includes row $A_B$, Laplace expansion along row $A_B$ yields at most $m$ nonzero terms (one per hub-arc column contained in $M$), each equal to $\pm \det(M')$ where $M'$ is a submatrix of $A_{\mathrm{inc}}$ with $\det(M') \in \{-1, 0, +1\}$. Hence $|\det(M)| \le m$.
- **Tight lower bound $|\det(B_{4m-3})| = m$:** For every $m \ge 2$ ($T = m+1, Z \ge 2, K \ge 1, c \ge 1$), extract the $(4m-3) \times (4m-3)$ submatrix $B_{4m-3}$ indexed by:
  - Rows: $(H'_1, v^{\mathrm{in}}_{1,1}, v^{\mathrm{out}}_{1,1}, H_2, H'_2, \dots, H_m, \mathrm{BUDGET})$,
  - Columns: $(u_1, a_{1,1}, x_{1,1}, r_{2,1}, u_2, a_{2,1}, x_{2,1}, r_{3,1}, \dots, u_m)$.
  Rows $1,\dots,4m-4$ form a bidiagonal matrix with $-1$ on the main diagonal and $+1$ on the superdiagonal; row $4m-3$ has $+1$ in columns $4k-3$ ($k=1,\dots,m$, i.e., $u_1,\dots,u_m$) and $0$ elsewhere.
  Expanding along row $4m-3$: deleting row $4m-3$ and column $j_k = 4k-3$ produces a block-diagonal matrix consisting of an upper-triangular block $U_{4(k-1)}$ with diagonal $-1$ (det $(-1)^{4(k-1)} = +1$) and a lower-triangular block $L_{4(m-k)}$ with diagonal $+1$ (det $+1$). The cofactor sign is $(-1)^{(4m-3)+(4k-3)} = (-1)^{4(m+k)-6} = +1$. Thus:
  $$\det(B_{4m-3}) = \sum_{k=1}^{m} (+1)(+1)(+1) = m.$$
- **Corollary:** $[A_{\mathrm{inc}}; A_B]$ is bimodular ($\Delta = 2$, Artmann–Weismantel–Zenklusen, STOC 2017) **if and only if $m = 2$ ($T = 3$)**. Fixed-$\Delta$ bounded-subdeterminant IP frameworks do not apply uniformly as $T$ grows.
- **Verification:** `verify_b2_subdeterminants.py` confirms $\det(B_{4m-3}) = m$ exactly via `Fraction` arithmetic for $m = 2,\dots,24$ (sizes $5\times 5$ to $93\times 93$), plus 185,591 submatrix checks confirming $|\det(M)| \le m$.

---

## 3. Theorem B1 — Randomized Pseudopolynomial Algorithm & Complexity Barrier

Assume integer rewards $w_{t,z} \in \mathbb{Z}$ and integer switching charges $(\gamma^+_{t,z}, \gamma^-_{t,z}, \gamma_t) \in \mathbb{Z}$ obeying (A1), with magnitude bound $W := \max\{|w_{t,z}|, |\gamma^+_{t,z}|, |\gamma^-_{t,z}|, |\gamma_t|\}$.

1. **Unit-capacity DAG $G' = (V', A')$:** Split each hub arc $H_t \to H'_t$ (cap $c$) into $c$ parallel unit-capacity **RED** arcs; all other arcs are **BLUE**. Size $|V'| = 2 + 2TZ + 2m = O(TZ)$, $|A'| = K + TZ + 3mZ + mc + Z = O(TZ)$. (If $c > Z$, cap $c$ at $Z$ since $\sum_z a_{t,z} \le Z$.)
2. **Exact reduction to Red–Blue Exact-Weight Bipartite Perfect Matching:**
   Let $b(v)$ be the node supply ($b(S)=K, b(Q)=-K$, else $0$), and $d^-(v)$ the in-degree of $v$ in $G'$. Because every feasible flow has $0 \le f(a) \le 1$, set $r(v) := b(v) + d^-(v) \ge 0$; note $\sum_{v \in V'} r(v) = \sum_v b(v) + \sum_v d^-(v) = |A'|$.
   Form bipartite graph $\mathcal{B} = (U \cup R, E_{\mathcal{B}})$ with $U = A'$ and $R = \bigsqcup_{v \in V'} R_v$ ($|R_v| = r(v)$).
   For each arc $a = (u, v) \in A'$:
   - Connect $a$ to every $q \in R_u$ with color and shifted non-negative reward $\tilde{r}(a)$ (choosing this edge corresponds to $f(a)=1$).
   - Connect $a$ to every $q \in R_v$ with color BLUE and reward $0$ (choosing this edge corresponds to $f(a)=0$).
   *Bijection check:* Each vertex $v$ receives $d^-(v) - f(\delta^-(v))$ matches from incoming arcs with $f=0$ and $f(\delta^+(v))$ matches from outgoing arcs with $f=1$; matching all $r(v)$ copies holds iff $f(\delta^+(v)) - f(\delta^-(v)) = b(v)$. Hence every unit integral $S$-$Q$ flow $f$ of value $K$ corresponds to exactly $\prod_{v \in V'} r(v)!$ perfect matchings in $\mathcal{B}$, preserving both the number of RED arcs $b = \sum_t u_t$ and the exact shifted objective.
3. **Non-cancellation, union bound & schedule extraction:** Assign independent random weights $\alpha_{i,j} \in \mathbb{F}_p$ for a prime $p > \max\{D+1,\; 6(mc+1)|A'|\}$ (where $D = O(TZW)$ bounds the maximum shifted reward) to each edge $(i,j) \in E_{\mathcal{B}}$ and define the bivariate matrix $A(x,y)$ with entry $\alpha_{a,q} x^{\mathbf{1}[\text{red}]} y^{\tilde{r}(a)}$ for $q \in R_u$ and $\alpha_{a,q}$ for $q \in R_v$. Distinct perfect matchings induce distinct monomials in $\{\alpha_{i,j}\}$, so infeasible $(b,C)$ yield the identically zero polynomial (zero false positives) while each coefficient has total degree $|A'|$. Evaluating $\det(A(x,y))$ on an $(mc+1)\times(D+1)$ grid and interpolating recovers the entire frontier $\{V^{\mathrm{flow}}_{\mathrm{IP}}(b)\}_{b=0}^{mc}$ simultaneously with failure probability $\le (mc+1)|A'|/p < 1/6$ by Schwartz–Zippel and a union bound over the $mc+1$ optimal pairs $(b, C^*(b))$. Extracting explicit optimal schedules $\hat{x}^*(B)$ via search-to-decision self-reducibility amplifies each of the $\le (mc+1)|A'|$ arc tests via $O(\log(TZ))$ trials to error $\le \frac{1}{6(mc+1)|A'|}$, keeping combined failure probability $\le 1/3$. For $\mathbf{RNC} \subseteq \mathbf{RP}$ (and Isolation-Lemma adjoint extraction), pack $(b, C)$ via the per-arc unary weight $W_{\mathrm{pack}}(a) = (D+1)\mathbf{1}[a\text{ red}] + \tilde{r}(a) \le O(TZW)$ (total matching weight $\le O(T^2 Z^2 W)$), or evaluate/interpolate $\det(A(x,y))$ in parallel $\mathbf{NC}^2$ over $\mathbb{F}_p$.
4. **Exact self-swap elimination under (A1):** Shifting a self-swap $\delta > 0$ at $(t,z)$ onto hold arc $h_{t,z}$ decreases hub flow by $\delta$ and increases objective by $\delta(\gamma^+_{t,z} + \gamma^-_{t,z} + \gamma_t) \ge 0$. Hence $V_{\mathrm{IP}}(B) = \max_{0 \le b \le B} V^{\mathrm{flow}}_{\mathrm{IP}}(b)$, and selecting the smallest $b^* \le B$ attaining this maximum admits a strictly self-swap-free optimal integer schedule.
5. **Corollary (Complexity Barrier):** Simultaneous $(c, B)$ with neither $K$ nor $T$ fixed is **not strongly NP-hard** unless $\mathbf{NP} \subseteq \mathbf{RP}$ (answering the spirit of Buchheim & Hügging 2026 §4 for unary/bounded-count instances, and separating aggregate budgets from switch-wise bounds which are strongly NP-hard). *Caveat:* Binary-weight complexity (weakly NP-hard vs. $\mathbf{P}$) and derandomization remain open.
- **Verification:** `verify_b1_exact_matching.py` achieves **61/61 exact matches** across 15 diverse instances (including `B_5`, `I_m`, tight (A1) zero-sum charges, $K=2, c=2$).

---

## 4. Theorem B3 — Exact Tightness of $\gamma^*(m-1)$ for All $m \ge 2$ & Zero-Charge Separation

1. **Part B3a (Exact tightness under (A1) for all $m \ge 2$):**
   Define $\mathcal{I}_m$ with $K=1, c=1, T=m+1, Z=m+1, I=\{0\}$, rewards $w_{m,m} = m$ (else $0$), hub fee $\gamma_t = 0$, and charges $\gamma^-_{t,z} = 0$ if $z=t-1$ (else $M=10m$), $\gamma^+_{t,z} = 0$ if $z=t$ (else $M$). All charges are $\ge 0$ so (A1) holds. Every zero-penalty schedule is either a truncated prefix $(0,1,\dots,k,k,\dots,k)$ ($0 \le k \le m-1$, with $s=k, V=0$) or the full chain $(0,1,\dots,m)$ ($s=m, V=m$); every other schedule incurs penalty $\ge M = 10m$ and has objective $\le -9m$. Hence $V_{\mathrm{IP}}(m-1) = 0$, while at $\gamma^* = 1$ the unique optimal schedules of $\mathrm{P}_{\mathrm{fee}}(1)$ are $(0,\dots,0)$ and $(0,1,\dots,m)$ (scoring $0$, whereas truncated prefixes with $k \ge 1$ score $-k < 0$). Therefore at $B = m-1$:
   $$\gamma^* = 1, \quad V_{\mathrm{LP}}(m-1) = m-1, \quad V_{\mathrm{IP}}(m-1) = V(\hat{x}) = 0 \implies V_{\mathrm{LP}}(B) - V_{\mathrm{IP}}(B) = V_{\mathrm{LP}}(B) - V(\hat{x}) = \gamma^*(m-1).$$
   Verified for $m \in \{2, 3, 4, 5, 6, 8, 12, 23\}$.
2. **Part B3b (Zero-charge $K=1, c=1$ separation):**
   When $\gamma^+ = \gamma^- = \gamma_t = 0$, $K=1, c=1$, and $B = m-1$:
   - Conformal **rounding gap** still hits $\gamma^*(m-1)$ on $\mathcal{J}_m$ ($Z=m+1, w_{t,t}=1$ for $t=1..m$, else $0$; $f^-=(0,\dots,0)$, $f^+=(0,1,\dots,m)$, single cycle $\Delta s = m$).
   - Yet the **true integrality gap** at $B=m-1$ obeys $V_{\mathrm{LP}}(m-1) - V_{\mathrm{IP}}(m-1) \le \gamma^*$: given any Lagrangian-optimal $f^+ = (z_0, z_1, \dots, z_m)$ with $s(f^+) = m$ and $f^- = (z_0,\dots,z_0)$ with $s(f^-)=0$, replacing $z_1$ by $z_0$ yields the budget-feasible suffix schedule $x' = (z_0, z_0, z_2, \dots, z_m)$ with $s(x') \le m-1$. Because $f^-$ and $f^+$ are Lagrangian optimal at $\gamma^*$, comparing $f^+$ against $(z_0, z_0, z_2, \dots, z_m)$ loses $w_{1,z_1} - w_{1,z_0}$ while saving at least $1$ swap; and comparing $f^-$ against $(z_0, z_1, z_0, \dots, z_0)$ (uses $\le 2$ swaps) gives $w_{1,z_1} - w_{1,z_0} \le 2\gamma^*$. Hence:
     $$V_{\mathrm{LP}}(m-1) - V_{\mathrm{IP}}(m-1) \le \bigl(V(f^+) - \gamma^*\bigr) - V(x') = (w_{1,z_1} - w_{1,z_0}) - \gamma^* \le 2\gamma^* - \gamma^* = \gamma^*.$$
   *(Exact LP check on $Z=2$, $m=2..6$ and 450 random instances confirms max gap $\le \gamma^*$.)*

---

## 5. Proposition 1 — Complexity of Algorithm 1 (Package A2)

- By induction on integer interval length $n = s_R - s_L \ge 1$, Step 2 performs at most $n - 1$ LP solves on $(s_L, s_R)$: intervals with $n = 1$ record the facet directly ($0$ solves), and intervals with $n \ge 2$ perform $1$ solve at $\gamma_{\mathrm{mid}}$ and either terminate or split into sub-intervals of lengths $n_1, n_2 \ge 1$ ($n_1 + n_2 = n$), giving at most $1 + (n_1 - 1) + (n_2 - 1) = n - 1$ solves. Adding the single initial $\mathrm{P}_{\mathrm{fee}}(0)$ solve in Step 1 yields **at most $\max(1, mc)$ LP solves** (i.e., $\le mc$ whenever $mc \ge 1$).
- For each facet $(s_L, s_R, \gamma_{\mathrm{mid}})$ with interior integers, conformal decomposition yields $q$ simple unit cycles ($q \le |\mathcal{E}| = O(TZ)$), each with $\Delta s(C_j) \in [-m, m]$; since every subset $S$ induces a feasible flow $f(S)$ with $0 \le s(f(S)) \le mc$, reachable partial sums stay inside $[-mc, mc]$ unconditionally (and inside $[-s_{\max}, s_{\max}]$ whenever $\gamma_{\mathrm{mid}} > 0$). The shifted 0–1 subset-sum DP therefore runs in **$O(q \cdot mc)$** time per non-trivial facet (and $O(mc)$ across a single facet when storing reachable bitsets).
