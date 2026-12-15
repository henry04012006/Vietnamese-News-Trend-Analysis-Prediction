"""Unit & Integration Tests for Phase 7: Unsupervised Evaluation & Human Precision@K."""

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

from vn_news_trends.config import get_paths, load_yaml_config
from vn_news_trends.evaluation.precision_at_k import (
    evaluate_human_precision_sheet,
    wilson_ci_95,
)
from vn_news_trends.evaluation.sample_for_human import SAMPLE_CSV_COLS


class TestPhase7Evaluation(unittest.TestCase):
    def test_01_human_precision_at_k_and_iaa_parser(self) -> None:
        """Verify Precision@25/50/100, Wilson CI, and Cohen's Kappa on synthetic filled sheet."""
        n = 110
        pools = (
            ["top_025"] * 25
            + ["top_050"] * 25
            + ["top_100"] * 50
            + ["stratified_2025"] * 10
        )
        rng = np.random.default_rng(7)
        prim = [1] * 24 + [0] + [1] * 23 + [0] * 2 + [1] * 43 + [0] * 7 + [1] * 8 + [0] * 2
        sec = [""] * n
        # Dual-annotate 20 rows with 90% agreement
        for idx in range(0, 100, 5):
            sec[idx] = prim[idx] if idx not in (5, 55) else (1 - prim[idx])

        df = pd.DataFrame({
            "sample_order": np.arange(1, n + 1),
            "sample_pool": pools,
            "year": [2026] * 100 + [2025] * 10,
            "label_primary": prim,
            "label_secondary": sec,
        })

        res = evaluate_human_precision_sheet(df)
        self.assertEqual(res["status"], "partially_annotated")
        # Conflicting independent labels require adjudication before official Precision@K.
        self.assertIsNone(res["precision_at_k"]["P@100"]["precision"])
        self.assertEqual(res["unresolved_disagreements"], 2)
        df['label_final'] = prim
        adjudicated = evaluate_human_precision_sheet(df)
        self.assertEqual(adjudicated["status"], "complete")
        self.assertAlmostEqual(adjudicated["precision_at_k"]["P@25"]["precision"], 24 / 25, places=4)
        self.assertAlmostEqual(adjudicated["precision_at_k"]["P@50"]["precision"], 47 / 50, places=4)
        self.assertAlmostEqual(adjudicated["precision_at_k"]["P@100"]["precision"], 90 / 100, places=4)
        self.assertEqual(res["inter_annotator_agreement"]["dual_evaluated_rows"], 20)
        self.assertAlmostEqual(res["inter_annotator_agreement"]["raw_agreement_pct"], 90.0, places=2)

        lo, hi = wilson_ci_95(90, 100)
        self.assertTrue(0.80 < lo < 0.90 < hi < 0.96)

    def test_02_live_phase7_outputs_and_sample_sheet(self) -> None:
        paths = get_paths()
        sample_csv = paths["annotations_dir"] / "trend_precision_samples" / "phase7_trend_precision_160.csv"
        summary_json = paths["interim_dir"] / "phase7_evaluation_summary.json"

        self.assertTrue(sample_csv.exists())
        self.assertTrue(summary_json.exists())

        df = pd.read_csv(sample_csv)
        self.assertListEqual(list(df.columns), SAMPLE_CSV_COLS)
        self.assertEqual(len(df), 160)
        self.assertEqual(int(df["trend_id"].duplicated().sum()), 0)

        # Verify Top-100 + 15/year stratified (4 * 15 = 60)
        self.assertEqual(int((df["sample_pool"] == "top_025").sum()), 25)
        self.assertEqual(int((df["sample_pool"] == "top_050").sum()), 25)
        self.assertEqual(int((df["sample_pool"] == "top_100").sum()), 50)
        for yr in (2023, 2024, 2025, 2026):
            self.assertEqual(int((df["sample_pool"] == f"stratified_{yr}").sum()), 15)

        # Every sampled trend must include representative article titles for human review
        self.assertTrue(bool((df["sample_article_titles"].fillna("").str.len() > 20).all()))
        # Configured annotator assignment & 20% secondary overlap (32 rows)
        self.assertEqual(set(df["primary_annotator"].unique()), set(load_yaml_config("evaluation")["human_precision"]["annotators"]))
        n_dual = int((df["secondary_annotator"].fillna("") != "").sum())
        self.assertEqual(n_dual, 32)

        with open(summary_json, "r", encoding="utf-8") as f:
            summary = json.load(f)
        self.assertEqual(len(summary["pillar_4_quarterly_rolling_origin"]), 16)
        latency = summary["pillar_5_online_detection_latency"]
        self.assertTrue(0.0 <= latency["detected_on_or_before_peak_pct"] <= 100.0)
        self.assertEqual(latency["online_detected_trends"] + latency["online_not_detected_trends"], latency["n_event_trends"])
        self.assertTrue((paths["p7_eval_figures"] / "fig1_phase7_quarterly_rolling_and_sensitivity.png").exists())
        self.assertTrue((paths["p7_eval_figures"] / "fig2_phase7_online_latency_and_archetype_agreement.png").exists())


if __name__ == "__main__":
    unittest.main()
