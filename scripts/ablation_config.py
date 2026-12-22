"""Strict, explicit configuration resolution for new ablation runs."""
import hashlib
import math
from pathlib import Path

import yaml

from vn_news_trends.trends.definition import TrendDefinitionParams

# YAML key -> runtime field, Python type, lower bound, upper bound, open lower/upper.
TREND = {
    'poisson_surprise.alpha': ('alpha', float, 0, 1, True, True),
    'poisson_surprise.min_expected_lambda': ('min_expected_lambda', float, 0, None, True, False),
    'kleinberg.s': ('kleinberg_s', float, 1, None, True, False),
    'kleinberg.gamma': ('kleinberg_gamma', float, 0, None, False, False),
    'robust_zscore.window_days': ('zscore_window', int, 1, None, False, False),
    'robust_zscore.threshold': ('zscore_threshold', float, 0, None, False, False),
    'robust_zscore.mad_scale': ('mad_scale', float, 0, None, True, False),
    'robust_zscore.eps': ('eps', float, 0, None, True, False),
    'trend_criteria.min_lift_ratio': ('min_lift_ratio', float, 0, None, True, False),
    'trend_criteria.min_daily_articles': ('min_daily_articles', int, 1, None, False, False),
    'trend_criteria.min_daily_volume_share': ('min_daily_volume_share', float, 0, 1, False, False),
    'trend_criteria.min_event_sources': ('min_event_sources', int, 1, None, False, False),
    'trend_criteria.max_bridge_gap_days': ('max_bridge_gap_days', int, 0, None, False, False),
}
PHASE4 = {
    'baseline_window_days': (int, 1, None, False, False),
    'cold_start_kappa': (float, 0, None, True, False),
    'cold_start_prior_share': (float, 0, 1, True, False),
    'post_event_tail_days': (int, 0, None, False, False),
    'min_event_total_articles': (int, 1, None, False, False),
    'min_term_total_articles': (int, 1, None, False, False),
    'min_term_max_daily': (int, 1, None, False, False),
}


class UniqueYaml(yaml.SafeLoader):
    pass


def unique_map(loader, node):
    result = {}
    for key, value in node.value:
        k = loader.construct_object(key)
        if not isinstance(k, str) or '.' in k or k in result:
            raise ValueError(f'Invalid or duplicate YAML key: {k!r}')
        result[k] = loader.construct_object(value)
    return result


UniqueYaml.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_map)


def flatten(obj, prefix=''):
    if not isinstance(obj, dict) or not obj:
        raise ValueError(f'Expected nonempty mapping at {prefix or "root"}')
    return {k2: value for k, v in obj.items() for k2, value in
            (flatten(v, prefix + k + '.') if isinstance(v, dict) else {prefix + k: v}).items()}


def number(key, value, rule):
    kind, lo, hi, open_lo, open_hi = rule
    if type(value) not in (int, float) or (kind is int and type(value) is not int) or not math.isfinite(value):
        raise ValueError(f'{key}: expected a finite {kind.__name__}, got {value!r}')
    if (value <= lo if open_lo else value < lo) or (
        hi is not None and (value >= hi if open_hi else value > hi)
    ):
        raise ValueError(f'{key}: invalid value {value}; expected {"(" if open_lo else "["}{lo}, {hi if hi is not None else "inf"}{")" if open_hi or hi is None else "]"}')
    return kind(value)


def poisson_settings(params):
    # Keep the Poisson ablation manifest compatible with the frozen reference.
    return {field: getattr(params, field) for field, *_ in TREND.values()}


def resolve(root, experiment=None, cli=()):
    sources, edits, values, origins = {}, [], {}, {}

    def read_file(path):
        path = Path(path).resolve()
        data = path.read_bytes()
        sources[str(path)] = hashlib.sha256(data).hexdigest()
        return yaml.load(data, Loader=UniqueYaml)

    def apply(layer, origin, base=False):
        for key, value in layer.items():
            if not base and key not in values:
                raise ValueError(f'{origin}: unknown or non-overridable key {key!r}; surprise_threshold is derived from alpha')
            if not base:
                edits.append({'key': key, 'previous': values[key], 'value': value, 'source': origin})
            values[key], origins[key] = value, origin

    for name in ('trend_detection', 'timeseries', 'evaluation'):
        path = root / 'configs' / f'{name}.yaml'
        raw = read_file(path)
        if name == 'trend_detection' and 'negbin_surprise' in raw:
            # NB2 has its own comparison script. Ablation varies the Poisson reference.
            raw = {key: value for key, value in raw.items() if key != 'negbin_surprise'}
        if name == 'evaluation':
            raw = {'cross_branch': raw['cross_branch']} if 'cross_branch' in raw else {}
        layer = flatten(raw, 'trend_detection.' if name == 'trend_detection' else '')
        apply(layer, str(path), base=True)
    required = {'trend_detection.' + k for k in TREND} | {'timeseries.' + k for k in PHASE4} | {
        'timeseries.freq', 'timeseries.timezone', 'cross_branch.time_tolerance_days'}
    if values.keys() != required:
        raise ValueError(f'Project config schema mismatch: missing={sorted(required - values.keys())}, unknown={sorted(values.keys() - required)}')
    if experiment:
        apply(flatten(read_file(experiment)), str(Path(experiment).resolve()))
    seen = set()
    for item in cli:
        key, sep, raw = item.partition('=')
        if not sep or key in seen:
            raise ValueError(f'Expected unique --set KEY=VALUE; got {item!r}')
        seen.add(key)
        apply({key: yaml.load(raw, Loader=UniqueYaml)}, 'CLI --set')
    params = TrendDefinitionParams(**{field: number(k, values['trend_detection.'+k], rule)
                                      for k, (field, *rule) in TREND.items()})
    phase4 = {k: number(k, values['timeseries.'+k], rule) for k, rule in PHASE4.items()}
    for key, supported in {'freq': 'D', 'timezone': 'Asia/Ho_Chi_Minh'}.items():
        if values['timeseries.'+key] != supported:
            raise ValueError(f'timeseries.{key}: only {supported!r} supported by Phase 4 implementation')
        phase4[key] = supported
    tol = number('cross_branch.time_tolerance_days', values['cross_branch.time_tolerance_days'], (int, 0, None, False, False))
    return params, {'trend_definition': poisson_settings(params), 'surprise_threshold': params.surprise_threshold,
                    'timeseries': phase4, 'time_tolerance_days': tol, 'sources_sha256': sources,
                    'resolved_from': origins, 'overrides': edits,
                    'inactive': {'zscore_threshold': 'diagnostic only; not read by the detector'}}
