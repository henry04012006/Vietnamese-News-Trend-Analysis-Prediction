"""Run the frozen Phase 3B comparison. Select audit or full output in clustering.yaml."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from time import perf_counter

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vn_news_trends.config import ensure_parent_dir, get_paths, load_yaml_config
from vn_news_trends.events.reranker import assign, audit, candidates, score_pairs
from vn_news_trends.io_schema import write_json


def main() -> None:
    paths = get_paths()
    config = load_yaml_config("clustering")
    base = config["branch_b_online_clustering"]
    cfg = config["phase3b_reranker"]
    full = cfg["full_corpus"]
    validation = json.loads(paths["phase3_annotation_validation"].read_text(encoding="utf-8"))
    gold_path = paths["phase3_gold_labels"]
    checksum = hashlib.sha256(gold_path.read_bytes()).hexdigest()
    if not validation["gold_dataset_ready"] or checksum != validation["gold_csv_sha256"]:
        raise ValueError("Gold labels are not validated or checksum changed")
    gold = pd.read_csv(gold_path, dtype=str, usecols=["article_id", "gold_cluster_id"])
    master = pd.read_csv(paths["phase3_sample"], dtype=str, usecols=["article_id", "sample_id", "date"])
    sample = master.merge(gold, on="article_id", validate="one_to_one")
    if len(master) != len(sample) or len(sample) != validation["article_count"]:
        raise ValueError("Gold and frozen sample IDs differ")

    original = pd.read_parquet(paths["article_events"])
    articles = pd.read_parquet(paths["articles_clean"], columns=["article_id", "title", "description"])
    frame = original.merge(articles, on="article_id", how="left", validate="one_to_one")
    if frame.title.isna().any() or not sample.article_id.isin(frame.article_id).all():
        raise ValueError("Missing article text or assignments")
    targets = set(frame.article_id if full else sample.article_id)
    pairs = candidates(frame, targets, max_gap_days=base["max_gap_days"],
                       max_event_days=base["max_event_days"], top_k=cfg["top_k"])
    print(f"Scoring {len(pairs)} pairs for {pairs.article_id.nunique()} articles", flush=True)
    text = (frame.title + " " + frame.description.fillna("")).set_axis(frame.article_id)
    start = perf_counter()
    pairs["score"] = score_pairs(pairs, text, cfg) if len(pairs) else []
    elapsed = perf_counter() - start
    revised = assign(original, pairs, cfg["cutoff"])
    aligned = sample.merge(original[["article_id", "decision", "event_id"]], on="article_id",
                           validate="one_to_one").sort_values("sample_id")
    before, before_errors = audit(aligned)
    aligned["baseline_event_id"] = aligned.event_id
    aligned["event_id"] = aligned.article_id.map(revised.set_index("article_id").event_id)
    after, after_errors = audit(aligned)
    summary = {
        "settings": cfg,
        "gold_csv_sha256": checksum,
        "articles_evaluated": len(aligned),
        "uncertain_evaluated": int(aligned.decision.eq("uncertain").sum()),
        "changed_in_audit": int(aligned.event_id.ne(aligned.baseline_event_id).sum()),
        "changed_total": int(original.event_id.ne(revised.event_id).sum()),
        "pairs_scored": len(pairs),
        "scoring_seconds": round(elapsed, 2),
        "baseline": before,
        "reranked": after,
    }
    print(json.dumps(summary, indent=2))
    summary["errors"] = {"baseline": before_errors, "reranked": after_errors}
    if full:
        revised.to_parquet(ensure_parent_dir(paths["phase3_rerank_full_events"]), index=False)
    else:
        aligned.to_csv(ensure_parent_dir(paths["phase3_rerank_sample"]), index=False)
    pairs_path = paths["phase3_rerank_full_pairs" if full else "phase3_rerank_pairs"]
    pairs.to_csv(ensure_parent_dir(pairs_path), index=False)
    write_json(summary, paths["phase3_rerank_full_audit" if full else "phase3_rerank_audit"])


if __name__ == "__main__":
    main()
