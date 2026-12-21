# G1 Table 2 — Draft

Structural solver comparison on Tuning only. No Benchmark/Q3/2025 data is read.

| Dataset | K | c (swaps/hour) | B_sw mode (swaps/day) | DAG median/P95/max (s/day) | LP median/P95/max (s/day) | HiGHS MILP median/P95/max (s/day) | LP gap max | Root gap max (%) | Fractional LP days | B_sw tight days | B&B nodes median/max |
|---|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| HVFHV | 5 | 1 | finite (Greedy budget) | — | 0.06591/0.06723/0.06831 | 0.1999/0.2039/0.2456 | 3.1925 | 0.0057467 | 3.28% | 63.93% | 1/1 |
| HVFHV | 5 | 1 | ∞ | 0.2881/0.3124/0.3267 | 0.06328/0.06462/0.08182 | 1.079/1.119/1.127 | 1.52795e-10 | 2.95199e-13 | 0.00% | — | 2/2 |
| HVFHV | 5 | 2 | finite (Greedy budget) | — | 0.06496/0.06616/0.06952 | 0.1789/0.1844/0.2213 | 2.185 | 0.00339744 | 3.28% | 77.05% | 1/1 |
| HVFHV | 5 | 2 | ∞ | 0.2711/0.3101/0.3151 | 0.06243/0.06466/0.07249 | 1.031/1.042/1.055 | 1.60071e-10 | 3.06625e-13 | 0.00% | — | 2/2 |
| HVFHV | 5 | 3 | finite (Greedy budget) | — | 0.06482/0.06636/0.06749 | 0.1785/0.1817/0.1824 | 3.63798e-11 | 7.14555e-14 | 0.00% | 91.80% | 1/1 |
| HVFHV | 5 | 3 | ∞ | 0.2854/0.3084/0.3256 | 0.06211/0.0638/0.06396 | 1.033/1.041/1.061 | 1.60071e-10 | 3.00113e-13 | 0.00% | — | 2/2 |
| HVFHV | 10 | 1 | finite (Greedy budget) | — | 0.07251/0.0743/0.0755 | 0.2063/0.2106/0.298 | 3.9 | 0.00453733 | 3.28% | 67.21% | 1/1 |
| HVFHV | 10 | 1 | ∞ | 0.4032/0.4393/0.4487 | 0.069/0.07157/0.07383 | 1.094/1.109/1.12 | 1.01863e-10 | 1.21187e-13 | 0.00% | — | 2/2 |
| HVFHV | 10 | 2 | finite (Greedy budget) | — | 0.06606/0.06736/0.08268 | 0.1914/0.1996/0.3125 | 0.9025 | 0.000773338 | 3.28% | 32.79% | 1/1 |
| HVFHV | 10 | 2 | ∞ | 0.4251/0.4491/0.4607 | 0.06352/0.06463/0.06877 | 1.046/1.08/1.089 | 1.16415e-10 | 1.09458e-13 | 0.00% | — | 2/2 |
| HVFHV | 10 | 3 | finite (Greedy budget) | — | 0.06549/0.06669/0.07947 | 0.1841/0.2103/0.2687 | 0.6875 | 0.000792758 | 4.92% | 77.05% | 1/1 |
| HVFHV | 10 | 3 | ∞ | 0.4177/0.4501/0.4616 | 0.06261/0.06352/0.06365 | 1.037/1.06/1.092 | 1.16415e-10 | 1.22663e-13 | 0.00% | — | 2/2 |
| HVFHV | 15 | 1 | finite (Greedy budget) | — | 0.07811/0.09144/0.09941 | 0.2118/0.225/0.2272 | 2.32831e-10 | 1.75812e-13 | 0.00% | 91.80% | 1/1 |
| HVFHV | 15 | 1 | ∞ | 0.5506/0.5797/0.5936 | 0.07574/0.08836/0.09224 | 1.121/1.157/1.186 | 2.91038e-10 | 2.10283e-13 | 0.00% | — | 2/2 |
| HVFHV | 15 | 2 | finite (Greedy budget) | — | 0.06884/0.07212/0.07963 | 0.194/0.2635/0.5602 | 1.9 | 0.00166534 | 8.20% | 65.57% | 1/1 |
| HVFHV | 15 | 2 | ∞ | 0.5511/0.5849/0.6012 | 0.06584/0.06769/0.07324 | 1.052/1.062/1.097 | 4.36557e-10 | 3.32942e-13 | 0.00% | — | 2/2 |
| HVFHV | 15 | 3 | finite (Greedy budget) | — | 0.06614/0.06711/0.06879 | 0.1898/0.192/0.1977 | 4.07454e-10 | 3.10066e-13 | 0.00% | 45.90% | 1/1 |
| HVFHV | 15 | 3 | ∞ | 0.5649/0.5912/0.6009 | 0.06354/0.06522/0.06644 | 1.044/1.078/1.094 | 4.65661e-10 | 3.54361e-13 | 0.00% | — | 2/2 |
| Yellow | 5 | 1 | finite (Greedy budget) | — | 0.06653/0.0704/0.08761 | 0.2016/0.2377/0.279 | 6.2625 | 0.0187342 | 8.20% | 81.97% | 1/1 |
| Yellow | 5 | 1 | ∞ | 0.2758/0.3248/0.3426 | 0.06325/0.06593/0.07089 | 1.072/1.116/1.223 | 1.52795e-10 | 4.27222e-13 | 0.00% | — | 2/2 |
| Yellow | 5 | 2 | finite (Greedy budget) | — | 0.0645/0.06725/0.09191 | 0.1839/0.2118/0.5266 | 0.8 | 0.00253979 | 4.92% | 73.77% | 1/1 |
| Yellow | 5 | 2 | ∞ | 0.2885/0.3121/0.3364 | 0.06187/0.06492/0.07519 | 1.025/1.062/1.082 | 1.52795e-10 | 4.25775e-13 | 0.00% | — | 2/2 |
| Yellow | 5 | 3 | finite (Greedy budget) | — | 0.06434/0.06663/0.06946 | 0.182/0.1921/0.2116 | 2.91038e-11 | 8.10913e-14 | 0.00% | 81.97% | 1/1 |
| Yellow | 5 | 3 | ∞ | 0.2904/0.3194/0.3405 | 0.06175/0.0641/0.09014 | 1.025/1.049/1.054 | 1.30967e-10 | 3.84295e-13 | 0.00% | — | 2/2 |
| Yellow | 10 | 1 | finite (Greedy budget) | — | 0.07059/0.07646/0.08815 | 0.204/0.2218/0.7241 | 1.6275 | 0.00317456 | 1.64% | 72.13% | 1/1 |
| Yellow | 10 | 1 | ∞ | 0.4165/0.4429/0.4453 | 0.06686/0.07155/0.08542 | 1.084/1.116/1.16 | 1.60071e-10 | 3.47541e-13 | 0.00% | — | 2/2 |
| Yellow | 10 | 2 | finite (Greedy budget) | — | 0.06581/0.06948/0.07119 | 0.1917/0.2037/0.3295 | 0.5325 | 0.00122625 | 4.92% | 29.51% | 1/1 |
| Yellow | 10 | 2 | ∞ | 0.4224/0.4527/0.467 | 0.06301/0.06633/0.06805 | 1.044/1.088/1.097 | 1.45519e-10 | 2.88712e-13 | 0.00% | — | 2/2 |
| Yellow | 10 | 3 | finite (Greedy budget) | — | 0.06472/0.06714/0.06908 | 0.1862/0.2015/0.4235 | 0.61 | 0.00126875 | 3.28% | 42.62% | 1/1 |
| Yellow | 10 | 3 | ∞ | 0.4257/0.462/0.4699 | 0.06228/0.06492/0.06828 | 1.031/1.059/1.087 | 1.67347e-10 | 3.21426e-13 | 0.00% | — | 2/2 |
| Yellow | 15 | 1 | finite (Greedy budget) | — | 0.07248/0.0767/0.08559 | 0.2054/0.2132/0.2208 | 5.09317e-11 | 8.40148e-14 | 0.00% | 68.85% | 1/1 |
| Yellow | 15 | 1 | ∞ | 0.5484/0.5794/0.6608 | 0.06889/0.07274/0.0732 | 1.099/1.121/1.142 | 1.45519e-10 | 2.38957e-13 | 0.00% | — | 2/2 |
| Yellow | 15 | 2 | finite (Greedy budget) | — | 0.06752/0.07061/0.08166 | 0.1916/0.2017/0.4775 | 0.0275 | 3.5517e-05 | 1.64% | 39.34% | 1/1 |
| Yellow | 15 | 2 | ∞ | 0.5615/0.5909/0.6906 | 0.06415/0.06696/0.07017 | 1.045/1.065/1.112 | 1.30967e-10 | 2.23274e-13 | 0.00% | — | 2/2 |
| Yellow | 15 | 3 | finite (Greedy budget) | — | 0.06551/0.06778/0.07583 | 0.1902/0.2042/0.3252 | 0.885 | 0.00146425 | 4.92% | 29.51% | 1/1 |
| Yellow | 15 | 3 | ∞ | 0.5598/0.614/0.6591 | 0.06278/0.06634/0.07277 | 1.041/1.073/1.153 | 1.45519e-10 | 2.35654e-13 | 0.00% | — | 2/2 |

`B_sw` is a daily swap budget; `c` is per-hour swaps; `T_comp` is a 60-second wall-clock cap per solver call/day/configuration; `g_opt` is HiGHS relative MIP gap, certified at `≤1e-8` with objective/bound agreement `≤1e-8`; for the no-`B_sw` swap-count check a second HiGHS MILP preserves the primary optimum within **`LEX_OBJ_TOL = 1e-10`** and minimizes swaps (so `B&B nodes = 2/2` on `B_sw = ∞` rows is the **sum of two 1-node solves**, whereas `B_sw < ∞` runs one solve with `0–1` node). A timeout without certificate is an audit failure, not an accepted value.

Exact DAG-MCF is guaranteed only without aggregate `B_sw` and without risk hinge. LP/MILP numerical comparison tolerance is `≤1e-8`; TU/integrality is an exact-arithmetic statement. Pure-LP gaps in finite-`B_sw` rows are formulation diagnostics, not evidence of NP-hardness. Across the 34/1,098 (`3.10%`) fractional finite-`B_sw` rows, HiGHS closes all gaps at root/presolve (`11/34` at `0` nodes, `23/34` at `1` node) and `13/34` have `B_sw` non-binding at the integer optimum.

**Runtime comparability note:** DAG-MCF is a **pure-Python** SSP implementation, whereas HiGHS LP/MILP is compiled **C++**; moreover, `B_sw = ∞` MILP runtime includes **two** sequential HiGHS solves (primary + swap tie-break), whereas `B_sw < ∞` and `g1_scalability.csv` run a **single** solve. Thus raw seconds compare implementations, not asymptotic complexity. Switching charges in this structural table are fixed, asymmetric, nonnegative test coefficients (not tuned operational parameters). Finite `B_sw` equals the forecast-only Greedy Cap-c daily swap count for each instance. See `g1_mcf_lp_daily.csv` for day-level records and `g1_scalability.csv` for a synthetic size probe.
