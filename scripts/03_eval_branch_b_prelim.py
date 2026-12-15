"""Script 03 (Branch B Preliminary): Audit manual annotations N1-N7 & compute preliminary B-Cubed."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from vn_news_trends.config import get_paths
from vn_news_trends.events.clustering_eval import bcubed_scores, pairwise_scores
from vn_news_trends.io_schema import write_json


def main() -> None:
    paths = get_paths()
    raw_dir = paths["annotations_dir"] / "event_clustering_1356" / "raw"
    ae = pd.read_parquet(paths["article_events"], columns=["article_id", "event_id", "decision"])

    per_annotator = []
    valid_slices = []
    for i in range(1, 8):
        p = raw_dir / f"n{i}.csv"
        if not p.exists():
            continue
        df = pd.read_csv(p)
        filled = df[df["temporary_event_id"].notna()]
        n_filled = int(len(filled))
        n_tmp = int(filled["temporary_event_id"].nunique()) if n_filled > 0 else 0
        n_gold = int(df["gold_cluster_id"].notna().sum()) if "gold_cluster_id" in df.columns else 0
        vc = filled["temporary_event_id"].value_counts() if n_filled > 0 else pd.Series(dtype=int)
        multi = int((vc > 1).sum())

        status = "valid_slice"
        if n_filled == 0:
            status = "missing_labels"
        elif multi == 0:
            status = "sequential_ids_no_grouping"

        rec = {
            "annotator": f"N{i}",
            "rows_in_file": int(len(df)),
            "tmp_filled": n_filled,
            "unique_tmp_clusters": n_tmp,
            "multi_article_clusters": multi,
            "gold_cluster_id_filled": n_gold,
            "status": status,
        }

        if status == "valid_slice":
            m = filled[["article_id", "temporary_event_id"]].merge(ae, on="article_id", how="inner")
            b3 = bcubed_scores(m["temporary_event_id"].tolist(), m["event_id"].tolist())
            pw = pairwise_scores(m["temporary_event_id"].tolist(), m["event_id"].tolist())
            rec.update(b3)
            rec.update(pw)
            valid_slices.append(rec)

        per_annotator.append(rec)

    df_val = pd.DataFrame(valid_slices)
    macro_avg = (
        df_val[[
            "bcubed_precision", "bcubed_recall", "bcubed_f1",
            "pairwise_precision", "pairwise_recall", "pairwise_f1",
        ]].mean().round(4).to_dict()
        if len(df_val) > 0
        else {}
    )

    payload = {
        "official_eval_ready": False,
        "blocking_issues": [
            "N5 (P3_0777..P3_0970, 194 articles) has 0 temporary_event_id and 0 event_summary filled.",
            "N1 (P3_0001..P3_0197, 197 articles) assigned 197 unique sequential IDs (0 multi-article clusters) and overlaps 3 articles with N2.",
            "gold_cluster_id is empty across all 7 files (cross-annotator cluster merging not yet completed).",
            "272-article cross-annotation table (20% IAA overlap) is not present in Labelling Result.",
        ],
        "preliminary_valid_annotators": [r["annotator"] for r in valid_slices],
        "preliminary_articles_evaluated": int(sum(r["tmp_filled"] for r in valid_slices)),
        "preliminary_macro_average": macro_avg,
        "per_annotator_audit": per_annotator,
    }
    out_path = paths["interim_dir"] / "phase3_branch_b_audit.json"
    write_json(payload, out_path)
    print(f"Saved Phase 3 Branch B audit to {out_path}")
    print("Preliminary macro-average (5 valid slices, n=968):", macro_avg)


if __name__ == "__main__":
    main()
