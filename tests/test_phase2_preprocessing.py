"""Unit & Integration Tests for Phase 2: Coverage Mask & Extended Periodic Filter."""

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
from vn_news_trends.preprocessing.coverage_mask import (
    REQUIRED_COVERAGE_MASK_COLS,
    build_coverage_mask,
)
from vn_news_trends.preprocessing.periodic_filter import (
    REQUIRED_ROUTINE_FLAG_COLS,
    build_periodic_routine_flags,
)


class TestPhase2Preprocessing(unittest.TestCase):
    def test_01_synthetic_coverage_mask_continuous_and_outage(self) -> None:
        cfg = load_yaml_config("preprocessing")
        # 20-day series with 1 missing calendar day and 1 Tuoi Tre outage day
        dates = pd.date_range("2026-05-01", "2026-05-20", freq="D")
        df_cov = pd.DataFrame({
            "date": dates.strftime("%Y-%m-%d"),
            "Thanh Niên": [200] * 20,
            "Tuổi Trẻ": [200] * 20,
            "VietnamNet": [200] * 20,
        })
        # Drop May 5 entirely from input and zero out Tuoi Tre on May 14
        df_cov = df_cov[df_cov["date"] != "2026-05-05"].copy()
        df_cov.loc[df_cov["date"] == "2026-05-14", "Tuổi Trẻ"] = 0

        mask = build_coverage_mask(df_cov, cfg)
        self.assertEqual(len(mask), 20)
        self.assertListEqual(list(mask.columns), REQUIRED_COVERAGE_MASK_COLS)
        # Missing date 2026-05-05 must be present and masked invalid
        row_05 = mask[mask["date"] == "2026-05-05"].iloc[0]
        self.assertFalse(bool(row_05["is_valid_corpus_day"]))
        # Outage date 2026-05-14 must be masked invalid
        row_14 = mask[mask["date"] == "2026-05-14"].iloc[0]
        self.assertFalse(bool(row_14["mask_tuoitre"]))
        self.assertFalse(bool(row_14["is_valid_corpus_day"]))
        # Normal date 2026-05-02 must be valid
        row_02 = mask[mask["date"] == "2026-05-02"].iloc[0]
        self.assertTrue(bool(row_02["is_valid_corpus_day"]))

    def test_02_synthetic_periodic_filter(self) -> None:
        cfg = load_yaml_config("preprocessing")
        df_a = pd.DataFrame({
            "article_id": ["a1", "a2", "a3", "a4"],
            "title": [
                "Giá vàng hôm nay 12/5 tăng mạnh",
                "Dự báo thời tiết hôm nay 12/5: Bắc Bộ có mưa",
                "Bão Bualoi đổ bộ miền Trung gây mưa lớn",
                "Kết quả xổ số miền Bắc hôm nay",
            ],
        })
        df_e = pd.DataFrame({
            "article_id": ["a1", "a2", "a3", "a4"],
            "decision": ["routine", "new", "match", "new"],
        })
        flags = build_periodic_routine_flags(df_a, df_e, cfg)
        self.assertListEqual(list(flags.columns), REQUIRED_ROUTINE_FLAG_COLS)
        self.assertTrue(bool(flags.loc[flags["article_id"] == "a1", "is_routine"].iloc[0]))
        self.assertTrue(bool(flags.loc[flags["article_id"] == "a2", "is_routine_v2"].iloc[0]))
        self.assertFalse(bool(flags.loc[flags["article_id"] == "a3", "is_routine"].iloc[0]))
        self.assertTrue(bool(flags.loc[flags["article_id"] == "a4", "is_routine_v2"].iloc[0]))

    def test_03_live_phase2_artifacts(self) -> None:
        paths = get_paths()
        self.assertTrue(paths["coverage_mask"].exists())
        self.assertTrue(paths["article_routine_flags"].exists())
        self.assertTrue(paths["raw_audit_summary"].exists())

        mask = pd.read_parquet(paths["coverage_mask"])
        self.assertEqual(len(mask), 1407)
        self.assertEqual(int(mask["date"].duplicated().sum()), 0)
        # Verify strictly continuous calendar (diff == 1 day everywhere)
        dt = pd.to_datetime(mask["date"])
        self.assertTrue(bool((dt.diff().dropna() == pd.Timedelta(days=1)).all()))
        # Tuoi Tre outage 2026-05-13..15 & partial day 2026-11-07 must be invalid
        for bad_d in ["2026-05-13", "2026-05-14", "2026-05-15", "2026-11-07"]:
            row = mask[mask["date"] == bad_d].iloc[0]
            self.assertFalse(bool(row["is_valid_corpus_day"]), f"{bad_d} should be masked")

        routine = pd.read_parquet(paths["article_routine_flags"])
        self.assertEqual(len(routine), 463995)
        self.assertEqual(int(routine["article_id"].duplicated().sum()), 0)
        self.assertGreater(int(routine["is_routine"].sum()), int(routine["is_routine_v1"].sum()))

        with open(paths["raw_audit_summary"], "r", encoding="utf-8") as f:
            summary = json.load(f)
        self.assertGreater(summary["corpus_expansion_2026_vs_2023"], 3.0)


if __name__ == "__main__":
    unittest.main()
