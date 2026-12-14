"""Unit & Integration Tests for Phase 3 Branch A (Lexical & Entity Stream) & B-Cubed Eval."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from vn_news_trends.config import get_paths, load_yaml_config
from vn_news_trends.events.clustering_eval import bcubed_scores, pairwise_scores
from vn_news_trends.events.lexical_entity_stream import (
    REQUIRED_ARTICLE_TERMS_COLS,
    REQUIRED_TERM_VOCAB_COLS,
    normalize_term,
)


class TestPhase3BranchAAndEval(unittest.TestCase):
    def test_01_normalize_term(self) -> None:
        self.assertEqual(normalize_term("  Bão   Bualoi! "), "bão bualoi")
        self.assertEqual(normalize_term("TP.HCM"), "tp.hcm")

    def test_02_bcubed_and_pairwise_exact(self) -> None:
        gold = ["E1", "E1", "E2", "E2", "E3"]
        pred_perfect = ["C1", "C1", "C2", "C2", "C3"]
        b3 = bcubed_scores(gold, pred_perfect)
        pw = pairwise_scores(gold, pred_perfect)
        self.assertEqual(b3["bcubed_f1"], 1.0)
        self.assertEqual(pw["pairwise_f1"], 1.0)

        # Over-merging E1 and E2 into one cluster reduces precision while recall stays 1.0
        pred_merged = ["C1", "C1", "C1", "C1", "C3"]
        b3_m = bcubed_scores(gold, pred_merged)
        self.assertEqual(b3_m["bcubed_recall"], 1.0)
        self.assertLess(b3_m["bcubed_precision"], 1.0)

    def test_03_live_branch_a_outputs(self) -> None:
        paths = get_paths()
        cfg = load_yaml_config("clustering")["branch_a_lexical_entity"]

        self.assertTrue(paths["article_terms"].exists())
        self.assertTrue(paths["term_vocab"].exists())
        self.assertTrue(paths["branch_a_summary"].exists())

        terms = pd.read_parquet(paths["article_terms"])
        vocab = pd.read_parquet(paths["term_vocab"])
        routine = pd.read_parquet(paths["article_routine_flags"])

        self.assertListEqual(list(terms.columns), REQUIRED_ARTICLE_TERMS_COLS)
        self.assertListEqual(list(vocab.columns), REQUIRED_TERM_VOCAB_COLS)

        # Primary key uniqueness
        self.assertEqual(int(terms.duplicated(subset=["article_id", "term", "term_type"]).sum()), 0)
        self.assertEqual(int(vocab.duplicated(subset=["term", "term_type"]).sum()), 0)

        # Zero routine articles may leak into article_terms
        routine_ids = set(routine.loc[routine["is_routine"], "article_id"])
        leaked = int(terms["article_id"].isin(routine_ids).sum())
        self.assertEqual(leaked, 0, f"Found {leaked} routine articles in article_terms")

        # Stop-entities and frequency bounds strictly respected
        stop_set = {normalize_term(s) for s in cfg["stop_entities"]}
        self.assertFalse(bool(vocab["term"].isin(stop_set).any()))
        self.assertTrue(bool((vocab["doc_freq"] >= cfg["min_doc_freq"]).all()))
        self.assertTrue(bool((vocab["doc_freq_ratio"] <= cfg["max_doc_freq_ratio"] + 1e-6).all()))

        with open(paths["branch_a_summary"], "r", encoding="utf-8") as f:
            summary = json.load(f)
        self.assertGreater(summary["unique_entities_kept"], 500)
        self.assertGreater(summary["unique_keyphrases_kept"], 500)


if __name__ == "__main__":
    unittest.main()
