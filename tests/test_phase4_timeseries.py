"""Unit & Integration Tests for Phase 4: Canonical Time Series & Zero-Leakage Causality."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from vn_news_trends.config import get_paths
from vn_news_trends.timeseries.causal_baseline import (
    compute_causal_baseline_1d,
    compute_causal_baseline_2d,
    compute_corpus_cold_start_prior,
)
from vn_news_trends.timeseries.panel_builder import (
    REQUIRED_CORPUS_TS_COLS,
    REQUIRED_EVENT_TS_COLS,
    REQUIRED_TERM_TS_COLS,
)


class TestPhase4TimeSeries(unittest.TestCase):
    def test_01_strict_causality_zero_future_leakage_1d(self) -> None:
        """Mutating future values y[t:] by 1000x must NOT change expected_baseline[:t+1]."""
        T = 40
        rng = np.random.default_rng(42)
        y = rng.poisson(2.0, size=T).astype(np.float64)
        corpus_n = np.full(T, 300.0)
        valid = np.ones(T, dtype=bool)
        valid[10] = False  # crawler outage day
        p0, n_bar = compute_corpus_cold_start_prior(corpus_n, np.full(T, 150.0), valid, window=14)

        _, lam_orig = compute_causal_baseline_1d(y, corpus_n, valid, p0, n_bar, window=14, kappa=3.0)

        # Mutate day 20 and everything after day 20 dramatically
        y_mut = y.copy()
        y_mut[20:] = 9999.0
        _, lam_mut = compute_causal_baseline_1d(y_mut, corpus_n, valid, p0, n_bar, window=14, kappa=3.0)

        # Day 0..20 inclusive must be bit-for-bit identical (day 20's baseline uses only <= 19)
        np.testing.assert_array_equal(lam_orig[:21], lam_mut[:21])
        # Outage day 10 must be NaN
        self.assertTrue(np.isnan(lam_orig[10]))

    def test_02_strict_causality_2d_matches_1d(self) -> None:
        """2D vectorized baseline must match 1D implementation and have zero future leakage."""
        T = 30
        rng = np.random.default_rng(7)
        Y = rng.poisson(1.5, size=(3, T)).astype(np.float32)
        corpus_n = np.linspace(200.0, 600.0, T)
        valid = np.ones(T, dtype=bool)
        valid[12] = False
        p0, n_bar = compute_corpus_cold_start_prior(corpus_n, np.full(T, 120.0), valid, window=14)

        vs2, lam2 = compute_causal_baseline_2d(Y, corpus_n, valid, p0, n_bar, window=14, kappa=3.0)
        for i in range(3):
            vs1, lam1 = compute_causal_baseline_1d(Y[i], corpus_n, valid, p0, n_bar, window=14, kappa=3.0)
            np.testing.assert_allclose(vs2[i], vs1, rtol=1e-5, atol=1e-6, equal_nan=True)
            np.testing.assert_allclose(lam2[i], lam1, rtol=1e-5, atol=1e-6, equal_nan=True)

    def test_03_live_phase4_panels_integrity(self) -> None:
        paths = get_paths()
        self.assertTrue(paths["corpus_daily_ts"].exists())
        self.assertTrue(paths["event_daily_ts"].exists())
        self.assertTrue(paths["term_entity_daily_ts"].exists())

        corpus = pd.read_parquet(paths["corpus_daily_ts"])
        self.assertListEqual(list(corpus.columns), REQUIRED_CORPUS_TS_COLS)
        self.assertEqual(len(corpus), 1407)
        # Continuous calendar check
        diffs = pd.to_datetime(corpus["date"]).diff().dropna()
        self.assertTrue(bool((diffs == pd.Timedelta(days=1)).all()))

        ev_ts = pd.read_parquet(paths["event_daily_ts"])
        self.assertListEqual(list(ev_ts.columns), REQUIRED_EVENT_TS_COLS)
        self.assertEqual(int(ev_ts.duplicated(subset=["event_id", "date"]).sum()), 0)

        # Invalid days M(t) == 0 MUST have NaN article_count, volume_share, expected_baseline
        inv_ev = ev_ts[~ev_ts["is_valid_corpus_day"]]
        if len(inv_ev) > 0:
            self.assertTrue(bool(inv_ev["article_count"].isna().all()))
            self.assertTrue(bool(inv_ev["volume_share"].isna().all()))
            self.assertTrue(bool(inv_ev["expected_baseline"].isna().all()))

        # Valid days M(t) == 1 MUST have finite non-negative article_count & positive expected_baseline
        val_ev = ev_ts[ev_ts["is_valid_corpus_day"]]
        self.assertTrue(bool(val_ev["article_count"].notna().all()))
        self.assertTrue(bool((val_ev["article_count"] >= 0).all()))
        self.assertTrue(bool((val_ev["expected_baseline"] > 0).all()))
        # Zero-filled days must exist (canonical regular grid)
        self.assertGreater(int((val_ev["article_count"] == 0).sum()), 100000)

        # Term panel schema & masked NaN check (sample check on parquet columns)
        term_sample = pd.read_parquet(
            paths["term_entity_daily_ts"],
            columns=REQUIRED_TERM_TS_COLS,
        )
        self.assertListEqual(list(term_sample.columns), REQUIRED_TERM_TS_COLS)
        self.assertEqual(len(term_sample) % 1407, 0)
        inv_t = term_sample[~term_sample["is_valid_corpus_day"]]
        self.assertTrue(bool(inv_t["article_count"].isna().all()))
        self.assertTrue(bool(inv_t["expected_baseline"].isna().all()))

        # Verify both Phase 4 figures exist
        self.assertTrue((paths["p4_timeseries_figures"] / "fig1_phase4_corpus_and_event_scale.png").exists())
        self.assertTrue((paths["p4_timeseries_figures"] / "fig2_phase4_canonical_event_examples.png").exists())


if __name__ == "__main__":
    unittest.main()
