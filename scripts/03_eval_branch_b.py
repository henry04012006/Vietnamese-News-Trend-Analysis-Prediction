"""Evaluate the consolidated Phase 3 gold labels without tuning clustering parameters."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from vn_news_trends.config import get_paths
from vn_news_trends.events.clustering_eval import bcubed_scores, pairwise_scores
from vn_news_trends.io_schema import write_json


def main() -> None:
    paths = get_paths()
    gold_path = paths["phase3_gold_labels"]
    gold = pd.read_csv(gold_path, dtype=str, keep_default_na=False)
    expected_columns = ["article_id", "gold_cluster_id", "annotator_id", "note"]
    if list(gold.columns) != expected_columns:
        raise ValueError(f"Gold columns must be {expected_columns}")
    if len(gold) != 1356 or gold["article_id"].duplicated().any():
        raise ValueError("Gold must contain exactly 1,356 unique article IDs")
    if gold.apply(lambda s: s.str.strip().eq("")).any().any():
        raise ValueError("Gold contains empty fields")
    if gold["note"].str.contains("CHUA_RO", case=False).any():
        raise ValueError("Gold contains unresolved annotations")

    master = pd.read_csv(
        PROJECT_ROOT / "data/phase3_annotation_1356.csv",
        usecols=["article_id", "sample_id", "date"], dtype=str,
    )
    if set(gold["article_id"]) != set(master["article_id"]):
        raise ValueError("Gold article IDs differ from the frozen annotation sample")

    validation = json.loads(paths["phase3_annotation_validation"].read_text(encoding="utf-8"))
    checksum = hashlib.sha256(gold_path.read_bytes()).hexdigest()
    if checksum != validation["gold_csv_sha256"]:
        raise ValueError("Gold checksum changed; update and validate the consolidation first")

    predictions = pd.read_parquet(
        paths["article_events"], columns=["article_id", "event_id", "decision"]
    )
    predictions = predictions[predictions["article_id"].isin(gold["article_id"])].copy()
    if predictions["article_id"].duplicated().any():
        raise ValueError("Model output contains duplicate article IDs")
    merged = gold.merge(master, on="article_id", validate="one_to_one").merge(
        predictions, on="article_id", how="left", validate="one_to_one", indicator=True
    )
    if merged["_merge"].ne("both").any():
        raise ValueError("Some gold articles are missing from the model output")
    unassigned = merged["event_id"].fillna("").astype(str).str.strip().eq("")
    # An unassigned/routine article is a predicted singleton, never a shared empty cluster.
    merged.loc[unassigned, "event_id"] = "__singleton__" + merged.loc[unassigned, "article_id"]

    def scores(frame: pd.DataFrame) -> dict:
        actual = frame["gold_cluster_id"].tolist()
        predicted = frame["event_id"].tolist()
        return {**bcubed_scores(actual, predicted), **pairwise_scores(actual, predicted)}

    result = {
        "evaluation_status": "scored_consolidated_gold",
        "gold_dataset_ready": True,
        "clustering_metrics_ready": True,
        "iaa_ready": bool(validation.get("iaa_ready", False)),
        "official_eval_ready": bool(validation.get("full_protocol_ready", False)),
        "articles_evaluated": len(merged),
        "gold_clusters": int(merged["gold_cluster_id"].nunique()),
        "predicted_clusters": int(merged["event_id"].nunique()),
        "unassigned_predictions_as_singletons": int(unassigned.sum()),
        "scores": scores(merged),
        "per_date": {
            day: {"articles": len(group), **scores(group)}
            for day, group in merged.groupby("date")
        },
        "gold_csv_sha256": checksum,
        "blocking_issues": validation.get("remaining_protocol_requirements", []),
        "evaluation_scope": "Frozen 1,356-article sample; no parameter tuning or Dev/Test claims",
    }
    write_json(result, paths["phase3_clustering_evaluation"])
    merged.drop(columns="_merge").sort_values("sample_id").to_csv(
        gold_path.parent / "evaluation_alignment.csv", index=False, encoding="utf-8-sig"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
