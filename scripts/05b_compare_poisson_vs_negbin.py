"""Script 05b: Controlled Comparison of Poisson vs. Negative Binomial (NB2) Detector.

Runs the canonical Phase 5 Event Branch (`detect_event_branch_trends`) and exact
cross-branch catalog linker (`build_cross_branch_trend_catalog`) on the exact same
event clusters, causal expected_baseline, Kleinberg states, lift, daily support,
multi-source criteria, and bridging gap—varying ONLY the daily surprise test from
Poisson to Negative Binomial (NB2).

Usage:
    python scripts/05b_compare_poisson_vs_negbin.py
    python scripts/05b_compare_poisson_vs_negbin.py --output-dir results/negbin
"""

from __future__ import annotations

import argparse
from dataclasses import replace
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from vn_news_trends.config import get_paths, load_yaml_config
from vn_news_trends.io_schema import write_json
from vn_news_trends.trends.catalog_builder import (
    build_cross_branch_trend_catalog,
    detect_event_branch_trends,
)
from vn_news_trends.trends.definition import TrendDefinitionParams
from vn_news_trends.trends.negbin_surprise import fit_nb2_dispersion, negbin_surprise_score


def resolve_data_paths(data_dir: Path | None) -> Dict[str, Path]:
    if data_dir is None:
        return get_paths()
    d = data_dir.resolve()
    return {
        "corpus_daily_ts": d / "processed" / "timeseries" / "corpus_daily_ts.parquet",
        "event_daily_ts": d / "processed" / "timeseries" / "event_daily_ts.parquet",
        "events": d / "processed" / "events.parquet",
        "article_events": d / "processed" / "article_events.parquet",
        "article_routine_flags": d / "interim" / "article_routine_flags.parquet",
        "article_terms": d / "interim" / "article_terms.parquet",
        "trend_catalog": d / "processed" / "trends" / "trend_catalog.parquet",
        "bursts_event_daily": d / "processed" / "trends" / "bursts_event_daily.parquet",
        "phase_summaries_dir": PROJECT_ROOT / "reports" / "phase_summaries",
    }


def map_to_baseline_trend_ids(
    ev_cat: pd.DataFrame, baseline_ev_cat: pd.DataFrame
) -> pd.Series:
    """Match each detected episode to its overlapping canonical Poisson trend_id."""
    lookup: Dict[str, List[tuple[str, str, str]]] = {}
    for row in baseline_ev_cat.itertuples(index=False):
        lookup.setdefault(row.object_id, []).append((row.onset_date, row.end_date, row.trend_id))

    matched = []
    for row in ev_cat.itertuples(index=False):
        tid = None
        for b_on, b_end, b_tid in lookup.get(row.object_id, []):
            if not (row.end_date < b_on or row.onset_date > b_end):
                tid = b_tid
                break
        matched.append(tid)
    return pd.Series(matched, index=ev_cat.index)


def evaluate_run(
    label: str,
    alpha_disp: float,
    bursts_ev: pd.DataFrame,
    ev_cat: pd.DataFrame,
    baseline_ev_cat: pd.DataFrame,
    base_burst_days: int,
    p7: pd.DataFrame | None,
) -> Dict[str, Any]:
    n_days = int(bursts_ev["is_burst_day"].sum())
    n_eps = int(len(ev_cat))
    n_unique = int(ev_cat["object_id"].nunique()) if n_eps else 0

    base_unique = baseline_ev_cat.drop_duplicates("object_id")
    det_unique = ev_cat.drop_duplicates("object_id") if n_eps else ev_cat
    topk = {}
    for k in (25, 50, 100):
        b_set = set(base_unique.head(k)["object_id"])
        d_set = set(det_unique.head(k)["object_id"])
        inter = len(b_set & d_set)
        union = len(b_set | d_set)
        topk[f"top{k}_overlap_pct"] = round(100.0 * inter / len(b_set), 2) if b_set else 0.0
        topk[f"top{k}_jaccard"] = round(inter / union, 4) if union else 0.0

    yr_counts = ev_cat["year"].value_counts().to_dict() if n_eps else {}
    cb_all = round(float(ev_cat["cross_branch_confirmed"].mean() * 100.0), 2) if n_eps else 0.0
    cb_top100 = round(float(ev_cat.head(100)["cross_branch_confirmed"].mean() * 100.0), 2) if n_eps else 0.0

    row: Dict[str, Any] = {
        "detector": label,
        "alpha_disp": round(alpha_disp, 4),
        "r_size": round(1.0 / alpha_disp, 3) if alpha_disp > 0 else float("inf"),
        "burst_days": n_days,
        "burst_days_delta_pct": round(100.0 * (n_days - base_burst_days) / base_burst_days, 2),
        "episodes": n_eps,
        "episodes_delta_pct": round(100.0 * (n_eps - len(baseline_ev_cat)) / len(baseline_ev_cat), 2),
        "unique_events": n_unique,
        "episodes_2023": int(yr_counts.get(2023, 0)),
        "episodes_2024": int(yr_counts.get(2024, 0)),
        "episodes_2025": int(yr_counts.get(2025, 0)),
        "episodes_2026": int(yr_counts.get(2026, 0)),
        "cross_branch_all_pct": cb_all,
        "cross_branch_top100_pct": cb_top100,
        **topk,
    }

    if p7 is not None:
        matched_tids = set(map_to_baseline_trend_ids(ev_cat, baseline_ev_cat).dropna().unique())
        p7_lab = p7[p7["label_primary"].isin([0.0, 1.0])].copy()
        p7_lab["retained"] = p7_lab["trend_id"].isin(matched_tids)
        ret = p7_lab[p7_lab["retained"]]
        drp = p7_lab[~p7_lab["retained"]]
        tot_pos = int((p7_lab["label_primary"] == 1.0).sum())
        tot_neg = int((p7_lab["label_primary"] == 0.0).sum())
        ret_pos = int((ret["label_primary"] == 1.0).sum())
        ret_neg = int((ret["label_primary"] == 0.0).sum())
        drp_pos = int((drp["label_primary"] == 1.0).sum())
        drp_neg = int((drp["label_primary"] == 0.0).sum())

        top100_pools = {"top_025", "top_050", "top_100"}
        ret_t100 = ret[ret["sample_pool"].isin(top100_pools)]

        row.update({
            "p7_retained_n": int(len(ret)),
            "p7_retained_tp": ret_pos,
            "p7_retained_fp": ret_neg,
            "p7_dropped_n": int(len(drp)),
            "p7_dropped_tp": drp_pos,
            "p7_dropped_fp": drp_neg,
            "p7_precision_retained_pct": round(100.0 * ret_pos / len(ret), 2) if len(ret) else 0.0,
            "p7_precision_dropped_pct": round(100.0 * drp_pos / len(drp), 2) if len(drp) else float("nan"),
            "p7_tp_retention_pct": round(100.0 * ret_pos / tot_pos, 2) if tot_pos else 0.0,
            "p7_fp_reduction_pct": round(100.0 * drp_neg / tot_neg, 2) if tot_neg else 0.0,
            "p7_top100_retained_n": int(len(ret_t100)),
            "p7_top100_prec_pct": round(float((ret_t100["label_primary"] == 1.0).mean() * 100.0), 2)
            if len(ret_t100)
            else 0.0,
        })

    return row


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare Poisson vs. Negative Binomial in Phase 5.")
    parser.add_argument("--data-dir", type=Path, default=None, help="Override data directory path.")
    parser.add_argument("--phase7-csv", type=Path, help="Optional Phase 7 CSV using label_primary.")
    parser.add_argument("--output-dir", type=Path, help="Output directory for a separate comparison run.")
    args = parser.parse_args()
    if args.phase7_csv is not None and not args.phase7_csv.is_file():
        parser.error(f"Phase 7 CSV not found: {args.phase7_csv}")

    t0 = time.time()
    paths = resolve_data_paths(args.data_dir)
    td_cfg = load_yaml_config("trend_detection")
    ev_cfg = load_yaml_config("evaluation")
    base_params = TrendDefinitionParams.from_yaml_dict(td_cfg)
    tol_days = int(ev_cfg.get("cross_branch", {}).get("time_tolerance_days", 1))

    df_corpus = pd.read_parquet(paths["corpus_daily_ts"])
    df_event_ts = pd.read_parquet(paths["event_daily_ts"])
    df_events_meta = pd.read_parquet(paths["events"], columns=["event_id", "name", "category", "last_seen"])
    df_routine = pd.read_parquet(paths["article_routine_flags"], columns=["article_id", "is_routine"])
    df_ae = pd.read_parquet(paths["article_events"], columns=["article_id", "event_id"])
    df_ae = df_ae.merge(df_routine, on="article_id", how="inner")
    df_ae = df_ae[~df_ae["is_routine"]][["article_id", "event_id"]]
    df_at = pd.read_parquet(paths["article_terms"], columns=["article_id", "term", "term_type", "date"])

    # Reuse canonical Branch A term episodes from trend_catalog so cross-branch confirmation is held constant
    canon_cat = pd.read_parquet(paths["trend_catalog"])
    tm_eps = canon_cat[canon_cat["branch"] == "term"].to_dict(orient="records")

    p7 = pd.read_csv(args.phase7_csv) if args.phase7_csv is not None else None

    # 1. Estimate empirical NB2 overdispersion on active event lifespan
    last_seen_map = dict(zip(df_events_meta["event_id"], df_events_meta["last_seen"].astype(str).str[:10]))
    valid_mask = df_event_ts["is_valid_corpus_day"].to_numpy(dtype=bool)
    active_mask = valid_mask & (df_event_ts["date"] <= df_event_ts["event_id"].map(last_seen_map)).to_numpy()
    fit_all = fit_nb2_dispersion(
        df_event_ts["article_count"].to_numpy(),
        df_event_ts["expected_baseline"].to_numpy(),
        valid_mask,
        min_expected_lambda=base_params.min_expected_lambda,
    )
    fit_active = fit_nb2_dispersion(
        df_event_ts["article_count"].to_numpy(),
        df_event_ts["expected_baseline"].to_numpy(),
        active_mask,
        min_expected_lambda=base_params.min_expected_lambda,
    )
    alpha_mle = fit_active["alpha_mle"]
    print(
        f"[Dispersion] Active-lifespan MLE: alpha={alpha_mle:.4f} (r={1/alpha_mle:.2f}, "
        f"2*dLL={fit_active['lrt_stat_2dll']:.1f}); Full-panel MoM: alpha={fit_all['alpha_mom']:.4f}"
    )

    # 2. Run canonical Poisson through the official Phase 5 pipeline
    pois_params = replace(base_params, detector="poisson")
    bursts_pois, ev_eps_pois = detect_event_branch_trends(df_event_ts, df_corpus, df_events_meta, pois_params)
    cat_pois = build_cross_branch_trend_catalog(ev_eps_pois, tm_eps, df_ae, df_at, time_tolerance_days=tol_days)
    ev_cat_pois = cat_pois[cat_pois["branch"] == "event"].reset_index(drop=True)
    base_burst_days = int(bursts_pois["is_burst_day"].sum())
    print(f"[Baseline Poisson] {base_burst_days:,} burst days, {len(ev_cat_pois):,} episodes.")

    # 3. Sweep NB2 dispersion grid from configs/trend_detection.yaml
    grid = td_cfg.get("negbin_surprise", {}).get(
        "sensitivity_grid", [0.0, 0.05, 0.10, alpha_mle, fit_all["alpha_mom"], 0.25, 0.50, fit_active["alpha_mom"], 1.0]
    )
    rows: List[Dict[str, Any]] = []
    disagreements_primary = pd.DataFrame()

    for a_disp in grid:
        a_val = float(a_disp)
        if a_val <= 0.0:
            rows.append(
                evaluate_run("Poisson (Baseline)", 0.0, bursts_pois, ev_cat_pois, ev_cat_pois, base_burst_days, p7)
            )
            continue

        label = (
            f"NB2 Active-MLE (alpha={a_val:.3f}, r={1/a_val:.2f})"
            if abs(a_val - alpha_mle) < 0.002
            else f"NB2 (alpha={a_val:.3f}, r={1/a_val:.2f})"
        )
        nb_params = replace(base_params, detector="negbin", negbin_dispersion_alpha=a_val)
        bursts_nb, ev_eps_nb = detect_event_branch_trends(df_event_ts, df_corpus, df_events_meta, nb_params)
        cat_nb = build_cross_branch_trend_catalog(ev_eps_nb, tm_eps, df_ae, df_at, time_tolerance_days=tol_days)
        ev_cat_nb = cat_nb[cat_nb["branch"] == "event"].reset_index(drop=True)

        rows.append(evaluate_run(label, a_val, bursts_nb, ev_cat_nb, ev_cat_pois, base_burst_days, p7))

        if abs(a_val - alpha_mle) < 0.002:
            retained = set(map_to_baseline_trend_ids(ev_cat_nb, ev_cat_pois).dropna().unique())
            disagreements_primary = ev_cat_pois[~ev_cat_pois["trend_id"].isin(retained)].copy()
            nb_scores = negbin_surprise_score(
                bursts_pois["article_count"].to_numpy(),
                bursts_pois["expected_baseline"].to_numpy(),
                bursts_pois["is_valid_corpus_day"].to_numpy(dtype=bool),
                dispersion_alpha=a_val,
                min_expected_lambda=base_params.min_expected_lambda,
            )
            tmp_daily = bursts_pois[["event_id", "date"]].copy()
            tmp_daily["nb_surprise"] = nb_scores
            sub_d = tmp_daily[tmp_daily["event_id"].isin(set(disagreements_primary["object_id"]))]
            max_nb = []
            for r_ep in disagreements_primary.itertuples(index=False):
                m = sub_d[(sub_d["event_id"] == r_ep.object_id) & (sub_d["date"] >= r_ep.onset_date) & (sub_d["date"] <= r_ep.end_date)]
                max_nb.append(round(float(m["nb_surprise"].max()), 4) if len(m) else 0.0)
            disagreements_primary["max_nb_surprise"] = max_nb
            if p7 is not None:
                disagreements_primary = disagreements_primary.merge(
                    p7[["trend_id", "sample_pool", "label_primary", "label_secondary", "note"]],
                    on="trend_id",
                    how="left",
                )

    out_dir = args.output_dir or paths["phase_summaries_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)
    summary_df = pd.DataFrame(rows)
    summary_df.to_csv(out_dir / "phase5_negbin_comparison.csv", index=False)
    if len(disagreements_primary):
        disagreements_primary.to_csv(
            out_dir / "phase5_negbin_disagreements.csv", index=False, encoding="utf-8-sig"
        )
    write_json(
        {
            "overdispersion_fits": {"all_valid": fit_all, "active_lifespan": fit_active},
            "comparison": rows,
            "runtime_seconds": round(time.time() - t0, 2),
        },
        out_dir / "phase5_negbin_comparison.json",
    )

    print("\n=== Official Pipeline Comparison: Poisson vs. NB2 ===")
    cols = [c for c in ["detector", "burst_days", "episodes", "cross_branch_all_pct", "top100_overlap_pct", "p7_precision_retained_pct", "p7_tp_retention_pct", "p7_fp_reduction_pct"] if c in summary_df.columns]
    print(summary_df[cols].to_string(index=False))
    print(f"\nSaved outputs to {out_dir} in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
