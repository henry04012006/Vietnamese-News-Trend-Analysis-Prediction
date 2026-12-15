"""Script 06: Execute Phase 6 Unsupervised Trend Lifecycle Shape Clustering (K-SC / k-Shape)."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from vn_news_trends.config import get_paths, load_yaml_config
from vn_news_trends.io_schema import write_json, write_parquet_checked
from vn_news_trends.patterns.archetype_profiler import (
    REQUIRED_LIFECYCLE_CLUSTER_COLS,
    build_lifecycle_cluster_table,
    plot_phase6_lifecycle_archetypes,
)
from vn_news_trends.patterns.shape_aligner import extract_peak_aligned_shapes
from vn_news_trends.patterns.shape_clustering import select_and_fit_lifecycle_clusters


def main() -> None:
    t0 = time.time()
    print("=" * 78)
    print("  PHASE 6: UNSUPERVISED TREND LIFECYCLE SHAPE CLUSTERING (K-SC / k-Shape)")
    print("=" * 78)
    paths = get_paths()
    cfg = load_yaml_config("lifecycle_patterns")

    al_cfg = cfg.get("alignment", {})
    cl_cfg = cfg.get("clustering", {})
    days_before = int(al_cfg.get("days_before_peak", 5))
    days_after = int(al_cfg.get("days_after_peak", 9))
    norm_mode = str(al_cfg.get("normalization", "l2"))
    k_cands = [int(k) for k in cl_cfg.get("k_candidates", [3, 4, 5, 6])]
    n_init = int(cl_cfg.get("n_init", 10))
    seed = int(cl_cfg.get("random_state", 42))

    catalog = pd.read_parquet(paths["trend_catalog"])
    ev_trends = catalog[catalog["branch"] == "event"].copy().reset_index(drop=True)
    df_event_ts = pd.read_parquet(
        paths["event_daily_ts"],
        columns=["event_id", "date", "volume_share", "is_valid_corpus_day"],
    )
    print(f"[1/4] Loaded {len(ev_trends):,} Event Trend Episodes in {time.time() - t0:.2f}s")

    t1 = time.time()
    aligned_df, X_norm, rel_cols = extract_peak_aligned_shapes(
        ev_trends,
        df_event_ts,
        days_before_peak=days_before,
        days_after_peak=days_after,
        normalization=norm_mode,
    )
    write_parquet_checked(
        aligned_df,
        paths["trend_aligned_shapes"],
        required_columns=["trend_id", "object_id", "peak_date"] + rel_cols,
        primary_key=["trend_id"],
        name="trend_aligned_shapes",
    )
    print(f"[2/4] Extracted {X_norm.shape[0]:,} x {X_norm.shape[1]}d L2-normalized shapes in {time.time() - t1:.2f}s")

    t2 = time.time()
    fit_res = select_and_fit_lifecycle_clusters(
        X_norm,
        k_candidates=k_cands,
        n_init=n_init,
        max_shift=1,
        random_state=seed,
    )
    sel_k = fit_res["selected_K"]
    sel_sil = fit_res["best_model"]["silhouette_score"]
    print(f"[3/4] Selected K={sel_k} (Shift-Invariant Silhouette={sel_sil:.4f}) in {time.time() - t2:.2f}s")

    cluster_df, profiles, ordered_centroids = build_lifecycle_cluster_table(
        ev_trends,
        X_norm,
        fit_res,
        days_before_peak=days_before,
    )
    write_parquet_checked(
        cluster_df,
        paths["trend_lifecycle_clusters"],
        required_columns=REQUIRED_LIFECYCLE_CLUSTER_COLS,
        primary_key=["trend_id"],
        name="trend_lifecycle_clusters",
    )

    f1, f2 = plot_phase6_lifecycle_archetypes(
        X_norm=X_norm,
        cluster_df=cluster_df,
        ordered_centroids=ordered_centroids,
        profiles=profiles,
        k_eval_table=fit_res["k_evaluation_table"],
        selected_K=sel_k,
        days_before_peak=days_before,
        days_after_peak=days_after,
        out_dir=paths["p6_patterns_figures"],
    )

    summary = {
        "n_event_trends_clustered": int(len(cluster_df)),
        "window_offsets": [int(x) for x in range(-days_before, days_after + 1)],
        "selected_K": int(sel_k),
        "k_evaluation_table": fit_res["k_evaluation_table"],
        "archetype_profiles": profiles,
        "centroids": {
            f"cluster_{i}": [round(float(v), 4) for v in ordered_centroids[i]]
            for i in range(len(profiles))
        },
        "runtime_seconds": round(time.time() - t0, 2),
    }
    write_json(summary, paths["interim_dir"] / "phase6_patterns_summary.json")
    print(f"[4/4] Saved trend_lifecycle_clusters.parquet & figures:\n  - {f1}\n  - {f2}")


if __name__ == "__main__":
    main()
