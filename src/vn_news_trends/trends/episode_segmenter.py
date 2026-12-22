"""Phase 5: Contiguous Burst Episode Segmenter & Kleinberg Weight Aggregator.

Merges burst days (`is_burst_day == True`) into maximal Trend Episodes [t_onset, t_end],
allowing bridges across at most `max_bridge_gap_days` (default 1) valid non-burst day
and across masked crawler-outage days (`M(t) == 0`).
"""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np


def segment_burst_episodes_1d(
    dates: np.ndarray,
    y: np.ndarray,
    vol_share: np.ndarray,
    lift_ratio: np.ndarray,
    surprise_score: np.ndarray,
    robust_z: np.ndarray,
    kleinberg_delta: np.ndarray,
    kleinberg_online: np.ndarray,
    is_burst_day: np.ndarray,
    sources_arr: np.ndarray,
    valid_mask: np.ndarray,
    max_bridge_gap_days: int = 1,
    *,
    bridge_gaps: bool = True,
) -> List[Dict[str, Any]]:
    """Extract all Trend Episodes from a single object's continuous time series."""
    burst_idx = np.flatnonzero(is_burst_day)
    if len(burst_idx) == 0:
        return []

    v = np.asarray(valid_mask, dtype=bool)
    # Group burst indices whenever number of intervening VALID non-burst days <= max_bridge_gap_days
    episodes_bounds: List[tuple[int, int]] = []
    cur_start = int(burst_idx[0])
    cur_end = int(burst_idx[0])
    calendar = None if bridge_gaps else np.asarray(dates, dtype="datetime64[D]")

    for nxt in burst_idx[1:]:
        nxt_i = int(nxt)
        # Count valid quiet days strictly between cur_end and nxt_i
        quiet_valid = int(v[cur_end + 1 : nxt_i].sum())
        join = (quiet_valid <= max_bridge_gap_days if calendar is None
                else calendar[nxt_i] - calendar[cur_end] == np.timedelta64(1, "D"))
        if join:
            cur_end = nxt_i
        else:
            episodes_bounds.append((cur_start, cur_end))
            cur_start = nxt_i
            cur_end = nxt_i
    episodes_bounds.append((cur_start, cur_end))

    results: List[Dict[str, Any]] = []
    for s_idx, e_idx in episodes_bounds:
        sl = slice(s_idx, e_idx + 1)
        v_sl = v[sl]
        vs_sl = np.where(v_sl, np.nan_to_num(vol_share[sl], nan=0.0), -1.0)
        rel_peak = int(np.argmax(vs_sl))
        peak_idx = s_idx + rel_peak

        y_sl = np.where(v_sl, np.nan_to_num(y[sl], nan=0.0), 0.0)
        delta_sl = np.where(v_sl, np.nan_to_num(kleinberg_delta[sl], nan=0.0), 0.0)
        surp_sl = np.where(v_sl, np.nan_to_num(surprise_score[sl], nan=0.0), 0.0)
        lift_sl = np.where(v_sl, np.nan_to_num(lift_ratio[sl], nan=0.0), 0.0)
        z_sl = np.where(v_sl, np.nan_to_num(robust_z[sl], nan=-99.0), -99.0)
        src_sl = np.where(v_sl, np.nan_to_num(sources_arr[sl], nan=0.0), 0.0)

        # Online causal detection onset within [s_idx, e_idx]
        online_hits = np.flatnonzero(v_sl & (kleinberg_online[sl] == 1))
        online_onset = str(dates[s_idx + int(online_hits[0])]) if len(online_hits) > 0 else None

        burst_weight = float(np.maximum(delta_sl, 0.0).sum())
        max_z = float(np.max(z_sl)) if np.any(v_sl) else 0.0

        results.append({
            "onset_date": str(dates[s_idx]),
            "peak_date": str(dates[peak_idx]),
            "end_date": str(dates[e_idx]),
            "online_onset_date": online_onset,
            "duration_days": int(e_idx - s_idx + 1),
            "active_burst_days": int(is_burst_day[sl].sum()),
            "total_burst_articles": int(round(float(y_sl.sum()))),
            "peak_daily_articles": int(round(float(y_sl.max()))),
            "peak_volume_share": float(max(0.0, float(vs_sl.max()))),
            "max_lift_ratio": float(lift_sl.max()),
            "burst_weight": round(burst_weight, 4),
            "max_surprise_score": round(float(surp_sl.max()), 4),
            "max_robust_zscore": round(max_z, 4),
            "n_sources": int(round(float(src_sl.max()))),
        })

    return results
