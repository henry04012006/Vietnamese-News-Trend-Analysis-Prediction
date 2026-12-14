"""Phase 2: Raw Data Audit summary & publication-grade diagnostic figures."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from vn_news_trends.viz.style import PALETTE, SOURCE_COLORS, apply_pub_style


def compute_raw_audit_summary(
    df_articles: pd.DataFrame,
    df_mask: pd.DataFrame,
    df_routine: pd.DataFrame,
) -> Dict[str, Any]:
    """Compute structured Phase 2 Raw Data Audit statistics."""
    df = df_articles[["article_id", "source", "date", "category"]].copy()
    df["year"] = pd.to_datetime(df["date"]).dt.year

    # Yearly daily median per source (corpus drift)
    daily_src = (
        df.groupby(["date", "year", "source"], as_index=False)
        .size()
        .rename(columns={"size": "n"})
    )
    yearly_total_median = (
        df.groupby(["date", "year"], as_index=False)
        .size()
        .groupby("year")["size"]
        .median()
        .to_dict()
    )
    yearly_source_median = {
        str(yr): grp.groupby("source")["n"].median().to_dict()
        for yr, grp in daily_src.groupby("year")
    }

    # Category missingness by source x year (highlights Thanh Nien 2026 'Không rõ')
    cat_unknown = (
        df.assign(is_unknown=df["category"].isin(["Không rõ", "Khác"]) | df["category"].isna())
        .groupby(["year", "source"])["is_unknown"]
        .mean()
        .round(4)
        .unstack(fill_value=0.0)
        .to_dict(orient="index")
    )
    cat_unknown_str = {str(k): v for k, v in cat_unknown.items()}

    invalid_days = df_mask[~df_mask["is_valid_corpus_day"]]

    return {
        "total_clean_articles": int(len(df_articles)),
        "total_calendar_days": int(len(df_mask)),
        "valid_corpus_days": int(df_mask["is_valid_corpus_day"].sum()),
        "masked_invalid_days": int(len(invalid_days)),
        "masked_dates_sample": invalid_days[["date", "total_articles", "mask_reason"]]
        .head(20)
        .to_dict(orient="records"),
        "yearly_total_daily_median": {str(k): float(v) for k, v in yearly_total_median.items()},
        "corpus_expansion_2026_vs_2023": round(
            float(yearly_total_median.get(2026, 0.0))
            / max(1.0, float(yearly_total_median.get(2023, 1.0))),
            2,
        ),
        "yearly_source_daily_median": yearly_source_median,
        "category_unknown_rate_by_year_source": cat_unknown_str,
        "routine_filter_summary": {
            "v1_routine_count": int(df_routine["is_routine_v1"].sum()),
            "v2_regex_count": int(df_routine["is_routine_v2"].sum()),
            "combined_routine_count": int(df_routine["is_routine"].sum()),
            "newly_caught_by_v2": int((df_routine["is_routine_v2"] & (~df_routine["is_routine_v1"])).sum()),
            "non_routine_articles": int((~df_routine["is_routine"]).sum()),
            "by_category": df_routine[df_routine["is_routine"]]["routine_category"]
            .value_counts()
            .to_dict(),
        },
    }


def plot_phase2_audit_figures(
    df_mask: pd.DataFrame,
    df_routine: pd.DataFrame,
    audit_summary: Dict[str, Any],
    out_dir: Path,
) -> Path:
    """Generate Phase 2 diagnostic figure: Corpus Drift, Coverage Mask & Extended Routine Filter."""
    apply_pub_style()
    out_dir.mkdir(parents=True, exist_ok=True)
    fig_path = out_dir / "fig1_phase2_raw_audit_mask_and_routine.png"

    fig, axes = plt.subplots(1, 2, figsize=(14.6, 5.2), gridspec_kw={"width_ratios": [1.35, 1.0]})

    # Panel A: Daily volume across 2023-2026 with masked outage/partial days highlighted
    ax = axes[0]
    dates = pd.to_datetime(df_mask["date"])
    roll7 = df_mask["total_articles"].rolling(7, min_periods=1).mean()
    ax.plot(dates, df_mask["total_articles"], color=PALETTE["sky"], alpha=0.45, linewidth=0.9, label="Daily Total Articles")
    ax.plot(dates, roll7, color=PALETTE["navy"], linewidth=2.0, label="7-Day Rolling Mean")

    invalid = df_mask[~df_mask["is_valid_corpus_day"]]
    if len(invalid) > 0:
        inv_dates = pd.to_datetime(invalid["date"])
        ax.scatter(
            inv_dates,
            invalid["total_articles"],
            color=PALETTE["red"],
            s=28,
            zorder=5,
            label=f"Masked Invalid / Outage Days (n={len(invalid)})",
        )

    exp_ratio = audit_summary["corpus_expansion_2026_vs_2023"]
    ax.set_title(f"A. Daily Corpus Volume (2023–2026): {exp_ratio:.2f}× Drift & Coverage Mask M(t)")
    ax.set_ylabel("Articles / Day (3 Newspapers)")
    ax.set_xlabel("Calendar Date")
    ax.legend(loc="upper left", fontsize=8.8)

    # Panel B: Routine/Periodic Articles Filtered (v1 vs v2 Extended Categories)
    ax2 = axes[1]
    by_cat = audit_summary["routine_filter_summary"]["by_category"]
    sorted_items = sorted(by_cat.items(), key=lambda kv: kv[1], reverse=True)
    labels = [k.replace("_", " ").title() for k, _ in sorted_items]
    vals = [v for _, v in sorted_items]
    colors = [
        PALETTE["grey"] if k == "v1_routine_only" else PALETTE["teal"]
        for k, _ in sorted_items
    ]

    y_pos = np.arange(len(labels))
    bars = ax2.barh(y_pos, vals, color=colors, height=0.62, alpha=0.92)
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(labels, fontsize=9.2)
    ax2.invert_yaxis()
    ax2.set_xlabel("Filtered Articles")
    ax2.set_xlim(0, max(vals) * 1.25 if vals else 10)
    tot_r = audit_summary["routine_filter_summary"]["combined_routine_count"]
    new_v2 = audit_summary["routine_filter_summary"]["newly_caught_by_v2"]
    ax2.set_title(f"B. Periodic Filter: {tot_r:,} Removed (+{new_v2:,} Caught by Extended Rules)")

    for bar, v in zip(bars, vals):
        ax2.text(
            v + (max(vals) * 0.018 if vals else 1),
            bar.get_y() + bar.get_height() / 2,
            f"{v:,}",
            va="center",
            ha="left",
            fontsize=8.6,
            fontweight="bold",
        )

    fig.suptitle(
        "Phase 2 Data Quality & Audit: Distinguishing Crawler Outages & Removing Periodic Noise",
        fontsize=13.5,
        fontweight="bold",
        y=1.02,
    )
    fig.tight_layout()
    fig.savefig(fig_path)
    plt.close(fig)
    return fig_path
