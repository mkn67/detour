# Experiment 1 Results Summary — V9.5 (`C1`: Persistent HiGHS Full-Frontier Solver & Scaling)

- **Backend:** Persistent `highspy` (HiGHS 1.16.1, `threads=1`, `OMP_NUM_THREADS=1`, shared exact sparse matrices — zero rebuilds for either `Alg 1` or `MILP`).
- **Wall time:** Stage A (4w) `431.4s` | Stage B (1w serial) `122.3s` | Stage C (4w stress) `553.4s` | **Total `1117.2s`**.
- **London pre-Q3 active stations:** `810` (excluded Q3 trip share from 2 new stations: `0.1092%`).
- **All Theorem 1 / Corollary 1 bounds & zero self-swaps:** **100% PASS**.

## 1. Real Urban Mobility Panels (Q3/2025, `F2 lag=14`, `T=24, K=10, c=2`)

| Dataset | Days (MILP) | `build` / `lp_set` / `lp` / `dp` (med s) | `Alg 1` med (s) | `MILP` med (s) | Speedup (med / sum) | LP solves (mean) | LP iters/chord | Gap=0 vs LP (%) | IP-opt (%) | Frac B-gap (%) | Timeouts | max `Δs(C)` / `m-1` | max soft dev / `⌊m/2⌋` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `NYC_HVFHV_2025` | 92 (10) | 0.004 / 0.002 / 0.525 / 0.016 | 0.592 | 13.347 | **26.70×** / 24.97× | 35.4 | 157.4 | 83.86% | 84.90% | 15.10% | 0 | 4 / 22 | 2 / 11 |
| `NYC_Yellow_2025` | 92 (10) | 0.004 / 0.002 / 0.517 / 0.017 | 0.586 | 13.956 | **26.15×** / 28.06× | 35.2 | 123.9 | 84.68% | 84.00% | 15.71% | 0 | 3 / 22 | 1 / 11 |
| `London_2025` | 92 (5) | 0.015 / 0.006 / 9.900 / 0.060 | 10.097 | 83.650 | **8.38×** / 8.40× | 44.2 | 1807.8 | 91.11% | 90.67% | 7.56% | 0 | 4 / 22 | 2 / 11 |

## 2. Uncontended Serial Timing Calibration (`max_workers=1`, `threads=1`) vs. 4-Worker Pool

| Dataset | Cal dates | Serial `Alg 1` med (s) | Serial `MILP` med (s) | Serial speedup (med) | 4w `Alg 1` med (s) | 4w `MILP` med (s) | 4w speedup (med) |
|---|---|---:|---:|---:|---:|---:|---:|
| `NYC_HVFHV_2025` | 2025-07-01, 2025-09-30 | 0.423 | 10.452 | **24.90×** | 0.525 | 13.347 | 26.70× |
| `NYC_Yellow_2025` | 2025-07-01, 2025-09-30 | 0.332 | 10.302 | **31.61×** | 0.502 | 13.956 | 26.15× |
| `London_2025` | 2025-07-01 | 8.178 | 70.778 | **8.65×** | 10.676 | 83.650 | 8.38× |

## 3. Synthetic Scaling & Chained-$B_5$ Fractional Stress Test

| Suite | Seeds (MILP, mode) | `Alg 1` med (s) | `MILP` cold med (s) | `MILP` WS med (s) | Speedup (med) | LP iters/chord | Gap=0 vs LP (%) | IP-opt (%) | Frac B-gap (%) | max `Δs(C)` / `m-1` | max bound ratio |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `ChainedB5_m10` | 3 (3, `full`) | 0.006 | 0.089 | 0.102 | **18.57×** | 3.7 | 44.44% | 100.00% | 55.56% | 2 / 9 | 0.111 |
| `ChainedB5_m22` | 3 (3, `full`) | 0.012 | 4.575 | 4.099 | **376.00×** | 5.0 | 47.62% | 100.00% | 52.38% | 2 / 21 | 0.048 |
| `ChainedB5_m46` | 3 (3, `full`) | 0.045 | 200.885 | 204.085 | **4505.33×** | 7.8 | 48.89% | 100.00% | 51.11% | 2 / 45 | 0.022 |
| `Synth_Z2000_T24_K10_c2` | 3 (1, `sampled_5B`) | 4.779 | 136.505 | — | **30.13×** | 80.6 | 72.31% | 100.00% | 0.00% | 4 / 22 | 0.136 |
| `Synth_Z263_T24_K10_c2` | 3 (3, `full`) | 0.665 | 16.805 | — | **24.86×** | 38.9 | 74.81% | 74.81% | 25.19% | 3 / 22 | 0.091 |
| `Synth_Z810_T24_K10_c2` | 3 (3, `full`) | 1.779 | 108.169 | — | **69.05×** | 62.4 | 71.65% | 71.65% | 28.35% | 4 / 22 | 0.136 |
| `Synth_Z810_T24_K20_c3` | 3 (1, `sampled_5B`) | 2.903 | 170.054 | — | **58.59×** | 52.9 | 76.50% | 80.00% | 20.00% | 4 / 22 | 0.136 |
| `Synth_Z810_T48_K10_c2` | 3 (1, `sampled_5B`) | 9.890 | 490.106 | — | **60.42×** | 147.2 | 74.72% | 80.00% | 40.00% | 4 / 46 | 0.065 |

## 4. Outputs
- `data/benchmarks/alternative_pickup_hotspots/v9/exp1_frontier_scaling/exp1_frontier_daily.csv`
- `data/benchmarks/alternative_pickup_hotspots/v9/exp1_frontier_scaling/exp1_serial_calibration.csv`
- `data/benchmarks/alternative_pickup_hotspots/v9/exp1_frontier_scaling/exp1_frontier_summary.json`
- `data/benchmarks/alternative_pickup_hotspots/v9/exp1_frontier_scaling/exp1_scaling_stress.csv`
