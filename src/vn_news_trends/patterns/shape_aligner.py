"""Phase 6: Peak-Centered Trajectory Aligner & L2 Shape Normalizer.

References:
  - Yang, J., & Leskovec, J. (2011), "Patterns of Temporal Variation in Online Media",
    Proceedings of ACM WSDM 2011, pp. 177-186, doi:10.1145/1935826.1935863.

Extracts a fixed-length window [t_peak - days_before, t_peak + days_after]
(default [-5, +9] -> 15 days) of corpus-normalized daily `volume_share` p_e(t)
around each Event Trend Episode's peak date, interpolates across masked crawler
outage days, pads unobserved pre-birth/post-tail days with 0.0, and applies L2
unit-norm scaling so clustering focuses purely on temporal lifecycle shape rather
than absolute news volume.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np
import pandas as pd


def extract_peak_aligned_shapes(
    df_catalog_events: pd.DataFrame,
    df_event_ts: pd.DataFrame,
    days_before_peak: int = 5,
    days_after_peak: int = 9,
    normalization: str = "l2",
) -> Tuple[pd.DataFrame, np.ndarray, List[str]]:
    """Extract and normalize peak-aligned 15-day shape vectors for Event Trends.

    Returns
    -------
    aligned_df : pd.DataFrame
        Columns: ['trend_id', 'object_id', 'peak_date', 'day_m5' .. 'day_p9'].
    X_norm     : np.ndarray of shape (N_trends, L_window), float64
    rel_cols   : list of column names ['day_m5', ..., 'day_0', ..., 'day_p9']
    """
    L = days_before_peak + days_after_peak + 1
    offsets = list(range(-days_before_peak, days_after_peak + 1))
    rel_cols = [
        f"day_m{abs(k)}" if k < 0 else (f"day_p{k}" if k > 0 else "day_0")
        for k in offsets
    ]

    # Index event trajectories by event_id -> (ordinal_date -> volume_share)
    target_eids = set(df_catalog_events["object_id"].unique())
    sub_ts = df_event_ts[df_event_ts["event_id"].isin(target_eids)][
        ["event_id", "date", "volume_share", "is_valid_corpus_day"]
    ].sort_values(["event_id", "date"])

    ev_series: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
    for eid, grp in sub_ts.groupby("event_id", sort=False):
        ords = np.array([pd.Timestamp(d).toordinal() for d in grp["date"]], dtype=np.int32)
        vs = grp["volume_share"].to_numpy(dtype=np.float64)
        # Linearly interpolate any internal NaN (masked crawler-outage day) within active span
        if np.isnan(vs).any():
            s_vs = pd.Series(vs).interpolate(method="linear", limit_direction="both").fillna(0.0)
            vs = s_vs.to_numpy(dtype=np.float64)
        ev_series[str(eid)] = (ords, vs)

    N = len(df_catalog_events)
    X_raw = np.zeros((N, L), dtype=np.float64)

    trend_ids = df_catalog_events["trend_id"].tolist()
    obj_ids = df_catalog_events["object_id"].tolist()
    peak_dates = df_catalog_events["peak_date"].tolist()

    for i, (eid, p_date) in enumerate(zip(obj_ids, peak_dates)):
        p_ord = pd.Timestamp(p_date).toordinal()
        target_ords = p_ord + np.array(offsets, dtype=np.int32)
        if eid in ev_series:
            ords, vs = ev_series[eid]
            # Fast lookup via searchsorted on sorted consecutive ordinals
            pos = np.searchsorted(ords, target_ords)
            in_bounds = (pos < len(ords))
            matched = np.zeros(L, dtype=bool)
            valid_pos = np.minimum(pos, len(ords) - 1)
            matched[in_bounds] = (ords[valid_pos[in_bounds]] == target_ords[in_bounds])
            X_raw[i, matched] = np.maximum(0.0, vs[valid_pos[matched]])

    if normalization == "max":
        denom = np.maximum(X_raw.max(axis=1, keepdims=True), 1e-12)
        X_norm = X_raw / denom
    else:
        # Canonical L2 unit-norm scaling (K-SC, Yang & Leskovec 2011)
        norms = np.linalg.norm(X_raw, ord=2, axis=1, keepdims=True)
        X_norm = X_raw / np.maximum(norms, 1e-12)

    aligned_df = pd.DataFrame(X_norm.astype(np.float32), columns=rel_cols)
    aligned_df.insert(0, "peak_date", peak_dates)
    aligned_df.insert(0, "object_id", obj_ids)
    aligned_df.insert(0, "trend_id", trend_ids)

    return aligned_df, X_norm, rel_cols
