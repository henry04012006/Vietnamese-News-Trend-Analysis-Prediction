"""Script 05b: One-at-a-time sensitivity of the Phase 5 detector (Person 2).

For every value in configs/sensitivity.yaml the script reruns the full Phase 5 detector
(and the Phase 4 baselines for the prior p0), keeping every other parameter at the
reference from trend_detection.yaml / timeseries.yaml. Outputs:
  reports/phase_summaries/p5_sensitivity_oat.csv      one row per setting
  reports/phase_summaries/p5_sensitivity_oat.md       table for the report
  reports/figures/p5_trends/fig3_phase5_sensitivity_oat.png
  data/interim/sensitivity/<param>=<value>.parquet     event catalog per setting

Optional Phase 7 labels: pass --labels <csv> (columns event_id/object_id, onset_date,
end_date and label_final or label_primary). Labels are carried to each variant through
interval matching on the same event.
"""

from __future__ import annotations

import argparse
import copy
import sys
import time
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from vn_news_trends.config import get_paths, load_yaml_config
from vn_news_trends.evaluation.sensitivity import (
    grid_variants,
    labeled_precision,
    labeled_retention,
    summarize_variant,
)
from vn_news_trends.timeseries.panel_builder import (
    build_corpus_daily_ts,
    build_event_daily_ts,
    build_term_entity_daily_ts,
)
from vn_news_trends.trends.catalog_builder import (
    build_cross_branch_trend_catalog,
    detect_event_branch_trends,
    detect_term_branch_trends,
)
from vn_news_trends.trends.definition import TrendDefinitionParams
from vn_news_trends.viz.style import PALETTE, apply_pub_style

PARAM_LABEL = {
    "trend_detection.kleinberg.s": "Kleinberg s",
    "trend_detection.trend_criteria.min_lift_ratio": "Lift floor k",
    "trend_detection.poisson_surprise.alpha": "Surprise S = -log10(alpha)",
    "trend_detection.trend_criteria.min_daily_articles": "Min. daily articles",
    "timeseries.timeseries.cold_start_prior_share": "Prior share p0",
    "timeseries.timeseries.baseline_window_days": "Baseline window (days)",
    "timeseries.timeseries.cold_start_kappa": "Prior strength kappa",
    "trend_detection.trend_criteria.min_daily_volume_share": "Corpus-share floor",
    "trend_detection.trend_criteria.min_event_sources": "Min. outlets",
    "trend_detection.trend_criteria.max_bridge_gap_days": "Bridged quiet days",
    "trend_detection.kleinberg.gamma": "Kleinberg gamma",
    "trend_detection.poisson_surprise.min_expected_lambda": "Lambda floor",
}


def _get(cfgs, key):
    f, sec, k = key.split(".")
    return cfgs[f][sec][k]


def _set(cfgs, key, value):
    f, sec, k = key.split(".")
    cfgs[f][sec][k] = value


def _display_value(key, v):
    if key.endswith("alpha"):
        return round(float(-np.log10(v)), 2)
    return v


def load_labels(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    oid = "object_id" if "object_id" in df else "event_id"
    lab = pd.Series(np.nan, index=df.index)
    for col in ("label_final", "label_primary"):  # adjudicated label first, else primary
        if col in df:
            lab = lab.combine_first(pd.to_numeric(df[col], errors="coerce"))
    out = pd.DataFrame({
        "trend_id": df["trend_id"] if "trend_id" in df else [f"L{i}" for i in range(len(df))],
        "object_id": df[oid],
        "onset_date": df["onset_date"],
        "end_date": df["end_date"],
        "peak_date": df.get("peak_date", df["onset_date"]),
        "online_onset_date": df.get("online_onset_date", df["onset_date"]),
        "label": lab,
    })
    return out[out["label"].isin([0, 1])].reset_index(drop=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", type=Path, default=None)
    args = ap.parse_args()

    t0 = time.time()
    paths = get_paths()
    sens = load_yaml_config("sensitivity")
    ref_cfgs = {"trend_detection": load_yaml_config("trend_detection"), "timeseries": load_yaml_config("timeseries")}
    tol = int(sens["evaluation"].get("match_tolerance_days", 0))
    top_k = list(sens["evaluation"]["top_k"])
    cross_tol = int(load_yaml_config("evaluation").get("cross_branch", {}).get("time_tolerance_days", 1))

    # Inputs (Phase 2/3 outputs) loaded once
    df_mask = pd.read_parquet(paths["coverage_mask"])
    df_routine = pd.read_parquet(paths["article_routine_flags"], columns=["article_id", "is_routine"])
    df_events_art = pd.read_parquet(paths["article_events"], columns=["article_id", "event_id", "source", "published_at"])
    df_terms = pd.read_parquet(paths["article_terms"])
    df_events_meta = pd.read_parquet(paths["events"], columns=["event_id", "name", "category"])
    df_ae = df_events_art[["article_id", "event_id"]].merge(df_routine, on="article_id")
    df_ae = df_ae[~df_ae["is_routine"]][["article_id", "event_id"]]
    df_at = df_terms[["article_id", "term", "term_type", "date"]]
    ref_panels = (
        pd.read_parquet(paths["corpus_daily_ts"]),
        pd.read_parquet(paths["event_daily_ts"]),
        pd.read_parquet(paths["term_entity_daily_ts"]),
    )
    print(f"[load] {time.time() - t0:.1f}s")

    def run(cfgs, panels):
        params = TrendDefinitionParams.from_yaml_dict(cfgs["trend_detection"])
        corpus, ev_ts, tm_ts = panels
        _, ev_eps = detect_event_branch_trends(ev_ts, corpus, df_events_meta, params)
        _, tm_eps = detect_term_branch_trends(tm_ts, corpus, params)
        cat = build_cross_branch_trend_catalog(ev_eps, tm_eps, df_ae, df_at, time_tolerance_days=cross_tol)
        ev = cat[cat["branch"] == "event"].reset_index(drop=True)
        return ev, int((cat["branch"] == "term").sum())

    base_ev, base_tm = run(ref_cfgs, ref_panels)
    print(f"[reference] {len(base_ev):,} event episodes, {base_tm:,} term episodes")

    labels = load_labels(args.labels) if args.labels else None
    base_with_labels = None
    if labels is not None:
        # Carry labels from the frozen annotation catalog to the reference rerun
        from vn_news_trends.evaluation.sensitivity import match_episodes
        m = match_episodes(base_ev, labels, tol)
        lab_map = dict(zip(labels["trend_id"], labels["label"]))
        base_with_labels = pd.DataFrame({"trend_id": m["trend_id"], "label": m["trend_id_v"].map(lab_map)}).dropna()
        print(f"[labels] {len(labels)} labeled episodes, {len(base_with_labels)} mapped to the reference rerun")

    ref_values = {k: _get(ref_cfgs, k) for k in sens["grids"]}
    out_dir = paths["interim_dir"] / "sensitivity"
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    panel_cache = {}
    for var in grid_variants(sens["grids"], ref_values):
        key, value = var["key"], var["value"]
        t1 = time.time()
        if var["is_reference"]:
            ev, n_tm = base_ev, base_tm
        else:
            cfgs = copy.deepcopy(ref_cfgs)
            _set(cfgs, key, value)
            if key.startswith("timeseries."):
                if (key, value) not in panel_cache:
                    corpus = build_corpus_daily_ts(df_mask, df_events_art, df_routine, cfgs["timeseries"])
                    ev_ts, _ = build_event_daily_ts(corpus, df_events_art, df_routine, cfgs["timeseries"])
                    tm_ts, _ = build_term_entity_daily_ts(corpus, df_terms, cfgs["timeseries"])
                    panel_cache = {(key, value): (corpus, ev_ts, tm_ts)}
                panels = panel_cache[(key, value)]
            else:
                panels = ref_panels
            ev, n_tm = run(cfgs, panels)
        short = key.split(".")[-1]
        ev.to_parquet(out_dir / f"{short}={value}.parquet", index=False)
        row = summarize_variant(
            label=f"{PARAM_LABEL[key]} = {_display_value(key, value)}",
            param=PARAM_LABEL[key],
            value=_display_value(key, value),
            is_reference=var["is_reference"],
            base_ev=base_ev,
            var_ev=ev,
            n_term_episodes=n_tm,
            top_k=top_k,
            tol_days=tol,
        )
        if base_with_labels is not None:
            row.update(labeled_retention(base_ev, ev, base_with_labels, tol))
            row.update(labeled_precision(base_ev, ev, base_with_labels, top_k, tol))
        rows.append(row)
        print(
            f"  {row['label']:<38} ev={row['event_episodes']:>5} tm={n_tm:>5} "
            f"top100={row['top100_overlap_pct']:>5}% before-peak={row['online_before_peak_pct']}% "
            f"({time.time() - t1:.1f}s)"
        )

    res = pd.DataFrame(rows)
    tables = paths["phase_summaries_dir"]
    tables.mkdir(parents=True, exist_ok=True)
    res.to_csv(tables / "p5_sensitivity_oat.csv", index=False)
    cols = ["label", "event_episodes", "distinct_events", "term_episodes", "ref_episodes_retained_pct"]
    cols += [f"top{k}_overlap_pct" for k in top_k]
    cols += ["online_before_peak_pct", "mean_lead_days", "top100_cross_branch_pct"]
    if base_with_labels is not None:
        cols += ["labeled_retained", "labeled_precision_pct", "tp_retained_pct", "fp_removed_pct"]
        cols += [f"P@{k}_labeled" for k in top_k]
    (tables / "p5_sensitivity_oat.md").write_text(res[cols].to_markdown(index=False), encoding="utf-8")
    core = [PARAM_LABEL[k] for k in sens.get("core", list(sens["grids"]))]
    extra = [p for p in dict.fromkeys(res["parameter"]) if p not in core]
    fig = plot_sensitivity(res, top_k, paths["p5_trends_figures"], core, "fig3_phase5_sensitivity_oat.png")
    figs = [fig]
    if extra:
        figs.append(plot_sensitivity(res, top_k, paths["p5_trends_figures"], extra,
                                     "fig4_phase5_sensitivity_oat_supplementary.png"))
    print(f"[done] {time.time() - t0:.1f}s -> {tables / 'p5_sensitivity_oat.csv'}, {figs}")


def plot_sensitivity(res: pd.DataFrame, top_k, out_dir: Path, params, filename: str) -> Path:
    apply_pub_style()
    out_dir.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(3, len(params), figsize=(3.3 * len(params), 8.4), sharey="row")
    colors = [PALETTE["sky"], PALETTE["blue"], PALETTE["navy"]]
    for j, p in enumerate(params):
        sub = res[res["parameter"] == p].reset_index(drop=True)
        x = np.arange(len(sub))
        ref_x = int(np.flatnonzero(sub["is_reference"])[0])
        ticks = [str(v) for v in sub["value"]]

        ax = axes[0, j]
        ax.bar(x, sub["event_episodes"], color=PALETTE["sky"])
        ax.bar(ref_x, sub["event_episodes"][ref_x], color=PALETTE["navy"])
        ax.set_title(p, fontsize=10)
        if j == 0:
            ax.set_ylabel("Event episodes")

        ax = axes[1, j]
        for c, k in zip(colors, top_k):
            ax.plot(x, sub[f"top{k}_overlap_pct"], marker="o", color=c, label=f"Top-{k}")
        ax.set_ylim(0, 105)
        if j == 0:
            ax.set_ylabel("Overlap with reference (%)")
            ax.legend(fontsize=8, loc="lower left")

        ax = axes[2, j]
        ax.plot(x, sub["online_before_peak_pct"], marker="s", color=PALETTE["blue"])
        if j == 0:
            ax.set_ylabel("Detected before peak (%)")
        for r in range(3):
            axes[r, j].set_xticks(x)
            axes[r, j].set_xticklabels(ticks, fontsize=8)
            axes[r, j].axvline(ref_x, color="grey", lw=0.8, ls="--")
    fig.suptitle("One-at-a-time sensitivity of the event detector (dashed line = reference setting)", fontsize=11)
    fig.tight_layout()
    path = out_dir / filename
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


if __name__ == "__main__":
    main()
