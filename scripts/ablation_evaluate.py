"""Offline scoring and blinded annotation export for saved ablation runs."""
from collections import defaultdict
import hashlib
import math
from pathlib import Path

import pandas as pd

from run_ablation import EP_KEY, csv, read, save, sha, verified_variant

KEY = EP_KEY[1:]
EVIDENCE = ["peak_date", "duration_days", "total_burst_articles", "peak_daily_articles", "n_sources", "burst_weight"]


def keys(frame):
    return list(frame[KEY].itertuples(index=False, name=None))


def binary(value):
    return int(value) if value in ("0", "1") else None


def historical_labels(out, paths, cfg):
    template = paths["annotations_dir"] / "trend_precision_samples/phase7_trend_precision_160.csv"
    source = paths["processed_dir"].parent / cfg["label_export"]
    snapshot = template.with_suffix(".manifest.json")
    frozen = paths["trend_catalog"]
    if not all(p.is_file() for p in (template, source, snapshot, frozen)):
        save(out / "label_audit.json", {"status": "missing_sources", "missing": [str(p) for p in (template, source, snapshot, frozen) if not p.is_file()]})
        return {}, None
    old, labels = csv(template).rename(columns={"event_id": "object_id"}), csv(source).rename(columns={"event_id": "object_id"})
    digest = sha(frozen)
    cat = pd.read_parquet(frozen).query("branch == 'event'")
    ref = {k: row for k, row in zip(keys(cat), cat.to_dict("records"))}
    if old.duplicated(KEY).any() or labels.duplicated(KEY).any():
        raise ValueError("Duplicate historical label content keys")
    original = {k: row for k, row in zip(keys(old), old.to_dict("records"))}
    verified = digest == read(snapshot)["catalog_sha256"] and len(old) == read(snapshot)["samples"]
    stats = {"status": "checked", "snapshot_hash_matches": verified, "rows": len(labels),
             "sources": {str(p): sha(p) for p in (source, template, snapshot, frozen)},
             "label_values": {col: labels[col].value_counts().to_dict() if col in labels else None
                              for col in ("label_primary", "label_secondary", "label_final")},
             "primary_ungraded": int(labels.label_primary.eq("").sum()),
             "secondary_assigned": int(labels.secondary_annotator.ne("").sum()),
             "secondary_assigned_without_binary": int((labels.secondary_annotator.ne("") & ~labels.label_secondary.isin(["0", "1"])).sum()),
             "dual_binary": 0, "disagreements": 0, "unresolved_disagreements": 0, "verified_content": 0,
             "identity_matches": 0, "evidence_mismatches": 0}
    result, rows = {}, []
    for k, row in zip(keys(labels), labels.to_dict("records")):
        a, b, f = (binary(row.get("label_" + field)) for field in ("primary", "secondary", "final"))
        dual = a is not None and b is not None
        conflict = dual and a != b
        unresolved = conflict and f is None
        stats["dual_binary"] += dual
        stats["disagreements"] += conflict
        stats["unresolved_disagreements"] += unresolved
        base, tpl = ref.get(k), original.get(k)
        identity = bool(verified and base and tpl and row["peak_date"] == tpl["peak_date"] == base["peak_date"]
                        and all(float(row[c]) == float(tpl[c]) == float(base[c]) for c in EVIDENCE[1:-1])
                        and float(row["burst_weight"]) == float(tpl["burst_weight"])
                        and math.isclose(float(tpl["burst_weight"]), float(base["burst_weight"]), rel_tol=0, abs_tol=0.000500000001))
        same = identity and all(row[c] == tpl[c] for c in ("sample_article_titles", "sample_urls"))
        stats["identity_matches"] += identity
        stats["evidence_mismatches"] += identity and not same
        stats["verified_content"] += same
        # Explicit CHUA_RO in a final column is not a binary adjudication.
        final_token = row.get("label_final", "")
        y = f if f is not None else (a if not unresolved and not final_token else None)
        if same and y is not None:
            result[k] = (y, tuple(base[c] for c in EVIDENCE))
        rows.append(dict(zip(KEY, k), source_row=int(row["sample_order"]),
                         trend_id_audit_only=row["trend_id"], label_primary=row["label_primary"],
                         label_secondary=row["label_secondary"], label_final_source=row.get("label_final", ""),
                         usable_label=y if same else None, verified_content=same, unresolved_disagreement=unresolved))
    stats["usable_labels"] = len(result)
    save(out / "label_audit.json", stats)
    pd.DataFrame(rows).to_csv(out / "verified_historical_labels.csv", index=False, encoding="utf-8-sig")
    return result, digest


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
    return hashlib.sha256(repr((fingerprint, k)).encode()).hexdigest()[:24]


def evaluate(source, paths, supplemental, out):
    run = read(source / "manifest.json")
    cfg = run["config"]
    # Recheck evidence dependencies and reject against changed article assignments.
    for k in ("article_events", "article_routine_flags"):
        if sha(paths[k]) != run["inputs"].get(k, {}).get("sha256"):
            raise ValueError(f"Review dependency changed: {k}; restore the run's input")
    out.mkdir(parents=True, exist_ok=True)
    history, frozen_digest = ({}, None)
    if "trend_catalog" in run["inputs"]:
        history, frozen_digest = historical_labels(out, paths, cfg)
        if frozen_digest != run["inputs"]["trend_catalog"]["sha256"]:
            history = {}
    else:
        save(out / "label_audit.json", {"status": "historical_labels_not_reused_on_unverified_reference"})
    fingerprint = (run["inputs"]["event_daily_ts"]["sha256"] if run.get("schema_version") != 2
                   else sha(source / "manifest.json"))
    cats, statuses = {}, {}
    for variant in cfg["variants"]:
        d = source / variant
        if not (d / "status.json").is_file():
            continue
        st = read(d / "status.json")
        if st["state"] != "complete":
            continue
        st = verified_variant(source, variant, run)
        statuses[variant] = st
        cats[variant] = pd.read_parquet(d / "trend_catalog.parquet").query("branch == 'event'")
    base = cats["full"]
    origin = keys(base)
    origin_set = set(origin)
    cutoff = max(cfg["episode_k"])
    pool, mapping = {}, []
    for v, cat in cats.items():
        top = cat.head(cutoff)
        for i, (k, row) in enumerate(zip(keys(top), top.to_dict("records")), 1):
            historical = history.get(k)
            y = historical[0] if historical and historical[1] == tuple(row[c] for c in EVIDENCE) else None
            rid = review_id(k, fingerprint)
            if y is None:
                pool[rid] = (k, row)
            mapping.append(dict(variant=v, rank=i, review_id=rid, historical_label=y, **dict(zip(KEY, k))))

    added_labels = {}
    if supplemental:
        supplied = csv(supplemental)
        if supplied.review_id.duplicated().any():
            raise ValueError("Duplicate review_id in supplemental labels")
        unknown = set(supplied.review_id) - set(pool)
        if unknown or not supplied.label_final.isin(["", "0", "1", "CHUA_RO"]).all():
            raise ValueError("Unknown review_id or invalid label_final in supplemental labels")
        added_labels = {r: binary(y) for r, y in zip(supplied.review_id, supplied.label_final)}
    save(out / "evaluation_manifest.json", {"source_manifest_sha256": sha(source / "manifest.json"),
          "supplemental_labels": str(supplemental.resolve()) if supplemental else None,
          "supplemental_sha256": sha(supplemental) if supplemental else None, "evaluation_code_sha256": sha(Path(__file__))})
    mapdf = pd.DataFrame(mapping, columns=["variant", "rank", "review_id", "historical_label", *KEY])
    mapdf["evaluation_label"] = mapdf.historical_label.fillna(mapdf.review_id.map(added_labels))
    mapdf.to_csv(out / "review_mapping_private.csv", index=False, encoding="utf-8-sig")
    make_batch(source, out, paths, pool, cfg["batch_seed"])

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
            row.update({f"top{k}_available": len(subset), f"top{k}_labeled": len(scores),
                        f"top{k}_label_coverage": len(scores) / k,
                        f"top{k}_precision_on_labeled_subset": scores.mean() if len(scores) else None,
                        f"precision_at_{k}": scores.mean() if len(scores) == k else None})
        new = cat.loc[[k not in origin_set for k in this]].head(4)
        examples.extend(new.assign(variant=v)[["variant", *KEY, "name", "burst_weight", "cross_branch_confirmed"]].to_dict("records"))
        rows.append(row)
    pd.DataFrame(rows).to_csv(out / "summary.csv", index=False)
    pd.DataFrame(edges, columns=["variant", "object_id", "kind", "full", "variant_intervals"]).to_csv(out / "episode_changes.csv", index=False)
    pd.DataFrame(examples).to_csv(out / "disagreement_examples.csv", index=False, encoding="utf-8-sig")
    print(f"Evaluation: {len(rows)} variants; {len(pool)} unique episodes without reusable historical labels.", flush=True)


def make_batch(run, out, paths, pool, seed):
    cols = ["review_id", "event_name", "onset_date", "end_date", "daily_evidence",
            "article_titles_and_urls", "label_final", "note"]
    rows = []
    if pool:
        ids = {k[0] for k, _ in pool.values()}
        daily = pd.read_parquet(run / "full/bursts_event_daily.parquet")
        daily = {eid: g for eid, g in daily[daily.event_id.isin(ids)].groupby("event_id")}
        ae = pd.read_parquet(paths["article_events"], columns=["article_id", "event_id"])
        ae = ae[ae.event_id.isin(ids)]
        flags = pd.read_parquet(paths["article_routine_flags"], columns=["article_id", "is_routine"])
        ae = ae.merge(flags[~flags.is_routine][["article_id"]], on="article_id")
        articles = pd.read_parquet(paths["articles_clean"], columns=["article_id", "date", "source", "title", "url"])
        articles = ae.merge(articles, on="article_id")
        articles["date"] = pd.to_datetime(articles.date).dt.strftime("%Y-%m-%d")
        groups = dict(tuple(articles.sort_values(["date", "source", "article_id"]).groupby("event_id")))
        for rid, ((eid, start, end), r) in sorted(pool.items()):
            d = daily[eid]
            # Window includes up to three observed calendar days of context on either side.
            lo = (pd.Timestamp(start) - pd.Timedelta(days=3)).date().isoformat()
            hi = (pd.Timestamp(end) + pd.Timedelta(days=3)).date().isoformat()
            d = d[d.date.astype(str).between(lo, hi)]
            evidence = "\n".join(f"{x.date}: {x.article_count:g} articles / baseline {x.expected_baseline:.3g}"
                                 if x.is_valid_corpus_day else f"{x.date}: MASKED" for x in d.itertuples())
            a = groups[eid]
            a = a[a.date.between(start, end)]
            titles = "\n".join(f"{x.date} | {x.source} | {x.title} | {x.url}" for x in a.itertuples())
            rows.append([rid, r["name"], start, end, evidence, titles, "", ""])
    batch = pd.DataFrame(rows, columns=cols)
    batch = batch.sample(frac=1, random_state=seed).reset_index(drop=True)
    batch.to_csv(out / "review_batch_blind.csv", index=False, encoding="utf-8-sig")