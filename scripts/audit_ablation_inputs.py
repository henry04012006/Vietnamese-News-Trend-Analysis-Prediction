"""Write a local, compact parquet/schema audit without loading article bodies."""
import argparse
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

from run_ablation import BASELINE, INPUTS, paths_for, save
from ablation_paths import output_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        args.out = output_path(args.out, '--out')
    except ValueError as exc:
        parser.error(str(exc))
    paths = paths_for(args.data_root)
    audit = {}
    for key in (*INPUTS, *BASELINE, "articles_clean", "coverage_mask", "trend_lifecycle_clusters"):
        p = paths[key]
        if not p.is_file():
            audit[key] = {"missing": True}
            continue
        obj = pq.ParquetFile(p)
        audit[key] = {"rows": obj.metadata.num_rows, "bytes": p.stat().st_size,
                      "schema": {f.name: str(f.type) for f in obj.schema_arrow}}
        m = obj.metadata
        missing = {}
        for j in range(m.num_columns):
            cols = [m.row_group(i).column(j) for i in range(m.num_row_groups)]
            if cols and all(c.statistics and c.statistics.has_null_count for c in cols):
                missing[cols[0].path_in_schema] = sum(c.statistics.null_count for c in cols)
        audit[key]["metadata_null_counts"] = missing
    definitions = {"corpus_daily_ts": ["date"], "coverage_mask": ["date"],
                   "event_daily_ts": ["event_id", "date"], "term_entity_daily_ts": ["term_type", "term", "date"],
                   "article_events": ["article_id"], "articles_clean": ["article_id"],
                   "article_routine_flags": ["article_id"], "events": ["event_id"]}
    frames = {}
    for key, keys in definitions.items():
        extra = [c for c in ("is_valid_corpus_day", "article_count", "expected_baseline", "event_id", "date", "source")
                 if c in audit[key]["schema"] and c not in keys]
        f = pd.read_parquet(paths[key], columns=keys + extra)
        frames[key] = f
        audit[key].update(duplicate_keys=int(f.duplicated(keys).sum()), null_key_rows=int(f[keys].isna().any(axis=1).sum()))
        if "date" in f:
            audit[key]["dates"] = [str(f.date.min()), str(f.date.max())]
        if "is_valid_corpus_day" in f:
            audit[key]["valid_rows"] = int(f.is_valid_corpus_day.sum())
        if "source" in f:
            audit[key]["source_counts"] = f.source.value_counts().to_dict()
    corp, ev, t = (frames[k] for k in INPUTS[:3])
    mask = frames["coverage_mask"]
    ae, art, e, flags = (frames[k] for k in ("article_events", "articles_clean", "events", "article_routine_flags"))
    lookup = corp.set_index("date").is_valid_corpus_day
    size = len(corp)
    audit["relationships"] = {
        "orphan_event_rows_in_panel": int((~ev.event_id.isin(e.event_id)).sum()),
        "orphan_event_assignments": int((~ae.event_id.isin(e.event_id)).sum()),
        "assignment_without_article": int((~ae.article_id.isin(art.article_id)).sum()),
        "article_without_assignment": int((~art.article_id.isin(ae.article_id)).sum()),
        "assignment_without_routine_flag": int((~ae.article_id.isin(flags.article_id)).sum()),
        "event_mask_mismatches": int(ev.date.map(lookup).ne(ev.is_valid_corpus_day).sum()),
        "corpus_mask_mismatches": int(mask.date.map(lookup).ne(mask.is_valid_corpus_day).sum()),
        "masked_dates": corp.loc[~corp.is_valid_corpus_day, "date"].astype(str).tolist(),
        "event_count_in_panel": int(ev.event_id.nunique()),
        "event_calendar_gaps": int((ev.sort_values(["event_id", "date"]).assign(date=lambda x: pd.to_datetime(x.date))
                                    .groupby("event_id").date.diff().dt.days.gt(1)).sum()),
        "term_date_blocks_in_corpus_order": bool(len(t) % size == 0 and
                                                  (t.date.to_numpy().reshape(-1, size) == corp.date.to_numpy()).all()),
        "term_keys": int(len(t[["term_type", "term"]].drop_duplicates())),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    save(args.out, audit)


if __name__ == "__main__":
    main()