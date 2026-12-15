"""Script 07: Execute Phase 7 Unsupervised Evaluation, Rolling Validation & Human Sample Export."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from vn_news_trends.config import ensure_parent_dir, get_paths, load_yaml_config
from vn_news_trends.evaluation.cross_branch_eval import evaluate_cross_branch_agreement
from vn_news_trends.evaluation.precision_at_k import evaluate_human_precision_sheet
from vn_news_trends.evaluation.sample_for_human import build_precision_annotation_sample
from vn_news_trends.evaluation.temporal_stability import (
    evaluate_online_detection_latency,
    evaluate_parameter_sensitivity,
    evaluate_quarterly_rolling_stability,
    plot_phase7_evaluation_figures,
)
from vn_news_trends.io_schema import write_json
from vn_news_trends.trends.definition import TrendDefinitionParams


def main() -> None:
    t0 = time.time()
    print("=" * 78)
    print("  PHASE 7: UNSUPERVISED EVALUATION, ROLLING VALIDATION & HUMAN SAMPLE EXPORT")
    print("=" * 78)
    paths = get_paths()
    ev_cfg = load_yaml_config("evaluation")
    td_cfg = load_yaml_config("trend_detection")
    base_params = TrendDefinitionParams.from_yaml_dict(td_cfg)

    df_corpus = pd.read_parquet(paths["corpus_daily_ts"])
    df_catalog = pd.read_parquet(paths["trend_catalog"])
    df_lifecycle = pd.read_parquet(paths["trend_lifecycle_clusters"])
    df_bursts_ev = pd.read_parquet(paths["bursts_event_daily"])
    df_routine = pd.read_parquet(paths["article_routine_flags"], columns=["article_id", "is_routine"])
    df_ae = pd.read_parquet(
        paths["article_events"],
        columns=["article_id", "event_id", "match_score"],
    )
    df_articles = pd.read_parquet(
        paths["articles_clean"],
        columns=["article_id", "date", "source", "title", "url"],
    )
    print(f"[1/5] Loaded artifacts in {time.time() - t0:.2f}s")

    # 1. Generate (or preserve if already partially annotated!) human Precision@K sample CSV
    sample_csv_path = (
        paths["annotations_dir"] / "trend_precision_samples" / "phase7_trend_precision_160.csv"
    )
    ensure_parent_dir(sample_csv_path)

    regenerate = True
    if sample_csv_path.exists():
        existing_eval = evaluate_human_precision_sheet(sample_csv_path)
        if existing_eval.get("filled_primary_labels", 0) > 0:
            regenerate = False
            print(
                f"[2/5] Found existing human labels ({existing_eval['filled_primary_labels']}/"
                f"{existing_eval['total_samples']}); preserving annotated CSV."
            )

    if regenerate:
        sample_df = build_precision_annotation_sample(
            df_catalog=df_catalog,
            df_lifecycle=df_lifecycle,
            df_article_events=df_ae,
            df_articles=df_articles,
            df_routine=df_routine,
            cfg=ev_cfg,
        )
        sample_df.to_csv(sample_csv_path, index=False, encoding="utf-8-sig")
        print(f"[2/5] Exported human Precision@K sheet ({len(sample_df)} samples) -> {sample_csv_path}")

    human_precision_res = evaluate_human_precision_sheet(sample_csv_path)

    # 2. Cross-Branch Agreement & Disagreement Error Analysis
    cross_res = evaluate_cross_branch_agreement(df_catalog, df_lifecycle)
    print(
        f"[3/5] Cross-Branch Agreement: Top-25={cross_res['event_confirmation_by_tier_pct'].get('top_25')}%, "
        f"Top-100={cross_res['event_confirmation_by_tier_pct'].get('top_100')}%, "
        f"All={cross_res['event_confirmation_by_tier_pct'].get('all_events')}%"
    )

    # 3. Rolling-Origin Quarterly Stability, Sensitivity & Online Causal Lead Time
    quarterly_res = evaluate_quarterly_rolling_stability(df_corpus, df_catalog)
    latency_res = evaluate_online_detection_latency(df_catalog, df_bursts_ev)
    sensitivity_res = evaluate_parameter_sensitivity(df_bursts_ev, base_params)
    print(
        f"[4/5] Online Causal Filter: {latency_res['detected_on_or_before_peak_pct']}% detected <= Peak Day "
        f"({latency_res['detected_strictly_before_peak_pct']}% strictly before peak)"
    )

    # 4. Pull Phase 3B clustering evaluation summary if present
    p3b_path = paths["interim_dir"] / "phase3_branch_b_audit.json"
    p3b_summary = {}
    if p3b_path.exists():
        with open(p3b_path, "r", encoding="utf-8") as f:
            p3b_raw = json.load(f)
            p3b_summary = {
                "official_eval_ready": p3b_raw.get("official_eval_ready"),
                "preliminary_articles_evaluated": p3b_raw.get("preliminary_articles_evaluated"),
                "preliminary_macro_average": p3b_raw.get("preliminary_macro_average"),
            }

    f1, f2 = plot_phase7_evaluation_figures(
        quarterly_rows=quarterly_res,
        sensitivity_rows=sensitivity_res,
        latency_stats=latency_res,
        cross_branch_stats=cross_res,
        out_dir=paths["p7_eval_figures"],
    )

    summary = {
        "pillar_1_event_clustering_phase3b": p3b_summary,
        "pillar_2_human_precision_at_k": human_precision_res,
        "pillar_3_cross_branch_validation": cross_res,
        "pillar_4_quarterly_rolling_origin": quarterly_res,
        "pillar_4b_parameter_sensitivity": sensitivity_res,
        "pillar_5_online_detection_latency": latency_res,
        "sample_csv_path": str(sample_csv_path),
        "runtime_seconds": round(time.time() - t0, 2),
    }
    out_json = paths["interim_dir"] / "phase7_evaluation_summary.json"
    write_json(summary, out_json)
    print(f"[5/5] Saved {out_json.name} & Phase 7 figures:\n  - {f1}\n  - {f2}")


if __name__ == "__main__":
    main()
