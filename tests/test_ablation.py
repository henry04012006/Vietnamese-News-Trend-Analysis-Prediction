import unittest

import numpy as np

from vn_news_trends.trends.definition import TrendDefinitionParams, evaluate_burst_day_criteria
from vn_news_trends.trends.episode_segmenter import segment_burst_episodes_1d


class AblationTest(unittest.TestCase):
    def test_omission_is_local_and_mask_and_count_stay(self):
        # Exactly one failed predicate per row, with a positive control at the end.
        gates = {"poisson": 3, "kleinberg": 4, "lift": 2, "volume_share": 1, "multisource": 5}
        args = [np.full(8, value) for value in (3, .01, 3., 4., 1, 2, True)]
        for row, col in enumerate(gates.values()):
            args[col][row] = 0
        args[0][5] = 2
        args[6][6] = False
        p = TrendDefinitionParams(alpha=.001, min_daily_articles=3, min_lift_ratio=2.5,
                                  min_daily_volume_share=.0075, min_event_sources=2)
        self.assertEqual(np.flatnonzero(evaluate_burst_day_criteria(*args, p)).tolist(), [7])
        for row, gate in enumerate(gates):
            with self.subTest(gate=gate):
                self.assertEqual(np.flatnonzero(evaluate_burst_day_criteria(*args, p, omit_gate=gate)).tolist(), [row, 7])
        with self.assertRaises(ValueError):
            evaluate_burst_day_criteria(*args, p, omit_gate="coverage")

    def test_gap_bridge_valid_quiet_masked_and_adjacent(self):
        dates = np.arange('2026-01-01', '2026-01-07', dtype='datetime64[D]')
        burst = np.array([1, 0, 1, 0, 1, 1], dtype=bool)
        valid = np.array([1, 1, 1, 0, 1, 1], dtype=bool)
        ones = np.ones(len(dates))
        args = (dates, *([ones] * 7), burst, ones, valid)
        seg = lambda **kw: [e["duration_days"] for e in segment_burst_episodes_1d(*args, **kw)]
        self.assertEqual(seg(max_bridge_gap_days=1), [6])
        self.assertEqual(seg(max_bridge_gap_days=0), [1, 4])
        self.assertEqual(seg(bridge_gaps=False), [1, 1, 2])
        sparse = (dates[[0, 2]], *([ones[:2]] * 7), burst[[0, 2]], ones[:2], valid[[0, 2]])
        self.assertEqual(len(segment_burst_episodes_1d(*sparse, bridge_gaps=False)), 2)

    def test_two_valid_quiet_days_split(self):
        dates = np.arange('2026-01-01', '2026-01-05', dtype='datetime64[D]')
        ones = np.ones(4)
        result = segment_burst_episodes_1d(dates, *([ones] * 7), np.array([1, 0, 0, 1], dtype=bool),
                                           ones, ones.astype(bool), max_bridge_gap_days=1)
        self.assertEqual([(r['duration_days'], r['active_burst_days']) for r in result], [(1, 1), (1, 1)])