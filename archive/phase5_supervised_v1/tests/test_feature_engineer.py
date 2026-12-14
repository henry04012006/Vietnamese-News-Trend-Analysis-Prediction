"""
Unit & Integration Tests for Phase 5 Feature Engineering & Labeling
===================================================================
Verifies:
1. Artifact existence & schema completeness
2. Zero NaNs / Infs across all engineered features
3. Temporal split integrity & exclusion of hiatus / right-censored dates
4. Target & Candidate Cohort class balance across splits and years (2023-2026)
5. Strict causal constraints (zero future lookahead leakage in source lags,
   rolling windows, and entity features)
6. Phase 6 XGBoost readiness gates (PR-AUC >= 0.40, ROC-AUC >= 0.77,
   F1 >= 0.44, Precision@50 >= 0.70, and non-trivial positive predictions)
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import (
    PHASE5_CANDIDATES_PARQUET,
    PHASE5_FEATURES_PARQUET,
    PHASE5_FIGURES_DIR,
    PHASE5_METADATA_JSON,
    PROCESSED_DIR,
)


class TestPhase5FeatureEngineering(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        assert PHASE5_FEATURES_PARQUET.exists(), "event_features_phase5.parquet missing"
        assert PHASE5_CANDIDATES_PARQUET.exists(), "event_candidates_phase5.parquet missing"
        assert PHASE5_METADATA_JSON.exists(), "phase5_feature_metadata.json missing"

        cls.df_full = pd.read_parquet(PHASE5_FEATURES_PARQUET)
        cls.df_cand = pd.read_parquet(PHASE5_CANDIDATES_PARQUET)
        with open(PHASE5_METADATA_JSON, "r", encoding="utf-8") as f:
            cls.meta = json.load(f)

    def test_01_metadata_and_feature_count(self) -> None:
        feature_cols = self.meta["feature_columns"]
        self.assertGreaterEqual(len(feature_cols), 100)
        self.assertIn("feature_families", self.meta)

        fam_cols = [c for cols in self.meta["feature_families"].values() for c in cols]
        self.assertEqual(set(fam_cols), set(feature_cols))
        self.assertEqual(len(fam_cols), len(feature_cols))

        # Ensure no in-sample high-cardinality entity target encoding is leaked
        self.assertNotIn("ent_hist_prior_max", feature_cols)
        self.assertNotIn("ent_hist_prior_mean", feature_cols)

    def test_02_zero_nans_and_infs(self) -> None:
        feature_cols = self.meta["feature_columns"]
        null_counts_full = int(self.df_full[feature_cols].isna().sum().sum())
        self.assertEqual(null_counts_full, 0)

        null_counts_cand = int(self.df_cand[feature_cols].isna().sum().sum())
        self.assertEqual(null_counts_cand, 0)

        mat = self.df_cand[feature_cols].to_numpy(dtype=np.float64)
        self.assertTrue(bool(np.isfinite(mat).all()))

    def test_03_temporal_splits_and_exclusions(self) -> None:
        tr_max = str(self.df_full[self.df_full["split"] == "train"]["date"].max())[:10]
        va_min = str(self.df_full[self.df_full["split"] == "val"]["date"].min())[:10]
        va_max = str(self.df_full[self.df_full["split"] == "val"]["date"].max())[:10]
        te_min = str(self.df_full[self.df_full["split"] == "test"]["date"].min())[:10]
        te_max = str(self.df_full[self.df_full["split"] == "test"]["date"].max())[:10]

        self.assertLess(tr_max, "2026-04-01")
        self.assertGreaterEqual(va_min, "2026-04-01")
        self.assertLess(va_max, "2026-08-01")
        self.assertGreaterEqual(te_min, "2026-08-01")
        self.assertLessEqual(te_max, "2026-11-03")

        # Right-censored boundary dates (2026-11-04..07) must be excluded
        dates_str = self.df_full["date"].astype(str).str[:10]
        self.assertFalse(bool(dates_str.isin(["2026-11-04", "2026-11-05", "2026-11-06", "2026-11-07"]).any()))

        # TuoiTre May 10-18, 2026 crawler hiatus must be excluded
        hiatus = [f"2026-05-{d:02d}" for d in range(10, 19)]
        self.assertFalse(bool(dates_str.isin(hiatus).any()))

    def test_04_candidate_cohort_and_target_balance(self) -> None:
        # Every candidate event at time t must not already be saturated (vol_7d <= 25)
        self.assertTrue(bool((self.df_cand["vol_7d"] <= 25).all()))
        self.assertTrue(bool((self.df_cand["is_candidate_cluster_at_t"] == 1).all()))

        # Candidate positive rate across splits must be well-balanced (12% to 25%)
        for sp in ["train", "val", "test"]:
            rate = float(self.df_cand[self.df_cand["split"] == sp]["is_emerging_next_3d"].mean())
            self.assertGreaterEqual(rate, 0.12)
            self.assertLessEqual(rate, 0.25)

        # Candidate positive rate across years (2023-2026) must be stable (no <1% collapse)
        for yr in [2023, 2024, 2025, 2026]:
            yr_rate = float(self.df_cand[self.df_cand["year"] == yr]["is_emerging_next_3d"].mean())
            self.assertGreaterEqual(yr_rate, 0.12)
            self.assertLessEqual(yr_rate, 0.25)

    def test_05_causal_feature_invariants(self) -> None:
        single_src = self.df_full[self.df_full["cumulative_sources"] < 2]
        self.assertTrue(bool((single_src["lag_2nd_src_hours_at_t"] == -1.0).all()))

        two_src = self.df_full[self.df_full["cumulative_sources"] < 3]
        self.assertTrue(bool((two_src["lag_3rd_src_hours_at_t"] == -1.0).all()))

        # Rolling windows must respect monotonicity: article_count <= vol_2d <= vol_3d <= vol_7d <= cumulative_articles
        self.assertTrue(bool((self.df_full["article_count"] <= self.df_full["vol_2d"]).all()))
        self.assertTrue(bool((self.df_full["vol_2d"] <= self.df_full["vol_3d"]).all()))
        self.assertTrue(bool((self.df_full["vol_3d"] <= self.df_full["vol_7d"]).all()))
        self.assertTrue(bool((self.df_full["vol_7d"] <= self.df_full["cumulative_articles"]).all()))

        # Intraday hours must lie in [0, 24]
        self.assertTrue(bool((self.df_full["first_pub_hour"] >= 0.0).all()))
        self.assertTrue(bool((self.df_full["first_pub_hour"] <= 24.0).all()))
        self.assertTrue(bool((self.df_full["last_pub_hour"] >= self.df_full["first_pub_hour"] - 1e-5).all()))

    def test_06_xgboost_benchmark_gates(self) -> None:
        bench_path = PROCESSED_DIR / "phase5_xgboost_benchmark_summary.json"
        self.assertTrue(bench_path.exists())
        with open(bench_path, "r", encoding="utf-8") as f:
            bench = json.load(f)

        # 1. Verify Legacy Naive Setup collapses to near-zero F1 at 0.5 threshold
        naive = bench["naive_legacy_collapse"]
        self.assertLess(naive["test_f1_05"], 0.05)

        # 2. Verify Cohort A Full Features meets all Phase 6 performance gates
        ca = bench["cohort_a_full_features"]
        self.assertGreaterEqual(ca["test_pr_auc"], 0.40)
        self.assertGreaterEqual(ca["test_roc_auc"], 0.77)
        self.assertGreaterEqual(ca["test_f1_opt"], 0.44)
        self.assertGreaterEqual(ca["test_f1_05"], 0.42)
        self.assertGreaterEqual(ca["p_at_50"], 0.70)
        self.assertGreaterEqual(ca["test_pred_pos_05"], 1000)

        # 3. Verify Regression beats Zero and Persistence baselines
        reg = bench["regression_benchmark_cohort_a"]
        self.assertLess(reg["xgboost_regressor"]["log_rmse"], reg["persistence_baseline"]["log_rmse"])
        self.assertLess(reg["xgboost_regressor"]["log_rmse"], reg["zero_baseline"]["log_rmse"])
        self.assertLess(reg["xgboost_regressor"]["log_mae"], reg["persistence_baseline"]["log_mae"])

        # 4. Verify all 4 Phase 5 charts exist
        for fname in [
            "fig1_target_and_cohort_design.png",
            "fig2_feature_ablation_and_importance.png",
            "fig3_xgboost_pr_roc_and_topk.png",
            "fig4_probability_calibration_and_regression.png",
        ]:
            self.assertTrue((PHASE5_FIGURES_DIR / fname).exists(), f"Missing figure {fname}")


if __name__ == "__main__":
    unittest.main()
