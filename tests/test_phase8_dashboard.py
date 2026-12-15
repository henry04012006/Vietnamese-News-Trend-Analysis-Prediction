"""Unit & Headless AppTest Smoke Tests for Phase 8 Streamlit + Plotly Dashboard."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from dashboard.data_loader import (
    filter_trend_catalog,
    get_daily_online_replay_alerts,
    get_event_articles_and_sources,
    load_dashboard_bundle,
)


class TestPhase8Dashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.bundle = load_dashboard_bundle()

    def test_01_bundle_and_catalog_filters(self) -> None:
        cat = self.bundle["catalog"]
        self.assertGreater(len(cat), 1000)

        ev_only = filter_trend_catalog(cat, branch="event", confirmed_only=True)
        self.assertGreater(len(ev_only), 500)
        self.assertTrue(bool((ev_only["branch"] == "event").all()))
        self.assertTrue(bool(ev_only["cross_branch_confirmed"].all()))

        q_res = filter_trend_catalog(cat, branch="event", query="lớp 10")
        self.assertGreaterEqual(len(q_res), 4)

    def test_02_event_articles_and_daily_online_replay(self) -> None:
        top_eid = str(
            filter_trend_catalog(self.bundle["catalog"], branch="event").iloc[0]["object_id"]
        )
        src_daily, arts = get_event_articles_and_sources(top_eid, self.bundle["paths"])
        self.assertGreater(len(src_daily), 0)
        self.assertGreater(len(arts), 5)
        self.assertIn("title", arts.columns)

        # Daily online replay on peak day of Ho Chi Minh City Grade 10 exam (2026-06-01)
        alerts = get_daily_online_replay_alerts(
            self.bundle["bursts_event"], self.bundle["catalog"], "2026-06-01"
        )
        self.assertGreater(len(alerts), 0)
        self.assertTrue(bool((alerts["date"] == "2026-06-01").all()))

    def test_03_streamlit_app_headless_render_no_exceptions(self) -> None:
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_file(str(PROJECT_ROOT / "dashboard" / "app.py"), default_timeout=30)
        at.run()
        self.assertEqual(len(at.exception), 0, f"Dashboard raised exceptions: {at.exception}")
        self.assertGreater(len(at.tabs), 0)


if __name__ == "__main__":
    unittest.main()
