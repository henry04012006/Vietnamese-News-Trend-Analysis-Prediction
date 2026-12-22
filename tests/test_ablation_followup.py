"""Parameter plumbing, provenance, and cause-analysis regression checks."""
import copy
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from ablation_config import resolve, TREND
from analyze_ablation import gate_states, ranking_changes, transitions
from run_ablation import INPUTS, RAW_PHASE4, eligibility, load_panels, read, require_same, select_inputs
from vn_news_trends.config import load_yaml_config
from vn_news_trends.trends.catalog_builder import detect_event_branch_trends


class ConfigTest(unittest.TestCase):
    def test_alpha_reaches_detector_and_other_signals_stay(self):
        # A 3-article day at lambda=.3 has surprise between 2 and 3.
        fixture = ['trend_detection.kleinberg.s=2.5', 'trend_detection.kleinberg.gamma=1',
                   'trend_detection.poisson_surprise.min_expected_lambda=0.05',
                   'trend_detection.trend_criteria.min_lift_ratio=2.5',
                   'trend_detection.trend_criteria.min_daily_articles=3',
                   'trend_detection.trend_criteria.min_daily_volume_share=0.0075',
                   'trend_detection.trend_criteria.min_event_sources=2']
        strict, default = resolve(ROOT, cli=fixture+['trend_detection.poisson_surprise.alpha=0.001'])
        liberal, override = resolve(ROOT, cli=fixture+['trend_detection.poisson_surprise.alpha=0.01'])
        self.assertEqual(default['surprise_threshold'], 3)
        self.assertEqual(override['surprise_threshold'], 2)
        self.assertGreater(strict.surprise_threshold, liberal.surprise_threshold)
        self.assertEqual(strict.kleinberg_s, liberal.kleinberg_s)
        dates = ['2026-01-01', '2026-01-02']
        corpus = pd.DataFrame({'date': dates, 'cold_start_prior_p0': [.002]*2})
        ev = pd.DataFrame({'event_id': ['E']*2, 'date': dates, 'article_count': [3, 0],
                           'expected_baseline': [.3, .3], 'volume_share': [.03, 0],
                           'is_valid_corpus_day': [True]*2, 'cumulative_sources': [2]*2})
        meta = pd.DataFrame({'event_id': ['E'], 'name': ['test']})
        a, _ = detect_event_branch_trends(ev, corpus, meta, strict)
        b, _ = detect_event_branch_trends(ev, corpus, meta, liberal)
        self.assertEqual(a.is_burst_day.tolist(), [False, False])
        self.assertEqual(b.is_burst_day.tolist(), [True, False])
        pd.testing.assert_frame_equal(a.drop(columns='is_burst_day'), b.drop(columns='is_burst_day'))
        self.assertEqual(gate_states(b, liberal)[0].poisson.tolist(), [True, False])

    def test_strict_config_and_priority(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'handoff.yaml'
            p.write_text('trend_detection:\n  poisson_surprise:\n    alpha: 0.01\n  kleinberg:\n    s: 3.0\n')
            params, spec = resolve(ROOT, p, ['trend_detection.poisson_surprise.alpha=0.005'])
            self.assertEqual((params.alpha, params.kleinberg_s), (.005, 3))
            self.assertEqual(params.min_lift_ratio, resolve(ROOT)[0].min_lift_ratio)
            self.assertEqual(len(spec['overrides']), 3)
            for cli in (['trend_detection.poisson_surprise.alpha=1'], ['trend_detection.poisson_surprise.alpha=.nan'],
                        ['trend_detection.poisson_surprise.surprise_threshold=3'],
                        ['trend_detection.poisson_surprise.alpha=0.01']*2):
                with self.subTest(cli=cli), self.assertRaises(ValueError):
                    resolve(ROOT, p, cli)
            p.write_text('timeseries:\n  cold_start_kappa: 2\n  cold_start_kappa: 5\n')
            with self.assertRaisesRegex(ValueError, 'duplicate'):
                resolve(ROOT, p)
            settings = Path(tmp)/'configs'
            settings.mkdir()
            for name in ('trend_detection', 'timeseries', 'evaluation'):
                src = ROOT/'configs'/f'{name}.yaml'
                txt = src.read_text(encoding='utf-8')
                if name == 'trend_detection':
                    txt = '\n'.join(line for line in txt.splitlines() if not line.startswith('  alpha:'))
                (settings/src.name).write_text(txt, encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'missing=.*alpha'):
                resolve(Path(tmp))

    def test_cache_invalidates_config_code_and_input(self):
        saved = {'resolved': {'alpha': .001}, 'inputs': {'panel': 'a'}, 'code': {'detector': 'b'}}
        require_same(saved, copy.deepcopy(saved))
        for dimension in saved:
            modified = copy.deepcopy(saved)
            modified[dimension]['edited'] = 'yes'
            with self.subTest(dimension=dimension), self.assertRaisesRegex(ValueError, dimension):
                require_same(saved, modified)

    def test_resolver_uses_declared_defaults(self):
        p, spec = resolve(ROOT)
        raw = load_yaml_config('trend_detection')
        for key, (field, *_) in TREND.items():
            section, entry = key.split('.')
            self.assertEqual(getattr(p, field), raw[section][entry])
        self.assertEqual(spec['surprise_threshold'], -math.log10(raw['poisson_surprise']['alpha']))
        self.assertEqual(p.detector, 'poisson')
        self.assertEqual(spec['trend_definition'], read(ROOT/'configs/ablation_reference.json')['trend_definition'])

    def test_eligibility_policy(self):
        ref = read(ROOT/'configs/ablation_reference.json')
        res = copy.deepcopy(ref)
        res['trend_definition']['min_daily_articles'] = 2
        with self.assertRaisesRegex(ValueError, 'explicit'):
            eligibility(res, ref, None)
        fixed = eligibility(res, ref, 'fixed-cohort')
        self.assertEqual(fixed['can_exclude_daily_eligible_series'], {'min_term_total_articles': 15, 'min_term_max_daily': 3})
        with self.assertRaisesRegex(ValueError, 'incompatible'):
            eligibility(res, ref, 'end-to-end')
        res['timeseries'].update(min_term_total_articles=2, min_term_max_daily=2)
        self.assertEqual(eligibility(res, ref, 'end-to-end')['can_exclude_daily_eligible_series'], {})
        with self.assertRaisesRegex(ValueError, 'Fixed cohort'):
            eligibility(res, ref, 'fixed-cohort')

    def test_phase4_requires_rebuild_and_supplies_resolved_values(self):
        _, resolved = resolve(ROOT, cli=['timeseries.baseline_window_days=7', 'timeseries.cold_start_prior_share=0.004'])
        ref = read(ROOT/'configs/ablation_reference.json')
        with tempfile.TemporaryDirectory() as d:
            paths = {k: Path(d)/k for k in set(INPUTS+RAW_PHASE4)}
            for k in RAW_PHASE4:
                paths[k].write_text(k)
            frozen, comp, records = select_inputs(paths, resolved, ref, False)
            self.assertFalse(frozen)
            self.assertFalse(comp)
            self.assertNotIn('event_daily_ts', records)
            corpus, event, term = object(), object(), object()
            with patch('run_ablation.pd.read_parquet', return_value=object()) as rdr, \
                 patch('vn_news_trends.timeseries.panel_builder.build_corpus_daily_ts', return_value=corpus) as c, \
                 patch('vn_news_trends.timeseries.panel_builder.build_event_daily_ts', return_value=(event, {})) as e, \
                 patch('vn_news_trends.timeseries.panel_builder.build_term_entity_daily_ts', return_value=(term, {})) as t:
                self.assertEqual(load_panels(paths, resolved, frozen), (corpus, event, term))
                self.assertEqual(rdr.call_args_list[0].args[0], paths['coverage_mask'])
                for builder in (c, e, t):
                    used = builder.call_args.args[-1]['timeseries']
                    self.assertEqual(used['baseline_window_days'], 7)
                    self.assertEqual(used['cold_start_prior_share'], .004)
            paths['coverage_mask'].unlink()
            with self.assertRaisesRegex(ValueError, 'missing coverage_mask'):
                select_inputs(paths, resolved, ref, False)


class AnalysisTest(unittest.TestCase):
    def test_split_merge_and_displaced_rank(self):
        def cat(items):
            return pd.DataFrame(items, columns=['object_id', 'onset_date', 'end_date', 'burst_weight', 'max_surprise_score'])
        base = cat([('E','01','05',10,4), ('A','01','02',9,5), ('B','01','01',8,6)])
        alt = cat([('B','01','01',8,6), ('E','01','02',6,4), ('E','04','05',4,3), ('A','01','02',9,5)])
        trans, loc = transitions(base, alt, 'split')
        self.assertEqual([t['kind'] for t in trans if t['event_id']=='E'], ['split'])
        self.assertEqual(len(loc), 7)
        self.assertIn('merge', {t['kind'] for t in transitions(alt, base, 'merge')[0]})
        rows = ranking_changes(base, alt, 'split', {'episode_k':[2], 'event_k':2}, loc)
        lookup = {(r['level'],r['event_id'],r['full_episode']):r['change'] for r in rows}
        self.assertEqual(lookup['episode','E','01..05'], 'boundary_identity_left')
        self.assertEqual(lookup['event','A','01..02'], 'fell_below_k')
        self.assertEqual(lookup['event','B','01..01'], 'rose_into_k')