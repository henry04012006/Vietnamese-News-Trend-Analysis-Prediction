"""Phase 6: Data-Driven Lifecycle Archetype Profiler & Visualization."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from vn_news_trends.viz.style import PALETTE, apply_pub_style

REQUIRED_LIFECYCLE_CLUSTER_COLS: List[str] = [
    "trend_id",
    "object_id",
    "name",
    "onset_date",
    "peak_date",
    "end_date",
    "duration_days",
    "burst_weight",
    "cluster_id",
    "archetype_code",
    "archetype_name",
    "silhouette_sample",
]

CLUSTER_COLORS = [
    PALETTE["red"],
    PALETTE["navy"],
    PALETTE["teal"],
    PALETTE["amber"],
    PALETTE["purple"],
    PALETTE["blue"],
]


def assign_archetype_names(
    centroids: np.ndarray,
    days_before_peak: int = 5,
) -> List[Tuple[str, str, Dict[str, float]]]:
    """Deterministically assign descriptive archetype names from centroid geometry.

    Features computed on squared unit-L2 energy c_tau^2 (which sums to 1.0):
      - peak_concentration: energy in [tau=-1 .. tau=+1] (sharpness around peak)
      - pre_peak_energy   : energy strictly before peak (tau <= -1) -> build-up / anticipation
      - post_peak_energy  : energy strictly after peak (tau >= +1)  -> decay / persistence
      - sustained_tail    : energy in extended tail (tau >= +3)     -> multi-wave / plateau
    """
    K, L = centroids.shape
    p_idx = days_before_peak

    feats = []
    for k in range(K):
        c = centroids[k]
        e = c ** 2
        e = e / max(float(e.sum()), 1e-12)
        peak_core = float(e[max(0, p_idx - 1) : min(L, p_idx + 2)].sum())
        peak_day0 = float(e[p_idx])
        pre_energy = float(e[:p_idx].sum())
        post_energy = float(e[p_idx + 1 :].sum())
        mid_rebound = float(np.max(np.maximum(0.0, c[p_idx + 2 : min(L, p_idx + 6)] - c[p_idx + 1 : min(L, p_idx + 5)])))
        late_tail_energy = float(e[min(L, p_idx + 5) :].sum())
        feats.append({
            "orig_k": k,
            "peak_day0_energy": round(peak_day0, 4),
            "peak_core_energy": round(peak_core, 4),
            "pre_peak_energy": round(pre_energy, 4),
            "post_peak_energy": round(post_energy, 4),
            "mid_rebound_jump": round(mid_rebound, 4),
            "sustained_tail_energy": round(late_tail_energy, 4),
        })

    # Assign unique canonical archetype labels matching exact centroid geometry
    assigned: Dict[int, Tuple[str, str, Dict[str, float]]] = {}

    # 1. Sharpest impulse at day 0 -> Flash Spike
    flash_k = max(feats, key=lambda d: d["peak_day0_energy"])["orig_k"]
    assigned[flash_k] = (
        "flash_spike",
        "Flash Spike (Bùng phát tức thời 1 ngày)",
        next(d for d in feats if d["orig_k"] == flash_k),
    )

    # 2. Highest pre-peak build-up among remaining -> Anticipatory Build-up
    rem = [d for d in feats if d["orig_k"] not in assigned]
    if rem:
        pre_k = max(rem, key=lambda d: d["pre_peak_energy"])["orig_k"]
        assigned[pre_k] = (
            "gradual_buildup",
            "Build-up & Peak (Tích lũy leo thang trước đỉnh)",
            next(d for d in feats if d["orig_k"] == pre_k),
        )

    # 3. Highest late tail energy (tau >= +5) among remaining -> Sustained / Late Multi-Wave
    rem = [d for d in feats if d["orig_k"] not in assigned]
    if rem:
        tail_k = max(rem, key=lambda d: d["sustained_tail_energy"])["orig_k"]
        assigned[tail_k] = (
            "sustained_multiwave",
            "Sustained / Multi-Wave (Kéo dài – Tái bùng phát muộn)",
            next(d for d in feats if d["orig_k"] == tail_k),
        )

    # 4. Among remaining, distinct secondary rebound jump (tau = +2..+4) -> Secondary Rebound
    rem = [d for d in feats if d["orig_k"] not in assigned]
    if len(rem) >= 2:
        reb_k = max(rem, key=lambda d: d["mid_rebound_jump"])["orig_k"]
        assigned[reb_k] = (
            "secondary_rebound",
            "Twin-Peak Rebound (Bùng phát hồi quy 2 đỉnh)",
            next(d for d in feats if d["orig_k"] == reb_k),
        )

    # 5. Remaining -> Shock & Gradual Decay (monotonic 2-3 day post-peak decay)
    rem = [d for d in feats if d["orig_k"] not in assigned]
    extra_names = [
        ("shock_and_decay", "Shock & Gradual Decay (Bùng nổ – Hạ nhiệt dần)"),
        ("broad_plateau", "Broad Plateau (Cao trào duy trì rộng)"),
    ]
    for idx_e, d in enumerate(sorted(rem, key=lambda x: -x["post_peak_energy"])):
        code, label = extra_names[min(idx_e, len(extra_names) - 1)]
        assigned[d["orig_k"]] = (code, label, d)

    return [assigned[k] for k in range(K)]


def build_lifecycle_cluster_table(
    df_catalog_events: pd.DataFrame,
    X_norm: np.ndarray,
    fit_result: Dict[str, Any],
    days_before_peak: int = 5,
) -> Tuple[pd.DataFrame, List[Dict[str, Any]], np.ndarray]:
    """Assemble `trend_lifecycle_clusters` table with canonical re-ordered cluster IDs."""
    best = fit_result["best_model"]
    raw_labels = best["labels"]
    raw_centroids = best["centroids"]
    sil_samples = best["silhouette_samples"]
    K = fit_result["selected_K"]

    raw_archetypes = assign_archetype_names(raw_centroids, days_before_peak=days_before_peak)

    # Re-order clusters 0..K-1 from largest cluster count to smallest for clean reporting
    counts = np.bincount(raw_labels, minlength=K)
    order = np.argsort(-counts)
    old_to_new = {int(old_k): int(new_k) for new_k, old_k in enumerate(order)}

    new_labels = np.array([old_to_new[int(k)] for k in raw_labels], dtype=np.int32)
    ordered_centroids = raw_centroids[order]

    out = df_catalog_events[[
        "trend_id", "object_id", "name", "onset_date", "peak_date",
        "end_date", "duration_days", "burst_weight",
    ]].copy().reset_index(drop=True)

    out["cluster_id"] = new_labels
    out["archetype_code"] = [raw_archetypes[order[c]][0] for c in new_labels]
    out["archetype_name"] = [raw_archetypes[order[c]][1] for c in new_labels]
    out["silhouette_sample"] = sil_samples

    profiles: List[Dict[str, Any]] = []
    for new_k in range(K):
        old_k = int(order[new_k])
        code, label, geom = raw_archetypes[old_k]
        sub = out[out["cluster_id"] == new_k]
        top_examples = (
            sub.sort_values("burst_weight", ascending=False)
            .head(3)[["trend_id", "name", "onset_date", "duration_days", "burst_weight"]]
            .to_dict(orient="records")
        )
        profiles.append({
            "cluster_id": int(new_k),
            "archetype_code": code,
            "archetype_name": label,
            "n_trends": int(len(sub)),
            "share_pct": round(float(len(sub) / max(1, len(out)) * 100.0), 2),
            "median_duration_days": float(sub["duration_days"].median()) if len(sub) else 0.0,
            "mean_duration_days": round(float(sub["duration_days"].mean()), 2) if len(sub) else 0.0,
            "mean_burst_weight": round(float(sub["burst_weight"].mean()), 2) if len(sub) else 0.0,
            "geometry": {k: v for k, v in geom.items() if k != "orig_k"},
            "top_examples": top_examples,
        })

    return out[REQUIRED_LIFECYCLE_CLUSTER_COLS], profiles, ordered_centroids


def plot_phase6_lifecycle_archetypes(
    X_norm: np.ndarray,
    cluster_df: pd.DataFrame,
    ordered_centroids: np.ndarray,
    profiles: List[Dict[str, Any]],
    k_eval_table: List[Dict[str, Any]],
    selected_K: int,
    days_before_peak: int,
    days_after_peak: int,
    out_dir: Path,
) -> Tuple[Path, Path]:
    """Generate 2 publication-grade Phase 6 figures: Archetype Centroids & Model Selection."""
    apply_pub_style()
    out_dir.mkdir(parents=True, exist_ok=True)

    offsets = np.arange(-days_before_peak, days_after_peak + 1)
    K = len(profiles)

    # Fig 1: Grid of Lifecycle Archetype Centroids + IQR envelopes
    ncols = 2
    nrows = int(np.ceil(K / ncols))
    fig1_path = out_dir / "fig1_phase6_lifecycle_archetype_centroids.png"
    fig, axes = plt.subplots(nrows, ncols, figsize=(14.6, 4.7 * nrows), squeeze=False)

    labels = cluster_df["cluster_id"].to_numpy()
    for k, prof in enumerate(profiles):
        ax = axes[k // ncols][k % ncols]
        color = CLUSTER_COLORS[k % len(CLUSTER_COLORS)]
        members = X_norm[labels == k]
        q25 = np.percentile(members, 25, axis=0)
        q75 = np.percentile(members, 75, axis=0)

        ax.fill_between(offsets, q25, q75, color=color, alpha=0.20, label="25th–75th Percentile Band")
        ax.plot(
            offsets,
            ordered_centroids[k],
            color=color,
            linewidth=2.8,
            marker="o",
            markersize=5,
            label="Spectral Centroid (K-SC)",
        )
        ax.axvline(0, color=PALETTE["grey"], linestyle="--", linewidth=1.2, label="Peak Day (τ = 0)")
        ax.set_title(
            f"Cluster {k}: {prof['archetype_name']}\n"
            f"n = {prof['n_trends']:,} trends ({prof['share_pct']:.1f}%) | "
            f"Mean Burst Duration = {prof['mean_duration_days']:.1f}d",
            fontsize=10.8,
        )
        ax.set_xlabel("Days Relative to Peak (τ)")
        ax.set_ylabel("L2-Normalized Intensity")
        ax.set_xticks(offsets)
        ax.set_ylim(-0.03, 1.05)
        ax.legend(loc="upper right", fontsize=8.4)

    for empty_k in range(K, nrows * ncols):
        axes[empty_k // ncols][empty_k % ncols].axis("off")

    fig.suptitle(
        "Phase 6 Unsupervised Trend Lifecycle Discovery: Spectral Shape Centroids (K-SC / k-Shape)",
        fontsize=13.8,
        fontweight="bold",
        y=1.02,
    )
    fig.tight_layout()
    fig.savefig(fig1_path)
    plt.close(fig)

    # Fig 2: Unsupervised K Selection (Silhouette & Davies-Bouldin) + Archetype Share & Duration
    fig2_path = out_dir / "fig2_phase6_k_selection_and_distribution.png"
    fig2, axes2 = plt.subplots(1, 2, figsize=(14.4, 5.2))

    ax_k = axes2[0]
    ks = [r["K"] for r in k_eval_table]
    sils = [r["silhouette_score"] for r in k_eval_table]
    dbis = [r["davies_bouldin_index"] for r in k_eval_table]

    ax_k.plot(ks, sils, marker="o", linewidth=2.5, markersize=7, color=PALETTE["navy"], label="Silhouette Score (Higher = Better)")
    ax_k.axvline(selected_K, color=PALETTE["red"], linestyle="--", linewidth=1.6, label=f"Selected K = {selected_K}")
    ax_k.set_xlabel("Number of Lifecycle Clusters (K)")
    ax_k.set_ylabel("Shift-Invariant Silhouette Score", color=PALETTE["navy"])
    ax_k.set_xticks(ks)

    ax_k2 = ax_k.twinx()
    ax_k2.plot(ks, dbis, marker="s", linewidth=2.2, markersize=6, linestyle=":", color=PALETTE["teal"], label="Davies-Bouldin Index (Lower = Better)")
    ax_k2.set_ylabel("Davies-Bouldin Index", color=PALETTE["teal"])
    ax_k2.grid(False)

    lines1, labels1 = ax_k.get_legend_handles_labels()
    lines2, labels2 = ax_k2.get_legend_handles_labels()
    ax_k.legend(lines1 + lines2, labels1 + labels2, loc="best", fontsize=8.5)
    ax_k.set_title("A. Unsupervised Model Selection Across K ∈ {3, 4, 5, 6}")

    # Panel B: Cluster Distribution & Mean Burst Weight
    ax_d = axes2[1]
    c_names = [f"C{p['cluster_id']}: {p['archetype_code'].replace('_', ' ').title()}" for p in profiles]
    c_shares = [p["share_pct"] for p in profiles]
    y_pos = np.arange(len(profiles))
    bars = ax_d.barh(
        y_pos,
        c_shares,
        color=[CLUSTER_COLORS[i % len(CLUSTER_COLORS)] for i in range(len(profiles))],
        height=0.58,
        alpha=0.92,
    )
    ax_d.set_yticks(y_pos)
    ax_d.set_yticklabels(c_names, fontsize=9.2)
    ax_d.invert_yaxis()
    ax_d.set_xlabel("Share of Detected Event Trends (%)")
    ax_d.set_xlim(0, max(c_shares) * 1.48 if c_shares else 100)
    ax_d.set_title("B. Lifecycle Archetype Distribution & Burst Strength")

    for bar, p in zip(bars, profiles):
        w_val = bar.get_width()
        ax_d.text(
            w_val + max(c_shares) * 0.02,
            bar.get_y() + bar.get_height() / 2,
            f"{w_val:.1f}%  (n={p['n_trends']:,}, mean W={p['mean_burst_weight']:.1f})",
            va="center",
            ha="left",
            fontsize=8.6,
            fontweight="bold",
        )

    fig2.suptitle(
        "Phase 6 Cluster Validity & Structural Breakdown of Vietnamese News Trends",
        fontsize=13.5,
        fontweight="bold",
        y=1.02,
    )
    fig2.tight_layout()
    fig2.savefig(fig2_path)
    plt.close(fig2)

    return fig1_path, fig2_path
