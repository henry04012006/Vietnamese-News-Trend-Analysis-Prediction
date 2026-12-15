"""Phase 7: Stratified & Top-K Human Annotation Sampler for Precision@K Evaluation.

Generates a clean, ready-to-annotate UTF-8-SIG CSV (`phase7_trend_precision_160.csv`)
combining:
  - Top-100 strongest Event Trends (`TR_EV_0001`..`TR_EV_0100`) -> yields exact
    Precision@25, Precision@50, and Precision@100.
  - Stratified random sample of 15 additional Event Trends per year (2023, 2024,
    2025, 2026 -> 60 rows) outside Top-100 -> yields Cross-Year Tail Precision.
  - Pre-assigned `primary_annotator` (N1..N7, ~23 rows each) and 20% dual-annotated
    `secondary_annotator` (32 rows) for Inter-Annotator Agreement (Cohen's Kappa).
"""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd

ANNOTATORS = ["N1", "N2", "N3", "N4", "N5", "N6", "N7"]

SAMPLE_CSV_COLS: List[str] = [
    "sample_order",
    "sample_pool",
    "trend_id",
    "event_id",
    "year",
    "event_name",
    "archetype_name",
    "onset_date",
    "peak_date",
    "end_date",
    "duration_days",
    "total_burst_articles",
    "peak_daily_articles",
    "n_sources",
    "burst_weight",
    "cross_branch_confirmed",
    "confirmed_links",
    "sample_article_titles",
    "sample_urls",
    "primary_annotator",
    "label_primary",
    "secondary_annotator",
    "label_secondary",
    "note",
]


def build_precision_annotation_sample(
    df_catalog: pd.DataFrame,
    df_lifecycle: pd.DataFrame,
    df_article_events: pd.DataFrame,
    df_articles: pd.DataFrame,
    df_routine: pd.DataFrame,
    cfg: Dict[str, Any],
) -> pd.DataFrame:
    """Create the 160-trend human evaluation table with representative article titles."""
    hp_cfg = cfg.get("human_precision", {})
    top_ks = sorted(int(k) for k in hp_cfg.get("top_k_values", [25, 50, 100]))
    max_k = max(top_ks)
    per_year = int(hp_cfg.get("stratified_per_year", 15))
    seed = int(hp_cfg.get("random_state", 42))
    annotators = list(hp_cfg.get("annotators", ANNOTATORS))
    if len(annotators) < 2 or len(set(annotators)) != len(annotators):
        raise ValueError("At least two distinct human annotators are required")
    rng = np.random.default_rng(seed)

    ev_cat = (
        df_catalog[df_catalog["branch"] == "event"]
        .sort_values("burst_weight", ascending=False)
        .reset_index(drop=True)
    )
    ev_cat = ev_cat.merge(
        df_lifecycle[["trend_id", "archetype_name"]],
        on="trend_id",
        how="left",
    )
    ev_cat["archetype_name"] = ev_cat["archetype_name"].fillna("Unassigned")

    # 1. Top-K head pool (Top 100)
    head = ev_cat.iloc[:max_k].copy()
    pools = []
    for idx in range(len(head)):
        rank = idx + 1
        if rank <= 25:
            pools.append("top_025")
        elif rank <= 50:
            pools.append("top_050")
        else:
            pools.append("top_100")
    head["sample_pool"] = pools

    # 2. Stratified cross-year pool outside Top-100
    rest = ev_cat.iloc[max_k:].copy()
    strat_parts = []
    for yr in sorted(rest["year"].unique()):
        yr_sub = rest[rest["year"] == yr]
        n_take = min(per_year, len(yr_sub))
        if n_take > 0:
            chosen_idx = rng.choice(yr_sub.index.to_numpy(), size=n_take, replace=False)
            part = yr_sub.loc[np.sort(chosen_idx)].copy()
            part["sample_pool"] = f"stratified_{yr}"
            strat_parts.append(part)

    sampled = pd.concat([head] + strat_parts, ignore_index=True)
    sampled["sample_order"] = np.arange(1, len(sampled) + 1, dtype=np.int32)

    # Gather representative non-routine articles for the sampled events
    target_eids = set(sampled["object_id"].unique())
    ae_sub = (
        df_article_events[df_article_events["event_id"].isin(target_eids)][
            ["article_id", "event_id", "match_score"]
        ]
        .merge(df_routine[["article_id", "is_routine"]], on="article_id", how="inner")
    )
    ae_sub = ae_sub[~ae_sub["is_routine"]]
    art_sub = df_articles[df_articles["article_id"].isin(set(ae_sub["article_id"]))][
        ["article_id", "date", "source", "title", "url"]
    ].copy()
    art_sub["date_str"] = pd.to_datetime(art_sub["date"]).dt.strftime("%Y-%m-%d")
    joined_arts = ae_sub.merge(art_sub, on="article_id", how="inner")

    by_eid = {eid: grp for eid, grp in joined_arts.groupby("event_id", sort=False)}

    titles_col: List[str] = []
    urls_col: List[str] = []
    for _, row in sampled.iterrows():
        eid = row["object_id"]
        onset_d = str(row["onset_date"])
        end_d = str(row["end_date"])
        grp = by_eid.get(eid)
        if grp is None or len(grp) == 0:
            titles_col.append("")
            urls_col.append("")
            continue
        # Prioritize articles inside [onset_date, end_date], sorted by date & match_score
        in_win = grp[(grp["date_str"] >= onset_d) & (grp["date_str"] <= end_d)]
        use_grp = in_win
        use_grp = use_grp.sort_values(["date_str", "match_score"], ascending=[True, False])
        use_grp = use_grp.drop_duplicates(subset=["title"]).head(8)

        lines = [
            f"[{r.date_str} | {r.source}] {str(r.title).strip()}"
            for r in use_grp.itertuples(index=False)
        ]
        urls = [str(r.url).strip() for r in use_grp.head(3).itertuples(index=False) if pd.notna(r.url)]
        titles_col.append(" || ".join(lines))
        urls_col.append(" | ".join(urls))

    # Round-robin balanced assignment across N1..N7 (~23 items each)
    n_total = len(sampled)
    n_ann = len(annotators)
    prim_ann = [annotators[i % n_ann] for i in range(n_total)]

    # Select 20% (32 items) stratified across pools for independent secondary annotation
    n_overlap = int(round(0.20 * n_total))
    overlap_indices = set()
    for _, pool in sampled.groupby('sample_pool'):
        count = min(len(pool), int(round(.20 * len(pool))))
        overlap_indices.update(rng.choice(pool.index.to_numpy(), size=count, replace=False).tolist())
    available = sorted(set(range(n_total)) - overlap_indices)
    if len(overlap_indices) < n_overlap:
        overlap_indices.update(rng.choice(available, n_overlap-len(overlap_indices), replace=False).tolist())
    elif len(overlap_indices) > n_overlap:
        overlap_indices = set(rng.choice(sorted(overlap_indices), n_overlap, replace=False).tolist())
    secondary_load = {a: 0 for a in annotators}
    sec_ann = [''] * n_total
    for i in sorted(overlap_indices):
        person = min((a for a in annotators if a != prim_ann[i]), key=lambda a: (secondary_load[a], annotators.index(a)))
        sec_ann[i] = person
        secondary_load[person] += 1

    out = pd.DataFrame({
        "sample_order": sampled["sample_order"],
        "sample_pool": sampled["sample_pool"],
        "trend_id": sampled["trend_id"],
        "event_id": sampled["object_id"],
        "year": sampled["year"],
        "event_name": sampled["name"],
        "archetype_name": sampled["archetype_name"],
        "onset_date": sampled["onset_date"],
        "peak_date": sampled["peak_date"],
        "end_date": sampled["end_date"],
        "duration_days": sampled["duration_days"],
        "total_burst_articles": sampled["total_burst_articles"],
        "peak_daily_articles": sampled["peak_daily_articles"],
        "n_sources": sampled["n_sources"],
        "burst_weight": sampled["burst_weight"].round(3),
        "cross_branch_confirmed": sampled["cross_branch_confirmed"],
        "confirmed_links": sampled["confirmed_links"],
        "sample_article_titles": titles_col,
        "sample_urls": urls_col,
        "primary_annotator": prim_ann,
        "label_primary": "",
        "secondary_annotator": sec_ann,
        "label_secondary": "",
        "note": "",
    })

    return out[SAMPLE_CSV_COLS]
