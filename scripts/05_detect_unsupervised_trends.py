"""Script 05: Execute Phase 5 Unsupervised Burst Detection & Cross-Branch Trend Catalog."""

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
from vn_news_trends.trends.catalog_builder import (
    REQUIRED_TREND_CATALOG_COLS,
    build_cross_branch_trend_catalog,
    detect_event_branch_trends,
    detect_term_branch_trends,
)
from vn_news_trends.trends.definition import TrendDefinitionParams
from vn_news_trends.viz.plots_trends import (
    plot_phase5_burst_anatomy,
    plot_phase5_stability_and_agreement,
)


def main() -> None:
    t0 = time.time()
    print("=" * 78)
    print("  PHASE 5: MATHEMATICAL TREND DEFINITION & UNSUPERVISED BURST DETECTION")
    print("=" * 78)
    paths = get_paths()
    td_cfg = load_yaml_config("trend_detection")
    ev_cfg = load_yaml_config("evaluation")
    params = TrendDefinitionParams.from_yaml_dict(td_cfg)
    tol_days = int(ev_cfg.get("cross_branch", {}).get("time_tolerance_days", 1))

    df_corpus = pd.read_parquet(paths["corpus_daily_ts"])
    df_event_ts = pd.read_parquet(paths["event_daily_ts"])
    df_term_ts = pd.read_parquet(paths["term_entity_daily_ts"])
    df_events_meta = pd.read_parquet(paths["events"], columns=["event_id", "name", "category"])
    df_routine = pd.read_parquet(paths["article_routine_flags"], columns=["article_id", "is_routine"])
    df_ae = pd.read_parquet(paths["article_events"], columns=["article_id", "event_id"])
    df_ae = df_ae.merge(df_routine, on="article_id", how="inner")
    df_ae = df_ae[~df_ae["is_routine"]][["article_id", "event_id"]]
    df_at = pd.read_parquet(paths["article_terms"], columns=["article_id", "term", "term_type", "date"])
    print(f"[1/4] Loaded canonical panels in {time.time() - t0:.2f}s")

    t1 = time.time()
    bursts_ev, ev_eps = detect_event_branch_trends(df_event_ts, df_corpus, df_events_meta, params)
    write_parquet_checked(
        bursts_ev,
        paths["bursts_event_daily"],
        required_columns=["event_id", "date", "is_burst_day", "poisson_surprise", "kleinberg_state"],
        primary_key=["event_id", "date"],
        name="bursts_event_daily",
    )
    print(
        f"[2/4] Branch B (Events): detected {len(ev_eps):,} Trend Episodes "
        f"({int(bursts_ev['is_burst_day'].sum()):,} burst days) in {time.time() - t1:.2f}s"
    )

    t2 = time.time()
    bursts_tm, tm_eps = detect_term_branch_trends(df_term_ts, df_corpus, params)
    write_parquet_checked(
        bursts_tm,
        paths["bursts_term_daily"],
        required_columns=["term", "term_type", "date", "is_burst_day", "poisson_surprise", "kleinberg_state"],
        primary_key=None,
        name="bursts_term_daily",
    )
    print(
        f"[3/4] Branch A (Terms): detected {len(tm_eps):,} Term Burst Episodes "
        f"in {time.time() - t2:.2f}s"
    )

    t3 = time.time()
    catalog = build_cross_branch_trend_catalog(
        ev_eps, tm_eps, df_ae, df_at, time_tolerance_days=tol_days
    )
    write_parquet_checked(
        catalog,
        paths["trend_catalog"],
        required_columns=REQUIRED_TREND_CATALOG_COLS,
        primary_key=["trend_id"],
        name="trend_catalog",
    )

    ev_cat = catalog[catalog["branch"] == "event"]
    tm_cat = catalog[catalog["branch"] == "term"]
    ev_conf_all = round(float(ev_cat["cross_branch_confirmed"].mean() * 100.0), 2) if len(ev_cat) else 0.0
    ev_conf_top100 = round(float(ev_cat.head(100)["cross_branch_confirmed"].mean() * 100.0), 2) if len(ev_cat) else 0.0

    summary = {
        "params": td_cfg,
        "total_catalog_episodes": int(len(catalog)),
        "event_trend_episodes": int(len(ev_cat)),
        "unique_trending_events": int(ev_cat["object_id"].nunique()),
        "term_burst_episodes": int(len(tm_cat)),
        "unique_bursting_terms": int(tm_cat["object_id"].nunique()),
        "event_trends_by_year": {str(k): int(v) for k, v in ev_cat["year"].value_counts().sort_index().items()},
        "term_bursts_by_year": {str(k): int(v) for k, v in tm_cat["year"].value_counts().sort_index().items()},
        "event_cross_branch_confirmed_pct_all": ev_conf_all,
        "event_cross_branch_confirmed_pct_top100": ev_conf_top100,
        "median_event_trend_duration_days": float(ev_cat["duration_days"].median()) if len(ev_cat) else 0.0,
        "top_15_event_trends": ev_cat.head(15)[[
            "trend_id", "object_id", "name", "onset_date", "peak_date", "end_date",
            "duration_days", "total_burst_articles", "peak_daily_articles",
            "burst_weight", "max_surprise_score", "n_sources", "cross_branch_confirmed", "confirmed_links",
        ]].to_dict(orient="records"),
        "top_10_term_bursts": tm_cat.head(10)[[
            "trend_id", "object_id", "name", "onset_date", "peak_date", "end_date",
            "duration_days", "total_burst_articles", "burst_weight", "cross_branch_confirmed",
        ]].to_dict(orient="records"),
        "runtime_seconds": round(time.time() - t0, 2),
    }
    write_json(summary, paths["interim_dir"] / "phase5_trends_summary.json")

    f1 = plot_phase5_stability_and_agreement(catalog, paths["p5_trends_figures"])
    f2 = plot_phase5_burst_anatomy(catalog, bursts_ev, paths["p5_trends_figures"])
    print(
        f"[4/4] Saved trend_catalog.parquet ({len(ev_cat):,} Event Trends, "
        f"Top-100 Cross-Branch Confirmed={ev_conf_top100}%) & figures:\n  - {f1}\n  - {f2}"
    )


if __name__ == "__main__":
    main()
