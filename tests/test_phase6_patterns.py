"""Unit & Integration Tests for Phase 6: Unsupervised Trend Lifecycle Shape Clustering."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from vn_news_trends.config import get_paths
from vn_news_trends.patterns.archetype_profiler import REQUIRED_LIFECYCLE_CLUSTER_COLS
from vn_news_trends.patterns.shape_clustering import fit_ksc_single_k


class TestPhase6Patterns(unittest.TestCase):
    def test_01_synthetic_ksc_recovers_distinct_temporal_shapes(self) -> None:
        """K-SC / k-Shape must cleanly separate sharp impulses from broad plateaus."""
        rng = np.random.default_rng(123)
        L = 15
        # Archetype A: sharp single-day impulse at index 5
        a_base = np.zeros(L)
        a_base[5] = 1.0
        # Archetype B: pre-peak ramp (indices 1..5)
        b_base = np.zeros(L)
        b_base[1:6] = np.array([0.3, 0.5, 0.7, 0.9, 1.0])
        # Archetype C: sustained post-peak plateau (indices 5..12)
        c_base = np.zeros(L)
        c_base[5:13] = np.array([1.0, 0.9, 0.85, 0.8, 0.7, 0.6, 0.5, 0.4])

        samples = []
        true_groups = []
        for g_idx, proto in enumerate([a_base, b_base, c_base]):
            for _ in range(20):
                noisy = np.maximum(0.0, proto + rng.normal(0.0, 0.03, size=L))
                noisy /= np.linalg.norm(noisy, ord=2)
                samples.append(noisy)
                true_groups.append(g_idx)

        X = np.array(samples)
        res = fit_ksc_single_k(X, K=3, n_init=8, max_shift=1, random_state=42)
        labels = res["labels"]
        # Each synthetic group of 20 should map homogenously to a distinct cluster
        cluster_modes = [int(np.bincount(labels[i * 20 : (i + 1) * 20]).argmax()) for i in range(3)]
        self.assertEqual(len(set(cluster_modes)), 3)
        for i, m in enumerate(cluster_modes):
            purity = float((labels[i * 20 : (i + 1) * 20] == m).mean())
            self.assertGreaterEqual(purity, 0.95)

    def test_02_live_phase6_lifecycle_outputs(self) -> None:
        paths = get_paths()
        self.assertTrue(paths["trend_aligned_shapes"].exists())
        self.assertTrue(paths["trend_lifecycle_clusters"].exists())

        shapes = pd.read_parquet(paths["trend_aligned_shapes"])
        clusters = pd.read_parquet(paths["trend_lifecycle_clusters"])

        self.assertListEqual(list(clusters.columns), REQUIRED_LIFECYCLE_CLUSTER_COLS)
        self.assertEqual(len(shapes), len(clusters))
        self.assertEqual(int(clusters["trend_id"].duplicated().sum()), 0)

        # Verify unit L2 norm on all aligned shapes
        rel_cols = [c for c in shapes.columns if c.startswith("day_")]
        self.assertEqual(len(rel_cols), 15)
        X = shapes[rel_cols].to_numpy(dtype=np.float64)
        norms = np.linalg.norm(X, ord=2, axis=1)
        np.testing.assert_allclose(norms, np.ones(len(X)), atol=1e-4)

        with open(paths["interim_dir"] / "phase6_patterns_summary.json", "r", encoding="utf-8") as f:
            summary = json.load(f)
        self.assertIn(summary["selected_K"], [3, 4, 5, 6])
        self.assertEqual(len(summary["archetype_profiles"]), summary["selected_K"])
        self.assertTrue((paths["p6_patterns_figures"] / "fig1_phase6_lifecycle_archetype_centroids.png").exists())
        self.assertTrue((paths["p6_patterns_figures"] / "fig2_phase6_k_selection_and_distribution.png").exists())


if __name__ == "__main__":
    unittest.main()
