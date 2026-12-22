"""Phase 5: Dual-Branch Unsupervised Trend Detection & Cross-Branch Catalog Builder.

Runs Poisson Surprise, 2-State Inhomogeneous Kleinberg Automaton, and Causal Robust
MAD Z-Score across both:
  - Branch B (`event_daily_ts.parquet` -> event-level bursts & episodes)
  - Branch A (`term_entity_daily_ts.parquet` -> entity/keyphrase bursts & episodes)
and performs bidirectional Cross-Branch Confirmation (`cross_branch_confirmed`)
via shared non-routine articles within +/- 1 day of episode boundaries.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

from vn_news_trends.trends.definition import (
    TrendDefinitionParams,
    compute_lift_ratio,
    evaluate_burst_day_criteria,
)
from vn_news_trends.trends.episode_segmenter import segment_burst_episodes_1d
from vn_news_trends.trends.kleinberg import kleinberg_2state_1d, kleinberg_2state_2d
from vn_news_trends.trends.negbin_surprise import negbin_surprise_score
from vn_news_trends.trends.poisson_surprise import poisson_surprise_score
from vn_news_trends.trends.robust_zscore import (
    causal_robust_zscore_1d,
    causal_robust_zscore_2d,
)

REQUIRED_TREND_CATALOG_COLS: List[str] = [
    "trend_id",
    "branch",
    "object_id",
    "term_type",
    "name",
    "category",
    "year",
    "onset_date",
    "peak_date",
    "end_date",
    "online_onset_date",
    "duration_days",
    "active_burst_days",
    "total_burst_articles",
    "peak_daily_articles",
    "peak_volume_share",
    "max_lift_ratio",
    "burst_weight",
    "max_surprise_score",
    "max_robust_zscore",
    "n_sources",
    "cross_branch_confirmed",
    "confirmed_links",
]


def detect_event_branch_trends(
    df_event_ts: pd.DataFrame,
    df_corpus: pd.DataFrame,
    df_events_meta: pd.DataFrame,
    params: TrendDefinitionParams,
    *,
    omit_gate: str | None = None,
    bridge_gaps: bool = True,
) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
    """Run all 3 unsupervised detectors on Level-2 `event_daily_ts`."""
    ev_ts = df_event_ts.sort_values(["event_id", "date"]).reset_index(drop=True)
    date_to_p0 = dict(zip(df_corpus["date"], df_corpus["cold_start_prior_p0"]))
    p0_all = ev_ts["date"].map(date_to_p0).to_numpy(dtype=np.float64)

    y_all = ev_ts["article_count"].to_numpy(dtype=np.float32)
    lam_all = ev_ts["expected_baseline"].to_numpy(dtype=np.float32)
    vs_all = ev_ts["volume_share"].to_numpy(dtype=np.float32)
    valid_all = ev_ts["is_valid_corpus_day"].to_numpy(dtype=bool)
    cum_src_all = ev_ts["cumulative_sources"].to_numpy(dtype=np.int16)
    dates_all = ev_ts["date"].to_numpy()
    eids_all = ev_ts["event_id"].to_numpy()

    # Global vectorized surprise (Poisson canonical or NB2) & lift ratio
    poisson_all = poisson_surprise_score(
        y_all, lam_all, valid_all, min_expected_lambda=params.min_expected_lambda
    )
    if params.detector == "negbin":
        surprise_all = negbin_surprise_score(
            y_all,
            lam_all,
            valid_all,
            dispersion_alpha=params.negbin_dispersion_alpha,
            min_expected_lambda=params.min_expected_lambda,
        )
    else:
        surprise_all = poisson_all
    lift_all = compute_lift_ratio(
        y_all, lam_all, valid_all, min_expected_lambda=params.min_expected_lambda
    )

    N = len(ev_ts)
    kl_vit_all = np.zeros(N, dtype=np.int8)
    kl_onl_all = np.zeros(N, dtype=np.int8)
    kl_del_all = np.zeros(N, dtype=np.float32)
    rob_z_all = np.zeros(N, dtype=np.float32)
    burst_day_all = np.zeros(N, dtype=bool)

    # Find contiguous event boundaries
    change_idx = np.flatnonzero(eids_all[1:] != eids_all[:-1]) + 1
    starts = np.concatenate(([0], change_idx))
    ends = np.concatenate((change_idx, [N]))

    meta_name = dict(zip(df_events_meta["event_id"], df_events_meta["name"]))
    meta_cat = (
        dict(zip(df_events_meta["event_id"], df_events_meta["category"]))
        if "category" in df_events_meta.columns
        else {}
    )

    episodes: List[Dict[str, Any]] = []

    for s, e in zip(starts, ends):
        v_seg = valid_all[s:e]
        y_seg = y_all[s:e]
        lam_seg = lam_all[s:e]
        vs_seg = vs_all[s:e]

        vit, onl, delta = kleinberg_2state_1d(
            y=y_seg,
            expected_lambda=lam_seg,
            valid_mask=v_seg,
            s=params.kleinberg_s,
            gamma=params.kleinberg_gamma,
            min_expected_lambda=params.min_expected_lambda,
        )
        rz = causal_robust_zscore_1d(
            vol_share=vs_seg,
            valid_mask=v_seg,
            p0_prior=p0_all[s:e],
            window=params.zscore_window,
            mad_scale=params.mad_scale,
            eps=params.eps,
        )
        b_seg = evaluate_burst_day_criteria(
            y=y_seg,
            vol_share=vs_seg,
            lift_ratio=lift_all[s:e],
            surprise_score=surprise_all[s:e],
            kleinberg_state=vit,
            sources_reached=cum_src_all[s:e],
            valid_mask=v_seg,
            params=params,
            omit_gate=omit_gate,
        )

        kl_vit_all[s:e] = vit
        kl_onl_all[s:e] = onl
        kl_del_all[s:e] = delta
        rob_z_all[s:e] = rz
        burst_day_all[s:e] = b_seg

        if np.any(b_seg):
            eid = str(eids_all[s])
            eps_list = segment_burst_episodes_1d(
                dates=dates_all[s:e],
                y=y_seg,
                vol_share=vs_seg,
                lift_ratio=lift_all[s:e],
                surprise_score=surprise_all[s:e],
                robust_z=rz,
                kleinberg_delta=delta,
                kleinberg_online=evaluate_burst_day_criteria(
                    y_seg, vs_seg, lift_all[s:e], surprise_all[s:e],
                    onl, cum_src_all[s:e], v_seg, params, omit_gate=omit_gate,
                ).astype(np.int8),
                is_burst_day=b_seg,
                sources_arr=cum_src_all[s:e],
                valid_mask=v_seg,
                max_bridge_gap_days=params.max_bridge_gap_days,
                bridge_gaps=bridge_gaps,
            )
            for ep in eps_list:
                ep["branch"] = "event"
                ep["object_id"] = eid
                ep["term_type"] = "event"
                ep["name"] = str(meta_name.get(eid, eid))
                ep["category"] = str(meta_cat.get(eid, "Không rõ"))
                ep["year"] = int(ep["onset_date"][:4])
                episodes.append(ep)

    ev_ts["lift_ratio"] = lift_all
    ev_ts["poisson_surprise"] = poisson_all
    if params.detector == "negbin":
        ev_ts["negbin_surprise"] = surprise_all
    ev_ts["robust_zscore"] = rob_z_all
    ev_ts["kleinberg_state"] = kl_vit_all
    ev_ts["kleinberg_state_online"] = kl_onl_all
    ev_ts["kleinberg_delta"] = kl_del_all
    ev_ts["is_burst_day"] = burst_day_all

    return ev_ts, episodes


def detect_term_branch_trends(
    df_term_ts: pd.DataFrame,
    df_corpus: pd.DataFrame,
    params: TrendDefinitionParams,
) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
    """Vectorized 3-detector burst detection across Level-1 `term_entity_daily_ts`."""
    T = len(df_corpus)
    M = len(df_term_ts) // T
    dates_arr = df_corpus["date"].to_numpy()
    valid_1d = df_corpus["is_valid_corpus_day"].to_numpy(dtype=bool)
    p0_1d = df_corpus["cold_start_prior_p0"].to_numpy(dtype=np.float64)

    terms_unique = df_term_ts["term"].to_numpy()[::T]
    types_unique = df_term_ts["term_type"].to_numpy()[::T]

    Y = df_term_ts["article_count"].to_numpy(dtype=np.float32).reshape(M, T)
    S = df_term_ts["source_count"].to_numpy(dtype=np.float32).reshape(M, T)
    VS = df_term_ts["volume_share"].to_numpy(dtype=np.float32).reshape(M, T)
    Lam = df_term_ts["expected_baseline"].to_numpy(dtype=np.float32).reshape(M, T)
    V_mat = np.broadcast_to(valid_1d[None, :], (M, T))

    PoissonSurprise = poisson_surprise_score(
        Y, Lam, V_mat, min_expected_lambda=params.min_expected_lambda
    )
    if params.detector == "negbin":
        Surprise = negbin_surprise_score(
            Y,
            Lam,
            V_mat,
            dispersion_alpha=params.negbin_dispersion_alpha,
            min_expected_lambda=params.min_expected_lambda,
        )
    else:
        Surprise = PoissonSurprise
    Lift = compute_lift_ratio(
        Y, Lam, V_mat, min_expected_lambda=params.min_expected_lambda
    )
    Vit, Onl, Delta = kleinberg_2state_2d(
        Y=Y,
        expected_lambda=Lam,
        valid_mask=valid_1d,
        s=params.kleinberg_s,
        gamma=params.kleinberg_gamma,
        min_expected_lambda=params.min_expected_lambda,
    )
    RobZ = causal_robust_zscore_2d(
        vol_share=VS,
        valid_mask=valid_1d,
        p0_prior=p0_1d,
        window=params.zscore_window,
        mad_scale=params.mad_scale,
        eps=params.eps,
    )

    IsBurst = evaluate_burst_day_criteria(
        y=Y,
        vol_share=VS,
        lift_ratio=Lift,
        surprise_score=Surprise,
        kleinberg_state=Vit,
        sources_reached=S,
        valid_mask=V_mat,
        params=params,
    )

    burst_term_rows = np.flatnonzero(IsBurst.any(axis=1))
    episodes: List[Dict[str, Any]] = []

    for r in burst_term_rows:
        t_name = str(terms_unique[r])
        t_type = str(types_unique[r])
        eps_list = segment_burst_episodes_1d(
            dates=dates_arr,
            y=Y[r],
            vol_share=VS[r],
            lift_ratio=Lift[r],
            surprise_score=Surprise[r],
            robust_z=RobZ[r],
            kleinberg_delta=Delta[r],
            kleinberg_online=evaluate_burst_day_criteria(
                Y[r], VS[r], Lift[r], Surprise[r], Onl[r], S[r], valid_1d, params,
            ).astype(np.int8),
            is_burst_day=IsBurst[r],
            sources_arr=S[r],
            valid_mask=valid_1d,
            max_bridge_gap_days=params.max_bridge_gap_days,
        )
        for ep in eps_list:
            ep["branch"] = "term"
            ep["object_id"] = f"{t_type}:{t_name}"
            ep["term_type"] = t_type
            ep["name"] = t_name
            ep["category"] = t_type
            ep["year"] = int(ep["onset_date"][:4])
            episodes.append(ep)

    # Keep complete 1,407-day trajectories for all terms that experienced >= 1 burst day
    if len(burst_term_rows) > 0:
        K = len(burst_term_rows)
        sub_terms = terms_unique[burst_term_rows]
        sub_types = types_unique[burst_term_rows]
        bursts_term_df = pd.DataFrame({
            "term": np.repeat(sub_terms, T),
            "term_type": np.repeat(sub_types, T),
            "date": np.tile(dates_arr, K),
            "article_count": Y[burst_term_rows].ravel(),
            "source_count": S[burst_term_rows].ravel(),
            "volume_share": VS[burst_term_rows].ravel(),
            "expected_baseline": Lam[burst_term_rows].ravel(),
            "lift_ratio": Lift[burst_term_rows].ravel(),
            "poisson_surprise": PoissonSurprise[burst_term_rows].ravel(),
            **(
                {"negbin_surprise": Surprise[burst_term_rows].ravel()}
                if params.detector == "negbin"
                else {}
            ),
            "robust_zscore": RobZ[burst_term_rows].ravel(),
            "kleinberg_state": Vit[burst_term_rows].ravel(),
            "kleinberg_state_online": Onl[burst_term_rows].ravel(),
            "kleinberg_delta": Delta[burst_term_rows].ravel(),
            "is_burst_day": IsBurst[burst_term_rows].ravel(),
            "is_valid_corpus_day": np.tile(valid_1d, K),
        })
    else:
        bursts_term_df = pd.DataFrame()

    return bursts_term_df, episodes


def build_cross_branch_trend_catalog(
    event_episodes: List[Dict[str, Any]],
    term_episodes: List[Dict[str, Any]],
    df_article_events: pd.DataFrame,
    df_article_terms: pd.DataFrame,
    time_tolerance_days: int = 1,
) -> pd.DataFrame:
    """Link Branch B Event Trends <-> Branch A Term Bursts and assemble `trend_catalog`."""
    all_eps = event_episodes + term_episodes
    if not all_eps:
        return pd.DataFrame(columns=REQUIRED_TREND_CATALOG_COLS)

    # Map bursting event_ids & bursting term keys to their episode intervals
    burst_eids = {ep["object_id"] for ep in event_episodes}
    burst_terms = {ep["name"] for ep in term_episodes}

    # Join articles belonging to bursting events with bursting terms
    ae_sub = df_article_events[df_article_events["event_id"].isin(burst_eids)][
        ["article_id", "event_id"]
    ]
    at_sub = df_article_terms[df_article_terms["term"].isin(burst_terms)][
        ["article_id", "term", "term_type", "date"]
    ]
    links = ae_sub.merge(at_sub, on="article_id", how="inner")
    links["term_obj_id"] = links["term_type"] + ":" + links["term"]

    # Event -> set of (term_obj_id, term_name) present in that event's articles
    ev_to_terms: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for eid, tobj in zip(links["event_id"].tolist(), links["term_obj_id"].tolist()):
        ev_to_terms[eid][tobj] += 1

    # Index term episodes by object_id with integer ordinal day bounds
    def _to_ord(d_str: str) -> int:
        return pd.Timestamp(d_str).toordinal()

    term_ep_intervals: Dict[str, List[tuple[int, int, str]]] = defaultdict(list)
    for ep in term_episodes:
        term_ep_intervals[ep["object_id"]].append((
            _to_ord(ep["onset_date"]),
            _to_ord(ep["end_date"]),
            ep["name"],
        ))

    ev_ep_intervals: Dict[str, List[tuple[int, int]]] = defaultdict(list)
    for ep in event_episodes:
        ev_ep_intervals[ep["object_id"]].append((
            _to_ord(ep["onset_date"]),
            _to_ord(ep["end_date"]),
        ))

    term_to_evs: Dict[str, set[str]] = defaultdict(set)
    for eid, tobj in zip(links["event_id"].tolist(), links["term_obj_id"].tolist()):
        term_to_evs[tobj].add(eid)

    # 1. Confirm Event Trends against overlapping Term Bursts (+/- tolerance days)
    for ep in event_episodes:
        eid = ep["object_id"]
        s_ord = _to_ord(ep["onset_date"]) - time_tolerance_days
        e_ord = _to_ord(ep["end_date"]) + time_tolerance_days
        matched_terms: List[tuple[int, str]] = []
        for tobj, cnt in ev_to_terms.get(eid, {}).items():
            for ts_ord, te_ord, tname in term_ep_intervals.get(tobj, []):
                if ts_ord <= e_ord and te_ord >= s_ord:
                    matched_terms.append((cnt, tname))
                    break
        matched_terms.sort(key=lambda x: (-x[0], x[1]))
        ep["cross_branch_confirmed"] = len(matched_terms) > 0
        ep["confirmed_links"] = ", ".join(t for _, t in matched_terms[:5])

    # 2. Confirm Term Bursts against overlapping Event Trends (+/- tolerance days)
    for ep in term_episodes:
        tobj = ep["object_id"]
        s_ord = _to_ord(ep["onset_date"]) - time_tolerance_days
        e_ord = _to_ord(ep["end_date"]) + time_tolerance_days
        matched_evs: List[str] = []
        for eid in term_to_evs.get(tobj, set()):
            for es_ord, ee_ord in ev_ep_intervals.get(eid, []):
                if es_ord <= e_ord and ee_ord >= s_ord:
                    matched_evs.append(eid)
                    break
        matched_evs.sort()
        ep["cross_branch_confirmed"] = len(matched_evs) > 0
        ep["confirmed_links"] = ", ".join(matched_evs[:5])

    catalog = pd.DataFrame(event_episodes + term_episodes)
    catalog = catalog.sort_values(
        ["branch", "burst_weight", "max_surprise_score"],
        ascending=[True, False, False],
    ).reset_index(drop=True)

    # Assign clean deterministic trend_id ranked by burst_weight within each branch
    ev_mask = catalog["branch"] == "event"
    tm_mask = catalog["branch"] == "term"
    trend_ids = np.empty(len(catalog), dtype=object)
    trend_ids[ev_mask] = [f"TR_EV_{i + 1:04d}" for i in range(int(ev_mask.sum()))]
    trend_ids[tm_mask] = [f"TR_TM_{i + 1:04d}" for i in range(int(tm_mask.sum()))]
    catalog["trend_id"] = trend_ids

    return catalog[REQUIRED_TREND_CATALOG_COLS]
