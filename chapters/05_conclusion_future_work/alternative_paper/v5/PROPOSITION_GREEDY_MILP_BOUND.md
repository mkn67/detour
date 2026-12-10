# WP-A5 — Theoretical Characterization: Bottleneck Upper Bound on Matched-Budget Lookahead Advantage

## Proposition 1 (Bottleneck Deficit Upper Bound on Predicted Lookahead Gain)

Fix a calendar day with horizon $T \ge 2$, $Z$ zones, nonnegative predicted scores $\hat{y}_{z,t} \ge 0$, list size $K$, hour-00 initialization $I$ ($|I|=K$), per-hour addition cap $c \in \{0,\dots,K\}$, and total daily addition budget $B \in \mathbb{Z}_{\ge 0}$. Let:
- $x^G \in \mathcal{X}(I, K, c, B)$ be the schedule produced by `Greedy Cap-c` under remaining daily budget $B_{\text{rem},t}^G = B - \sum_{\tau=1}^{t-1}\sum_z a_{z,\tau}^G$, with effective available swaps at hour $t \ge 1$ given by $c_t^{\text{rem}} = \min(c,\, B_{\text{rem},t}^G)$;
- $x^M \in \arg\max_{x \in \mathcal{X}(I,K,c,B)} \hat{J}(x)$ be an optimal `Nominal MILP` schedule for predicted coverage $\hat{J}(x) = \sum_{t=0}^{T-1}\sum_{z=1}^Z \hat{y}_{z,t} x_{z,t}$;
- $S_t^{\text{unc}} = \text{Top-}K(\hat{y}_{\cdot,t})$ be an unconstrained hour-$t$ Top-$K$ selection ($x^{\text{unc}}$).

For each hour $t \ge 1$, let $A_t = S_t^{\text{unc}} \setminus S_{t-1}^G$ and $R_t = S_{t-1}^G \setminus S_t^{\text{unc}}$, with common cardinality $d_t = |A_t| = |R_t|$. Sort the scores in $A_t$ descending as $a_{t,1} \ge \dots \ge a_{t,d_t}$ and the scores in $R_t$ ascending as $r_{t,1} \le \dots \le r_{t,d_t}$, and define the nonincreasing marginal swap gains $g_t^{(j)} = a_{t,j} - r_{t,j} \ge 0$ for $j = 1,\dots,d_t$.

Then the predicted lookahead advantage of `Nominal MILP` over `Greedy Cap-c` satisfies:
$$0 \;\le\; \hat{J}(x^M) - \hat{J}(x^G) \;\le\; \sum_{t=1}^{T-1}\sum_{j = c_t^{\text{rem}} + 1}^{d_t} g_t^{(j)} \;\le\; \sum_{t=1}^{T-1} \max\!\big(0,\; d_t - c_t^{\text{rem}}\big)\cdot g_t^{(c_t^{\text{rem}}+1)}$$
*(with the convention that an empty sum is $0$ and $g_t^{(j)} = 0$ for $j > d_t$).*

### Proof

1. **Feasibility and Unconstrained Dominance:** Since $x^G \in \mathcal{X}(I,K,c,B)$ and $x^M$ maximizes $\hat{J}$ over $\mathcal{X}(I,K,c,B)$, we have $\hat{J}(x^M) \ge \hat{J}(x^G)$. Because $x^M_{z,0} = x^G_{z,0} = I_z$ for all $z$, hour $t=0$ cancels in $\hat{J}(x^M) - \hat{J}(x^G)$. Moreover, for each $t \ge 1$, $\sum_z x^M_{z,t} = K$ implies $\sum_z \hat{y}_{z,t} x^M_{z,t} \le \sum_{z \in S_t^{\text{unc}}} \hat{y}_{z,t}$, hence:
   $$\hat{J}(x^M) - \hat{J}(x^G) = \sum_{t=1}^{T-1}\sum_{z=1}^Z \hat{y}_{z,t}(x^M_{z,t} - x^G_{z,t}) \;\le\; \sum_{t=1}^{T-1}\left(\sum_{z \in S_t^{\text{unc}}} \hat{y}_{z,t} - \sum_{z \in S_t^G} \hat{y}_{z,t}\right).$$

2. **Exact Characterization of Greedy's Hour-$t$ Deficit:** Fix $t \ge 1$. Because $S_t^{\text{unc}}$ contains the $K$ highest-scoring zones at hour $t$, every zone in $A_t = S_t^{\text{unc}} \setminus S_{t-1}^G$ has score $\ge$ every zone outside $S_{t-1}^G \cup S_t^{\text{unc}}$, and every zone in $R_t = S_{t-1}^G \setminus S_t^{\text{unc}}$ has score $\le$ every zone in $S_{t-1}^G \cap S_t^{\text{unc}}$. Consequently:
   - The top $d_t$ incoming candidates in $\{1,\dots,Z\} \setminus S_{t-1}^G$ are precisely $A_t$ (scores $a_{t,1} \ge \dots \ge a_{t,d_t}$);
   - The bottom $d_t$ outgoing candidates in $S_{t-1}^G$ are precisely $R_t$ (scores $r_{t,1} \le \dots \le r_{t,d_t}$);
   - Every pair satisfies $a_{t,j} \ge r_{t,j}$, so $g_t^{(1)} \ge g_t^{(2)} \ge \dots \ge g_t^{(d_t)} \ge 0$.

   `Greedy Cap-c` executes the first $m_t \le \min(d_t, c_t^{\text{rem}})$ strictly positive pairs $(a_{t,j} > r_{t,j})$, stopping early only if $a_{t,j} = r_{t,j}$ (in which case all remaining $g_t^{(j')} = 0$ for $j' \ge j$). Therefore:
   $$\sum_{z \in S_t^{\text{unc}}} \hat{y}_{z,t} - \sum_{z \in S_t^G} \hat{y}_{z,t} = \sum_{j=1}^{d_t} g_t^{(j)} - \sum_{j=1}^{m_t} g_t^{(j)} = \sum_{j = c_t^{\text{rem}} + 1}^{d_t} g_t^{(j)} \;\le\; \max\!\big(0,\, d_t - c_t^{\text{rem}}\big)\cdot g_t^{(c_t^{\text{rem}}+1)}.$$
   Summing over $t = 1,\dots,T-1$ yields the stated bound. $\blacksquare$

---

## Corollaries Explaining the Empirical Findings

1. **Corollary 1 (Cap-Relaxation Collapse — Explains `3A`):** Under matched unstarved budgets ($B = \text{Churn}(x^G)$, so $c_t^{\text{rem}} = c$ for all $t$), the lookahead advantage vanishes identically ($\hat{J}(x^M) = \hat{J}(x^G)$) whenever $c \ge \max_{t \ge 1} d_t$. More generally, increasing $c$ removes the largest marginal swap gains $g_t^{(1)}, \dots, g_t^{(c)}$ from the upper bound, leaving only the tail beyond rank $c$ — explaining why MILP's advantage drops an order of magnitude from $c=1$ (`+0.18–+0.28 pp`) to $c=2$ (`+0.022 pp`) and near zero at $c=3$.
2. **Corollary 2 (Budget-Starvation Amplification — Explains Estimand 1 vs. Estimand 2 in `WP-A2`):** Under **Estimand 2** ($B = B^{(m)} = \text{Churn}(x^{G,(m)})$), Greedy never exhausts $B^{(m)}$ before hour $T-1$, so $c_t^{\text{rem}} = c$ at every hour. Under **Estimand 1**, when a noisier model $m$ with native churn $B^{(m)} > B^{(F2)}$ is constrained to $B^{(F2)}$, Greedy exhausts $B^{(F2)}$ early in the day, collapsing $c_t^{\text{rem}} \to 0$ on all subsequent hours and exposing the full unconstrained swap sum $\sum_{j=1}^{d_t} g_t^{(j)}$ to MILP reallocation. This directly explains why Estimand 1 artificially amplified `F1`'s MILP gain by `3.4×` (`+0.1278 pp` vs. `+0.0378 pp` under Estimand 2, where $B^{(F1)} - B^{(F2)} = +4.85$ swaps/day).
3. **Corollary 3 (Realized-Coverage Decomposition):** Writing $y_{z,t} = \hat{y}_{z,t} + e_{z,t}$, realized coverage satisfies
   $$J(x^M) - J(x^G) = \big(\hat{J}(x^M) - \hat{J}(x^G)\big) + \sum_{t=1}^{T-1}\sum_{z=1}^Z e_{z,t}\,(x^M_{z,t} - x^G_{z,t}).$$
   When $c \ge 2$ and budgets are unstarved, the first term is tightly bounded by infrequent bottleneck hours ($d_t > c$), keeping realized gains small across all forecast models (`+0.017–+0.038 pp`) while exposing marginal swaps to forecast error $e_{z,t}$.
