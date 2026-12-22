"""Offline scoring and blinded annotation export for saved ablation runs."""
from collections import defaultdict
import math
from pathlib import Path

import pandas as pd

import ablation_annotations as ann
from ablation_paths import output_path
from run_ablation import EP_KEY, ROOT, csv, file_record, read, save, sha, verified_variant

KEY = EP_KEY[1:]
EVIDENCE = ["peak_date", "duration_days", "total_burst_articles", "peak_daily_articles", "n_sources", "burst_weight"]


def keys(frame):
    return list(frame[KEY].itertuples(index=False, name=None))


def binary(value):
    return int(value) if value in ("0", "1") else None


def article_groups(paths, ids):
    ae = pd.read_parquet(paths['article_events'], columns=['article_id', 'event_id', 'match_score'])
    ae = ae[ae.event_id.isin(ids)]
    flags = pd.read_parquet(paths['article_routine_flags'], columns=['article_id', 'is_routine'])
    ae = ae.merge(flags, on='article_id', how='left', validate='one_to_one')
    if ae.is_routine.isna().any():
        raise ValueError('Routine flag missing for a review article')
    ae = ae.loc[~ae.is_routine]
    arts = pd.read_parquet(paths['articles_clean'], columns=['article_id', 'date', 'source', 'title', 'url'])
    joined = ae.merge(arts, on='article_id', how='left', validate='one_to_one', indicator=True)
    if joined['_merge'].ne('both').any():
        raise ValueError('Missing articles_clean row for a review article')
    joined['date'] = pd.to_datetime(joined.date).dt.strftime('%Y-%m-%d')
    return dict(tuple(joined.groupby('event_id', sort=False)))


def original_evidence(articles, key):
    eid, start, end = key
    g = articles[eid]
    g = g[g.date.between(start, end)].sort_values(['date', 'match_score'], ascending=[True, False])
    g = g.drop_duplicates('title').head(8)
    return (' || '.join(f'[{r.date} | {r.source}] {str(r.title).strip()}' for r in g.itertuples()),
            ' | '.join(str(u).strip() for u in g.url.head(3) if pd.notna(u)))


def historical_labels(paths, source, run, dependency_records):
    template = paths["phase7_review_sample"]
    snapshot = template.with_suffix(".manifest.json")
    frozen = paths["trend_catalog"]
    sources = {p.name: file_record(p) for p in (source, template, snapshot, frozen)}
    old = ann.validate([ann.normalize(r) for r in csv(template).to_dict('records')])
    labels, parsing = ann.load_workbook(source)
    manifest = read(snapshot)
    digest = sources[frozen.name]['sha256']
    decisions_path = template.with_name("phase7_adjudication.json")
    approved = {}
    if decisions_path.is_file():
        decisions = read(decisions_path)
        if (decisions["workbook_sha256"], decisions["catalog_sha256"]) == (
                sources[source.name]["sha256"], digest):
            approved = decisions["user_decisions"]
            sources[decisions_path.name] = file_record(decisions_path)
    cat = pd.read_parquet(frozen).query("branch == 'event'")
    if cat.duplicated(KEY).any():
        raise ValueError('Duplicate frozen catalog episode keys')
    ref = {k: row for k, row in zip(keys(cat), cat.to_dict("records"))}
    original = dict(zip(old.sample_order, old.to_dict('records')))
    if len(labels) != len(old) or len(old) != manifest['samples'] or digest != manifest['catalog_sha256']:
        raise ValueError('Workbook/template/snapshot manifest count or catalog hash mismatch')
    articles = article_groups(paths, set(old.object_id))
    reusable = digest == run['inputs'].get('trend_catalog', {}).get('sha256')
    rank_checked = tuple(keys(old.head(100))) == tuple(keys(cat.head(100)))
    stats = {"status": "checked", "snapshot_hash_matches": True, "run_eligible_for_reuse": reusable,
             "template_top100_order_matches_snapshot": rank_checked, "rows": len(labels), **parsing,
             "sources": sources, 'evidence_sources': dependency_records,
             'articles_clean_status': 'current hash; original snapshot hash not available; sampled titles/URLs reconstructed',
             'raw_primary_top': {k: int(labels.label_primary.head(k).eq('1').sum()) for k in (25, 50, 100)},
             "label_values": {col: labels[col].value_counts().to_dict() if col in labels else None
                              for col in ("label_primary", "label_secondary", "label_final")},
             "primary_ungraded": int(labels.label_primary.eq("").sum()),
             "dual_binary": 0, "disagreements": 0, "unresolved_disagreements": 0,
             "verified_content": 0, "mismatches": [], "accepted_url_differences": [],
             'verified_display_conversions': []}
    result, rows = {}, []
    for k, row in zip(keys(labels), labels.to_dict("records")):
        a, b = (binary(row[field]) for field in ann.LABELS[:2])
        dual = a is not None and b is not None
        conflict = dual and a != b
        y, resolution = ann.judgment(row)
        stats["dual_binary"] += dual
        stats["disagreements"] += conflict
        stats["unresolved_disagreements"] += conflict and y is None
        base, tpl = ref.get(k), original[row['sample_order']]
        differences = [c for c in (*KEY, 'sample_pool', 'year', *EVIDENCE[:-1], *ann.TEXT_EVIDENCE)
                       if row[c] != tpl[c]]
        converted = []
        if ('event_name' in differences and row['event_name_quote_prefix']
                and "'" + row['event_name'] == tpl['event_name']):
            differences.remove('event_name')
            converted.append('Excel quote-prefix')
        if row['burst_weight'] != tpl['burst_weight']:
            if row['weight_dot_grouped'] and ann.number(row['weight_dot_grouped']) == tpl['burst_weight']:
                converted.append('Excel dot grouping')
            else:
                differences.append('burst_weight')
        if (base is None or tpl['peak_date'] != base['peak_date'] or
                any(float(tpl[c]) != float(base[c]) for c in EVIDENCE[1:-1]) or
                not math.isclose(float(tpl['burst_weight']), float(base['burst_weight']), rel_tol=0, abs_tol=0.000500000001)
                or tpl['event_name'] != base['name'] or int(tpl['year']) != int(base['year'])):
            differences.append('catalog_snapshot')
        if k[0] not in articles or original_evidence(articles, k) != tuple(tpl[c] for c in ann.TEXT_EVIDENCE[-2:]):
            differences.append('reconstructed_titles_or_urls')
        same = not differences
        decision = approved.get(row["sample_order"], {})
        accepted_url = (differences == ["sample_urls"] and y is not None
                        and decision.get("accepted_evidence_difference") == "sample_urls"
                        and decision.get("accepted_label") == y)
        usable = same or accepted_url
        if accepted_url:
            stats["accepted_url_differences"].append(int(row["sample_order"]))
            resolution = "user_accepted_url_difference"
        if converted and 'catalog_snapshot' not in differences:
            stats['verified_display_conversions'].append({'sample_order': int(row['sample_order']), 'rules': converted})
        stats["verified_content"] += same
        if differences:
            stats['mismatches'].append({'sample_order': int(row['sample_order']), 'fields': differences})
        if reusable:
            fields = tuple(base[c] for c in (*EVIDENCE, 'name')) if base else None
            result[k] = (y if usable else None, fields, resolution if usable else 'evidence_mismatch')
        rows.append(dict(zip(KEY, k), source_row=int(row["sample_order"]),
                         trend_id_audit_only=row["trend_id"], label_primary=row["label_primary"],
                         label_secondary=row["label_secondary"], label_final_source=row.get("label_final", ""),
                         usable_label=y if usable and reusable else None, verified_content=same,
                         resolution=resolution, mismatch_fields='|'.join(differences)))
    stats["usable_labels"] = sum(y is not None for y, _, _ in result.values())
    return result, stats, rows


def components(base, alt):
    by_event = defaultdict(lambda: [[], []])
    for side, items in enumerate((base, alt)):
        for key in items:
            by_event[key[0]][side].append(key)
    for eid, (left, right) in by_event.items():
        graph = {(s, k): set() for s, arr in enumerate((left, right)) for k in arr}
        for a in left:
            for b in right:
                if max(a[1], b[1]) <= min(a[2], b[2]):
                    graph[0, a].add((1, b))
                    graph[1, b].add((0, a))
        while graph:
            todo = [next(iter(graph))]
            found = [[], []]
            while todo:
                node = todo.pop()
                if node in graph:
                    todo.extend(graph.pop(node))
                    found[node[0]].append(node[1])
            a, b = map(sorted, found)
            la, lb = len(a), len(b)
            kind = ("added" if not la else "removed" if not lb else
                    "exact" if a == b else "one_to_one_changed" if la == lb == 1 else
                    "split" if la == 1 else "merge" if lb == 1 else "complex")
            yield eid, kind, a, b


def overlap(a, b):
    a, b = set(a), set(b)
    return len(a & b), len(a & b) / len(a) if a else None, len(a & b) / len(a | b) if a | b else None


def review_id(k, fingerprint):
    return ann.digest([fingerprint, k])[:24]


def evaluate(source, paths, supplemental, out, workbook=None, batch_manifest=None):
    source, out = source.resolve(), output_path(out, '--evaluation-out')
    if out == source or source in out.parents or out.exists():
        raise ValueError('Evaluation requires a new directory outside the detector run')
    run = read(source / "manifest.json")
    cfg = run["config"]
    if run.get('smoke'):
        raise ValueError('Smoke outputs are not eligible for Phase 7 evaluation')
    if workbook is None:
        workbook = paths['phase7_workbook']
    if workbook.suffix.lower() != '.xlsx' or not workbook.is_file():
        raise ValueError(f'Phase 7 workbook not found at {workbook}; pass --phase7-xlsx for a different file')
    if bool(supplemental) != bool(batch_manifest):
        raise ValueError('Legacy supplemental provenance unverified: supply a v2 --batch-manifest and its completed CSV; otherwise re-review')
    dependencies = {k: file_record(paths[k]) for k in ('articles_clean', 'article_events', 'article_routine_flags')}
    for k in ("article_events", "article_routine_flags"):
        if dependencies[k]['sha256'] != run["inputs"].get(k, {}).get("sha256"):
            raise ValueError(f"Review dependency changed: {k}; restore the run's input")
    fingerprint = sha(source / 'manifest.json')
    cats, statuses = {}, {}
    for variant in cfg["variants"]:
        d = source / variant
        statuses[variant] = verified_variant(source, variant, run)
        whole = pd.read_parquet(d / 'trend_catalog.parquet')
        if whole.duplicated(EP_KEY).any():
            raise ValueError(f'Duplicate catalog keys: {variant}')
        cats[variant] = whole.query("branch == 'event'")
        dependencies[f'{variant}/trend_catalog'] = file_record(d / 'trend_catalog.parquet')
    dependencies['full/bursts_event_daily'] = file_record(source / 'full/bursts_event_daily.parquet')
    history, audit, historical_rows = historical_labels(paths, workbook, run, dependencies)
    base = cats["full"]
    origin = keys(base)
    origin_set = set(origin)
    cutoff = max(cfg["episode_k"])
    template = paths["phase7_review_sample"]
    sample = ann.validate([ann.normalize(r) for r in csv(template).to_dict('records')])
    audit['template_top_membership_matches_full'] = {k: set(keys(sample.head(k))) == set(origin[:k]) for k in cfg['episode_k']}
    audit['template_top_order_matches_full'] = {k: keys(sample.head(k)) == origin[:k] for k in cfg['episode_k']}
    pool, mapping = {}, []
    for v, cat in cats.items():
        top = cat.head(cutoff)
        for i, (k, row) in enumerate(zip(keys(top), top.to_dict("records")), 1):
            historical = history.get(k)
            y, state = None, 'missing'
            if historical and historical[1] == tuple(row[c] for c in (*EVIDENCE, 'name')):
                y, state = historical[0], historical[2]
            if y is None and state != 'missing_primary' and historical and state == 'missing':
                state = 'episode_evidence_changed'
            rid = review_id(k, fingerprint)
            if y is None:
                if rid in pool and (pool[rid][0] != k or pool[rid][1]['name'] != row['name']):
                    raise ValueError(f'Incompatible displayed evidence for episode {k}')
                pool[rid] = (k, row)
            mapping.append(dict(variant=v, rank=i, review_id=rid, historical_label=y, status=state, **dict(zip(KEY, k))))

    batch, batch_spec = make_batch(source, paths, pool, cfg['batch_seed'], dependencies, fingerprint)
    added_labels = {}
    supplemental_files = []
    if supplemental:
        issued = read(batch_manifest)
        supplemental_files = [supplemental] if isinstance(supplemental, Path) else supplemental
        for file in supplemental_files:
            for rid, label in import_supplemental(csv(file), issued, batch_spec).items():
                prior = added_labels.get(rid, '')
                if prior in ('0', '1') and label in ('0', '1') and label != prior:
                    raise ValueError(f'Conflicting supplemental judgments: {rid}')
                if prior not in ('0', '1'):
                    added_labels[rid] = label or prior
        batch_spec = issued
        batch['batch_id'] = issued['batch_id']
    mapdf = pd.DataFrame(mapping, columns=["variant", "rank", "review_id", "historical_label", 'status', *KEY])
    supplied = mapdf.review_id.map(added_labels)
    mapdf["evaluation_label"] = mapdf.historical_label.fillna(supplied.map(binary))
    mapdf.loc[supplied.eq('CHUA_RO') & mapdf.historical_label.isna(), 'status'] = 'unclear'
    remaining = set(mapdf.loc[mapdf.evaluation_label.isna(), 'review_id']) & set(pool)
    out.mkdir(parents=True, exist_ok=False)
    save(out / 'label_audit.json', audit)
    pd.DataFrame(historical_rows).to_csv(out / 'verified_historical_labels.csv', index=False, encoding='utf-8-sig')
    mapdf.to_csv(out / "review_mapping_private.csv", index=False, encoding="utf-8-sig")
    batch.to_csv(out / 'review_batch_issued_blind.csv', index=False, encoding='utf-8-sig')
    batch.loc[batch.review_id.isin(remaining)].to_csv(out / 'review_batch_remaining_blind.csv', index=False, encoding='utf-8-sig')
    save(out / 'review_batch_manifest_private.json', batch_spec)
    mapdf.loc[mapdf.review_id.isin(remaining)].to_csv(out / 'remaining_private.csv', index=False, encoding='utf-8-sig')

    rows, edges, examples = [], [], []
    for v, cat in cats.items():
        this = keys(cat)
        daily = pd.read_parquet(source / v / "bursts_event_daily.parquet", columns=["event_id", "date", "is_burst_day"])
        burst = daily[daily.is_burst_day]
        duration = cat.duration_days
        row = {"variant": v, "events_with_burst": burst.event_id.nunique(), "event_burst_days": len(burst),
               "distinct_calendar_burst_days": burst.date.nunique(), "episodes": len(cat),
               "episode_added_exact": len(set(this) - origin_set), "episode_removed_exact": len(origin_set - set(this)),
               "duration_min": duration.min(), "duration_p25": duration.quantile(.25), "duration_median": duration.median(),
               "duration_p75": duration.quantile(.75), "duration_p90": duration.quantile(.90), "duration_max": duration.max(),
               "duration_1d": int(duration.eq(1).sum()), "duration_2d": int(duration.eq(2).sum()),
               "duration_3plus": int(duration.ge(3).sum()), "cross_branch_rate": cat.cross_branch_confirmed.mean(),
               "runtime_seconds": statuses[v]["runtime_seconds"]}
        for kind in ("added", "removed", "split", "merge", "complex", "one_to_one_changed", "exact"):
            row[f"components_{kind}"] = 0
        for eid, kind, a, b in components(origin, this):
            row[f"components_{kind}"] += 1
            if kind != "exact":
                edges.append({"variant": v, "object_id": eid, "kind": kind,
                              "full": "; ".join(f"{k[1]}..{k[2]}" for k in a),
                              "variant_intervals": "; ".join(f"{k[1]}..{k[2]}" for k in b)})
        e_k = cfg["event_k"]
        for metric, value in zip(("intersection", "overlap", "jaccard"), overlap(
                base.object_id.drop_duplicates().head(e_k), cat.object_id.drop_duplicates().head(e_k))):
            row[f"event_top{e_k}_{metric}"] = value
        for k in cfg["episode_k"]:
            for metric, value in zip(("intersection", "overlap", "jaccard"), overlap(origin[:k], this[:k])):
                row[f"episode_top{k}_{metric}"] = value
            subset = mapdf[mapdf.variant.eq(v)].head(k)
            scores = pd.to_numeric(subset.evaluation_label).dropna()
            pending = subset.loc[subset.evaluation_label.isna(), 'status']
            unresolved = pending.isin({'unclear', 'disagreement', 'evidence_mismatch', 'episode_evidence_changed'}).sum()
            row.update({f"top{k}_available": len(subset), f"top{k}_labeled": len(scores),
                        f"top{k}_reused": int(subset.historical_label.notna().sum()),
                        f"top{k}_positive": int(scores.eq(1).sum()), f"top{k}_negative": int(scores.eq(0).sum()),
                        f"top{k}_unresolved": int(unresolved), f"top{k}_missing": int(len(pending) - unresolved),
                        f"top{k}_label_coverage": len(scores) / k,
                        f"top{k}_precision_on_labeled_subset": scores.mean() if len(scores) else None,
                        f"precision_at_{k}": scores.mean() if len(scores) == k else None})
        new = cat.loc[[k not in origin_set for k in this]].head(4)
        examples.extend(new.assign(variant=v)[["variant", *KEY, "name", "burst_weight", "cross_branch_confirmed"]].to_dict("records"))
        rows.append(row)
    pd.DataFrame(rows).to_csv(out / "summary.csv", index=False)
    pd.DataFrame(edges, columns=["variant", "object_id", "kind", "full", "variant_intervals"]).to_csv(out / "episode_changes.csv", index=False)
    pd.DataFrame(examples).to_csv(out / "disagreement_examples.csv", index=False, encoding="utf-8-sig")
    save(out / 'evaluation_manifest.json', {
        'detector': {'source_run': source.name, 'manifest_sha256': fingerprint,
                     'status_sha256': {v: sha(source / v / 'status.json') for v in cats}},
        'evaluation': {'code': {'ablation_evaluate.py': sha(Path(__file__)),
                                'run_ablation.py': sha(Path(__file__).with_name('run_ablation.py'))},
                       'missing_label_union': len(remaining), 'cutoffs': cfg['episode_k'],
                       'remaining_batch': {'file': 'review_batch_remaining_blind.csv',
                                           'manifest': 'review_batch_manifest_private.json',
                                           'schema_version': batch_spec['schema_version'], 'is_subset_of_issued': True}},
        'annotation': {'workbook_sha256': audit['sources'][workbook.name]['sha256'],
                        'batch_id': batch_spec['batch_id'], 'supplemental': [file_record(f) for f in supplemental_files],
                       'input_batch_manifest': file_record(batch_manifest) if batch_manifest else None},
        'outputs_sha256': {p.name: sha(p) for p in sorted(out.iterdir()) if p.is_file()}})
    print(f"Evaluation: {len(rows)} variants; {len(remaining)} unique episodes still without usable labels.", flush=True)


DISPLAY = ['event_name', 'onset_date', 'end_date', 'daily_evidence', 'article_titles_and_urls']
BATCH_COLUMNS = ['batch_id', 'review_id', 'evidence_sha256', *DISPLAY, 'label_final', 'note']
# Only change this version when the batch evidence contract changes.
BATCH_GENERATOR = ann.digest('phase7-blind-v2: frozen union, original display and seeded order')
LEGACY_GENERATORS = (
    '9632d621ac1b85678de707d28e474d558b2970e4749f0273721b5250281ecab4',
    '590f59fa878cfa669ecf599daf84f9c28203f4a825984a8522b191ded10ef7ab',
)
LEGACY_CANONICALIZERS = (
    'ee667d8dfa2f5237c3005e73a46cedfe3e182070e1b77719c3c1f6e4d0b09ef0',
    '781824138eeadee35ed1dd6d437103d4fc1ed44dda2fda22152f4b60d1c37a19',
)


def import_supplemental(frame, supplied_manifest, expected):
    # Accept the known pre-refactor v2 producer (CRLF/LF), but still compare
    # all dependencies, identities and evidence against reconstruction.
    generator = supplied_manifest.get('generator_sha256')
    canonicalizer = supplied_manifest.get('canonicalization_sha256')
    if generator in LEGACY_GENERATORS and canonicalizer in LEGACY_CANONICALIZERS:
        expected = {**expected, 'generator_sha256': generator, 'canonicalization_sha256': canonicalizer}
        expected.pop('batch_id')
        expected['batch_id'] = ann.digest(expected)
    if supplied_manifest.get('schema_version') != 2 or supplied_manifest != expected:
        raise ValueError('Unverified or different review batch; restore its exact evidence or issue a new blinded batch')
    if set(frame.columns) != set(BATCH_COLUMNS) or frame.review_id.duplicated().any():
        raise ValueError('Supplemental schema/duplicate IDs invalid (legacy CSV is unverified)')
    labels = {}
    for row in frame.to_dict('records'):
        r = expected['items'].get(row['review_id'])
        if (not r or row['batch_id'] != expected['batch_id'] or row['evidence_sha256'] != r['evidence_sha256']
                or ann.digest([r['key'], [ann.text(row[c]) for c in DISPLAY]]) != r['evidence_sha256']):
            raise ValueError(f"Review identity or displayed evidence changed: {row['review_id']}")
        value = row['label_final']
        # Missing scalars are blanks; the literal CSV token "NaN" is invalid.
        labels[row['review_id']] = '' if pd.isna(value) else ann.label(value)
    return labels


def make_batch(run, paths, pool, seed, dependencies, source_hash):
    cols = ['review_id', *DISPLAY]
    rows = []
    if pool:
        ids = {k[0] for k, _ in pool.values()}
        daily = pd.read_parquet(run / "full/bursts_event_daily.parquet")
        daily = {eid: g for eid, g in daily[daily.event_id.isin(ids)].groupby("event_id")}
        groups = article_groups(paths, ids)
        for rid, ((eid, start, end), r) in sorted(pool.items()):
            d = daily[eid]
            # Window includes up to three observed calendar days of context on either side.
            lo = (pd.Timestamp(start) - pd.Timedelta(days=3)).date().isoformat()
            hi = (pd.Timestamp(end) + pd.Timedelta(days=3)).date().isoformat()
            d = d[d.date.astype(str).between(lo, hi)]
            evidence = "\n".join(f"{x.date}: {x.article_count:g} articles / baseline {x.expected_baseline:.3g}"
                                 if x.is_valid_corpus_day else f"{x.date}: MASKED" for x in d.itertuples())
            a = groups[eid]
            a = a[a.date.between(start, end)].sort_values(['date', 'source', 'article_id'])
            titles = "\n".join(f"{x.date} | {x.source} | {x.title} | {x.url}" for x in a.itertuples())
            rows.append([rid, *map(ann.text, (r['name'], start, end, evidence, titles))])
    batch = pd.DataFrame(rows, columns=cols, dtype=str)
    batch = batch.sample(frac=1, random_state=seed).reset_index(drop=True)
    items = {r: {'key': list(pool[r][0]), 'evidence_sha256': ann.digest([pool[r][0], fields])}
             for r, *fields in rows}
    criteria = ROOT / "docs/phase7_review_criteria.txt"
    manifest = {'schema_version': 2, 'source_run': run.name, 'source_manifest_sha256': source_hash,
                'dependencies_sha256': {k: v['sha256'] for k, v in dependencies.items()},
                'generator_sha256': BATCH_GENERATOR,
                'canonicalization_sha256': ann.digest(Path(ann.__file__).read_text(encoding='utf-8')),
                'criteria_version': 'phase7-blind-v2', 'criteria_sha256': sha(criteria),
                'items': items, 'seed': seed}
    manifest['batch_id'] = ann.digest(manifest)
    batch['batch_id'] = manifest['batch_id']
    batch['evidence_sha256'] = batch.review_id.map({r: m['evidence_sha256'] for r, m in items.items()})
    batch['label_final'] = batch['note'] = ''
    return batch[BATCH_COLUMNS], manifest