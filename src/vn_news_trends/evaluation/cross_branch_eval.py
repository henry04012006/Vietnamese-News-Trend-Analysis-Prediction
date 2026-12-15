"""Phase 7: Unsupervised Cross-Branch Validation & Disagreement Error Analysis.

Analyzes bidirectional confirmation between:
  - Branch B (Document-Pivot Event Trends)
  - Branch A (Feature-Pivot NER Entity & TF-IDF Keyphrase Bursts)
across burst strength tiers, calendar years (2023-2026), and the 5 Lifecycle Archetypes.
"""

from __future__ import annotations

from typing import Any, Dict

import pandas as pd


def evaluate_cross_branch_agreement(
    df_catalog: pd.DataFrame,
    df_lifecycle: pd.DataFrame,
) -> Dict[str, Any]:
    """Compute cross-branch confirmation breakdown & error-analysis case examples."""
    ev = (
        df_catalog[df_catalog["branch"] == "event"]
        .sort_values("burst_weight", ascending=False)
        .reset_index(drop=True)
    )
    ev = ev.merge(
        df_lifecycle[["trend_id", "cluster_id", "archetype_code", "archetype_name"]],
        on="trend_id",
        how="left",
    )
    tm = (
        df_catalog[df_catalog["branch"] == "term"]
        .sort_values("burst_weight", ascending=False)
        .reset_index(drop=True)
    )

    by_tier = {}
    for k in (25, 50, 100, 250, 500):
        if len(ev) >= k:
            by_tier[f"top_{k}"] = round(
                float(ev.head(k)["cross_branch_confirmed"].mean() * 100.0), 2
            )
    by_tier["all_events"] = round(float(ev["cross_branch_confirmed"].mean() * 100.0), 2)

    by_year = {
        str(yr): {
            "n_event_trends": int(len(grp)),
            "confirmed_pct": round(float(grp["cross_branch_confirmed"].mean() * 100.0), 2),
        }
        for yr, grp in ev.groupby("year")
    }

    by_archetype = []
    for (cid, aname), grp in ev.groupby(["cluster_id", "archetype_name"]):
        by_archetype.append({
            "cluster_id": int(cid),
            "archetype_name": str(aname),
            "n_trends": int(len(grp)),
            "confirmed_pct": round(float(grp["cross_branch_confirmed"].mean() * 100.0), 2),
        })

    tm_by_type = {
        str(tt): {
            "n_term_bursts": int(len(grp)),
            "confirmed_by_event_pct": round(float(grp["cross_branch_confirmed"].mean() * 100.0), 2),
        }
        for tt, grp in tm.groupby("term_type")
    }

    # Diagnostic Error Analysis samples:
    # 1) Strong Event Trends NOT confirmed by Branch A (e.g., generic stop-entity events or multi-facet clusters)
    unconf_ev = (
        ev[~ev["cross_branch_confirmed"]]
        .head(8)[[
            "trend_id", "object_id", "name", "onset_date", "end_date",
            "total_burst_articles", "burst_weight", "archetype_name",
        ]]
        .to_dict(orient="records")
    )
    # 2) Strong Term Bursts NOT confirmed by a single Event Trend (umbrella topics fragmented across small events)
    unconf_tm = (
        tm[~tm["cross_branch_confirmed"]]
        .head(8)[[
            "trend_id", "object_id", "name", "onset_date", "end_date",
            "total_burst_articles", "burst_weight",
        ]]
        .to_dict(orient="records")
    )

    return {
        "event_confirmation_by_tier_pct": by_tier,
        "event_confirmation_by_year": by_year,
        "event_confirmation_by_archetype": by_archetype,
        "term_confirmation_by_type": tm_by_type,
        "diagnostic_unconfirmed_top_events": unconf_ev,
        "diagnostic_unconfirmed_top_terms": unconf_tm,
    }
