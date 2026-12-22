"""Run or re-evaluate the isolated Branch B ablation from the project root."""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.metadata as metadata
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
import time
import traceback
from dataclasses import asdict
from unittest.mock import patch

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from vn_news_trends.config import get_paths, load_yaml_config
from vn_news_trends.trends import catalog_builder as cb
from vn_news_trends.trends.definition import TrendDefinitionParams
from ablation_config import resolve
from ablation_paths import MIB, output_log, output_path, require_space

INPUTS = ("corpus_daily_ts", "event_daily_ts", "term_entity_daily_ts", "events",
          "article_routine_flags", "article_events", "article_terms")
RAW_PHASE4 = (*INPUTS[3:], "coverage_mask")
BASELINE = ("bursts_event_daily", "bursts_term_daily", "trend_catalog")
EP_KEY = ["branch", "object_id", "onset_date", "end_date"]
EVENT_KEY = ["event_id", "date"]
TERM_KEY = ["term_type", "term", "date"]
VARIANTS = {"full": None, "no_poisson_gate": "poisson", "no_kleinberg_gate": "kleinberg",
            "no_lift_gate": "lift", "no_volume_share_gate": "volume_share",
            "no_multisource_gate": "multisource", "no_gap_bridge": "gap_bridge"}


def sha(path):
    with path.open("rb") as f:
        h = hashlib.sha256()
        for block in iter(lambda: f.read(8 << 20), b""):
            h.update(block)
        return h.hexdigest()


def save(path, obj):
    path = output_path(path, 'JSON output')
    tmp = output_path(path.with_suffix(path.suffix + ".tmp"), 'temporary JSON output')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def csv(path, **kwargs):
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig", **kwargs)


def paths_for(root):
    paths = get_paths()
    if root is None:
        roots = [ROOT / "data", ROOT / "Data" / "data"]
        root = next((p for p in roots if (p / "processed/timeseries/event_daily_ts.parquet").is_file()), roots[0])
    for k, p in paths.items():
        rel = p.relative_to(ROOT)
        if rel.parts[0] == "data":
            paths[k] = root.resolve().joinpath(*rel.parts[1:])
    return paths


def file_record(p):
    return {"path": str(p), "bytes": p.stat().st_size, "sha256": sha(p)}


FILTERS = ('min_event_total_articles', 'min_term_total_articles', 'min_term_max_daily')


def eligibility(resolved, reference, scope):
    ts, original = resolved['timeseries'], reference['timeseries']
    count = resolved['trend_definition']['min_daily_articles']
    changed = count != reference['trend_definition']['min_daily_articles'] or any(ts[k] != original[k] for k in FILTERS)
    if changed and not scope:
        raise ValueError('Count/Phase 4 eligibility change requires explicit --cohort fixed-cohort or end-to-end')
    scope = scope or 'fixed-cohort'
    blockers = {k: ts[k] for k in FILTERS if ts[k] > count}
    if scope == 'fixed-cohort' and any(ts[k] != original[k] for k in FILTERS):
        raise ValueError('Fixed cohort cannot change Phase 4 eligibility filters')
    if scope == 'fixed-cohort' and ts['post_event_tail_days'] != original['post_event_tail_days']:
        raise ValueError('Fixed cohort cannot change the panel date span')
    if scope == 'end-to-end' and blockers:
        raise ValueError(f'End-to-end needs explicit Phase 4 floors <= min_daily_articles={count}; incompatible: {blockers}')
    return {'scope': scope, 'min_daily_articles': count, 'phase4_floors': {k: ts[k] for k in FILTERS},
            'can_exclude_daily_eligible_series': blockers,
            'scope_limit': 'Phase 4 onward; upstream routine flags, assignments and Phase 3 term vocabulary remain fixed'}


def select_inputs(paths, resolved, reference, smoke):
    anchor = reference["inputs_sha256"]
    def matches(k):
        return paths[k].is_file() and sha(paths[k]) == anchor[k]

    # Normalize line endings so a Windows checkout does not force an unnecessary rebuild.
    phase4 = ROOT / "src/vn_news_trends/timeseries"
    source_matches = all(hashlib.sha256((phase4 / k).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == h
                         for k, h in reference["phase4_code_sha256"].items())
    scope = resolved.get('eligibility', {}).get('scope')
    if scope == 'fixed-cohort' and not all(matches(k) for k in INPUTS):
        raise ValueError('Fixed cohort requires the verified reference panels and assignments')
    frozen = (scope != 'end-to-end' and source_matches and resolved['timeseries'] == reference['timeseries']
              and all(matches(k) for k in INPUTS))
    dependencies = (INPUTS if frozen else
                    (*RAW_PHASE4, *INPUTS[:3]) if scope == 'fixed-cohort' else RAW_PHASE4)
    missing = [f"{k}: {paths[k]}" for k in dependencies if not paths[k].is_file()]
    if missing:
        raise ValueError("Unverified/changed Phase 4 panels require rebuilding from source; missing " + "; ".join(missing))
    canonical = frozen and all(resolved[k] == reference[k] for k in ("trend_definition", "time_tolerance_days"))
    comparison = tuple(k for k in BASELINE if canonical and not smoke and matches(k))
    return frozen, comparison, {k: file_record(paths[k]) for k in (*dependencies, *comparison)}


def manifest(inputs, cfg, resolved, smoke, frozen, comparison):
    package = ROOT / "src/vn_news_trends"
    files = [ROOT / "pyproject.toml", Path(__file__), ROOT / "scripts/ablation_config.py", ROOT / "scripts/ablation_paths.py",
             *(ROOT / "configs" / p for p in ("paths.yaml", "ablation.yaml", "ablation_reference.json")),
             package / "config.py", package / "__init__.py",
             *sorted((package / "trends").glob("*.py")), *sorted((package / "timeseries").glob("*.py"))]
    git = shutil_git_sha()
    return {"schema_version": 2, "inputs": inputs,
            "code": {p.relative_to(ROOT).as_posix(): sha(p) for p in files}, "git_sha": git,
            "environment": {"python": sys.version, "platform": platform.platform(),
                            **{p: metadata.version(p) for p in ("numpy", "pandas", "pyarrow", "scipy", "pyyaml")}},
            "config": cfg, "params": resolved["trend_definition"], "time_tolerance_days": resolved["time_tolerance_days"],
            "resolved": resolved, "smoke": smoke, "phase4_mode": "verified_frozen" if frozen else "rebuild",
            "original_artifact_comparison": list(comparison)}


def require_same(saved, actual):
    different = sorted(k for k in saved.keys() | actual.keys() if saved.get(k) != actual.get(k))
    if different:
        raise ValueError(f"Cannot resume: provenance differs in {', '.join(different)}. Use a new --run-id.")


def variant_config(name, cfg, params, tol):
    gate = cfg["variants"][name]
    return {"variant": name, "omitted_condition": gate, "params": asdict(params),
            "branch_a_changed": False, "time_tolerance_days": tol, "bridge_gaps": gate != "gap_bridge",
            "omit_gate": gate if gate != "gap_bridge" else None}


def verified_variant(run, name, spec):
    directory = run / name
    st = read(directory / "status.json")
    if st["state"] != "complete":
        raise ValueError(f"Incomplete variant: {directory}")
    if spec.get("schema_version") == 2 and st.get("manifest_sha256") != sha(run / "manifest.json"):
        raise ValueError(f"Missing or inconsistent provenance: {directory}. Rebuild with a new run ID.")
    for p in ("bursts_event_daily.parquet", "trend_catalog.parquet", "config.json"):
        if not (directory / p).is_file() or st.get("outputs", {}).get(p) != sha(directory / p):
            raise ValueError(f"Missing or modified saved output: {directory / p}")
    expected = variant_config(name, spec["config"], TrendDefinitionParams(**spec["params"]), spec["time_tolerance_days"])
    if read(directory / "config.json") != expected:
        raise ValueError(f"Variant config does not match run baseline: {directory}")
    return st


def load_panels(paths, resolved, frozen):
    if frozen:
        return tuple(pd.read_parquet(paths[k]) for k in INPUTS[:3])
    from vn_news_trends.timeseries.panel_builder import (
        build_corpus_daily_ts, build_event_daily_ts, build_term_entity_daily_ts,
    )
    cfg = {"timeseries": resolved["timeseries"]}
    try:
        mask = pd.read_parquet(paths["coverage_mask"])
        ae = pd.read_parquet(paths["article_events"], columns=["article_id", "event_id", "source", "published_at"])
        flags = pd.read_parquet(paths["article_routine_flags"], columns=["article_id", "is_routine"])
        terms = pd.read_parquet(paths["article_terms"], columns=["article_id", "term", "term_type", "date", "source"])
        corp = build_corpus_daily_ts(mask, ae, flags, cfg)
        ev, _ = build_event_daily_ts(corp, ae, flags, cfg)
        tm, _ = build_term_entity_daily_ts(corp, terms, cfg)
        return corp, ev, tm
    except (KeyError, ValueError, OSError) as exc:
        raise ValueError(f"Cannot rebuild Phase 4 from coverage/assignments/routine/terms: {exc}") from exc


def shutil_git_sha():
    if not (ROOT / ".git").exists():
        return None
    return subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()


def normalized(frame, key):
    return frame.drop(columns="trend_id", errors="ignore").sort_values(key).reset_index(drop=True).sort_index(axis=1)


def compare(current, original, key, *, artifact=False):
    a, b = normalized(current, key), normalized(original, key)
    details = {}
    if artifact:
        for col in ("robust_zscore", "max_robust_zscore"):
            if col in a and col in b and len(a) == len(b):
                x, y = a.pop(col).to_numpy(dtype=float), b.pop(col).to_numpy(dtype=float)
                diff = np.abs(x - y)
                details[col] = {"exact_mismatches": int((~np.isclose(x, y, atol=0, rtol=0, equal_nan=True)).sum()),
                                "max_abs_diff": float(np.nanmax(diff, initial=0))}
                np.testing.assert_allclose(x, y, atol=0.0002, rtol=1e-5, equal_nan=True, err_msg=col)
    pd.testing.assert_frame_equal(a, b, check_dtype=not artifact, check_exact=not artifact, atol=1e-7, rtol=1e-6)
    if artifact:
        for col in ("is_burst_day", "kleinberg_state", "kleinberg_state_online", "burst_weight", "max_surprise_score"):
            if col in a:
                pd.testing.assert_series_equal(a[col], b[col], check_exact=True, check_dtype=False)
    return details


def original_gate(y, vol_share, lift_ratio, surprise_score, kleinberg_state,
                  sources_reached, valid_mask, params, *, omit_gate=None):
    """Original conjunction retained here independently for the full reference check."""
    assert omit_gate is None
    return (np.asarray(valid_mask, dtype=bool)
            & (np.nan_to_num(surprise_score, nan=0.0) >= params.surprise_threshold)
            & (kleinberg_state == 1)
            & (np.nan_to_num(lift_ratio, nan=0.0) >= params.min_lift_ratio)
            & (np.nan_to_num(y, nan=0.0) >= params.min_daily_articles)
            & (np.nan_to_num(vol_share, nan=0.0) >= params.min_daily_volume_share)
            & (np.nan_to_num(sources_reached, nan=0.0) >= params.min_event_sources))


def smoke_ids(ev):
    # Take entire histories, including known burst-positive histories when available.
    ids = list(ev["event_id"].drop_duplicates().head(12))
    ids += list(ev.nlargest(100, "article_count").event_id.drop_duplicates().head(12))
    ids += list(ev.loc[~ev.is_valid_corpus_day, "event_id"].drop_duplicates().head(12))
    return sorted(set(ids))


def detect(out, paths, cfg, params, resolved, args):
    out = output_path(out, 'detector run')
    # Resuming may encounter pre-existing variant directories or artifact links.
    targets = [out / f for f in ('resolved_config.json', 'parameter_comparison.csv', 'manifest.json',
                                'smoke_sample.json', 'shared_term_status.json', 'baseline_verification.json')]
    for name in cfg['variants']:
        d = out / name
        targets.extend([d, *(d / f for f in ('config.json', 'status.json', 'bursts_event_daily.parquet',
                                             'trend_catalog.parquet'))])
    for target in targets:
        if output_path(target, 'detector artifact') != target:
            raise ValueError(f'Detector artifact redirects to another location: {target}')
    tol = resolved["time_tolerance_days"]
    reference = read(ROOT / "configs/ablation_reference.json")
    frozen, comparison, inputs = select_inputs(paths, resolved, reference, args.smoke)
    spec = manifest(inputs, cfg, resolved, args.smoke, frozen, comparison)
    if (out / "manifest.json").exists():
        require_same(read(out / "manifest.json"), spec)
        resolved_saved = out / "resolved_config.json"
        if not resolved_saved.is_file() or read(resolved_saved) != resolved:
            raise ValueError("Missing or modified resolved_config.json; use a new --run-id.")
    else:
        if any(out.iterdir()):
            raise ValueError("Nonempty run directory without provenance; use a new --run-id.")
        save(out / "resolved_config.json", resolved)
        rows = {**{"trend_definition."+k: (reference["trend_definition"][k], v) for k, v in asdict(params).items()},
                **{"timeseries."+k: (reference["timeseries"][k], v) for k, v in resolved["timeseries"].items()},
                "time_tolerance_days": (reference["time_tolerance_days"], tol),
                "surprise_threshold": (TrendDefinitionParams(**reference["trend_definition"]).surprise_threshold, params.surprise_threshold)}
        pd.DataFrame([(k, a, b, a != b) for k, (a, b) in sorted(rows.items())],
                     columns=["parameter", "original", "resolved", "changed"]).to_csv(out / "parameter_comparison.csv", index=False)
        save(out / "manifest.json", spec)

    def complete(name):
        d = out / name
        if not (d / "status.json").exists():
            return False
        status = read(d / "status.json")
        if status["state"] == "complete":
            verified_variant(out, name, spec)
            return True
        return False

    todo = list(args.variant or cfg["variants"])
    if not complete("full") and "full" not in todo:
        todo.insert(0, "full")
    todo = sorted(set(todo), key=list(cfg["variants"]).index)
    pending = [v for v in todo if not complete(v)]
    if not pending:
        return
    corp, ev, terms = load_panels(paths, resolved, frozen)
    if not frozen and resolved['eligibility']['scope'] == 'fixed-cohort':
        for key, rebuilt, columns in [('corpus_daily_ts', corp, ['date', 'is_valid_corpus_day']),
                                     ('event_daily_ts', ev, [*EVENT_KEY, 'is_valid_corpus_day']),
                                     ('term_entity_daily_ts', terms, [*TERM_KEY, 'is_valid_corpus_day'])]:
            original = pd.read_parquet(paths[key], columns=columns)
            try:
                compare(rebuilt[columns], original, columns)
            except AssertionError as exc:
                raise ValueError(f'Phase 4 rebuild changed fixed-cohort keys or coverage in {key}') from exc
    meta = pd.read_parquet(paths["events"], columns=["event_id", "name", "category"])
    ae = pd.read_parquet(paths["article_events"], columns=["article_id", "event_id"])
    flags = pd.read_parquet(paths["article_routine_flags"], columns=["article_id", "is_routine"])
    ae = ae.merge(flags, on="article_id", validate="one_to_one")
    ae = ae.loc[~ae.is_routine, ["article_id", "event_id"]]
    at = pd.read_parquet(paths["article_terms"], columns=["article_id", "term", "term_type", "date"])
    if args.smoke:
        ids = smoke_ids(ev)
        ev = ev[ev.event_id.isin(ids)]
        choices = terms[["term_type", "term"]].drop_duplicates().head(12)
        terms = terms[terms.set_index(["term_type", "term"]).index.isin(pd.MultiIndex.from_frame(choices))]
        save(out / "smoke_sample.json", {"events": ids, "event_rows": len(ev), "term_rows": len(terms)})
    t = time.perf_counter()
    bm, term_eps = cb.detect_term_branch_trends(terms, corp, params)
    save(out / "shared_term_status.json", {"seconds": time.perf_counter() - t, "episodes": len(term_eps)})
    del terms
    for name in pending:
        d = out / name
        d.mkdir(exist_ok=True)
        config = variant_config(name, cfg, params, tol)
        save(d / "config.json", config)
        t = time.perf_counter()
        save(d / "status.json", {"state": "running"})
        try:
            daily, eps = cb.detect_event_branch_trends(ev, corp, meta, params,
                                                       omit_gate=config["omit_gate"], bridge_gaps=config["bridge_gaps"])
            assert not (daily.is_burst_day & ~daily.is_valid_corpus_day).any()
            cat = cb.build_cross_branch_trend_catalog(eps, copy.deepcopy(term_eps), ae, at, time_tolerance_days=tol)
            if cat.duplicated(EP_KEY).any():
                raise ValueError("Duplicate content key in catalog")
            elapsed = time.perf_counter() - t
            if name == "full":
                with patch.object(cb, "evaluate_burst_day_criteria", original_gate):
                    ref, ref_eps = cb.detect_event_branch_trends(ev, corp, meta, params)
                    ref_cat = cb.build_cross_branch_trend_catalog(ref_eps, copy.deepcopy(term_eps), ae, at, time_tolerance_days=tol)
                compare(daily, ref, EVENT_KEY)
                compare(cat, ref_cat, EP_KEY)
                checks = {"same_input_original_conjunction": "match", "same_input_original_default_segmentation": "match"}
                if not args.smoke:
                    for k, frame, keys in zip(BASELINE, (daily, bm, cat), (EVENT_KEY, TERM_KEY, EP_KEY)):
                        checks[k] = "not_compared_nonreference_or_unverified"
                        if k in comparison:
                            details = compare(frame, pd.read_parquet(paths[k]), keys, artifact=True)
                            checks[k] = {"status": "match", "diagnostic_drift": details}
                save(out / "baseline_verification.json", checks)
            daily.to_parquet(d / "bursts_event_daily.parquet", index=False)
            cat.to_parquet(d / "trend_catalog.parquet", index=False)
            outputs = {p: sha(d / p) for p in ("bursts_event_daily.parquet", "trend_catalog.parquet", "config.json")}
            save(d / "status.json", {"state": "complete", "runtime_seconds": elapsed,
                                      "wall_seconds": time.perf_counter() - t, "outputs": outputs,
                                      "manifest_sha256": sha(out / "manifest.json")})
            print(f"{name}: {int(daily.is_burst_day.sum())} burst rows, {len(eps)} event episodes ({elapsed:.2f}s)", flush=True)
        except Exception:
            save(d / "status.json", {"state": "failed", "wall_seconds": time.perf_counter() - t,
                                      "error": traceback.format_exc()})
            raise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-id", required=True)
    p.add_argument('--runs-root', type=Path, default=ROOT / 'results/ablation', help='Parent directory containing detector runs')
    p.add_argument("--data-root", type=Path)
    p.add_argument("--experiment-config", type=Path)
    p.add_argument("--set", action="append", default=[], metavar="KEY=VALUE")
    p.add_argument("--variant", action="append", choices=VARIANTS)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--smoke", action="store_true")
    mode.add_argument("--evaluate-only", action="store_true")
    p.add_argument("--supplemental-labels", type=Path, action='append', help='Repeat for successive copies of the same issued batch')
    p.add_argument("--batch-manifest", type=Path)
    p.add_argument("--phase7-xlsx", type=Path)
    p.add_argument("--cohort", choices=['fixed-cohort', 'end-to-end'])
    p.add_argument("--evaluation-out", type=Path, help="Separate output directory for --evaluate-only")
    p.add_argument('--log', type=Path, help='New project-local log file')
    args = p.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", args.run_id):
        p.error("Invalid --run-id")
    try:
        runs_root = output_path(args.runs_root, '--runs-root')
        out = output_path(runs_root / args.run_id, '--run-id')
        log = output_path(args.log, '--log') if args.log else None
        paths = paths_for(args.data_root)
        if args.evaluate_only:
            if args.experiment_config or args.set or args.variant or args.cohort or not args.evaluation_out:
                p.error("--evaluate-only requires --evaluation-out, and reads stored config (no overrides/variants)")
            dest = output_path(args.evaluation_out, '--evaluation-out')
            if dest == out or out in dest.parents:
                p.error("--evaluation-out must be outside the source run")
            if log and (log == dest or log == out or dest in log.parents or out in log.parents):
                p.error('--log must be separate from the run and evaluation directories')
            from ablation_evaluate import evaluate
            require_space(dest, 4 * MIB)
            with output_log(log):
                evaluate(out, paths, args.supplemental_labels, dest, args.phase7_xlsx, args.batch_manifest)
        else:
            if args.evaluation_out or args.supplemental_labels or args.phase7_xlsx or args.batch_manifest:
                p.error("evaluation output/labels require --evaluate-only")
            if log and (log == out or out in log.parents):
                p.error('--log must be separate from the detector directory')
            require_space(out, (2 if args.smoke else 64) * MIB)
            cfg = load_yaml_config('ablation')
            if cfg.get('variants') != VARIANTS:
                p.error('configs/ablation.yaml variants must match the seven predefined one-condition ablations')
            td, resolved = resolve(ROOT, args.experiment_config, args.set)
            resolved['eligibility'] = eligibility(resolved, read(ROOT / 'configs/ablation_reference.json'), args.cohort)
            out.mkdir(parents=True, exist_ok=True)
            with output_log(log):
                detect(out, paths, cfg, td, resolved, args)
    except (ValueError, OSError) as exc:
        p.exit(2, f"Run refused: {exc}\n")


if __name__ == "__main__":
    # Ensure helpers import this very module when invoked as a script.
    sys.modules["run_ablation"] = sys.modules[__name__]
    main()