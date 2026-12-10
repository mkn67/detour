# Frozen Protocol — DETOUR `WP-D2` (Zero-Scan Metadata Cost Advisor) & `WP-D3` (Break-even Cost Model)

- **Protocol ID:** `DETOUR-WP-D2-ZERO-SCAN-FROZEN-20261210`
- **Git Tag:** `v5-detour-wp-d2-protocol-frozen` (committed & tagged **before** generating or running the 6 brand-new held-out cells on Spark).
- **Calibration Source (Strict Dev-Only):** Fitted **exclusively** on the 12 development cells + broadcast boundary evidence of `track1_v4_20261204T073741Z` (`advisor_frozen.json`, `forced_broadcast_boundary.json`).

---

## 1. Architectural Diagnosis of v4 Failure & Zero-Scan Solution

In Track 1 v4 (`track1_v4_20261204T073741Z`), `Sampling Auto-Advisor` failed its 5% regret gate (`26.4%` median relative regret on the 6 held-out cells) for two compounding reasons:
1. It read up to 2 Parquet row groups per table (`read_key_sample`) costing **`0.458s` median** (`20%–34%` of `1.55–2.57s` query latency) solely to estimate `hot_key_row_share` for `Partial-Broadcast-Direct` — a branch that **lost to SMJ/AQE** due to double fact-table scanning (`132.91s` vs `66.81s` at `240 MiB` S3 WideDim).
2. The 6 v4 held-out cells only spanned `5–60 MiB` (all below the `272.0 MiB` BroadcastExchange memory-guard limit), so `Always-Forced-Broadcast` never triggered the memory guard.

**Zero-Scan Metadata Cost Advisor (`WP-D2`):**
- **Zero row-group reads (`O(1)` metadata only):** Reads solely file byte sizes (`stat().st_size`) and Parquet footer metadata (`num_rows`, `num_row_groups`, `total_uncompressed_size` across row groups) without decompressing a single data page (`< 5 ms` overhead).
- **Frozen Dev-Calibrated Rule (from 12 v4 development cells, `safe_broadcast_limit_bytes = 285,212,672` = `272.0 MiB`, `slope = 2.3602616`, `intercept = -11,329,053.53`):**
  1. Compute $\widehat{\text{JVM}}_{\text{dim}} = \text{slope} \times \text{dimension\_parquet\_bytes} + \text{intercept}$ (with conservative safety margin `0.90 × safe_broadcast_limit_bytes = 256,691,405 bytes = 244.8 MiB`).
  2. If $\widehat{\text{JVM}}_{\text{dim}} \le 0.90 \times \text{safe\_broadcast\_limit\_bytes}$: select **`Forced-Broadcast`**.
  3. Else (exceeds safe memory guard): select **`AQE-Skew`** (the fastest safe non-broadcast fixed strategy on the 12 v4 development cells: `2.790s` median vs `2.905s` `AQE-Coalesce`, `4.831s` `SMJ`, `5.037s` `Salting-S8`, `4.854s` `Partial-Broadcast-Direct`), completely eliminating the double-scan `Partial-Broadcast-Direct` trap.

---

## 2. Two-Tier Verification Discipline

1. **Post-Hoc Architectural Ablation on the 6 Existing v4 Held-Out Cells:**
   - Directly measures the exact `O(1)` metadata profiling time vs v4's `0.458s` sampling cost on the exact 6 v4 held-out inputs (`z0_8_5mib_5m`, `z0_8_60mib_10m`, `z1_4_25mib_10m`, `z1_4_60mib_5m`, `z2_0_25mib_5m`, `z2_0_5mib_10m`) — explicitly labeled **`post-hoc ablation`**.
2. **Clean Confirmatory Evaluation on 6 Brand-New Two-Regime Held-Out Cells (Unopened Seeds, Never Used in Dev):**
   - Spans **BOTH regimes** (4 below-boundary cells + 2 above-boundary `240 MiB` cells testing the real policy boundary where `Always-Forced-Broadcast` hits Spark's memory guard!):
     1. `new_z1_0_10mib_5m` (Zipf `1.0`, `10 MiB`, `5M` rows, seed `7101`) — expected: `Forced-Broadcast`
     2. `new_z1_6_40mib_5m` (Zipf `1.6`, `40 MiB`, `5M` rows, seed `7102`) — expected: `Forced-Broadcast`
     3. `new_z1_2_80mib_10m` (Zipf `1.2`, `80 MiB`, `10M` rows, seed `7103`) — expected: `Forced-Broadcast`
     4. `new_z2_2_40mib_10m` (Zipf `2.2`, `40 MiB`, `10M` rows, seed `7104`) — expected: `Forced-Broadcast`
     5. `new_z1_4_240mib_5m` (Zipf `1.4`, `240 MiB`, `5M` rows, seed `7105`) — expected: `AQE-Skew` (avoids memory guard!)
     6. `new_z2_0_240mib_10m` (Zipf `2.0`, `240 MiB`, `10M` rows, seed `7106`) — expected: `AQE-Skew` (avoids memory guard!)
   - **Pre-Specified Confirmatory Gate Criteria:**
     - **G1 (Zero Failures & 100% Correctness):** `Zero-Scan Advisor` completes `6/6` cells (`18/18` measured runs `OK` + DuckDB `PASS`), including `2/2` above-boundary `240 MiB` cells where `Forced-Broadcast` triggers Spark's memory guard.
     - **G2 (Profiling Overhead):** Median metadata profiling wall time `< 1%` of end-to-end query latency (and `< 0.01s` absolute).
     - **G3 (Regret Gate):**
       - On the 4 below-boundary cells: median relative regret vs `Always-Forced-Broadcast` **`< 5.0%`**.
       - Across all 6 two-regime cells: median relative regret vs best universally-safe fixed policy (`Always-AQE-Skew` / `Always-SMJ`) **`<= 0%`** (i.e., strictly faster than every safe fixed policy!), and median relative regret vs the hindsight oracle best-per-cell strategy **`< 5.0%`**.
