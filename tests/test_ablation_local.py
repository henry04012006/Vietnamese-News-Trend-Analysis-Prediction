import copy
from dataclasses import asdict
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd
from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import ablation_annotations as ann
import ablation_evaluate as ev
import run_ablation as runner
from ablation_paths import output_log, output_path
from relocate_ablation import relocate


class LocalAblationTest(unittest.TestCase):
    def setUp(self):
        runs_root = ROOT / 'results/ablation'
        runs_root.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=runs_root)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_output_path_and_log(self):
        self.assertEqual(output_path('results/ablation/local', 'output'), ROOT / 'results/ablation/local')
        for outside in (ROOT.parent / 'not-an-output', Path('../not-an-output')):
            with self.assertRaisesRegex(ValueError, 'inside the project'):
                output_path(outside, 'output')
            with self.assertRaisesRegex(ValueError, '--log'):
                with output_log(outside):
                    self.fail('unsafe log opened')
        logfile = self.root / 'logs/test.log'
        with output_log(logfile):
            print('fixture log')
        self.assertEqual(logfile.read_text().strip(), 'fixture log')

    def test_link_escape(self):
        link = self.root / 'escape'
        try:
            link.symlink_to(ROOT.parent, target_is_directory=True)
        except OSError:
            if sys.platform != 'win32':
                self.skipTest('directory symlink unavailable')
            cmd = subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(link), str(ROOT.parent)],
                                 capture_output=True, check=False)
            if cmd.returncode:
                self.skipTest('directory symlink and junction unavailable')
        try:
            with self.assertRaisesRegex(ValueError, 'inside the project'):
                output_path(link / 'no-output', '--analysis-out')
        finally:
            link.unlink() if link.is_symlink() else link.rmdir()

    def test_relocation_preserves_bytes_and_refuses_conflict(self):
        origin = self.root / 'historical'
        item = origin / 'phase7-verified/evaluation_manifest.json'
        item.parent.mkdir(parents=True)
        item.write_bytes(b'{"path":"historical location"}\r\n')
        dest = self.root / 'destination'
        manifest = dest / 'logs/relocation.json'
        relocate(origin, dest, manifest)
        copy_path = dest / 'evaluations/phase7-verified/evaluation_manifest.json'
        record = runner.read(manifest)['entries'][0]['files'][0]
        self.assertEqual(runner.sha(item), runner.sha(copy_path))
        self.assertEqual(record['source_sha256'], record['destination_sha256'])
        copy_path.write_text('do not overwrite')
        with self.assertRaisesRegex(ValueError, 'overwrite'):
            relocate(origin, dest, dest / 'logs/conflict.json')
        self.assertEqual(copy_path.read_text(), 'do not overwrite')

    def test_supplemental_validation(self):
        key = ['E1', '2025-01-01', '2025-01-01']
        fields = ['episode', *key[1:], '4 articles', 'title | URL']
        digest = ann.digest([key, fields])
        spec = {'schema_version': 2, 'batch_id': 'issued', 'items': {'id': {'key': key, 'evidence_sha256': digest}}}
        base = pd.DataFrame([['issued', 'id', digest, *fields, '', '']], columns=ev.BATCH_COLUMNS)
        for value, normalized, binary in [('1', '1', 1), ('0', '0', 0), ('1.0', '1', 1), ('0.0', '0', 0),
                                          ('', '', None), ('CHUA_RO', 'CHUA_RO', None), (float('nan'), '', None)]:
            actual = ev.import_supplemental(base.assign(label_final=value), spec, spec)['id']
            self.assertEqual(actual, normalized)
            self.assertEqual(ev.binary(actual), binary)
        self.assertIsNone(ev.binary(float('nan')))
        wrong = copy.deepcopy(spec)
        wrong['items']['id']['key'][0] = 'other'
        for frame, manifest, message in [(pd.concat([base, base]), spec, 'duplicate'),
                                         (base.assign(review_id='unknown'), spec, 'evidence changed'),
                                         (base.assign(label_final='2'), spec, 'Invalid label'),
                                         (base.assign(label_final='NaN'), spec, 'Invalid numeric'),
                                         (base.assign(article_titles_and_urls='edited'), spec, 'evidence changed'),
                                         (base, wrong, 'Unverified')]:
            with self.assertRaisesRegex(ValueError, message):
                ev.import_supplemental(frame, manifest, spec)

    def test_real_evaluation_only_mixed_and_remaining_round_trip(self):
        root = self.root
        run = root / 'frozen'
        full = run / 'full'
        full.mkdir(parents=True)
        annotations = root / 'annotations/trend_precision_samples'
        annotations.mkdir(parents=True)
        day = '2025-01-01'
        ids = [f'E{i}' for i in range(7)]
        paths = {'trend_catalog': full / 'trend_catalog.parquet'}
        cols = dict(onset_date=day, end_date=day, peak_date=day, year=2025, duration_days=1,
                    total_burst_articles=4, peak_daily_articles=4, n_sources=1, burst_weight=1.5)
        catalog = [dict(object_id=e, branch='event', name=e, cross_branch_confirmed=False, **cols) for e in ids]
        pd.DataFrame(catalog).to_parquet(paths['trend_catalog'])
        pd.DataFrame(dict(event_id=ids, date=day, is_burst_day=True, article_count=4, expected_baseline=.1,
                          is_valid_corpus_day=True)).to_parquet(full / 'bursts_event_daily.parquet')
        for name, cols_ in {'articles_clean': dict(date=day, source='paper', title=ids, url=ids),
                            'article_events': dict(event_id=ids, match_score=1),
                            'article_routine_flags': dict(is_routine=False)}.items():
            paths[name] = root / f'{name}.parquet'
            pd.DataFrame(dict(article_id=ids, **cols_)).to_parquet(paths[name])
        template = root / 'interim/phase7_review/phase7_trend_precision_160.csv'
        template.parent.mkdir(parents=True)
        paths['phase7_review_sample'] = template
        sample = dict(event_id='E0', trend_id='fixture-0', sample_order=1, sample_pool='top_025',
                      event_name='E0', archetype_name='', cross_branch_confirmed='false', confirmed_links='',
                      sample_article_titles=f'[{day} | paper] E0', sample_urls='E0', label_primary='', label_secondary='', **cols)
        pd.DataFrame([sample]).to_csv(template, index=False)
        runner.save(template.with_suffix('.manifest.json'), {'samples': 1, 'catalog_sha256': runner.sha(paths['trend_catalog'])})
        workbook = annotations / ann.WORKBOOK
        paths['phase7_workbook'] = workbook
        wb = Workbook()
        wb.active.append(list(sample))
        wb.active.append(list(sample.values()))
        wb.save(workbook)
        params = runner.TrendDefinitionParams(**runner.read(ROOT / 'configs/ablation_reference.json')['trend_definition'])
        cfg = {'variants': {'full': None}, 'episode_k': [4, 7], 'event_k': 7, 'batch_seed': 1}
        runner.save(run / 'manifest.json', dict(schema_version=2, config=cfg, params=asdict(params), time_tolerance_days=1,
                    inputs={k: runner.file_record(paths[k]) for k in ('article_events', 'article_routine_flags', 'trend_catalog')}))
        runner.save(full / 'config.json', runner.variant_config('full', cfg, params, 1))
        runner.save(full / 'status.json', dict(state='complete', runtime_seconds=1,
                    manifest_sha256=runner.sha(run / 'manifest.json'), outputs={p.name: runner.sha(p) for p in full.iterdir()}))

        def evaluate(name, *supplemental, manifest=None):
            out = root / name
            args = ['run_ablation.py', '--run-id', 'frozen', '--runs-root', str(root), '--evaluate-only',
                    '--evaluation-out', str(out)]
            if manifest:
                args += ['--batch-manifest', str(manifest)]
            for file in supplemental:
                args += ['--supplemental-labels', str(file)]
            with patch.object(sys, 'argv', args), patch.object(runner, 'paths_for', return_value=paths), \
                    patch.object(runner, 'require_space'), patch.object(runner, 'detect') as detector:
                runner.main()
                detector.assert_not_called()
            return out

        issued = evaluate('issued')
        manifest_file = issued / 'review_batch_manifest_private.json'
        spec = runner.read(manifest_file)
        blind = runner.csv(issued / 'review_batch_issued_blind.csv').set_index('event_name', drop=False)
        # Simulate a pre-refactor issued manifest and CSV, without touching real labels.
        spec['generator_sha256'] = ev.LEGACY_GENERATORS[1]
        spec['canonicalization_sha256'] = ev.LEGACY_CANONICALIZERS[1]
        del spec['batch_id']
        spec['batch_id'] = ann.digest(spec)
        manifest_file = root / 'legacy-manifest.json'
        runner.save(manifest_file, spec)
        blind['batch_id'] = spec['batch_id']
        completed = root / 'completed.csv'
        mixed = blind.loc[ids[:6]].copy()
        mixed['label_final'] = ['1', '0', '1.0', '0.0', '', 'CHUA_RO']
        mixed.to_csv(completed, index=False)
        review = evaluate('review', completed, manifest=manifest_file)
        row = pd.read_csv(review / 'summary.csv').iloc[0]
        self.assertEqual(tuple(row[f'top7_{s}'] for s in ('positive', 'negative', 'unresolved', 'missing')), (2, 2, 1, 2))
        self.assertEqual(row.precision_at_4, .5)
        self.assertTrue(pd.isna(row.precision_at_7))
        remaining = runner.csv(review / 'review_batch_remaining_blind.csv')
        self.assertEqual(set(remaining.event_name), set(ids[4:]))
        self.assertEqual(set(remaining.batch_id), {runner.read(manifest_file)['batch_id']})
        second = root / 'second.csv'
        remaining.assign(label_final='0').to_csv(second, index=False)
        final = evaluate('final', completed, second, manifest=manifest_file)
        row = pd.read_csv(final / 'summary.csv').iloc[0]
        self.assertAlmostEqual(row.precision_at_7, 2 / 7)
        self.assertEqual(len(runner.csv(final / 'review_batch_remaining_blind.csv')), 0)