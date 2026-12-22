"""Unit tests for Phase 5 Negative Binomial (NB2) Surprise Detector."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from vn_news_trends.trends.catalog_builder import detect_event_branch_trends
from vn_news_trends.trends.definition import TrendDefinitionParams
from vn_news_trends.trends.negbin_surprise import fit_nb2_dispersion, negbin_surprise_score
from vn_news_trends.trends.poisson_surprise import poisson_surprise_score


class TestPhase5NegBinDetector(unittest.TestCase):
    def test_01_reduces_to_poisson_at_zero_dispersion(self) -> None:
        y = np.array([0.0, 1.0, 5.0, 12.0, 30.0, np.nan], dtype=np.float32)
        lam = np.array([0.5, 0.5, 1.0, 2.0, 3.0, 1.0], dtype=np.float32)
        valid = np.array([True, True, True, True, True, False])

        s_pois = poisson_surprise_score(y, lam, valid)
        s_nb0 = negbin_surprise_score(y, lam, valid, dispersion_alpha=0.0)
        np.testing.assert_allclose(s_nb0[:5], s_pois[:5], rtol=1e-5, atol=1e-5)
        self.assertTrue(np.isnan(s_nb0[5]))

        # Very small dispersion approaches Poisson closely
        s_nb_tiny = negbin_surprise_score(y, lam, valid, dispersion_alpha=1e-5)
        np.testing.assert_allclose(s_nb_tiny[:5], s_pois[:5], rtol=1e-2, atol=1e-2)

    def test_02_monotonic_conservativeness_and_extreme_spike_stability(self) -> None:
        y = np.array([15.0, 50.0, 500.0], dtype=np.float32)
        lam = np.array([2.0, 3.0, 1.0], dtype=np.float32)
        valid = np.ones(3, dtype=bool)

        s_pois = poisson_surprise_score(y, lam, valid)
        s_nb1 = negbin_surprise_score(y, lam, valid, dispersion_alpha=0.16)
        s_nb2 = negbin_surprise_score(y, lam, valid, dispersion_alpha=0.50)

        self.assertTrue(np.all(np.isfinite(s_nb1)))
        self.assertTrue(np.all(np.isfinite(s_nb2)))
        self.assertTrue(bool((s_pois >= s_nb1).all()))
        self.assertTrue(bool((s_nb1 >= s_nb2).all()))

    def test_03_fit_nb2_dispersion_recovers_synthetic_overdispersion(self) -> None:
        rng = np.random.default_rng(42)
        n = 20000
        mu = rng.uniform(0.5, 5.0, size=n)
        true_alpha = 0.25
        r = 1.0 / true_alpha
        p = r / (r + mu)
        y = rng.negative_binomial(r, p).astype(np.float64)
        valid = np.ones(n, dtype=bool)

        fit = fit_nb2_dispersion(y, mu, valid)
        self.assertAlmostEqual(fit["alpha_mle"], true_alpha, delta=0.04)
        self.assertGreater(fit["lrt_stat_2dll"], 100.0)

    def test_04_event_branch_negbin_is_controlled_subset_of_poisson(self) -> None:
        dates = [f"2026-06-{d:02d}" for d in range(1, 21)]
        y = np.full(20, 2.0, dtype=np.float32)
        y[8] = 16.0  # Moderate spike over baseline 2.0
        y[14] = 40.0  # Strong spike over baseline 2.0
        df_corpus = pd.DataFrame({
            "date": dates,
            "cold_start_prior_p0": np.full(20, 0.002),
            "is_valid_corpus_day": np.ones(20, dtype=bool),
        })
        df_event_ts = pd.DataFrame({
            "event_id": ["E_SYNTH"] * 20,
            "date": dates,
            "article_count": y,
            "expected_baseline": np.full(20, 2.0, dtype=np.float32),
            "volume_share": y / 500.0,
            "is_valid_corpus_day": np.ones(20, dtype=bool),
            "cumulative_sources": np.full(20, 3, dtype=np.int16),
        })
        df_meta = pd.DataFrame({"event_id": ["E_SYNTH"], "name": ["Synthetic Event"], "category": ["Thời sự"]})

        p_pois = TrendDefinitionParams(detector="poisson")
        p_nb = TrendDefinitionParams(detector="negbin", negbin_dispersion_alpha=0.25)

        b_pois, _ = detect_event_branch_trends(df_event_ts, df_corpus, df_meta, p_pois)
        b_nb, _ = detect_event_branch_trends(df_event_ts, df_corpus, df_meta, p_nb)

        self.assertIn("negbin_surprise", b_nb.columns)
        self.assertIn("poisson_surprise", b_nb.columns)
        # NB burst days must be a subset of Poisson burst days
        self.assertTrue(bool((b_nb["is_burst_day"] <= b_pois["is_burst_day"]).all()))
        # Strong spike (day 14) must still be detected by NB
        self.assertTrue(bool(b_nb.loc[14, "is_burst_day"]))


if __name__ == "__main__":
    unittest.main()
