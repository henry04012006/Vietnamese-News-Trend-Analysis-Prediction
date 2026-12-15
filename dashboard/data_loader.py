"""Phase 8: Pure Data Loading & Query Helpers for the Streamlit Dashboard.

Kept decoupled from Streamlit UI primitives so all queries, filters, article
lookups, and daily online-replay slices can be unit-tested deterministically.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from vn_news_trends.config import get_paths


def load_dashboard_bundle() -> Dict[str, Any]:
    """Load core Phase 4-7 parquet & JSON artifacts required by the dashboard."""
    paths = get_paths()

    corpus_ts = pd.read_parquet(paths["corpus_daily_ts"])
    catalog = pd.read_parquet(paths["trend_catalog"])
    lifecycle = pd.read_parquet(paths["trend_lifecycle_clusters"])
    aligned_shapes = pd.read_parquet(paths["trend_aligned_shapes"])
    bursts_event = pd.read_parquet(paths["bursts_event_daily"])

    # Enrich catalog with lifecycle cluster metadata for event-branch trends
    catalog = catalog.merge(
        lifecycle[["trend_id", "cluster_id", "archetype_code", "archetype_name", "silhouette_sample"]],
        on="trend_id",
        how="left",
    )
    catalog["archetype_name"] = catalog["archetype_name"].fillna("Term / Entity Burst")

    summaries: Dict[str, Any] = {}
    for key, fname in [
        ("p2", "phase2_raw_audit_summary.json"),
        ("p3a", "phase3_branch_a_summary.json"),
        ("p3b", "phase3_branch_b_audit.json"),
        ("p4", "phase4_timeseries_summary.json"),
        ("p5", "phase5_trends_summary.json"),
        ("p6", "phase6_patterns_summary.json"),
        ("p7", "phase7_evaluation_summary.json"),
    ]:
        p = paths["interim_dir"] / fname
        if p.exists():
            with open(p, "r", encoding="utf-8") as f:
                summaries[key] = json.load(f)
        else:
            summaries[key] = {}

    return {
        "paths": paths,
        "corpus_ts": corpus_ts,
        "catalog": catalog,
        "lifecycle": lifecycle,
        "aligned_shapes": aligned_shapes,
        "bursts_event": bursts_event,
        "summaries": summaries,
    }


def filter_trend_catalog(
    catalog: pd.DataFrame,
    branch: str = "event",
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
    archetypes: Optional[List[str]] = None,
    confirmed_only: bool = False,
    query: str = "",
) -> pd.DataFrame:
    """Filter `trend_catalog` according to sidebar controls."""
    df = catalog.copy()
    if branch in ("event", "term"):
        df = df[df["branch"] == branch]
    if date_start:
        df = df[df["onset_date"] >= str(date_start)]
    if date_end:
        df = df[df["onset_date"] <= str(date_end)]
    if archetypes:
        df = df[df["archetype_name"].isin(archetypes)]
    if confirmed_only:
        df = df[df["cross_branch_confirmed"] == True]  # noqa: E712
    q = (query or "").strip().lower()
    if q:
        mask = (
            df["name"].astype(str).str.lower().str.contains(q, regex=False, na=False)
            | df["confirmed_links"].astype(str).str.lower().str.contains(q, regex=False, na=False)
            | df["object_id"].astype(str).str.lower().str.contains(q, regex=False, na=False)
        )
        df = df[mask]
    return df.sort_values("burst_weight", ascending=False).reset_index(drop=True)


def get_event_articles_and_sources(
    event_id: str,
    paths: Dict[str, Path],
    max_rows: int = 100,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fetch source breakdown by date and representative articles for a single event_id."""
    ae = pd.read_parquet(
        paths["article_events"],
        columns=["article_id", "event_id", "source", "published_at", "match_score"],
        filters=[("event_id", "==", event_id)],
    )
    if len(ae) == 0:
        return pd.DataFrame(), pd.DataFrame()

    routine = pd.read_parquet(
        paths["article_routine_flags"],
        columns=["article_id", "is_routine"],
    )
    ae = ae.merge(routine, on="article_id", how="inner")
    ae = ae[~ae["is_routine"]].copy()
    if len(ae) == 0:
        return pd.DataFrame(), pd.DataFrame()

    ae["date"] = pd.to_datetime(ae["published_at"]).dt.strftime("%Y-%m-%d")
    source_daily = (
        ae.groupby(["date", "source"], as_index=False)
        .size()
        .rename(columns={"size": "articles"})
        .sort_values(["date", "source"])
    )

    # Load matching titles & URLs from articles_clean
    target_ids = set(ae["article_id"].tolist())
    arts = pd.read_parquet(
        paths["articles_clean"],
        columns=["article_id", "title", "url", "category"],
    )
    arts = arts[arts["article_id"].isin(target_ids)]
    articles_tbl = (
        ae.merge(arts, on="article_id", how="left")
        .sort_values(["published_at", "match_score"], ascending=[False, False])
        .head(max_rows)[["date", "source", "title", "category", "match_score", "url"]]
        .reset_index(drop=True)
    )
    return source_daily, articles_tbl


def get_daily_online_replay_alerts(
    bursts_event: pd.DataFrame,
    catalog: pd.DataFrame,
    as_of_date: str,
) -> pd.DataFrame:
    """Simulate strictly causal daily inference at calendar date `as_of_date`.

    Returns events whose strictly causal online Kleinberg filter is active
    (`kleinberg_state_online == 1`) AND satisfy burst criteria on `as_of_date`,
    using ZERO information after `as_of_date`.
    """
    day_slice = bursts_event[
        (bursts_event["date"] == str(as_of_date))
        & (bursts_event["is_valid_corpus_day"] == True)  # noqa: E712
        & (bursts_event["kleinberg_state_online"] == 1)
        & (bursts_event["is_burst_day"] == True)  # noqa: E712
    ].copy()

    if len(day_slice) == 0:
        return pd.DataFrame()

    ev_meta = (
        catalog[catalog["branch"] == "event"]
        .drop_duplicates(subset=["object_id"])[["object_id", "name", "archetype_name", "confirmed_links"]]
        .rename(columns={"object_id": "event_id"})
    )
    out = day_slice.merge(ev_meta, on="event_id", how="left")
    out["name"] = out["name"].fillna(out["event_id"])
    return out.sort_values(["poisson_surprise", "article_count"], ascending=[False, False])[
        [
            "event_id",
            "name",
            "date",
            "article_count",
            "expected_baseline",
            "lift_ratio",
            "poisson_surprise",
            "cumulative_sources",
            "archetype_name",
            "confirmed_links",
        ]
    ].reset_index(drop=True)
