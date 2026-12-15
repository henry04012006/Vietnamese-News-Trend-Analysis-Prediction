"""Phase 7: Quarterly Rolling-Origin Stability, Parameter Sensitivity & Online Latency.

Evaluates the unsupervised burst detector strictly in time-order without random K-Fold:
  1. 16-Quarter Rolling-Origin Trajectory (2023-Q1 .. 2026-Q4) with normalized trend yield
     (detected trends per 1,000 non-routine articles).
  2. Parameter Sensitivity Analysis across perturbations of (alpha, min_lift_ratio,
     min_daily_volume_share) measuring Top-100 Jaccard overlap & count stability.
  3. Online Causal Detection Latency (`online_onset_date` vs `peak_date` and `onset_date`).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from vn_news_trends.trends.definition import (
    TrendDefinitionParams,
    evaluate_burst_day_criteria,
)
from vn_news_trends.viz.style import PALETTE, apply_pub_style


def evaluate_quarterly_rolling_stability(
    df_corpus: pd.DataFrame,
    df_catalog: pd.DataFrame,
) -> List[Dict[str, Any]]:
    """Compute quarterly rolling-origin trend counts and volume-normalized trend yield."""
    corp = df_corpus[df_corpus["is_valid_corpus_day"]].copy()
    dt_c = pd.to_datetime(corp["date"])
    corp["quarter"] = dt_c.dt.to_period("Q").astype(str)

    q_corp = (
        corp.groupby("quarter", as_index=False)
        .agg(
            valid_days=("date", "count"),
            non_routine_articles=("non_routine_articles", "sum"),
            mean_daily_articles=("non_routine_articles", "mean"),
        )
        .sort_values("quarter")
    )

    ev = df_catalog[df_catalog["branch"] == "event"].copy()
    ev["quarter"] = pd.to_datetime(ev["onset_date"]).dt.to_period("Q").astype(str)
    q_ev = (
        ev.groupby("quarter", as_index=False)
        .agg(
            event_trends=("trend_id", "count"),
            confirmed_trends=("cross_branch_confirmed", "sum"),
            mean_burst_weight=("burst_weight", "mean"),
        )
    )

    tm = df_catalog[df_catalog["branch"] == "term"].copy()
    tm["quarter"] = pd.to_datetime(tm["onset_date"]).dt.to_period("Q").astype(str)
    q_tm = tm.groupby("quarter", as_index=False).agg(term_bursts=("trend_id", "count"))

    merged = (
        q_corp.merge(q_ev, on="quarter", how="left")
        .merge(q_tm, on="quarter", how="left")
    )
    merged["event_trends"] = merged["event_trends"].fillna(0).astype(int)
    merged["confirmed_trends"] = merged["confirmed_trends"].fillna(0).astype(int)
    merged["term_bursts"] = merged["term_bursts"].fillna(0).astype(int)
    merged["mean_burst_weight"] = merged["mean_burst_weight"].fillna(0.0).round(2)
    merged["mean_daily_articles"] = merged["mean_daily_articles"].round(1)
    merged["trends_per_1k_articles"] = (
        merged["event_trends"] / np.maximum(merged["non_routine_articles"], 1) * 1000.0
    ).round(3)

    return merged.to_dict(orient="records")


def evaluate_online_detection_latency(
    df_catalog: pd.DataFrame,
    df_bursts_event: pd.DataFrame,
) -> Dict[str, Any]:
    """Measure strictly causal online detection lead time relative to peak_date & first_seen."""
    ev = df_catalog[df_catalog["branch"] == "event"].copy()
    if len(ev) == 0:
        return {}

    onset_dt = pd.to_datetime(ev["onset_date"])
    peak_dt = pd.to_datetime(ev["peak_date"])
    online_dt = pd.to_datetime(ev["online_onset_date"])

    first_seen_map = (
        df_bursts_event.groupby("event_id")["date"].min().to_dict()
    )
    first_dt = pd.to_datetime(ev["object_id"].map(first_seen_map))

    # Lead days before peak: peak_date - online_onset_date (>= 0 means detected on or before peak!)
    lead_before_peak = (peak_dt - online_dt).dt.days.to_numpy()
    # Lag relative to retrospective Viterbi onset: online_onset_date - onset_date
    online_vs_viterbi_lag = (online_dt - onset_dt).dt.days.to_numpy()
    # Delay from very first article of event: online_onset_date - first_seen
    delay_from_birth = (online_dt - first_dt).dt.days.to_numpy()

    return {
        "n_event_trends": int(len(ev)),
        "detected_strictly_before_peak_pct": round(float((lead_before_peak > 0).mean() * 100.0), 2),
        "detected_at_peak_day_pct": round(float((lead_before_peak == 0).mean() * 100.0), 2),
        "detected_on_or_before_peak_pct": round(float((lead_before_peak >= 0).mean() * 100.0), 2),
        "zero_lag_vs_retrospective_viterbi_pct": round(
            float((online_vs_viterbi_lag <= 0).mean() * 100.0), 2
        ),
        "mean_lead_days_before_peak": round(float(lead_before_peak.mean()), 3),
        "mean_delay_from_event_first_seen_days": round(float(delay_from_birth.mean()), 3),
        "lead_days_distribution": {
            str(k): int(v)
            for k, v in pd.Series(lead_before_peak).value_counts().sort_index().items()
        },
    }


def evaluate_parameter_sensitivity(
    df_bursts_event: pd.DataFrame,
    base_params: TrendDefinitionParams,
) -> List[Dict[str, Any]]:
    """Test perturbation stability of Top-100 trending events across threshold variations."""
    y = df_bursts_event["article_count"].to_numpy(dtype=np.float32)
    vs = df_bursts_event["volume_share"].to_numpy(dtype=np.float32)
    lift = df_bursts_event["lift_ratio"].to_numpy(dtype=np.float32)
    surp = df_bursts_event["poisson_surprise"].to_numpy(dtype=np.float32)
    kl = df_bursts_event["kleinberg_state"].to_numpy(dtype=np.int8)
    delta = np.maximum(np.nan_to_num(df_bursts_event["kleinberg_delta"].to_numpy(dtype=np.float32), nan=0.0), 0.0)
    srcs = df_bursts_event["cumulative_sources"].to_numpy(dtype=np.int16)
    valid = df_bursts_event["is_valid_corpus_day"].to_numpy(dtype=bool)
    eids = df_bursts_event["event_id"].to_numpy()

    def _top100_and_count(p: TrendDefinitionParams) -> Tuple[set[str], int]:
        b = evaluate_burst_day_criteria(y, vs, lift, surp, kl, srcs, valid, p)
        if not np.any(b):
            return set(), 0
        sub = pd.DataFrame({"eid": eids[b], "w": delta[b]})
        agg = sub.groupby("eid", as_index=False)["w"].sum().sort_values("w", ascending=False)
        return set(agg.head(100)["eid"].tolist()), int(len(agg))

    base_top100, base_cnt = _top100_and_count(base_params)

    variants = [
        ("Canonical (α=1e-3, k=2.5, share≥0.75%)", base_params),
        ("Relaxed α=5e-3", TrendDefinitionParams(**{**base_params.__dict__, "alpha": 0.005})),
        ("Strict α=1e-4", TrendDefinitionParams(**{**base_params.__dict__, "alpha": 0.0001})),
        ("Relaxed Lift k=2.0", TrendDefinitionParams(**{**base_params.__dict__, "min_lift_ratio": 2.0})),
        ("Strict Lift k=3.0", TrendDefinitionParams(**{**base_params.__dict__, "min_lift_ratio": 3.0})),
        ("Relaxed Share≥0.60%", TrendDefinitionParams(**{**base_params.__dict__, "min_daily_volume_share": 0.0060})),
        ("Strict Share≥0.90%", TrendDefinitionParams(**{**base_params.__dict__, "min_daily_volume_share": 0.0090})),
    ]

    results: List[Dict[str, Any]] = []
    for label, p in variants:
        top100, cnt = _top100_and_count(p)
        inter = len(base_top100.intersection(top100))
        union = max(1, len(base_top100.union(top100)))
        results.append({
            "setting": label,
            "detected_trending_events": cnt,
            "top100_overlap_pct": round(float(inter / 100.0 * 100.0), 1),
            "top100_jaccard": round(float(inter / union), 4),
        })
    return results


def plot_phase7_evaluation_figures(
    quarterly_rows: List[Dict[str, Any]],
    sensitivity_rows: List[Dict[str, Any]],
    latency_stats: Dict[str, Any],
    cross_branch_stats: Dict[str, Any],
    out_dir: Path,
) -> Tuple[Path, Path]:
    """Generate 2 publication-grade Phase 7 unsupervised evaluation figures."""
    apply_pub_style()
    out_dir.mkdir(parents=True, exist_ok=True)

    # Figure 1: 16-Quarter Rolling-Origin Stability & Parameter Sensitivity
    fig1_path = out_dir / "fig1_phase7_quarterly_rolling_and_sensitivity.png"
    fig, axes = plt.subplots(1, 2, figsize=(15.0, 5.4), gridspec_kw={"width_ratios": [1.22, 1.0]})

    ax = axes[0]
    q_df = pd.DataFrame(quarterly_rows)
    x = np.arange(len(q_df))
    bars = ax.bar(x, q_df["event_trends"], color=PALETTE["sky"], alpha=0.88, width=0.62, label="Detected Event Trends / Quarter")
    ax.set_xticks(x)
    ax.set_xticklabels(q_df["quarter"], rotation=38, ha="right", fontsize=8.5)
    ax.set_ylabel("Event Trends per Quarter", color=PALETTE["blue"])
    ax.set_title("A. 16-Quarter Rolling-Origin Evaluation (2023Q1–2026Q4)")

    ax_r = ax.twinx()
    ax_r.plot(
        x,
        q_df["trends_per_1k_articles"],
        color=PALETTE["navy"],
        marker="o",
        linewidth=2.4,
        markersize=5.5,
        label="Normalized Yield (Trends / 1k Articles)",
    )
    ax_r.set_ylabel("Trends per 1,000 Non-Routine Articles", color=PALETTE["navy"])
    ax_r.set_ylim(0, max(q_df["trends_per_1k_articles"].max() * 1.30, 1.0))
    ax_r.grid(False)

    l1, lb1 = ax.get_legend_handles_labels()
    l2, lb2 = ax_r.get_legend_handles_labels()
    ax.legend(l1 + l2, lb1 + lb2, loc="upper left", fontsize=8.4)

    # Panel B: Parameter Sensitivity (Top-100 Overlap %)
    ax2 = axes[1]
    s_df = pd.DataFrame(sensitivity_rows)
    y_pos = np.arange(len(s_df))
    b_colors = [PALETTE["navy"] if i == 0 else PALETTE["teal"] for i in range(len(s_df))]
    b2 = ax2.barh(y_pos, s_df["top100_overlap_pct"], color=b_colors, height=0.58, alpha=0.92)
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(s_df["setting"], fontsize=8.8)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 122)
    ax2.set_xlabel("Top-100 Ranking Overlap with Canonical Setting (%)")
    ax2.set_title("B. Hyperparameter Sensitivity Analysis (Top-100 Stability)")
    for bar, row in zip(b2, s_df.itertuples(index=False)):
        ax2.text(
            bar.get_width() + 1.5,
            bar.get_y() + bar.get_height() / 2,
            f"{row.top100_overlap_pct:.0f}%  (n={row.detected_trending_events:,})",
            va="center",
            ha="left",
            fontsize=8.3,
            fontweight="bold",
        )

    fig.suptitle(
        "Phase 7 Time-Order Validation: Quarterly Rolling-Origin Trajectory & Parameter Robustness",
        fontsize=13.5,
        fontweight="bold",
        y=1.02,
    )
    fig.tight_layout()
    fig.savefig(fig1_path)
    plt.close(fig)

    # Figure 2: Online Causal Detection Lead Time & Cross-Branch Agreement by Archetype
    fig2_path = out_dir / "fig2_phase7_online_latency_and_archetype_agreement.png"
    fig2, axes2 = plt.subplots(1, 2, figsize=(14.6, 5.2))

    ax_l = axes2[0]
    dist = latency_stats.get("lead_days_distribution", {})
    ks = sorted(int(k) for k in dist.keys())
    vals = [dist[str(k)] for k in ks]
    tot = max(1, sum(vals))
    pcts = [v / tot * 100.0 for v in vals]
    c_lat = [PALETTE["teal"] if k > 0 else (PALETTE["navy"] if k == 0 else PALETTE["red"]) for k in ks]
    b_lat = ax_l.bar([str(k) for k in ks], pcts, color=c_lat, width=0.58, alpha=0.92)
    for bar, p in zip(b_lat, pcts):
        if p >= 0.8:
            ax_l.text(
                bar.get_x() + bar.get_width() / 2,
                p + 1.2,
                f"{p:.1f}%",
                ha="center",
                va="bottom",
                fontsize=8.4,
                fontweight="bold",
            )
    ax_l.set_ylim(0, max(pcts + [10.0]) * 1.18)
    ax_l.set_xlabel("Online Lead Days Before Peak (t_peak − t_online_onset)")
    ax_l.set_ylabel("Share of Event Trends (%)")
    on_or_before = latency_stats.get("detected_on_or_before_peak_pct", 0.0)
    ax_l.set_title(f"A. Online Causal Filter Timeliness ({on_or_before:.1f}% Detected ≤ Peak Day)")

    ax_c = axes2[1]
    arch_rows = cross_branch_stats.get("event_confirmation_by_archetype", [])
    a_labels = [f"C{r['cluster_id']}: {r['archetype_name'].split('(')[0].strip()}" for r in arch_rows]
    a_rates = [r["confirmed_pct"] for r in arch_rows]
    y_a = np.arange(len(arch_rows))
    b_arch = ax_c.barh(y_a, a_rates, color=PALETTE["blue"], height=0.56, alpha=0.90)
    ax_c.set_yticks(y_a)
    ax_c.set_yticklabels(a_labels, fontsize=9.0)
    ax_c.invert_yaxis()
    ax_c.set_xlim(0, 108)
    ax_c.set_xlabel("Confirmed by Branch A Entity/Keyphrase Burst (%)")
    ax_c.set_title("B. Cross-Branch Confirmation Across Lifecycle Archetypes")
    for bar, r in zip(b_arch, arch_rows):
        ax_c.text(
            bar.get_width() + 1.5,
            bar.get_y() + bar.get_height() / 2,
            f"{r['confirmed_pct']:.1f}% (n={r['n_trends']})",
            va="center",
            ha="left",
            fontsize=8.5,
            fontweight="bold",
        )

    fig2.suptitle(
        "Phase 7 Operational Verification: Causal Online Lead Time & Cross-Branch Agreement",
        fontsize=13.5,
        fontweight="bold",
        y=1.02,
    )
    fig2.tight_layout()
    fig2.savefig(fig2_path)
    plt.close(fig2)

    return fig1_path, fig2_path
