"""Phase 2: Extended periodic/routine news filter.

Identifies recurring daily/weekly bulletins (gold prices, forex, weather forecasts,
lunar calendar, lottery results, TV episode guides, sports fixture tables) that
would otherwise trigger false-positive statistical bursts in Phase 5.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

import pandas as pd

REQUIRED_ROUTINE_FLAG_COLS: List[str] = [
    "article_id",
    "is_routine_v1",
    "is_routine_v2",
    "is_routine",
    "routine_category",
]


def build_periodic_routine_flags(
    df_articles: pd.DataFrame,
    df_events: pd.DataFrame,
    cfg: Dict[str, Any],
) -> pd.DataFrame:
    """Flag periodic/routine articles combining Phase 3 v1 flags and extended regex rules.

    Parameters
    ----------
    df_articles : pd.DataFrame
        Must contain ['article_id', 'title'].
    df_events : pd.DataFrame
        Must contain ['article_id', 'decision'].
    cfg : dict
        Loaded from `configs/preprocessing.yaml`.
    """ 
    merged = df_articles[["article_id", "title"]].merge(
        df_events[["article_id", "decision"]],
        on="article_id",
        how="left",
    )

    is_routine_v1 = (merged["decision"] == "routine").fillna(False)
    titles = merged["title"].fillna("").astype(str)

    categories_cfg: Dict[str, List[str]] = (
        cfg.get("periodic_filter", {}).get("categories", {})
    )

    matched_cat = pd.Series("", index=merged.index, dtype="object")
    is_routine_v2 = pd.Series(False, index=merged.index, dtype=bool)

    for cat_name, patterns in categories_cfg.items():
        if not patterns:
            continue
        combined = re.compile("|".join(f"(?:{p})" for p in patterns), flags=re.IGNORECASE)
        hit = titles.str.contains(combined, regex=True, na=False)
        newly_hit = hit & (~is_routine_v2)
        matched_cat = matched_cat.mask(newly_hit, cat_name)
        is_routine_v2 = is_routine_v2 | hit

    is_routine = is_routine_v1 | is_routine_v2
    routine_category = matched_cat.where(
        is_routine_v2,
        other=pd.Series("v1_routine_only", index=merged.index).where(is_routine_v1, "none"),
    )

    out = pd.DataFrame({
        "article_id": merged["article_id"].astype(str),
        "is_routine_v1": is_routine_v1.astype(bool),
        "is_routine_v2": is_routine_v2.astype(bool),
        "is_routine": is_routine.astype(bool),
        "routine_category": routine_category.astype(str),
    })
    return out[REQUIRED_ROUTINE_FLAG_COLS].reset_index(drop=True)
