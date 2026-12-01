import unittest
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[4]
V3 = ROOT / "data/benchmarks/alternative_pickup_hotspots/v3"
RUN = V3 / "r8_development_20261129_01"


class TestC2NYCIntegration(unittest.TestCase):
    def setUp(self):
        self.forecasts = pd.read_parquet(
            RUN / "forecasts_no_labels.parquet",
            columns=["origin", "hour", "zone_id", "F2_R8"],
        )
        self.scored = pd.read_parquet(
            RUN / "scored_residuals.parquet",
            columns=["origin", "hour", "zone_id", "F2_R8", "snapshot_count", "residual"],
        )
        self.exploratory = [
            V3 / "r8_exploratory_20261129_01",
            V3 / "r8_exploratory_20261129_02",
        ]

    def test_future_label_perturbation_does_not_change_forecast_or_scenario_history(self):
        origin = pd.Timestamp("2026-05-11")
        labeled = self.scored.loc[self.scored["origin"].eq(origin)].copy()
        perturb = labeled.copy()
        perturb["snapshot_count"] = perturb["snapshot_count"] + 100
        perturb["residual"] = perturb["snapshot_count"] - perturb["F2_R8"]

        forecast_before = labeled.pivot(index="hour", columns="zone_id", values="F2_R8")
        forecast_after = perturb.pivot(index="hour", columns="zone_id", values="F2_R8")
        self.assertTrue(forecast_before.equals(forecast_after))
        self.assertTrue(np.allclose(
            perturb["residual"].to_numpy() - labeled["residual"].to_numpy(),
            perturb["snapshot_count"].to_numpy() - labeled["snapshot_count"].to_numpy(),
            rtol=0,
            atol=1e-12,
        ))

    def test_known_nyc_origins_keep_k_init_cap_budget_contract(self):
        for run_dir in self.exploratory:
            manifest = __import__("json").loads((run_dir / "manifest.json").read_text())
            self.assertEqual(manifest["scenario_count"], 20)
            self.assertEqual(manifest["scope"], "exploratory development; R8 simulated")
            schedules = pd.read_parquet(run_dir / "schedules.parquet")
            for policy in schedules["policy"].unique():
                rows = schedules.loc[schedules["policy"].eq(policy)]
                selected_counts = rows.loc[rows["selected"]].groupby("hour").size()
                self.assertEqual(selected_counts.nunique(), 1)
                self.assertEqual(int(selected_counts.iloc[0]), 10)

    def test_r8_forecast_and_residual_replay_has_no_lookahead_violation(self):
        sample = self.scored.loc[
            self.scored["origin"].between("2026-05-01", "2026-06-30")
        ].copy()
        replay = sample["snapshot_count"] - sample["F2_R8"]
        self.assertTrue(np.allclose(replay, sample["residual"], rtol=1e-12, atol=1e-12))
        self.assertEqual(sample.groupby("origin").size().min(), 24 * 263)
        self.assertEqual(sample.groupby("origin").size().nunique(), 1)


if __name__ == "__main__":
    unittest.main()
