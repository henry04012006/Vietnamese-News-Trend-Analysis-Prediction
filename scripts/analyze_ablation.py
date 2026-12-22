"""Explain verified detector artifacts without running detection or reading labels/articles."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from run_ablation import EP_KEY, EVENT_KEY, read, save, sha, verified_variant
from ablation_evaluate import components, keys
from ablation_paths import MIB, output_log, output_path, require_space
from vn_news_trends.trends.definition import TrendDefinitionParams

SIGNALS = {
    'coverage': ('is_valid_corpus_day', None), 'poisson': ('poisson_surprise', 'surprise_threshold'),
    'kleinberg': ('kleinberg_state', None), 'lift': ('lift_ratio', 'min_lift_ratio'),
    'count': ('article_count', 'min_daily_articles'), 'volume_share': ('volume_share', 'min_daily_volume_share'),
    'multisource': ('cumulative_sources', 'min_event_sources'),
}
VALUES = [c for c, _ in SIGNALS.values()] + ['expected_baseline', 'kleinberg_delta']


def gate_states(day, p):
    passes, thresholds = {}, {}
    for gate, (column, field) in SIGNALS.items():
        threshold = getattr(p, field) if field else (True if gate == 'coverage' else 1)
        thresholds['threshold_'+gate] = threshold
        x = day[column].to_numpy()
        passes[gate] = (x == threshold if field is None else np.nan_to_num(x, nan=0.0) >= threshold)
    return pd.DataFrame(passes, index=day.index), thresholds


def diagnostics(full, alt, states, gate, variant):
    # All non-decision signals (including online, score and metadata) must be identical.
    pd.testing.assert_frame_equal(full.drop(columns='is_burst_day'), alt.drop(columns='is_burst_day'), check_exact=True)
    a, b = full.is_burst_day, alt.is_burst_day
    if not a.equals(states.all(axis=1)):
        raise ValueError('Saved full decisions disagree with manifest thresholds')
    applied = states.drop(columns=gate) if gate in SIGNALS else states
    if (a & ~b).any() or not b.equals(applied.all(axis=1)):
        raise ValueError(f'{variant}: gate-only superset/decision invariant broken')
    summary = dict(variant=variant, omitted_gate=gate, common=int((a & b).sum()),
                   new=int((~a & b).sum()), lost=int((a & ~b).sum()))
    d = full.loc[a.ne(b), VALUES].copy()
    d['full_burst'], d['variant_burst'] = a, b
    d = d.join(states.add_prefix('passes_')).reset_index()
    d.insert(0, 'variant', variant)
    if gate in SIGNALS:
        fails = ~states[gate]
        others = ~applied
        blocked = others.loc[fails]
        summary.update(panel_rows=len(full), fails_gate=int(fails.sum()),
                       fails_gate_valid=int((fails & states.coverage).sum()),
                       only_gate=int((fails & ~others.any(axis=1)).sum()),
                       blocked_by_others=int((fails & others.any(axis=1)).sum()),
                       blocked_by_others_valid=int((fails & states.coverage & others.any(axis=1)).sum()))
        summary.update({f'also_fails_{c}': int(blocked[c].sum()) for c in blocked})
        # Nonexclusive co-fail counts above; separate exact combinations below.
        grouped = blocked.value_counts(sort=False)
        combos = [dict(variant=variant, blockers='|'.join(c for c, failed in zip(blocked.columns, idx) if failed),
                       rows=int(count)) for idx, count in grouped.items()]
    else:
        combos = []
    return summary, d, combos


def verify_episode_scores(event_days, catalog):
    membership = {}
    for eid, group in event_days.groupby(level='event_id', sort=False):
        membership[eid] = group.droplevel('event_id')
    accounted = set()
    for key, row in zip(keys(catalog), catalog.itertuples(index=False)):
        eid, start, end = key
        series = membership[eid].loc[start:end]
        hits = series.index[series.is_burst_day]
        active = {(eid, date) for date in hits}
        if not active or hits[0] != start or hits[-1] != end or len(active) != row.active_burst_days or accounted & active:
            raise ValueError(f'Duplicate or inconsistent episode membership: {key}')
        accounted.update(active)
        delta = np.where(series.is_valid_corpus_day, series.kleinberg_delta.to_numpy(dtype=np.float32), 0.0)
        if round(float(np.maximum(delta, 0).sum()), 4) != row.burst_weight:
            raise ValueError(f'Unexpected episode ranking weight: {key}')
    if accounted != set(event_days.index[event_days.is_burst_day]):
        raise ValueError('Catalog does not account for all burst days')
    return membership


def transitions(base, alt, variant):
    def fmt(items):
        return ';'.join(f'{k[1]}..{k[2]}' for k in items)

    ak, bk = keys(base), keys(alt)
    loc = {}
    result = []
    for eid, kind, a, b in components(sorted(ak), sorted(bk)):
        if kind == 'one_to_one_changed':
            _, x, y = a[0]
            _, u, v = b[0]
            kind = 'expanded' if u <= x and v >= y else 'contracted' if x <= u and y >= v else 'boundary_shift'
        cid = f'{eid}:{fmt(a)}>{fmt(b)}'
        result.append(dict(variant=variant, event_id=eid, transition_id=cid, kind=kind, full_intervals=fmt(a),
                           variant_intervals=fmt(b), n_full=len(a), n_variant=len(b)))
        for side, group in enumerate((a, b)):
            for k in group:
                if (side, k) in loc:
                    raise ValueError(f'Double-counted episode: {k}')
                loc[side, k] = (kind, cid)
    if len(loc) != len(ak) + len(bk):
        raise ValueError('Incomplete episode transitions')
    return result, loc


def ranking(cat, level):
    items = {}
    for k, row in zip(keys(cat), cat.itertuples(index=False)):
        identity = k if level == 'episode' else k[0]
        if identity not in items:
            items[identity] = (len(items) + 1, k, row.burst_weight, row.max_surprise_score)
    return items


def ranking_changes(base, alt, variant, cfg, loc):
    rows = []
    for level, cutoffs in [('episode', cfg['episode_k']), ('event', [cfg['event_k']])]:
        a, b = ranking(base, level), ranking(alt, level)
        for k in cutoffs:
            top = {x for d in (a, b) for x in list(d)[:k]}
            for key in sorted(top):
                r, s = (d.get(key, (None, None, None, None)) for d in (a, b))
                x, y = ((w[0] is not None and w[0] <= k) for w in (r, s))
                t = ([loc[i, w[1]] if w[1] else (None, None) for i, w in enumerate((r, s))])
                if x and y:
                    change = 'retained_rank_changed' if r[0] != s[0] else 'retained_rank_same'
                elif r[0] is None or s[0] is None:
                    kind = t[0 if x else 1][0]
                    change = ('boundary_identity_left' if x else 'boundary_identity_entered') if (
                        level == 'episode' and kind not in ('added', 'removed')) else ('left_catalog' if x else 'new_to_catalog')
                else:
                    change = 'fell_below_k' if x else 'rose_into_k'
                rows.append(dict(variant=variant, level=level, k=k, event_id=(key[0] if level == 'episode' else key),
                                 change=change, full_rank=r[0], variant_rank=s[0],
                                 full_episode='..'.join(r[1][1:]) if r[1] else None,
                                 variant_episode='..'.join(s[1][1:]) if s[1] else None,
                                 full_weight=r[2], variant_weight=s[2], full_max_surprise=r[3], variant_max_surprise=s[3],
                                 weight_difference=s[2]-r[2] if r[2] is not None and s[2] is not None else None,
                                 full_transition=t[0][1], variant_transition=t[1][1]))
    return rows


def gap_details(trans, full_membership):
    rows = []
    for t in trans:
        if t['kind'] == 'exact':
            continue
        if t['kind'] != 'split':
            raise ValueError(f"Unexpected no_gap_bridge transition: {t['kind']}")
        group = full_membership[t['event_id']]
        intervals = [k.split('..') for k in t['variant_intervals'].split(';')]
        for (_, left), (right, _) in zip(intervals, intervals[1:]):
            dates = pd.date_range(pd.Timestamp(left)+pd.Timedelta(days=1), pd.Timestamp(right)-pd.Timedelta(days=1))
            if not len(dates):
                raise ValueError('Adjacent burst days were split')
            for d in dates.strftime('%Y-%m-%d'):
                day = group.loc[d] if d in group.index else None
                if day is not None and day.is_burst_day:
                    raise ValueError(f'Bridged date is a burst day: {d}')
                rows.append(dict(event_id=t['event_id'], transition_id=t['transition_id'], left_burst_day=left,
                                 right_burst_day=right, gap_date=d, reason='missing_row' if day is None else
                                 'valid_quiet' if day.is_valid_corpus_day else 'masked'))
    return rows


def analysis(run, out):
    out = output_path(out, '--analysis-out')
    spec = read(run / 'manifest.json')
    if out.exists() or out.resolve() == run.resolve() or run.resolve() in out.resolve().parents:
        raise ValueError('Analysis requires a new directory outside the detector run')
    if spec.get('smoke'):
        raise ValueError('Use a full-data run for cause analysis')
    p = TrendDefinitionParams(**spec['params'])
    if spec.get('schema_version') == 2 and read(run / 'resolved_config.json') != spec['resolved']:
        raise ValueError('Resolved config does not match run manifest')
    def load(v):
        verified_variant(run, v, spec)
        d = run / v
        a = pd.read_parquet(d / 'bursts_event_daily.parquet').set_index(EVENT_KEY).sort_index()
        if not a.index.is_unique:
            raise ValueError(f'Duplicate event-day keys: {v}')
        c = pd.read_parquet(d / 'trend_catalog.parquet')
        if c.duplicated(EP_KEY).any():
            raise ValueError(f'Duplicate episode keys: {v}')
        return a, c

    full, full_cat = load('full')
    branch_a = full_cat.query("branch == 'term'").drop(
        columns=['trend_id', 'cross_branch_confirmed', 'confirmed_links'], errors='ignore').reset_index(drop=True)
    base = full_cat.query("branch == 'event'")
    states, thresholds = gate_states(full, p)
    full_groups = verify_episode_scores(full.loc[full.is_burst_day.groupby(level='event_id').transform('any')], base)
    gd, days, combos, tr, tk, gap = [], [], [], [], [], []
    variants = spec['config']['variants']
    for v, gate in variants.items():
        if v == 'full':
            continue
        alt, whole = load(v)
        pd.testing.assert_frame_equal(branch_a, whole.query("branch == 'term'").drop(
            columns=['trend_id', 'cross_branch_confirmed', 'confirmed_links'], errors='ignore').reset_index(drop=True))
        cat = whole.query("branch == 'event'")
        g, d, c = diagnostics(full, alt, states, gate, v)
        g.update(thresholds)
        gd.append(g)
        days.append(d.assign(**thresholds, source_daily=f'{v}/bursts_event_daily.parquet', full_daily='full/bursts_event_daily.parquet'))
        combos.extend(c)
        verify_episode_scores(alt.loc[alt.is_burst_day.groupby(level='event_id').transform('any')], cat)
        changes, loc = transitions(base, cat, v)
        tr.extend(changes)
        tk.extend(ranking_changes(base, cat, v, spec['config'], loc))
        if gate == 'gap_bridge':
            gap = gap_details(changes, full_groups)
    tables = {'gate_diagnostics': pd.DataFrame(gd), 'changed_days': pd.concat(days, ignore_index=True),
              'gate_blocker_combinations': pd.DataFrame(combos), 'episode_transitions': pd.DataFrame(tr),
              'topk_changes': pd.DataFrame(tk), 'gap_causes': pd.DataFrame(gap)}
    tables['transition_counts'] = tables['episode_transitions'].groupby(['variant', 'kind']).size().rename('groups').reset_index()
    tables['topk_change_counts'] = tables['topk_changes'].groupby(['variant', 'level', 'k', 'change']).size().rename('items').reset_index()
    # One deterministic earliest key per nonempty category; no selection by judgment/status.
    examples = []
    for v, g in tables['changed_days'].sort_values(['date', 'event_id']).groupby('variant'):
        r = g.iloc[0]
        examples.append((v, 'new_burst_day', r.event_id, r.date, r.source_daily))
    for (v, kind), g in tables['episode_transitions'].sort_values(['event_id', 'full_intervals', 'variant_intervals']).groupby(['variant', 'kind']):
        if kind != 'exact':
            r = g.iloc[0]
            examples.append((v, kind, r.event_id, r.transition_id, f'{v}/trend_catalog.parquet'))
    for (v, lvl, k, change), g in tables['topk_changes'].sort_values(['full_rank', 'variant_rank', 'event_id']).groupby(['variant', 'level', 'k', 'change']):
        if not change.startswith('retained'):
            r = g.iloc[0]
            examples.append((v, f'{lvl}_top{k}_{change}', r.event_id, f'{r.full_episode} -> {r.variant_episode}', f'{v}/trend_catalog.parquet'))
    tables['examples'] = pd.DataFrame(examples, columns=['variant', 'category', 'event_id', 'detail_key', 'variant_artifact'])
    out.mkdir(parents=True, exist_ok=False)
    for name, table in tables.items():
        table.to_csv(out / f'{name}.csv', index=False)
    save(out / 'analysis_manifest.json', {'source_run': str(run), 'manifest_sha256': sha(run/'manifest.json'),
          'analysis_sha256': sha(Path(__file__)), 'matching_code_sha256': sha(Path(__file__).with_name('ablation_evaluate.py')),
          'outputs_sha256': {p.name: sha(p) for p in sorted(out.glob('*.csv'))},
          'variant_status_sha256': {v: sha(run/v/'status.json') for v in variants}})
    print(f'Analyzed {len(variants)} verified variants and {len(full):,} full panel rows: {out}')


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True, type=Path)
    parser.add_argument('--analysis-out', '--out', dest='out', required=True, type=Path)
    parser.add_argument('--log', type=Path)
    args = parser.parse_args()
    try:
        run, out = args.run.resolve(), output_path(args.out, '--analysis-out')
        log = output_path(args.log, '--log') if args.log else None
        if out == run or run in out.parents:
            parser.error('--analysis-out must be outside the immutable source run')
        if log and (log == out or log == run or out in log.parents or run in log.parents):
            parser.error('--log must be separate from the run and analysis directories')
        require_space(out, 320 * MIB)
        with output_log(log):
            analysis(run, out)
    except (ValueError, OSError) as exc:
        parser.exit(2, f'Analysis refused: {exc}\n')


if __name__ == '__main__':
    main()