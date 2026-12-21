"""Focused Phase 3B tests without downloading a model."""

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vn_news_trends.events import reranker


class TestReranker(unittest.TestCase):
    def test_candidates_only_use_earlier_active_events(self):
        # Keep the saved event, deduplicate alternatives, and enforce both age limits.
        frame = pd.DataFrame([
            ("old", 1, "X", "tin mới"),
            ("stale", 13, "Y", "tin mới"),
            ("saved", 14, "A", "khác"),
            ("match", 15, "B", "tin mới"),
            ("recent", 16, "B", "tin"),
            ("expired", 16, "X", "tin mới"),
            ("routine", 16, "", "tin mới"),
            ("query", 17, "Q", "tin mới"),
            ("same", 17, "C", "tin mới"),
            ("later", 18, "D", "tin mới"),
        ], columns=["article_id", "day", "event_id", "title"])
        frame["published_at"] = pd.to_datetime(frame.day, unit="D")
        frame["decision"] = "new"
        frame.loc[7, ["decision", "best_candidate"]] = ["uncertain", "A"]

        pairs = reranker.candidates(frame, {"query"}, max_gap_days=3,
                                    max_event_days=14, top_k=3)

        self.assertEqual(list(pairs.itertuples(index=False, name=None)),
                         [("query", "A", "saved"), ("query", "B", "match")])

    def test_assign_only_uncertain_above_cutoff(self):
        # A tie at the threshold favors the first candidate. Low or absent scores keep the baseline.
        frame = pd.DataFrame({
            "article_id": list("abcdef"),
            "decision": ["uncertain"] * 4 + ["match", "new"],
            "event_id": list("ABCDEF"),
        })
        scores = pd.DataFrame([
            ("a", "E", 0.1), ("a", "F", 0.8), ("b", "F", 0.49),
            ("c", "E", 0.5), ("c", "F", 0.5), ("e", "F", 0.9),
        ], columns=["article_id", "candidate", "score"])

        result = reranker.assign(frame, scores, cutoff=0.5)

        self.assertEqual(result.event_id.tolist(), list("FBEDEF"))
        self.assertEqual(frame.event_id.tolist(), list("ABCDEF"))

    def test_audit_counts_missed_and_incorrect_links_with_blank_ids(self):
        # Missing assignments are independent singletons, even if both are blank.
        sample = pd.DataFrame({
            "sample_id": list("abcde"),
            "gold_cluster_id": list("AABCD"),
            "event_id": ["X", "Y", "X", "", None],
        })

        scores, errors = reranker.audit(sample)

        self.assertEqual(scores["predicted_clusters"], 4)
        self.assertEqual(scores["pairwise_f1"], 0.0)
        self.assertAlmostEqual(scores["bcubed_f1"], 0.8)
        self.assertEqual(errors, {"false_merge": [("a", "c")], "false_split": [("a", "b")]})
