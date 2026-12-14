"""Script 02: Build Phase 2 coverage_mask.parquet, article_routine_flags.parquet & audit figures."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from vn_news_trends.config import get_paths, load_yaml_config
from vn_news_trends.io_schema import write_json, write_parquet_checked
from vn_news_trends.preprocessing.coverage_mask import (
    REQUIRED_COVERAGE_MASK_COLS,
    build_coverage_mask,
)
from vn_news_trends.preprocessing.periodic_filter import (
    REQUIRED_ROUTINE_FLAG_COLS,
    build_periodic_routine_flags,
)
from vn_news_trends.preprocessing.raw_audit import (
    compute_raw_audit_summary,
    plot_phase2_audit_figures,
)


def main() -> None:
    print("=" * 78)
    print("  PHASE 2: COVERAGE MASK, EXTENDED PERIODIC FILTER & RAW DATA AUDIT")
    print("=" * 78)
    paths = get_paths()
    cfg = load_yaml_config("preprocessing")

    df_cov = pd.read_csv(paths["coverage_daily"])
    df_mask = build_coverage_mask(df_cov, cfg)
    write_parquet_checked(
        df_mask,
        paths["coverage_mask"],
        required_columns=REQUIRED_COVERAGE_MASK_COLS,
        primary_key=["date"],
        name="coverage_mask",
    )
    n_inv = int((~df_mask["is_valid_corpus_day"]).sum())
    print(f"[1/3] Saved coverage_mask.parquet ({len(df_mask):,} days, {n_inv} masked invalid days)")

    df_articles = pd.read_parquet(
        paths["articles_clean"],
        columns=["article_id", "source", "date", "title", "category", "is_partial_day"],
    )
    df_events = pd.read_parquet(
        paths["article_events"],
        columns=["article_id", "decision"],
    )
    df_routine = build_periodic_routine_flags(df_articles, df_events, cfg)
    write_parquet_checked(
        df_routine,
        paths["article_routine_flags"],
        required_columns=REQUIRED_ROUTINE_FLAG_COLS,
        primary_key=["article_id"],
        name="article_routine_flags",
    )
    n_v1 = int(df_routine["is_routine_v1"].sum())
    n_comb = int(df_routine["is_routine"].sum())
    print(f"[2/3] Saved article_routine_flags.parquet (v1={n_v1:,} -> combined={n_comb:,}, +{n_comb - n_v1:,} newly filtered)")

    summary = compute_raw_audit_summary(df_articles, df_mask, df_routine)
    write_json(summary, paths["raw_audit_summary"])
    fig_path = plot_phase2_audit_figures(df_mask, df_routine, summary, paths["p2_audit_figures"])
    print(f"[3/3] Saved audit JSON & figure: {fig_path}")


if __name__ == "__main__":
    main()
