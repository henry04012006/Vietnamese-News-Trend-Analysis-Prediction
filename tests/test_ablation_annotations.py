import copy
from datetime import datetime
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd
from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import ablation_annotations as ann
import ablation_evaluate as ev
import run_ablation as runner


class AnnotationTest(unittest.TestCase):
    def xlsx(self, target, issue=None):
        wb = Workbook()
        ws = wb.active
        row = {k: '' for k in sorted(ann.REQUIRED)}
        row.update(event_id='E1', trend_id='not-a-key', sample_pool='top_025', sample_order=1.0,
                   year=2026.0, event_name="Example", duration_days=1, total_burst_articles=3,
                   peak_daily_articles=3, n_sources=2, burst_weight=27070.0,
                   label_primary=0.0, label_secondary=None)
        row.update({k: datetime(2026, 7, 1) for k in ann.DATES})
        ws.append(list(row))
        ws.append(list(row.values()))
        ws.cell(2, list(row).index('burst_weight') + 1).number_format = '#,##0'
        if issue == 'partial':
            ws.cell(5, list(row).index('label_primary') + 1, 1)
        if issue == 'duplicate':
            ws.append(list(row.values()))
        ws.cell(12, 1).number_format = '0'
        wb.save(target)

    def test_xlsx_blank_rows_numeric_zero_and_dates(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'synthetic.xlsx'
            self.xlsx(target)
            labels, meta = ann.load_workbook(target)
            r = labels.iloc[0]
            self.assertEqual((len(labels), meta['blank_rows_skipped']), (1, 10))
            self.assertEqual((r.onset_date, r.label_primary, r.label_secondary, r.sample_order), ('2026-07-01', '0', '', '1'))
            self.assertEqual((r.burst_weight, r.weight_dot_grouped), ('27070', '27.07'))

    def test_duplicate_and_partial_inputs_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'synthetic.xlsx'
            for issue, message in [('partial', 'Partially filled'), ('duplicate', 'Duplicate')]:
                self.xlsx(f, issue)
                with self.assertRaisesRegex(ValueError, message):
                    ann.load_workbook(f)

    def test_judgments(self):
        r = {'label_primary': '1', 'label_secondary': '0'}
        self.assertEqual(ann.judgment(r), (None, 'disagreement'))
        self.assertEqual(ann.judgment(dict(r, label_final='0')), (0, 'adjudicated'))
        self.assertEqual(ann.judgment(dict(r, label_secondary='CHUA_RO')), (None, 'unclear'))
        self.assertEqual(ann.judgment(dict(r, label_primary='')), (None, 'missing_primary'))
        self.assertEqual(ann.judgment(dict(r, label_secondary='')), (1, 'primary'))

    def test_supplemental_rechecks_display_and_manifest(self):
        key = ['E1', '2026-01-01', '2026-01-02']
        fields = ['example', *key[1:], '4 articles', 'title | URL']
        evidence = ann.digest([key, fields])
        expected = {'schema_version': 2, 'batch_id': 'batch', 'dependencies_sha256': {'articles_clean': 'fixed'},
                    'items': {'review': {'key': key, 'evidence_sha256': evidence}}}
        frame = pd.DataFrame([['batch', 'review', evidence, *fields, '1.0', '']], columns=ev.BATCH_COLUMNS)
        self.assertEqual(ev.import_supplemental(frame, copy.deepcopy(expected), expected), {'review': '1'})
        edited = copy.deepcopy(expected)
        edited['dependencies_sha256']['articles_clean'] = 'changed'
        with self.assertRaisesRegex(ValueError, 'Unverified'):
            ev.import_supplemental(frame, edited, expected)
        frame.loc[0, 'article_titles_and_urls'] = 'different evidence'
        with self.assertRaisesRegex(ValueError, 'displayed evidence'):
            ev.import_supplemental(frame, expected, expected)
        with self.assertRaisesRegex(ValueError, 'Unverified'):
            ev.import_supplemental(frame, {}, expected)

    def test_evaluate_only_calls_neither_detector_nor_live_resolver(self):
        args = ['run_ablation.py', '--run-id', 'old', '--evaluate-only', '--evaluation-out', 'new']
        with patch.object(sys, 'argv', args), patch.object(runner, 'paths_for'), \
                patch.object(runner, 'detect') as detect, patch.object(runner, 'resolve') as resolve, \
                patch.object(runner, 'load_yaml_config') as config, patch.object(ev, 'evaluate') as evaluate, \
                patch.object(runner, 'require_space'):
            runner.main()
            detect.assert_not_called()
            resolve.assert_not_called()
            config.assert_not_called()
            evaluate.assert_called_once()


if __name__ == '__main__':
    unittest.main()