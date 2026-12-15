"""Phase 4: Canonical 3-Level Regular Time-Series Panel Builder.

Constructs:
  Level 0: `corpus_daily_ts.parquet`      (1,407 continuous days)
  Level 1: `term_entity_daily_ts.parquet` (burst-eligible terms x 1,407 continuous days)
  Level 2: `event_daily_ts.parquet`       (multi-article events x [first_seen .. last_seen + 14d])

Guarantees:
  - Continuous daily calendar grid (zero-filled on valid quiet days)
  - NaN on crawler outage / partial crawl days M(t) == 0 (never treated as 0)
  - Strictly causal volume_share and Empirical Bayes expected_baseline lambda_hat(t)
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

from vn_news_trends.timeseries.causal_baseline import (
    compute_causal_baseline_1d,
    compute_causal_baseline_2d,
    compute_corpus_cold_start_prior,
)

REQUIRED_CORPUS_TS_COLS: List[str] = [
    "date",
    "total_articles",
    "non_routine_articles",
    "count_thanhnien",
    "count_tuoitre",
    "count_vietnamnet",
    "active_events_count",
    "is_valid_corpus_day",
    "cold_start_prior_p0",
    "rolling_valid_mean_n",
]

REQUIRED_EVENT_TS_COLS: List[str] = [
    "event_id",
    "date",
    "event_age_days",
    "article_count",
    "source_count",
    "cumulative_articles",
    "cumulative_sources",
    "volume_share",
    "expected_baseline",
    "is_valid_corpus_day",
]

REQUIRED_TERM_TS_COLS: List[str] = [
    "term",
    "term_type",
    "date",
    "article_count",
    "source_count",
    "volume_share",
    "expected_baseline",
    "is_valid_corpus_day",
]


def build_corpus_daily_ts(
    df_mask: pd.DataFrame,
    df_events: pd.DataFrame,
    df_routine: pd.DataFrame,
    cfg: Dict[str, Any],
) -> pd.DataFrame:
    """Build Level-0 continuous corpus daily time series."""
    ts_cfg = cfg.get("timeseries", {})
    W = int(ts_cfg.get("baseline_window_days", 14))

    ev = df_events[["article_id", "event_id", "published_at"]].merge(
        df_routine[["article_id", "is_routine"]],
        on="article_id",
        how="inner",
    )
    ev = ev[~ev["is_routine"]].copy()
    ev["date"] = pd.to_datetime(ev["published_at"]).dt.strftime("%Y-%m-%d")

    daily_non_routine = (
        ev.groupby("date", as_index=False)
        .agg(
            non_routine_articles=("article_id", "count"),
            active_events_count=("event_id", "nunique"),
        )
    )

    corpus = df_mask[[
        "date",
        "total_articles",
        "count_thanhnien",
        "count_tuoitre",
        "count_vietnamnet",
        "is_valid_corpus_day",
    ]].merge(daily_non_routine, on="date", how="left")

    corpus["non_routine_articles"] = corpus["non_routine_articles"].fillna(0).astype(np.int64)
    corpus["active_events_count"] = corpus["active_events_count"].fillna(0).astype(np.int64)
    corpus = corpus.sort_values("date").reset_index(drop=True)

    p0_share = float(ts_cfg.get("cold_start_prior_share", 0.0020))
    p0, n_bar = compute_corpus_cold_start_prior(
        non_routine_total=corpus["non_routine_articles"].to_numpy(),
        active_events=corpus["active_events_count"].to_numpy(),
        valid_mask=corpus["is_valid_corpus_day"].to_numpy(dtype=bool),
        window=W,
        prior_share=p0_share,
    )
    corpus["cold_start_prior_p0"] = p0.astype(np.float64)
    corpus["rolling_valid_mean_n"] = n_bar.astype(np.float64)

    return corpus[REQUIRED_CORPUS_TS_COLS]


def build_event_daily_ts(
    df_corpus: pd.DataFrame,
    df_events: pd.DataFrame,
    df_routine: pd.DataFrame,
    cfg: Dict[str, Any],
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Build Level-2 continuous canonical event daily time series panel."""
    ts_cfg = cfg.get("timeseries", {})
    W = int(ts_cfg.get("baseline_window_days", 14))
    kappa = float(ts_cfg.get("cold_start_kappa", 3.0))
    tail_days = int(ts_cfg.get("post_event_tail_days", 14))
    min_ev_arts = int(ts_cfg.get("min_event_total_articles", 2))

    # Map dates to integer calendar indices 0..T-1
    dates_arr = df_corpus["date"].to_numpy()
    date_to_idx = {d: i for i, d in enumerate(dates_arr)}
    T = len(dates_arr)

    corpus_n = df_corpus["non_routine_articles"].to_numpy(dtype=np.float64)
    valid_mask = df_corpus["is_valid_corpus_day"].to_numpy(dtype=bool)
    p0 = df_corpus["cold_start_prior_p0"].to_numpy(dtype=np.float64)
    n_bar = df_corpus["rolling_valid_mean_n"].to_numpy(dtype=np.float64)

    ev = df_events[["article_id", "event_id", "source", "published_at"]].merge(
        df_routine[["article_id", "is_routine"]],
        on="article_id",
        how="inner",
    )
    ev = ev[~ev["is_routine"]].copy()
    ev["date"] = pd.to_datetime(ev["published_at"]).dt.strftime("%Y-%m-%d")
    ev["d_idx"] = ev["date"].map(date_to_idx)
    ev = ev[ev["d_idx"].notna()].copy()
    ev["d_idx"] = ev["d_idx"].astype(np.int32)

    total_events_all = int(ev["event_id"].nunique())

    # Filter to events with >= min_ev_arts non-routine articles
    ev_totals = ev.groupby("event_id")["article_id"].count()
    eligible_ids = ev_totals[ev_totals >= min_ev_arts].index
    ev = ev[ev["event_id"].isin(eligible_ids)].copy()

    # Daily observed stats per event
    daily = (
        ev.groupby(["event_id", "d_idx"], as_index=False)
        .agg(
            article_count=("article_id", "count"),
            source_count=("source", "nunique"),
        )
    )

    # First appearance day of each source per event (for strictly monotonic cumulative_sources)
    src_first = (
        ev.groupby(["event_id", "source"], as_index=False)["d_idx"]
        .min()
        .groupby(["event_id", "d_idx"], as_index=False)["source"]
        .count()
        .rename(columns={"source": "new_sources"})
    )
    daily = daily.merge(src_first, on=["event_id", "d_idx"], how="left")
    daily["new_sources"] = daily["new_sources"].fillna(0).astype(np.int16)

    # Span per event: [first_d_idx .. min(last_d_idx + tail_days, T - 1)]
    spans = (
        daily.groupby("event_id", as_index=False)["d_idx"]
        .agg(first_idx="min", last_idx="max")
        .sort_values("event_id")
        .reset_index(drop=True)
    )
    spans["end_idx"] = np.minimum(spans["last_idx"] + tail_days, T - 1)
    spans["length"] = (spans["end_idx"] - spans["first_idx"] + 1).astype(np.int32)

    lengths = spans["length"].to_numpy()
    total_rows = int(lengths.sum())

    # Vectorized continuous calendar expansion
    ev_id_rep = np.repeat(spans["event_id"].to_numpy(), lengths)
    first_rep = np.repeat(spans["first_idx"].to_numpy(), lengths)
    offsets = np.arange(total_rows, dtype=np.int32) - np.repeat(
        np.cumsum(lengths) - lengths, lengths
    )
    d_idx_rep = first_rep + offsets

    grid = pd.DataFrame({
        "event_id": ev_id_rep,
        "d_idx": d_idx_rep,
        "event_age_days": offsets.astype(np.int16),
    })

    grid = grid.merge(
        daily[["event_id", "d_idx", "article_count", "source_count", "new_sources"]],
        on=["event_id", "d_idx"],
        how="left",
    )
    grid["article_count_raw"] = grid["article_count"].fillna(0).astype(np.float32)
    grid["source_count_raw"] = grid["source_count"].fillna(0).astype(np.float32)
    grid["new_sources"] = grid["new_sources"].fillna(0).astype(np.int16)

    # Cumulative counts along continuous grid (ignoring NaN on masked days for y, keeping raw observed)
    is_valid_row = valid_mask[grid["d_idx"].to_numpy()]
    grid["is_valid_corpus_day"] = is_valid_row

    # Vectorized per-event cumulative sums & causal baselines via segment boundaries
    seg_starts = np.cumsum(lengths) - lengths
    seg_ends = np.cumsum(lengths)

    y_all = grid["article_count_raw"].to_numpy(dtype=np.float64)
    ns_all = grid["new_sources"].to_numpy(dtype=np.int32)
    d_all = grid["d_idx"].to_numpy(dtype=np.int32)

    vol_share_out = np.empty(total_rows, dtype=np.float32)
    exp_base_out = np.empty(total_rows, dtype=np.float32)
    cum_arts_out = np.empty(total_rows, dtype=np.int32)
    cum_srcs_out = np.empty(total_rows, dtype=np.int16)

    for s, e in zip(seg_starts, seg_ends):
        d_seg = d_all[s:e]
        y_seg = y_all[s:e]
        v_seg = valid_mask[d_seg]
        vs, eb = compute_causal_baseline_1d(
            y=y_seg,
            corpus_n=corpus_n[d_seg],
            valid_mask=v_seg,
            p0=p0[d_seg],
            n_bar=n_bar[d_seg],
            window=W,
            kappa=kappa,
        )
        vol_share_out[s:e] = vs
        exp_base_out[s:e] = eb
        cum_arts_out[s:e] = np.cumsum(y_seg).astype(np.int32)
        cum_srcs_out[s:e] = np.cumsum(ns_all[s:e]).astype(np.int16)

    # Enforce NaN on masked invalid days M(t) == 0 for article_count and source_count
    art_out = np.where(is_valid_row, grid["article_count_raw"].to_numpy(), np.nan).astype(np.float32)
    src_out = np.where(is_valid_row, grid["source_count_raw"].to_numpy(), np.nan).astype(np.float32)

    out = pd.DataFrame({
        "event_id": grid["event_id"],
        "date": dates_arr[d_all],
        "event_age_days": grid["event_age_days"],
        "article_count": art_out,
        "source_count": src_out,
        "cumulative_articles": cum_arts_out,
        "cumulative_sources": cum_srcs_out,
        "volume_share": vol_share_out,
        "expected_baseline": exp_base_out,
        "is_valid_corpus_day": is_valid_row,
    })

    stats = {
        "total_non_routine_events": total_events_all,
        "eligible_multi_article_events": int(len(spans)),
        "singletons_excluded_from_panel": int(total_events_all - len(spans)),
        "event_ts_rows": int(len(out)),
        "zero_filled_valid_days_pct": round(
            float(((out["article_count"] == 0) & out["is_valid_corpus_day"]).mean() * 100.0), 2
        ),
        "masked_nan_rows": int((~out["is_valid_corpus_day"]).sum()),
    }
    return out[REQUIRED_EVENT_TS_COLS], stats


def build_term_entity_daily_ts(
    df_corpus: pd.DataFrame,
    df_terms: pd.DataFrame,
    cfg: Dict[str, Any],
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Build Level-1 continuous canonical term/entity daily time series panel."""
    ts_cfg = cfg.get("timeseries", {})
    W = int(ts_cfg.get("baseline_window_days", 14))
    kappa = float(ts_cfg.get("cold_start_kappa", 3.0))
    min_total = int(ts_cfg.get("min_term_total_articles", 15))
    min_max_daily = int(ts_cfg.get("min_term_max_daily", 3))

    dates_arr = df_corpus["date"].to_numpy()
    date_to_idx = {d: i for i, d in enumerate(dates_arr)}
    T = len(dates_arr)

    corpus_n = df_corpus["non_routine_articles"].to_numpy(dtype=np.float64)
    valid_mask = df_corpus["is_valid_corpus_day"].to_numpy(dtype=bool)
    p0 = df_corpus["cold_start_prior_p0"].to_numpy(dtype=np.float64)
    n_bar = df_corpus["rolling_valid_mean_n"].to_numpy(dtype=np.float64)

    # Aggregate daily counts per (term, term_type, date)
    daily = (
        df_terms.groupby(["term", "term_type", "date"], as_index=False)
        .agg(
            article_count=("article_id", "nunique"),
            source_count=("source", "nunique"),
        )
    )
    daily["d_idx"] = daily["date"].map(date_to_idx)
    daily = daily[daily["d_idx"].notna()].copy()
    daily["d_idx"] = daily["d_idx"].astype(np.int32)

    # Keep burst-eligible terms (tot >= min_total & max_daily >= min_max_daily)
    term_stats = (
        daily.groupby(["term", "term_type"], as_index=False)
        .agg(tot=("article_count", "sum"), max_d=("article_count", "max"))
    )
    eligible = term_stats[
        (term_stats["tot"] >= min_total) & (term_stats["max_d"] >= min_max_daily)
    ][["term", "term_type"]].sort_values(["term_type", "term"]).reset_index(drop=True)

    M = len(eligible)
    eligible["t_idx"] = np.arange(M, dtype=np.int32)

    daily = daily.merge(eligible, on=["term", "term_type"], how="inner")

    # Populate dense (M, T) count & source matrices
    Y = np.zeros((M, T), dtype=np.float32)
    S = np.zeros((M, T), dtype=np.float32)
    Y[daily["t_idx"].to_numpy(), daily["d_idx"].to_numpy()] = daily["article_count"].to_numpy(dtype=np.float32)
    S[daily["t_idx"].to_numpy(), daily["d_idx"].to_numpy()] = daily["source_count"].to_numpy(dtype=np.float32)

    vol_share, exp_base = compute_causal_baseline_2d(
        Y=Y,
        corpus_n=corpus_n,
        valid_mask=valid_mask,
        p0=p0,
        n_bar=n_bar,
        window=W,
        kappa=kappa,
    )

    invalid = ~valid_mask
    if np.any(invalid):
        Y[:, invalid] = np.nan
        S[:, invalid] = np.nan

    # Flatten to canonical long-format DataFrame
    term_rep = np.repeat(eligible["term"].to_numpy(), T)
    type_rep = np.repeat(eligible["term_type"].to_numpy(), T)
    date_tile = np.tile(dates_arr, M)
    valid_tile = np.tile(valid_mask, M)

    out = pd.DataFrame({
        "term": term_rep,
        "term_type": type_rep,
        "date": date_tile,
        "article_count": Y.ravel(),
        "source_count": S.ravel(),
        "volume_share": vol_share.ravel(),
        "expected_baseline": exp_base.ravel(),
        "is_valid_corpus_day": valid_tile,
    })

    stats = {
        "burst_eligible_terms": int(M),
        "entities_in_panel": int((eligible["term_type"] == "entity").sum()),
        "keyphrases_in_panel": int((eligible["term_type"] == "keyphrase").sum()),
        "calendar_days_per_term": int(T),
        "term_ts_rows": int(len(out)),
    }
    return out[REQUIRED_TERM_TS_COLS], stats
