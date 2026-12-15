"""Phase 4: Final Dataset Visualization charts for canonical time series."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from vn_news_trends.viz.style import PALETTE, apply_pub_style


def plot_phase4_corpus_and_scale(
    df_corpus: pd.DataFrame,
    df_events_meta: pd.DataFrame,
    event_stats: Dict,
    out_dir: Path,
) -> Path:
    """Fig 1: Corpus drift vs. cold-start prior stability & event size power-law."""
    apply_pub_style()
    out_dir.mkdir(parents=True, exist_ok=True)
    fig_path = out_dir / "fig1_phase4_corpus_and_event_scale.png"

    fig, axes = plt.subplots(1, 2, figsize=(14.6, 5.2))

    # Panel A: Non-routine daily volume N(t) & active events count across 2023-2026
    ax = axes[0]
    dates = pd.to_datetime(df_corpus["date"])
    valid = df_corpus["is_valid_corpus_day"].to_numpy(dtype=bool)
    n_valid = np.where(valid, df_corpus["non_routine_articles"], np.nan)
    ev_valid = np.where(valid, df_corpus["active_events_count"], np.nan)

    ax.plot(
        dates,
        pd.Series(n_valid).rolling(14, min_periods=1).mean(),
        color=PALETTE["navy"],
        linewidth=2.2,
        label="Non-Routine Articles / Day (14d Mean)",
    )
    ax.plot(
        dates,
        pd.Series(ev_valid).rolling(14, min_periods=1).mean(),
        color=PALETTE["teal"],
        linewidth=2.0,
        linestyle="--",
        label="Active Events / Day (14d Mean)",
    )
    ax.set_title("A. Level-0 Corpus Time Series N(t) (Masked Outage Days Excluded)")
    ax.set_ylabel("Daily Count")
    ax.set_xlabel("Calendar Date")
    ax.legend(loc="upper left", fontsize=8.8)

    # Panel B: Power-law distribution of event sizes (log-log)
    ax2 = axes[1]
    sizes = df_events_meta["n_articles"].value_counts().sort_index()
    ax2.loglog(
        sizes.index.to_numpy(),
        sizes.values,
        marker="o",
        markersize=3.8,
        linestyle="None",
        color=PALETTE["blue"],
        alpha=0.78,
        label="Observed Events",
    )
    ax2.axvline(
        2,
        color=PALETTE["red"],
        linestyle="--",
        linewidth=1.6,
        label=f"Panel Cutoff >= 2 Articles ({event_stats['eligible_multi_article_events']:,} events)",
    )
    ax2.set_title("B. Power-Law Event Scale Distribution (85% Singletons Excluded)")
    ax2.set_xlabel("Total Articles per Event (log scale)")
    ax2.set_ylabel("Number of Events (log scale)")
    ax2.legend(loc="upper right", fontsize=8.8)

    fig.suptitle(
        "Phase 4 Final Dataset Overview: Level-0 Corpus Trajectory & Event Scale Distribution",
        fontsize=13.5,
        fontweight="bold",
        y=1.02,
    )
    fig.tight_layout()
    fig.savefig(fig_path)
    plt.close(fig)
    return fig_path


def plot_phase4_canonical_examples(
    df_event_ts: pd.DataFrame,
    df_events_meta: pd.DataFrame,
    out_dir: Path,
) -> Path:
    """Fig 2: 2 real event time series showing continuous zero-fill, decay tail & causal baseline."""
    apply_pub_style()
    out_dir.mkdir(parents=True, exist_ok=True)
    fig_path = out_dir / "fig2_phase4_canonical_event_examples.png"

    # Pick 2 well-known large events with distinct trajectories (e.g., 1st and 4th largest)
    top_ev = (
        df_events_meta[df_events_meta["event_id"].isin(df_event_ts["event_id"].unique())]
        .sort_values("n_articles", ascending=False)
        .head(8)
    )
    chosen = top_ev.iloc[[0, min(4, len(top_ev) - 1)]]

    fig, axes = plt.subplots(1, 2, figsize=(14.8, 5.2))
    for ax, (_, row) in zip(axes, chosen.iterrows()):
        eid = row["event_id"]
        title_short = str(row["name"])[:58] + ("..." if len(str(row["name"])) > 58 else "")
        sub = df_event_ts[df_event_ts["event_id"] == eid].sort_values("date")
        x = np.arange(len(sub))
        y = sub["article_count"].to_numpy()
        lam = sub["expected_baseline"].to_numpy()

        ax.bar(x, np.nan_to_num(y, nan=0.0), color=PALETTE["sky"], alpha=0.85, label="Observed Daily Articles y_e(t)")
        ax.plot(x, lam, color=PALETTE["red"], linewidth=2.3, marker="o", markersize=4, label="Causal Expected Baseline λ̂_e(t)")
        ax.set_title(f"{eid}: {title_short}", fontsize=10.5)
        ax.set_xlabel("Event Age (Continuous Calendar Days incl. +14d Decay Tail)")
        ax.set_ylabel("Daily Articles")
        ax.legend(loc="upper right", fontsize=8.4)

    fig.suptitle(
        "Phase 4 Canonical Event Time Series: Continuous Grid, Zero-Fill & Causal Baseline λ̂_e(t)",
        fontsize=13.4,
        fontweight="bold",
        y=1.02,
    )
    fig.tight_layout()
    fig.savefig(fig_path)
    plt.close(fig)
    return fig_path
