"""Script 04: Build Phase 4 Canonical 3-Level Time Series Panels & Final Dataset Figures."""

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
from vn_news_trends.timeseries.panel_builder import (
    REQUIRED_CORPUS_TS_COLS,
    REQUIRED_EVENT_TS_COLS,
    REQUIRED_TERM_TS_COLS,
    build_corpus_daily_ts,
    build_event_daily_ts,
    build_term_entity_daily_ts,
)
from vn_news_trends.viz.plots_audit_ts import (
    plot_phase4_canonical_examples,
    plot_phase4_corpus_and_scale,
)


def main() -> None:
    t0 = time.time()
    print("=" * 78)
    print("  PHASE 4: CANONICAL 3-LEVEL TIME SERIES PANELS & FINAL VISUALIZATION")
    print("=" * 78)
    paths = get_paths()
    cfg = load_yaml_config("timeseries")

    df_mask = pd.read_parquet(paths["coverage_mask"])
    df_routine = pd.read_parquet(paths["article_routine_flags"], columns=["article_id", "is_routine"])
    df_events = pd.read_parquet(
        paths["article_events"],
        columns=["article_id", "event_id", "source", "published_at"],
    )
    df_events_meta = pd.read_parquet(paths["events"], columns=["event_id", "name", "n_articles"])
    df_terms = pd.read_parquet(paths["article_terms"])
    print(f"[1/4] Loaded inputs in {time.time() - t0:.2f}s")

    # Level 0: Corpus daily time series
    t1 = time.time()
    corpus_ts = build_corpus_daily_ts(df_mask, df_events, df_routine, cfg)
    write_parquet_checked(
        corpus_ts,
        paths["corpus_daily_ts"],
        required_columns=REQUIRED_CORPUS_TS_COLS,
        primary_key=["date"],
        name="corpus_daily_ts",
    )
    print(f"[2/4] Built corpus_daily_ts.parquet ({len(corpus_ts):,} days) in {time.time() - t1:.2f}s")

    # Level 2: Canonical Event daily time series
    t2 = time.time()
    event_ts, ev_stats = build_event_daily_ts(corpus_ts, df_events, df_routine, cfg)
    write_parquet_checked(
        event_ts,
        paths["event_daily_ts"],
        required_columns=REQUIRED_EVENT_TS_COLS,
        primary_key=["event_id", "date"],
        name="event_daily_ts",
    )
    print(
        f"[3/4] Built event_daily_ts.parquet ({len(event_ts):,} rows, "
        f"{ev_stats['eligible_multi_article_events']:,} events, "
        f"zero-fill={ev_stats['zero_filled_valid_days_pct']}%) in {time.time() - t2:.2f}s"
    )

    # Level 1: Canonical Term/Entity daily time series
    t3 = time.time()
    term_ts, term_stats = build_term_entity_daily_ts(corpus_ts, df_terms, cfg)
    write_parquet_checked(
        term_ts,
        paths["term_entity_daily_ts"],
        required_columns=REQUIRED_TERM_TS_COLS,
        primary_key=None,  # Guaranteed unique by construction (M terms x T calendar days)
        name="term_entity_daily_ts",
    )
    print(
        f"[4/4] Built term_entity_daily_ts.parquet ({len(term_ts):,} rows, "
        f"{term_stats['burst_eligible_terms']:,} terms x {term_stats['calendar_days_per_term']}d) "
        f"in {time.time() - t3:.2f}s"
    )

    summary = {
        "corpus_days": int(len(corpus_ts)),
        "valid_corpus_days": int(corpus_ts["is_valid_corpus_day"].sum()),
        "event_panel": ev_stats,
        "term_panel": term_stats,
        "total_runtime_seconds": round(time.time() - t0, 2),
    }
    write_json(summary, paths["interim_dir"] / "phase4_timeseries_summary.json")

    f1 = plot_phase4_corpus_and_scale(corpus_ts, df_events_meta, ev_stats, paths["p4_timeseries_figures"])
    f2 = plot_phase4_canonical_examples(event_ts, df_events_meta, paths["p4_timeseries_figures"])
    print(f"Generated Phase 4 figures:\n  - {f1}\n  - {f2}")


if __name__ == "__main__":
    main()
