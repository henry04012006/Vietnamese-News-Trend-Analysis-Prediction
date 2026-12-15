"""Phase 5 & Phase 6 visualization helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from vn_news_trends.viz.style import PALETTE, apply_pub_style


def plot_phase5_stability_and_agreement(
    catalog: pd.DataFrame,
    out_dir: Path,
) -> Path:
    """Fig 1 (Phase 5): Detected trend rates by year and cross-branch confirmation."""
    apply_pub_style()
    out_dir.mkdir(parents=True, exist_ok=True)
    fig_path = out_dir / "fig1_phase5_trend_stability_and_agreement.png"

    fig, axes = plt.subplots(1, 2, figsize=(14.6, 5.3))

    # Panel A: Monthly Trend Density across Years (2023-2026)
    ax = axes[0]
    ev_cat = catalog[catalog["branch"] == "event"].copy()
    tm_cat = catalog[catalog["branch"] == "term"].copy()

    # Months observed per year (2023:12, 2024:12, 2025:12, 2026:10.2)
    months_map = {2023: 12.0, 2024: 12.0, 2025: 12.0, 2026: 10.2}
    years = [2023, 2024, 2025, 2026]
    ev_per_mo = [len(ev_cat[ev_cat["year"] == y]) / months_map[y] for y in years]
    tm_per_mo = [len(tm_cat[tm_cat["year"] == y]) / months_map[y] for y in years]

    x = np.arange(len(years))
    w = 0.34
    b1 = ax.bar(x - w / 2, ev_per_mo, w, color=PALETTE["navy"], alpha=0.93, label="Branch B: Event Trends / Month")
    b2 = ax.bar(x + w / 2, tm_per_mo, w, color=PALETTE["teal"], alpha=0.90, label="Branch A: Term Bursts / Month")

    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                h + max(max(ev_per_mo), max(tm_per_mo), 1.0) * 0.02,
                f"{h:.1f}",
                ha="center",
                va="bottom",
                fontsize=8.5,
                fontweight="bold",
            )

    ax.set_xticks(x)
    ax.set_xticklabels([str(y) for y in years])
    ax.set_ylabel("Detected Trends per Month")
    ax.set_ylim(0, max(max(ev_per_mo), max(tm_per_mo), 1.0) * 1.25)
    ax.set_title("A. Monthly Detected Trend Rate Across 2023–2026")
    ax.legend(loc="upper left", fontsize=8.8)

    # Panel B: Cross-Branch Confirmation Rate by Burst Strength Tier (Event Trends)
    ax2 = axes[1]
    if len(ev_cat) > 0:
        tiers = [
            ("Top 50\nStrongest", ev_cat.head(50)),
            ("Top 100\nStrongest", ev_cat.head(100)),
            ("Top 250\nStrongest", ev_cat.head(250)),
            (f"All Event Trends\n(n={len(ev_cat):,})", ev_cat),
        ]
        t_labels = [t[0] for t in tiers]
        t_rates = [float(t[1]["cross_branch_confirmed"].mean() * 100.0) for t in tiers]

        bars2 = ax2.bar(
            np.arange(len(tiers)),
            t_rates,
            width=0.52,
            color=[PALETTE["navy"], PALETTE["blue"], PALETTE["teal"], PALETTE["sky"]],
            alpha=0.92,
        )
        for bar, r in zip(bars2, t_rates):
            ax2.text(
                bar.get_x() + bar.get_width() / 2,
                r + 1.8,
                f"{r:.1f}%",
                ha="center",
                va="bottom",
                fontsize=9.2,
                fontweight="bold",
            )
        ax2.set_xticks(np.arange(len(tiers)))
        ax2.set_xticklabels(t_labels, fontsize=9.2)
        ax2.set_ylim(0, 112)
        ax2.set_ylabel("Cross-Branch Confirmed by Branch A (%)")
        ax2.set_title("B. Unsupervised Cross-Branch Agreement (Event <-> Entity/Term)")

    fig.suptitle(
        "Phase 5 Unsupervised Trend Detection: Trend Yield & Cross-Branch Agreement",
        fontsize=13.5,
        fontweight="bold",
        y=1.02,
    )
    fig.tight_layout()
    fig.savefig(fig_path)
    plt.close(fig)
    return fig_path


def plot_phase5_burst_anatomy(
    catalog: pd.DataFrame,
    bursts_event_df: pd.DataFrame,
    out_dir: Path,
) -> Path:
    """Fig 2 (Phase 5): Anatomy of 2 Top Detected Event Trends with Kleinberg Burst Shading."""
    apply_pub_style()
    out_dir.mkdir(parents=True, exist_ok=True)
    fig_path = out_dir / "fig2_phase5_top_trend_burst_anatomy.png"

    ev_cat = catalog[catalog["branch"] == "event"].reset_index(drop=True)
    # Pick the strongest episode from each of the first two distinct events.
    seen_eids = set()
    chosen_rows = []
    for _, row in ev_cat.iterrows():
        if row["object_id"] not in seen_eids:
            seen_eids.add(row["object_id"])
            chosen_rows.append(row)
        if len(chosen_rows) == 2:
            break

    fig, axes = plt.subplots(1, 2, figsize=(15.0, 5.4))
    for ax, row in zip(axes, chosen_rows):
        eid = row["object_id"]
        sub = bursts_event_df[bursts_event_df["event_id"] == eid].sort_values("date").reset_index(drop=True)
        x = np.arange(len(sub))
        y = sub["article_count"].to_numpy()
        lam = sub["expected_baseline"].to_numpy()
        is_b = sub["is_burst_day"].to_numpy(dtype=bool)

        dates = pd.to_datetime(sub["date"])
        in_episode = dates.between(pd.Timestamp(row["onset_date"]), pd.Timestamp(row["end_date"]))
        episode_indices = np.flatnonzero(in_episode)
        if len(episode_indices) > 0:
            ax.axvspan(
                episode_indices[0] - 0.45,
                episode_indices[-1] + 0.45,
                color=PALETTE["amber"],
                alpha=0.23,
                label=f"Detected Trend Episode ({row['onset_date']} → {row['end_date']})",
            )

        bar_colors = [PALETTE["red"] if flag else PALETTE["sky"] for flag in is_b & in_episode]
        ax.bar(x, y, color=bar_colors, alpha=0.88, label="Daily Articles (Orange = Burst in Selected Episode)")
        ax.plot(x, lam, color=PALETTE["navy"], linewidth=2.2, linestyle="--", label="Causal Baseline λ̂_e(t)")

        short_name = str(row["name"])[:54] + ("..." if len(str(row["name"])) > 54 else "")
        ax.set_title(
            f"{row['trend_id']} ({eid}): {short_name}\n"
            f"Weight={row['burst_weight']:.1f} | Max Surprise={row['max_surprise_score']:.1f} | Lift={row['max_lift_ratio']:.1f}×",
            fontsize=10.0,
        )
        ax.set_xlabel("Days Since Event First Seen (+14d Decay Tail)")
        ax.set_ylabel("Articles / Day")
        ax.legend(loc="upper right", fontsize=8.2)

    fig.suptitle(
        "Phase 5 Burst Anatomy: Observed Stream vs. Causal Expected Baseline & Kleinberg State",
        fontsize=13.5,
        fontweight="bold",
        y=1.03,
    )
    fig.tight_layout()
    fig.savefig(fig_path)
    plt.close(fig)
    return fig_path
