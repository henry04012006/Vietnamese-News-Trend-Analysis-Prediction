"""Regressions for causal alarms and incomplete human evaluation."""
import unittest

import numpy as np
import pandas as pd

from vn_news_trends.evaluation.precision_at_k import evaluate_human_precision_sheet
from vn_news_trends.trends.kleinberg import kleinberg_2state_1d, kleinberg_2state_2d
from vn_news_trends.trends.episode_segmenter import segment_burst_episodes_1d


class TestPipelineRegressions(unittest.TestCase):
    def test_online_alarm_does_not_depend_on_future_horizon(self):
        y = np.array([1., 1., 1., 4., 6., 1., 10., 1.])
        lam = np.ones(len(y))
        valid = np.ones(len(y), dtype=bool)
        _, short, _ = kleinberg_2state_1d(y, lam, valid)
        long_y = np.r_[y, np.zeros(100)]
        _, long, _ = kleinberg_2state_1d(long_y, np.ones(len(long_y)), np.ones(len(long_y), bool))
        np.testing.assert_array_equal(short, long[:len(y)])
        _, matrix, _ = kleinberg_2state_2d(y[None, :], lam[None, :], valid)
        np.testing.assert_array_equal(short, matrix[0])

    def test_missing_online_alarm_is_not_replaced_by_peak(self):
        x = np.array([1., 8., 1.])
        episodes = segment_burst_episodes_1d(
            np.array(['2026-01-01', '2026-01-02', '2026-01-03']),
            x, x / 100, x, x, x, x, np.zeros(3, dtype=int),
            np.array([False, True, False]), np.full(3, 2), np.ones(3, bool),
        )
        self.assertIsNone(episodes[0]['online_onset_date'])

    def test_partial_top_k_has_no_official_precision(self):
        frame = pd.DataFrame({'sample_order':range(100), 'sample_pool':['top_100']*100,
                              'year':[2026]*100, 'label_primary':[1]*10+['']*90,
                              'label_secondary':['']*100})
        result = evaluate_human_precision_sheet(frame)
        self.assertIsNone(result['precision_at_k']['P@100']['precision'])
        self.assertEqual(result['precision_at_k']['P@100']['evaluated'], 10)


if __name__ == '__main__':
    unittest.main()
