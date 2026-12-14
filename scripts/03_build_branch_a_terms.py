"""Script 03 (Branch A): Build article_terms.parquet & term_vocab.parquet."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from vn_news_trends.config import get_paths, load_yaml_config
from vn_news_trends.events.lexical_entity_stream import (
    REQUIRED_ARTICLE_TERMS_COLS,
    REQUIRED_TERM_VOCAB_COLS,
    build_branch_a_term_stream,
    plot_branch_a_overview,
)
from vn_news_trends.io_schema import write_json, write_parquet_checked


def main() -> None:
    t0 = time.time()
    print("=" * 78)
    print("  PHASE 3 (BRANCH A): LEXICAL & NER ENTITY STREAM EXTRACTION")
    print("=" * 78)
    paths = get_paths()
    cfg = load_yaml_config("clustering")

    df_articles = pd.read_parquet(
        paths["articles_clean"],
        columns=["article_id", "date", "source", "title"],
    )
    df_events = pd.read_parquet(
        paths["article_events"],
        columns=["article_id", "entities"],
    )
    df_routine = pd.read_parquet(
        paths["article_routine_flags"],
        columns=["article_id", "is_routine"],
    )
    print(f"[1/3] Loaded inputs in {time.time() - t0:.2f}s (articles={len(df_articles):,})")

    t1 = time.time()
    article_terms, vocab, summary = build_branch_a_term_stream(
        df_articles, df_events, df_routine, cfg
    )
    print(
        f"[2/3] Extracted {len(article_terms):,} article-term links "
        f"(entities={summary['unique_entities_kept']:,}, keyphrases={summary['unique_keyphrases_kept']:,}, "
        f"coverage={summary['article_term_coverage_pct']}%) in {time.time() - t1:.2f}s"
    )

    write_parquet_checked(
        article_terms,
        paths["article_terms"],
        required_columns=REQUIRED_ARTICLE_TERMS_COLS,
        primary_key=["article_id", "term", "term_type"],
        name="article_terms",
    )
    write_parquet_checked(
        vocab,
        paths["term_vocab"],
        required_columns=REQUIRED_TERM_VOCAB_COLS,
        primary_key=["term", "term_type"],
        name="term_vocab",
    )
    write_json(summary, paths["branch_a_summary"])
    fig_path = plot_branch_a_overview(vocab, summary, paths["p3_clustering_figures"])
    print(f"[3/3] Saved article_terms.parquet, term_vocab.parquet & figure: {fig_path}")


if __name__ == "__main__":
    main()
