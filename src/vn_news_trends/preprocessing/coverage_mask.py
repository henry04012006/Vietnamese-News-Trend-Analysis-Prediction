"""Phase 2: Machine-readable daily crawler coverage mask M(t) in {0, 1}.

Distinguishes genuine zero-article days (0) from crawler outages or partial crawl
boundary days (NaN in downstream canonical time series).
"""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd

SOURCE_COL_MAP = {
    "Thanh Niên": ("count_thanhnien", "mask_thanhnien"),
    "Tuổi Trẻ": ("count_tuoitre", "mask_tuoitre"),
    "VietnamNet": ("count_vietnamnet", "mask_vietnamnet"),
}

REQUIRED_COVERAGE_MASK_COLS: List[str] = [
    "date",
    "count_thanhnien",
    "count_tuoitre",
    "count_vietnamnet",
    "total_articles",
    "mask_thanhnien",
    "mask_tuoitre",
    "mask_vietnamnet",
    "is_partial_day",
    "is_valid_corpus_day",
    "mask_reason",
]


def build_coverage_mask(
    df_coverage: pd.DataFrame,
    cfg: Dict[str, Any],
) -> pd.DataFrame:
    """Build a continuous daily coverage mask DataFrame from coverage_daily.csv.

    Parameters
    ----------
    df_coverage : pd.DataFrame
        Columns: ['date', 'Tuổi Trẻ', 'Thanh Niên', 'VietnamNet'].
    cfg : dict
        Loaded from `configs/preprocessing.yaml`.
    """
    cm_cfg = cfg.get("coverage_mask", {})
    drop_ratio = float(cm_cfg.get("drop_ratio_threshold", 0.25))
    min_daily = int(cm_cfg.get("min_daily_articles_per_source", 5))
    known_partials = set(cm_cfg.get("known_partial_days", []))
    known_outages = cm_cfg.get("known_outage_ranges", [])

    df = df_coverage.copy()
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()

    # Create strictly continuous calendar grid from min(date) to max(date)
    full_dates = pd.date_range(df["date"].min(), df["date"].max(), freq="D")
    grid = pd.DataFrame({"date": full_dates}).merge(df, on="date", how="left")

    for src, (cnt_col, _) in SOURCE_COL_MAP.items():
        if src in grid.columns:
            grid[cnt_col] = grid[src].fillna(0).astype(np.int64)
        else:
            grid[cnt_col] = np.int64(0)

    grid["total_articles"] = (
        grid["count_thanhnien"] + grid["count_tuoitre"] + grid["count_vietnamnet"]
    ).astype(np.int64)

    date_str = grid["date"].dt.strftime("%Y-%m-%d")
    grid["is_partial_day"] = date_str.isin(known_partials)

    reasons: List[List[str]] = [[] for _ in range(len(grid))]

    # Evaluate per-source health using 31-day rolling median (computed on non-zero days)
    for src, (cnt_col, mask_col) in SOURCE_COL_MAP.items():
        counts = grid[cnt_col].astype(float)
        nonzero = counts.replace(0.0, np.nan)
        roll_med = nonzero.rolling(window=31, min_periods=7, center=True).median()
        roll_med = roll_med.bfill().ffill().fillna(0.0)

        low_abs = counts < min_daily
        low_rel = (roll_med > 0) & (counts < drop_ratio * roll_med)
        healthy = ~(low_abs | low_rel)

        # Apply explicit known outage ranges
        for outage in known_outages:
            if outage.get("source") == src:
                in_range = (date_str >= outage["start"]) & (date_str <= outage["end"])
                healthy = healthy & (~in_range)

        grid[mask_col] = healthy.astype(bool)

        for idx in np.where(~healthy)[0]:
            reasons[idx].append(f"{src}:low_or_outage({int(counts.iloc[idx])})")

    for idx in np.where(grid["is_partial_day"])[0]:
        reasons[idx].append("partial_crawl_day")

    grid["is_valid_corpus_day"] = (
        grid["mask_thanhnien"]
        & grid["mask_tuoitre"]
        & grid["mask_vietnamnet"]
        & (~grid["is_partial_day"])
    ).astype(bool)

    grid["date"] = date_str
    grid["mask_reason"] = ["; ".join(r) if r else "ok" for r in reasons]

    return grid[REQUIRED_COVERAGE_MASK_COLS].reset_index(drop=True)
