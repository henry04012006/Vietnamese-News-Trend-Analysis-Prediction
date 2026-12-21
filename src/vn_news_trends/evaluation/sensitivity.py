"""One-at-a-time sensitivity of the Phase 5 trend detector (full rerun per setting).

Each variant reruns Kleinberg decoding, burst-day rules, episode segmentation and the
cross-branch catalog, so the comparison covers episode boundaries, ranking by burst
weight and the forward-filter detection day. Variants of the cold-start prior p0
rebuild the Phase 4 baselines first.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List

import numpy as np
import pandas as pd


def _intervals(df: pd.DataFrame) -> pd.DataFrame:
    out = df[["trend_id", "object_id", "onset_date", "end_date", "peak_date", "online_onset_date"]].copy()
    out["rank"] = np.arange(1, len(out) + 1)
    for c in ("onset_date", "end_date", "peak_date", "online_onset_date"):
        out[c] = pd.to_datetime(out[c])
    return out


def match_episodes(base: pd.DataFrame, var: pd.DataFrame, tol_days: int = 0) -> pd.DataFrame:
    """Match each reference episode to the best-ranked overlapping variant episode of the same event.

    Returns one row per reference episode with the matched variant rank (NaN if none).
    """
    b = _intervals(base)
    v = _intervals(var)
    tol = pd.Timedelta(days=tol_days)
    m = b.merge(v, on="object_id", suffixes=("_b", "_v"))
    m = m[(m["onset_date_v"] <= m["end_date_b"] + tol) & (m["end_date_v"] >= m["onset_date_b"] - tol)]
    m = m.sort_values(["rank_b", "rank_v"]).drop_duplicates("rank_b")
    keep = ["rank_b", "trend_id_v", "rank_v", "onset_date_v", "peak_date_v"]
    out = b.merge(m[keep], left_on="rank", right_on="rank_b", how="left").drop(columns="rank_b")
    return out


def _timing(ev: pd.DataFrame) -> Dict[str, float]:
    peak = pd.to_datetime(ev["peak_date"])
    onl = pd.to_datetime(ev["online_onset_date"])
    lead = (peak - onl).dt.days
    n = max(1, len(ev))
    return {
        "online_before_peak_pct": round(float((lead > 0).sum() / n * 100), 2),
        "online_on_peak_pct": round(float((lead == 0).sum() / n * 100), 2),
        "online_missing_pct": round(float(onl.isna().sum() / n * 100), 2),
        "mean_lead_days": round(float(lead.mean()), 3) if lead.notna().any() else np.nan,
    }


def summarize_variant(
    label: str,
    param: str,
    value: Any,
    is_reference: bool,
    base_ev: pd.DataFrame,
    var_ev: pd.DataFrame,
    n_term_episodes: int,
    top_k: Iterable[int],
    tol_days: int = 0,
) -> Dict[str, Any]:
    """Compare a variant event catalog (ranked by burst weight) with the reference."""
    row: Dict[str, Any] = {
        "parameter": param,
        "value": value,
        "is_reference": is_reference,
        "label": label,
        "event_episodes": int(len(var_ev)),
        "distinct_events": int(var_ev["object_id"].nunique()),
        "term_episodes": int(n_term_episodes),
        "median_duration_days": float(var_ev["duration_days"].median()) if len(var_ev) else np.nan,
    }
    m = match_episodes(base_ev, var_ev, tol_days)
    row["ref_episodes_retained_pct"] = round(float(m["rank_v"].notna().mean() * 100), 2)
    mv = match_episodes(var_ev, base_ev, tol_days)
    row["new_episodes_vs_ref"] = int(mv["rank_v"].isna().sum())
    for k in top_k:
        mk = m[m["rank"] <= k]
        row[f"top{k}_overlap_pct"] = round(float((mk["rank_v"] <= k).mean() * 100), 1)
        row[f"top{k}_retained_any_rank_pct"] = round(float(mk["rank_v"].notna().mean() * 100), 1)
    matched = m[m["rank_v"].notna()]
    row["matched_onset_shift_mean_days"] = (
        round(float((matched["onset_date_v"] - matched["onset_date"]).dt.days.mean()), 3) if len(matched) else np.nan
    )
    row["matched_peak_changed_pct"] = (
        round(float((matched["peak_date_v"] != matched["peak_date"]).mean() * 100), 2) if len(matched) else np.nan
    )
    row.update(_timing(var_ev))
    top100 = var_ev.head(100)
    row["top100_cross_branch_pct"] = round(float(top100["cross_branch_confirmed"].mean() * 100), 1) if len(top100) else np.nan
    row["all_cross_branch_pct"] = round(float(var_ev["cross_branch_confirmed"].mean() * 100), 2) if len(var_ev) else np.nan
    return row


def labeled_precision(
    base_ev: pd.DataFrame,
    var_ev: pd.DataFrame,
    labels: pd.DataFrame,
    top_k: Iterable[int],
    tol_days: int = 0,
) -> Dict[str, Any]:
    """Precision@K of a variant using Phase 7 labels carried over from matched reference episodes.

    `labels` has columns trend_id (reference id) and label (1/0). Variant episodes in the
    top K without a labeled reference match are counted as unlabeled, not as errors.
    """
    mv = match_episodes(var_ev, base_ev, tol_days)
    lab = dict(zip(labels["trend_id"], labels["label"]))
    mv["label"] = mv["trend_id_v"].map(lab)
    out: Dict[str, Any] = {}
    for k in top_k:
        sub = mv[mv["rank"] <= k]
        known = sub["label"].dropna()
        out[f"P@{k}_labeled"] = round(float(known.mean() * 100), 1) if len(known) else np.nan
        out[f"P@{k}_n_labeled"] = int(len(known))
    return out


def labeled_retention(
    base_ev: pd.DataFrame,
    var_ev: pd.DataFrame,
    labels: pd.DataFrame,
    tol_days: int = 0,
) -> Dict[str, Any]:
    """Precision, true-positive retention and false-positive reduction on the labeled sample.

    `labels` has columns trend_id (reference id) and label (1/0). A labeled reference episode
    is retained when an overlapping episode of the same event exists in the variant catalog.
    Same convention as the Poisson vs NB2 comparison (Person 6).
    """
    m = match_episodes(base_ev, var_ev, tol_days)
    lab = dict(zip(labels["trend_id"], labels["label"]))
    m["label"] = m["trend_id"].map(lab)
    m = m[m["label"].notna()]
    kept = m["rank_v"].notna()
    pos, neg = m["label"] == 1, m["label"] == 0
    return {
        "labeled_retained": int(kept.sum()),
        "labeled_precision_pct": round(float(m.loc[kept, "label"].mean() * 100), 2) if kept.any() else np.nan,
        "tp_retained_pct": round(float((kept & pos).sum() / max(1, pos.sum()) * 100), 2),
        "fp_removed_pct": round(float((~kept & neg).sum() / max(1, neg.sum()) * 100), 2),
    }


def grid_variants(grids: Dict[str, List[Any]], ref_values: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows = []
    for key, values in grids.items():
        for v in values:
            rows.append({"key": key, "value": v, "is_reference": bool(np.isclose(float(v), float(ref_values[key])))})
    return rows
