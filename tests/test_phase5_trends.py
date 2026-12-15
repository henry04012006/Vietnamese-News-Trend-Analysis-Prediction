"""Unit & Integration Tests for Phase 5: Unsupervised Burst Detection & Trend Catalog."""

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
from vn_news_trends.trends.catalog_builder import REQUIRED_TREND_CATALOG_COLS
from vn_news_trends.trends.episode_segmenter import segment_burst_episodes_1d
from vn_news_trends.trends.kleinberg import kleinberg_2state_1d, kleinberg_2state_2d
from vn_news_trends.trends.poisson_surprise import poisson_surprise_score
from vn_news_trends.trends.robust_zscore import causal_robust_zscore_1d


class TestPhase5Trends(unittest.TestCase):
    def test_01_synthetic_spike_detection_and_kleinberg_causality(self) -> None:
        """Injected 3-day burst on days 10-12 must be recovered; online filter has zero lookahead."""
        L = 25
        y = np.ones(L, dtype=np.float32)
        y[10:13] = np.array([12.0, 20.0, 14.0], dtype=np.float32)
        lam = np.full(L, 1.0, dtype=np.float32)
        valid = np.ones(L, dtype=bool)

        surp = poisson_surprise_score(y, lam, valid)
        self.assertTrue(bool((surp[10:13] > 6.0).all()))
        self.assertTrue(bool((surp[:10] < 1.0).all()))

        vit, onl, delta = kleinberg_2state_1d(y, lam, valid, s=2.5, gamma=1.0)
        self.assertTrue(bool((vit[10:13] == 1).all()))
        self.assertTrue(bool((vit[:9] == 0).all()))

        # Online causal filter invariance: mutating days >= 15 cannot change online_state[:15]
        y2 = y.copy()
        y2[15:] = 500.0
        _, onl2, _ = kleinberg_2state_1d(y2, lam, valid, s=2.5, gamma=1.0)
        np.testing.assert_array_equal(onl[:15], onl2[:15])

        # Verify 2D vectorized Kleinberg matches 1D exact output
        Y_mat = np.vstack([y, y2])
        Lam_mat = np.vstack([lam, lam])
        vit2d, onl2d, del2d = kleinberg_2state_2d(Y_mat, Lam_mat, valid, s=2.5, gamma=1.0)
        np.testing.assert_array_equal(vit2d[0], vit)
        np.testing.assert_array_equal(onl2d[0], onl)
        np.testing.assert_allclose(del2d[0], delta, atol=1e-5)

    def test_02_episode_bridging_across_one_quiet_day(self) -> None:
        """Two burst days separated by 1 quiet day must merge into a single 3-day episode."""
        dates = np.array([f"2026-06-{d:02d}" for d in range(1, 8)])
        y = np.array([1.0, 10.0, 1.0, 12.0, 0.0, 0.0, 0.0], dtype=np.float32)
        vs = y / 500.0
        lift = y / 1.0
        surp = np.array([0.2, 5.0, 0.2, 6.0, 0.0, 0.0, 0.0], dtype=np.float32)
        rz = causal_robust_zscore_1d(vs, np.ones(7, dtype=bool), np.full(7, 0.002))
        delta = np.array([0.0, 7.5, -0.5, 9.5, 0.0, 0.0, 0.0], dtype=np.float32)
        onl = np.array([0, 1, 1, 1, 0, 0, 0], dtype=np.int8)
        is_b = np.array([False, True, False, True, False, False, False])
        srcs = np.full(7, 2, dtype=np.int16)
        valid = np.ones(7, dtype=bool)

        eps = segment_burst_episodes_1d(
            dates, y, vs, lift, surp, rz, delta, onl, is_b, srcs, valid, max_bridge_gap_days=1
        )
        self.assertEqual(len(eps), 1)
        self.assertEqual(eps[0]["onset_date"], "2026-06-02")
        self.assertEqual(eps[0]["end_date"], "2026-06-04")
        self.assertEqual(eps[0]["peak_date"], "2026-06-04")
        self.assertEqual(eps[0]["duration_days"], 3)

    def test_03_live_trend_catalog_integrity_and_cross_year_stability(self) -> None:
        paths = get_paths()
        self.assertTrue(paths["trend_catalog"].exists())
        self.assertTrue(paths["bursts_event_daily"].exists())
        self.assertTrue(paths["bursts_term_daily"].exists())

        cat = pd.read_parquet(paths["trend_catalog"])
        self.assertListEqual(list(cat.columns), REQUIRED_TREND_CATALOG_COLS)
        self.assertEqual(int(cat["trend_id"].duplicated().sum()), 0)
        self.assertTrue(bool((cat["onset_date"] <= cat["peak_date"]).all()))
        self.assertTrue(bool((cat["peak_date"] <= cat["end_date"]).all()))
        self.assertTrue(bool((cat["burst_weight"] > 0).all()))
        self.assertTrue(bool((cat["n_sources"] >= 2).all()))

        ev_cat = cat[cat["branch"] == "event"]
        self.assertGreater(len(ev_cat), 200)
        # Every year 2023-2026 must have substantial detected event trends (no <30 collapse)
        yr_counts = ev_cat["year"].value_counts().to_dict()
        for yr in [2023, 2024, 2025, 2026]:
            self.assertGreaterEqual(yr_counts.get(yr, 0), 40, f"Year {yr} has too few trends: {yr_counts}")

        # Strong cross-branch confirmation on Top-100 Event Trends (>= 75%)
        top100_conf = float(ev_cat.head(100)["cross_branch_confirmed"].mean())
        self.assertGreaterEqual(top100_conf, 0.75)

        with open(paths["interim_dir"] / "phase5_trends_summary.json", "r", encoding="utf-8") as f:
            summary = json.load(f)
        self.assertEqual(summary["total_catalog_episodes"], len(cat))


if __name__ == "__main__":
    unittest.main()
