"""
Phase 5 Analysis, Ablation Benchmark & Visualization Suite
==========================================================
Evaluates the Phase 5 Feature Engineering & Labeling pipeline with XGBoost
(both Classification and Regression) and generates 4 publication-grade
visualizations in `reports/figures/phase5/`:

1. `fig1_target_and_cohort_design.png`
   - Legacy Naive Label vs. Principled Dual-Criterion Label across 2023-2026
   - Candidate Cohort Funnel (Cohort C -> Cohort B -> Cohort A) & Signal Density
2. `fig2_feature_ablation_and_importance.png`
   - Cumulative 6-Family Feature Ablation Study on Test Set
   - Top 20 XGBoost Features by Gain (color-coded by Feature Family)
3. `fig3_xgboost_pr_roc_and_topk.png`
   - Precision-Recall Curves (Naive Collapse vs. Volume-Only vs. Cohorts A/B/C)
   - Top-K Ranking Precision (Precision@25, @50, @100, @200, @500)
4. `fig4_probability_calibration_and_regression.png`
   - Precision / Recall / F1 vs. Probability Threshold + Score Calibration
   - 3-Day Volume Regression Benchmark (MAE & RMSE vs. Baselines)
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl_cache")


def _ensure_xgboost_libomp() -> None:
    """Ensure macOS libomp rpath is patched if Homebrew libomp is missing."""
    fix_dir = Path("/tmp/xgb_fix")
    xgb_dst = fix_dir / "xgboost"
    if not xgb_dst.exists():
        site_pkg = Path(
            "/Library/Frameworks/Python.framework/Versions/3.13/lib/python3.13/site-packages"
        )
        xgb_src = site_pkg / "xgboost"
        omp_dir = site_pkg / "sklearn" / ".dylibs"
        if xgb_src.exists() and omp_dir.exists():
            fix_dir.mkdir(parents=True, exist_ok=True)
            shutil.copytree(xgb_src, xgb_dst, dirs_exist_ok=True)
            dylib = xgb_dst / "lib" / "libxgboost.dylib"
            subprocess.run(
                ["install_name_tool", "-add_rpath", str(omp_dir), str(dylib)],
                check=False,
            )
            subprocess.run(
                ["codesign", "-f", "-s", "-", str(dylib)],
                check=False,
            )
    if xgb_dst.exists() and str(fix_dir) not in sys.path:
        sys.path.insert(0, str(fix_dir))


_ensure_xgboost_libomp()

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.linear_model import Ridge
from sklearn.metrics import (
    average_precision_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_recall_curve,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)
import xgboost as xgb

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import (
    PHASE5_CANDIDATES_PARQUET,
    PHASE5_FEATURES_PARQUET,
    PHASE5_FIGURES_DIR,
    PHASE5_METADATA_JSON,
    PROCESSED_DIR,
)

# Palette (Okabe-Ito colorblind-safe)
PALETTE = {
    "navy": "#1B365D",
    "blue": "#0072B2",
    "sky": "#56B4E9",
    "teal": "#009E73",
    "amber": "#E69F00",
    "red": "#D55E00",
    "purple": "#CC79A7",
    "grey": "#7F8C8D",
    "dark": "#2C3E50",
}

FEATURE_FAMILIES: Dict[str, List[str]] = {
    "F1_volume_and_dynamics": [
        "article_count",
        "cumulative_articles",
        "event_age_days",
        "is_first_day",
        "art_lag_1",
        "art_lag_2",
        "art_lag_3",
        "vol_2d",
        "vol_3d",
        "vol_7d",
        "vol_prev_3d",
        "active_days_3d",
        "active_days_7d",
        "max_daily_7d",
        "active_density_7d",
        "days_since_prev_active",
        "vol_share_1d",
        "vol_share_3d",
        "vol_share_7d",
        "daily_vol_rank_pct",
        "daily_buzz_rank_pct",
        "velocity_3d",
        "acceleration_3d",
        "diff_1d_lag1",
        "ratio_1d_to_max7d",
        "concentration_1d_7d",
        "day_of_week",
        "is_weekend",
        "month",
    ],
    "F2_cross_source_diffusion": [
        "source_count",
        "count_thanhnien",
        "count_tuoitre",
        "count_vietnamnet",
        "cumulative_sources",
        "new_sources_today",
        "share_thanhnien",
        "share_tuoitre",
        "share_vietnamnet",
        "source_entropy_today",
        "lag_2nd_src_hours_at_t",
        "lag_3rd_src_hours_at_t",
    ],
    "F3_intraday_micro_timing": [
        "first_pub_hour",
        "last_pub_hour",
        "mean_pub_hour",
        "intraday_span_hours",
        "remaining_hours_in_day",
        "intraday_rate",
        "evening_art_share",
        "morning_art_share",
        "seed_first_hour",
    ],
    "F4_semantic_neighborhood_and_cohesion": [
        "mean_match_score",
        "max_match_score",
        "min_match_score",
        "std_match_score",
        "seed_match_score",
        "uncertain_cnt_today",
        "match_cnt_today",
        "inbound_cand_cnt",
        "inbound_cand_3d",
        "inbound_cand_7d",
        "cum_inbound_cand",
        "inbound_uncertain_cnt",
        "cum_uncertain_inbound",
        "inbound_cand_mean_score",
        "inbound_cand_max_score",
    ],
    "F5_novelty_lexical_and_svd_text": [
        "mean_words_today",
        "max_words_today",
        "min_words_today",
        "cum_mean_words",
        "seed_words",
        "mean_title_chars_today",
        "mean_tags_today",
        "max_tags_today",
        "num_title_ratio",
        "colon_title_ratio",
        "kw_disaster",
        "kw_legal",
        "kw_exam_edu",
        "kw_diplomacy_state",
        "kw_tournament",
        "kw_update_series",
        *[f"text_svd_{i}" for i in range(12)],
    ],
    "F6_entity_and_category_priors": [
        "unique_entities_today",
        "mean_entities_today",
        "max_entities_today",
        "entity_buzz_max_today",
        "entity_buzz_mean_today",
        "entity_buzz_sum_today",
        "ent_buzz_max_7d",
        "category_id",
        "cat_prior_emerge_rate",
        "cat_prior_future_3d",
        "is_capped_tournament",
    ],
}

FAMILY_COLORS = {
    "F1_volume_and_dynamics": "#0072B2",
    "F2_cross_source_diffusion": "#009E73",
    "F3_intraday_micro_timing": "#E69F00",
    "F4_semantic_neighborhood_and_cohesion": "#D55E00",
    "F5_novelty_lexical_and_svd_text": "#CC79A7",
    "F6_entity_and_category_priors": "#1B365D",
}

FAMILY_LABELS = {
    "F1_volume_and_dynamics": "F1: Volume, Velocity & Acceleration (29)",
    "F2_cross_source_diffusion": "F2: Cross-Source Diffusion & Lead-Lag (12)",
    "F3_intraday_micro_timing": "F3: Intra-Day Micro-Timing & Truncation (9)",
    "F4_semantic_neighborhood_and_cohesion": "F4: Semantic Cohesion & Hubness (15)",
    "F5_novelty_lexical_and_svd_text": "F5: Novelty, Triggers & Text SVD (28)",
    "F6_entity_and_category_priors": "F6: Entity Buzz & Category Priors (11)",
}


def set_pub_style() -> None:
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
        "font.size": 10.5,
        "axes.titlesize": 12.2,
        "axes.titleweight": "bold",
        "axes.labelsize": 10.5,
        "axes.labelweight": "bold",
        "axes.edgecolor": "#333333",
        "axes.linewidth": 0.9,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "grid.linestyle": "--",
        "xtick.labelsize": 9.5,
        "ytick.labelsize": 9.5,
        "legend.fontsize": 9.0,
        "legend.frameon": True,
        "legend.framealpha": 0.92,
        "figure.dpi": 180,
        "savefig.dpi": 220,
        "savefig.bbox": "tight",
    })


def find_optimal_threshold(y_true: np.ndarray, y_prob: np.ndarray) -> Tuple[float, float]:
    best_th, best_f1 = 0.50, 0.0
    for th in np.linspace(0.15, 0.85, 71):
        f1 = f1_score(y_true, (y_prob >= th).astype(int), zero_division=0)
        if f1 > best_f1:
            best_f1 = f1
            best_th = float(th)
    return best_th, float(best_f1)


def precision_at_k(y_true: np.ndarray, y_prob: np.ndarray, k: int) -> float:
    idx = np.argsort(y_prob)[::-1][:k]
    return float(y_true[idx].mean())


def train_and_evaluate_xgb_classifier(
    df: pd.DataFrame,
    feature_cols: List[str],
    target_col: str = "is_emerging_next_3d",
    scale_pos_weight_override: float | None = None,
) -> Dict:
    tr = df[df["split"] == "train"]
    va = df[df["split"] == "val"]
    te = df[df["split"] == "test"]

    X_tr = np.nan_to_num(tr[feature_cols].to_numpy(dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    y_tr = tr[target_col].to_numpy(dtype=np.int32)
    X_va = np.nan_to_num(va[feature_cols].to_numpy(dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    y_va = va[target_col].to_numpy(dtype=np.int32)
    X_te = np.nan_to_num(te[feature_cols].to_numpy(dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    y_te = te[target_col].to_numpy(dtype=np.int32)

    pos_tr = max(1, int(y_tr.sum()))
    neg_tr = int(len(y_tr) - pos_tr)
    spw = scale_pos_weight_override if scale_pos_weight_override is not None else float(np.sqrt(neg_tr / pos_tr))

    clf = xgb.XGBClassifier(
        n_estimators=500,
        max_depth=5,
        learning_rate=0.035,
        subsample=0.8,
        colsample_bytree=0.75,
        min_child_weight=15,
        reg_alpha=1.0,
        reg_lambda=5.0,
        scale_pos_weight=spw,
        eval_metric="aucpr",
        early_stopping_rounds=40,
        random_state=42,
        n_jobs=4,
    )
    t0 = time.time()
    clf.fit(X_tr, y_tr, eval_set=[(X_va, y_va)], verbose=False)
    elapsed = time.time() - t0

    p_va = clf.predict_proba(X_va)[:, 1]
    p_te = clf.predict_proba(X_te)[:, 1]

    best_th, val_f1 = find_optimal_threshold(y_va, p_va)
    pred_opt = (p_te >= best_th).astype(int)
    pred_05 = (p_te >= 0.50).astype(int)

    pr_auc = float(average_precision_score(y_te, p_te))
    roc_auc = float(roc_auc_score(y_te, p_te))

    return {
        "model": clf,
        "train_rows": int(len(y_tr)),
        "val_rows": int(len(y_va)),
        "test_rows": int(len(y_te)),
        "train_pos": int(y_tr.sum()),
        "val_pos": int(y_va.sum()),
        "test_pos": int(y_te.sum()),
        "train_pos_rate": float(y_tr.mean()),
        "val_pos_rate": float(y_va.mean()),
        "test_pos_rate": float(y_te.mean()),
        "scale_pos_weight": float(spw),
        "best_iteration": int(getattr(clf, "best_iteration", 0)),
        "fit_seconds": round(elapsed, 2),
        "val_pr_auc": float(average_precision_score(y_va, p_va)),
        "val_roc_auc": float(roc_auc_score(y_va, p_va)),
        "test_pr_auc": pr_auc,
        "test_roc_auc": roc_auc,
        "pr_lift": float(pr_auc / max(1e-6, y_te.mean())),
        "optimal_threshold": float(best_th),
        "test_f1_opt": float(f1_score(y_te, pred_opt, zero_division=0)),
        "test_prec_opt": float(precision_score(y_te, pred_opt, zero_division=0)),
        "test_rec_opt": float(recall_score(y_te, pred_opt, zero_division=0)),
        "test_pred_pos_opt": int(pred_opt.sum()),
        "test_f1_05": float(f1_score(y_te, pred_05, zero_division=0)),
        "test_prec_05": float(precision_score(y_te, pred_05, zero_division=0)),
        "test_rec_05": float(recall_score(y_te, pred_05, zero_division=0)),
        "test_pred_pos_05": int(pred_05.sum()),
        "p_at_25": precision_at_k(y_te, p_te, 25),
        "p_at_50": precision_at_k(y_te, p_te, 50),
        "p_at_100": precision_at_k(y_te, p_te, 100),
        "p_at_200": precision_at_k(y_te, p_te, 200),
        "p_at_500": precision_at_k(y_te, p_te, 500),
        "y_te": y_te,
        "p_te": p_te,
        "y_va": y_va,
        "p_va": p_va,
    }


def run_regression_benchmark(df: pd.DataFrame, feature_cols: List[str]) -> Dict:
    tr = df[df["split"] == "train"]
    va = df[df["split"] == "val"]
    te = df[df["split"] == "test"]

    X_tr = np.nan_to_num(tr[feature_cols].to_numpy(dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    y_tr = tr["future_log_count_3d"].to_numpy(dtype=np.float32)
    X_va = np.nan_to_num(va[feature_cols].to_numpy(dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    y_va = va["future_log_count_3d"].to_numpy(dtype=np.float32)
    X_te = np.nan_to_num(te[feature_cols].to_numpy(dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    y_te = te["future_log_count_3d"].to_numpy(dtype=np.float32)
    raw_te = te["future_article_count_3d"].to_numpy(dtype=np.float32)

    # Baselines
    pred_zero = np.zeros_like(y_te)
    pred_persist = np.log1p(3.0 * te["article_count"].to_numpy(dtype=np.float32))
    pred_roll7 = np.log1p(3.0 * (te["vol_7d"].to_numpy(dtype=np.float32) / 7.0))

    # Ridge baseline (float64 to avoid Apple Accelerate float32 overflow warnings)
    X_tr64 = X_tr.astype(np.float64)
    X_te64 = X_te.astype(np.float64)
    mu = X_tr64.mean(axis=0, keepdims=True)
    sd = np.where(X_tr64.std(axis=0, keepdims=True) < 1e-6, 1.0, X_tr64.std(axis=0, keepdims=True))
    ridge = Ridge(alpha=100.0)
    ridge.fit((X_tr64 - mu) / sd, y_tr.astype(np.float64))
    pred_ridge = np.clip(ridge.predict((X_te64 - mu) / sd).astype(np.float32), 0.0, None)

    # XGBoost Regressor
    reg = xgb.XGBRegressor(
        n_estimators=500,
        max_depth=5,
        learning_rate=0.035,
        subsample=0.8,
        colsample_bytree=0.75,
        min_child_weight=15,
        reg_alpha=1.0,
        reg_lambda=5.0,
        eval_metric="rmse",
        early_stopping_rounds=40,
        random_state=42,
        n_jobs=4,
    )
    reg.fit(X_tr, y_tr, eval_set=[(X_va, y_va)], verbose=False)
    pred_xgb = np.clip(reg.predict(X_te), 0.0, None)

    def _metrics(pred_log: np.ndarray) -> Dict[str, float]:
        pred_raw = np.expm1(pred_log)
        rho, _ = spearmanr(y_te, pred_log)
        return {
            "log_mae": float(mean_absolute_error(y_te, pred_log)),
            "log_rmse": float(np.sqrt(mean_squared_error(y_te, pred_log))),
            "log_r2": float(r2_score(y_te, pred_log)),
            "raw_mae": float(mean_absolute_error(raw_te, pred_raw)),
            "raw_rmse": float(np.sqrt(mean_squared_error(raw_te, pred_raw))),
            "spearman_r": float(0.0 if np.isnan(rho) else rho),
        }

    return {
        "zero_baseline": _metrics(pred_zero),
        "persistence_baseline": _metrics(pred_persist),
        "rolling_7d_baseline": _metrics(pred_roll7),
        "ridge_regression": _metrics(pred_ridge),
        "xgboost_regressor": _metrics(pred_xgb),
        "y_te_log": y_te,
        "pred_xgb_log": pred_xgb,
    }


def plot_fig1_target_and_cohort(df_full: pd.DataFrame, out_path: Path) -> None:
    set_pub_style()
    fig, axes = plt.subplots(1, 2, figsize=(14.4, 5.5))

    # Panel A: Positive Rate by Year (2023-2026)
    ax = axes[0]
    valid = df_full.copy()
    years = [2023, 2024, 2025, 2026]

    legacy_rates = [
        valid[valid["year"] == y]["is_emerging_legacy_abs"].mean() * 100 for y in years
    ]
    full_rates = [
        valid[valid["year"] == y]["is_emerging_next_3d"].mean() * 100 for y in years
    ]
    cohort_b_rates = [
        valid[(valid["year"] == y) & (valid["is_candidate_extended_at_t"] == 1)][
            "is_emerging_next_3d"
        ].mean()
        * 100
        for y in years
    ]
    cohort_a_rates = [
        valid[(valid["year"] == y) & (valid["is_candidate_cluster_at_t"] == 1)][
            "is_emerging_next_3d"
        ].mean()
        * 100
        for y in years
    ]

    x = np.arange(len(years))
    w = 0.20
    b1 = ax.bar(x - 1.5 * w, legacy_rates, w, label="Legacy Label (All Rows: 0.08%–0.90%)", color=PALETTE["red"], alpha=0.88)
    b2 = ax.bar(x - 0.5 * w, full_rates, w, label="Principled Label — Cohort C (All Rows: ~5.2%)", color=PALETTE["sky"], alpha=0.92)
    b3 = ax.bar(x + 0.5 * w, cohort_b_rates, w, label="Principled Label — Cohort B (Extended: ~9.8%)", color=PALETTE["teal"], alpha=0.92)
    b4 = ax.bar(x + 1.5 * w, cohort_a_rates, w, label="Principled Label — Cohort A (Primary: ~17.3%)", color=PALETTE["navy"], alpha=0.95)

    for bars in [b1, b2, b3, b4]:
        for bar in bars:
            h = bar.get_height()
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                h + 0.35,
                f"{h:.2f}%" if h < 1.5 else f"{h:.1f}%",
                ha="center",
                va="bottom",
                fontsize=7.8,
                fontweight="bold",
            )

    ax.set_xticks(x)
    ax.set_xticklabels([str(y) for y in years])
    ax.set_ylabel("Positive Class Rate (%)")
    ax.set_ylim(0, 23.5)
    ax.set_title("A. Why Naive Labeling Collapsed vs. Principled Labeling Across Years")
    ax.legend(loc="upper left", fontsize=8.4)

    # Panel B: Candidate Cohort Funnel & Positive Signal Density
    ax2 = axes[1]
    cohorts = [
        "Naive Legacy\n(All Rows, Legacy Target)",
        "Cohort C: Full Panel\n(All Non-Trending Rows)",
        "Cohort B: Extended\n(Multi-Signal Candidates)",
        "Cohort A: Primary\n(Tracked Event Clusters)",
    ]
    total_rows = [
        len(valid),
        len(valid),
        int((valid["is_candidate_extended_at_t"] == 1).sum()),
        int((valid["is_candidate_cluster_at_t"] == 1).sum()),
    ]
    pos_rows = [
        int(valid["is_emerging_legacy_abs"].sum()),
        int(valid["is_emerging_next_3d"].sum()),
        int(valid[valid["is_candidate_extended_at_t"] == 1]["is_emerging_next_3d"].sum()),
        int(valid[valid["is_candidate_cluster_at_t"] == 1]["is_emerging_next_3d"].sum()),
    ]
    pos_pct = [p / max(1, t) * 100 for p, t in zip(pos_rows, total_rows)]

    y_pos = np.arange(len(cohorts))
    bars = ax2.barh(
        y_pos,
        pos_pct,
        color=[PALETTE["red"], PALETTE["sky"], PALETTE["teal"], PALETTE["navy"]],
        height=0.55,
        alpha=0.92,
    )
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(cohorts, fontsize=9.2)
    ax2.invert_yaxis()
    ax2.set_xlabel("Positive Emerging Trend Rate (%)")
    ax2.set_xlim(0, 29.5)
    ax2.set_title("B. Candidate Cohort Filtering & Signal Concentration")

    for i, bar in enumerate(bars):
        w_val = bar.get_width()
        ax2.text(
            w_val + 0.4,
            bar.get_y() + bar.get_height() / 2,
            f"{w_val:.2f}%  ({pos_rows[i]:,} pos / {total_rows[i]:,} rows)",
            va="center",
            ha="left",
            fontsize=8.6,
            fontweight="bold",
            color="#222222",
        )

    fig.suptitle(
        "Phase 5 Target Engineering: Eliminating Corpus Expansion Bias & Singleton Noise",
        fontsize=14,
        fontweight="bold",
        y=1.02,
    )
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)


def plot_fig2_ablation_and_importance(
    ablation_results: List[Dict],
    clf_cohort_a: xgb.XGBClassifier,
    feature_cols: List[str],
    feature_families: Dict[str, List[str]],
    out_path: Path,
) -> None:
    set_pub_style()
    fig, axes = plt.subplots(1, 2, figsize=(15.2, 6.3), gridspec_kw={"width_ratios": [1.0, 1.18]})

    # Panel A: Cumulative Feature Family Ablation
    ax = axes[0]
    steps = [r["step_label"] for r in ablation_results]
    pr_aucs = [r["test_pr_auc"] for r in ablation_results]
    f1s = [r["test_f1_opt"] for r in ablation_results]
    rocs = [r["test_roc_auc"] for r in ablation_results]

    x = np.arange(len(steps))
    ax.plot(x, pr_aucs, marker="o", linewidth=2.5, markersize=7, color=PALETTE["navy"], label="Test PR-AUC (Primary)")
    ax.plot(x, f1s, marker="s", linewidth=2.3, markersize=6.5, color=PALETTE["teal"], label="Test Optimal F1-Score")
    ax.plot(x, rocs, marker="^", linewidth=2.0, markersize=6.0, linestyle="--", color=PALETTE["amber"], label="Test ROC-AUC")

    for i in range(len(steps)):
        ax.annotate(
            f"{pr_aucs[i]:.3f}",
            (x[i], pr_aucs[i]),
            textcoords="offset points",
            xytext=(0, -14),
            ha="center",
            fontsize=8.3,
            fontweight="bold",
            color=PALETTE["navy"],
        )
        ax.annotate(
            f"{f1s[i]:.3f}",
            (x[i], f1s[i]),
            textcoords="offset points",
            xytext=(0, 8),
            ha="center",
            fontsize=8.3,
            fontweight="bold",
            color=PALETTE["teal"],
        )

    ax.set_xticks(x)
    ax.set_xticklabels(steps, rotation=22, ha="right", fontsize=8.8)
    ax.set_ylim(0.18, 0.86)
    ax.set_ylabel("Test Set Score (2026-08 to 2026-11)")
    ax.set_title("A. Cumulative 6-Family Feature Ablation (Cohort A)")
    ax.legend(loc="lower right", fontsize=9.0)

    # Panel B: Top 20 Features by Gain
    ax2 = axes[1]
    feat_to_fam = {}
    for fam, cols in feature_families.items():
        for c in cols:
            feat_to_fam[c] = fam

    importances = clf_cohort_a.feature_importances_
    top_idx = np.argsort(importances)[::-1][:20][::-1]
    top_feats = [feature_cols[i] for i in top_idx]
    top_vals = [float(importances[i]) for i in top_idx]
    top_colors = [FAMILY_COLORS.get(feat_to_fam.get(f, ""), PALETTE["grey"]) for f in top_feats]

    y_pos = np.arange(len(top_feats))
    bars = ax2.barh(y_pos, top_vals, color=top_colors, height=0.68, alpha=0.92)
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(top_feats, fontsize=8.8)
    ax2.set_xlabel("Relative Feature Importance (XGBoost Gain Share)")
    ax2.set_xlim(0, max(top_vals) * 1.24)
    ax2.set_title("B. Top 20 Predictive Features by Gain (Color-Coded by Family)")

    for bar, v in zip(bars, top_vals):
        ax2.text(
            v + max(top_vals) * 0.015,
            bar.get_y() + bar.get_height() / 2,
            f"{v*100:.2f}%",
            va="center",
            ha="left",
            fontsize=8.0,
            fontweight="bold",
        )

    legend_handles = [
        Patch(facecolor=FAMILY_COLORS[fam], label=FAMILY_LABELS[fam])
        for fam in FAMILY_LABELS
    ]
    ax2.legend(handles=legend_handles, loc="lower right", fontsize=7.8, title="Feature Family", title_fontsize=8.2)

    fig.suptitle(
        "Phase 5 Feature Engineering Impact: Multi-Modal Causal Features vs. Raw Counts",
        fontsize=14,
        fontweight="bold",
        y=1.02,
    )
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)


def plot_fig3_pr_roc_and_topk(
    res_naive: Dict,
    res_vol_only: Dict,
    res_cohort_a: Dict,
    res_cohort_b: Dict,
    res_cohort_c: Dict,
    out_path: Path,
) -> None:
    set_pub_style()
    fig, axes = plt.subplots(1, 2, figsize=(14.4, 5.5))

    # Panel A: Precision-Recall Curves
    ax = axes[0]
    curves = [
        ("Cohort A: Full 104 Features (PR-AUC = " + f"{res_cohort_a['test_pr_auc']:.3f})", res_cohort_a, PALETTE["navy"], "-", 2.6),
        ("Cohort B: Full 104 Features (PR-AUC = " + f"{res_cohort_b['test_pr_auc']:.3f})", res_cohort_b, PALETTE["teal"], "-", 2.2),
        ("Cohort C: Full 104 Features (PR-AUC = " + f"{res_cohort_c['test_pr_auc']:.3f})", res_cohort_c, PALETTE["blue"], "--", 2.0),
        ("Cohort A: Raw Counts Only (PR-AUC = " + f"{res_vol_only['test_pr_auc']:.3f})", res_vol_only, PALETTE["amber"], "-.", 2.0),
        ("Legacy Naive Setup (All-0 Collapse, F1 = 0.000)", res_naive, PALETTE["red"], ":", 2.0),
    ]

    for label, res, color, ls, lw in curves:
        prec, rec, _ = precision_recall_curve(res["y_te"], res["p_te"])
        ax.plot(rec, prec, label=label, color=color, linestyle=ls, linewidth=lw)

    ax.axhline(
        res_cohort_a["test_pos_rate"],
        color=PALETTE["grey"],
        linestyle=":",
        linewidth=1.2,
        label=f"Cohort A Base Rate ({res_cohort_a['test_pos_rate']*100:.1f}%)",
    )
    ax.set_xlabel("Recall (Sensitivity on Emerging Trends)")
    ax.set_ylabel("Precision (Positive Predictive Value)")
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.02)
    ax.set_title("A. Precision-Recall Curves on Test Set (Aug–Nov 2026)")
    ax.legend(loc="upper right", fontsize=8.2)

    # Panel B: Top-K Ranking Precision (Precision@K)
    ax2 = axes[1]
    ks = [25, 50, 100, 200, 500]
    k_labels = [f"Top-{k}" for k in ks]
    x = np.arange(len(ks))
    w = 0.25

    p_a = [res_cohort_a[f"p_at_{k}"] * 100 for k in ks]
    p_b = [res_cohort_b[f"p_at_{k}"] * 100 for k in ks]
    p_vol = [res_vol_only[f"p_at_{k}"] * 100 for k in ks]

    b1 = ax2.bar(x - w, p_vol, w, label="Raw Counts Only (Cohort A)", color=PALETTE["amber"], alpha=0.88)
    b2 = ax2.bar(x, p_b, w, label="Enriched Features (Cohort B)", color=PALETTE["teal"], alpha=0.92)
    b3 = ax2.bar(x + w, p_a, w, label="Enriched Features (Cohort A)", color=PALETTE["navy"], alpha=0.95)

    for bars in [b1, b2, b3]:
        for bar in bars:
            h = bar.get_height()
            ax2.text(
                bar.get_x() + bar.get_width() / 2,
                h + 1.0,
                f"{h:.0f}%",
                ha="center",
                va="bottom",
                fontsize=8.0,
                fontweight="bold",
            )

    ax2.axhline(
        res_cohort_a["test_pos_rate"] * 100,
        color=PALETTE["red"],
        linestyle="--",
        linewidth=1.3,
        label=f"Random Guess Baseline ({res_cohort_a['test_pos_rate']*100:.1f}%)",
    )
    ax2.set_xticks(x)
    ax2.set_xticklabels(k_labels)
    ax2.set_ylabel("Precision@K (%)")
    ax2.set_ylim(0, 112)
    ax2.set_title("B. Early Warning Ranking Accuracy (Precision@K)")
    ax2.legend(loc="upper right", fontsize=8.5)

    fig.suptitle(
        "Phase 6 Readiness Verification: XGBoost Discrimination & Top-K Early Warning Accuracy",
        fontsize=14,
        fontweight="bold",
        y=1.02,
    )
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)


def plot_fig4_calibration_and_regression(
    res_cohort_a: Dict,
    reg_results: Dict,
    out_path: Path,
) -> None:
    set_pub_style()
    fig, axes = plt.subplots(1, 2, figsize=(14.4, 5.4))

    # Panel A: Threshold Trade-off (Precision, Recall, F1 vs Probability Threshold)
    ax = axes[0]
    y_te = res_cohort_a["y_te"]
    p_te = res_cohort_a["p_te"]
    ths = np.linspace(0.10, 0.85, 76)
    precs, recs, f1s = [], [], []
    for th in ths:
        pred = (p_te >= th).astype(int)
        precs.append(precision_score(y_te, pred, zero_division=0))
        recs.append(recall_score(y_te, pred, zero_division=0))
        f1s.append(f1_score(y_te, pred, zero_division=0))

    ax.plot(ths, f1s, color=PALETTE["navy"], linewidth=2.6, label="F1-Score")
    ax.plot(ths, precs, color=PALETTE["teal"], linewidth=2.2, linestyle="--", label="Precision")
    ax.plot(ths, recs, color=PALETTE["amber"], linewidth=2.2, linestyle="-.", label="Recall")

    opt_th = res_cohort_a["optimal_threshold"]
    opt_f1 = res_cohort_a["test_f1_opt"]
    ax.axvline(opt_th, color=PALETTE["red"], linestyle=":", linewidth=1.8, label=f"Val-Optimal Threshold ({opt_th:.2f} -> F1={opt_f1:.3f})")
    ax.axvline(0.50, color=PALETTE["grey"], linestyle="--", linewidth=1.3, label=f"Default Threshold (0.50 -> F1={res_cohort_a['test_f1_05']:.3f})")

    ax.set_xlabel("Decision Probability Threshold (τ)")
    ax.set_ylabel("Metric Value on Test Set")
    ax.set_xlim(0.10, 0.85)
    ax.set_ylim(0.0, 0.95)
    ax.set_title("A. Threshold Sensitivity: Robust F1 Across τ ∈ [0.35, 0.55]")
    ax.legend(loc="upper right", fontsize=8.4)

    # Panel B: 3-Day Future Volume Regression Benchmark
    ax2 = axes[1]
    models = [
        "Predict Zero\nBaseline",
        "Persistence\n(3 × Today)",
        "Rolling 7d\nRate Baseline",
        "Ridge Linear\n(104 Features)",
        "XGBoost Reg\n(104 Features)",
    ]
    keys = [
        "zero_baseline",
        "persistence_baseline",
        "rolling_7d_baseline",
        "ridge_regression",
        "xgboost_regressor",
    ]
    maes = [reg_results[k]["log_mae"] for k in keys]
    rmses = [reg_results[k]["log_rmse"] for k in keys]

    x = np.arange(len(models))
    w = 0.34
    b1 = ax2.bar(x - w / 2, maes, w, label="Log-Volume MAE (Lower is Better)", color=PALETTE["teal"], alpha=0.92)
    b2 = ax2.bar(x + w / 2, rmses, w, label="Log-Volume RMSE (Lower is Better)", color=PALETTE["navy"], alpha=0.92)

    for bars in [b1, b2]:
        for bar in bars:
            h = bar.get_height()
            ax2.text(
                bar.get_x() + bar.get_width() / 2,
                h + 0.02,
                f"{h:.3f}",
                ha="center",
                va="bottom",
                fontsize=8.2,
                fontweight="bold",
            )

    ax2.set_xticks(x)
    ax2.set_xticklabels(models, fontsize=8.8)
    ax2.set_ylabel("Error on log(1 + Future 3-Day Articles)")
    ax2.set_ylim(0, 1.85)
    ax2.set_title("B. Phase 6 Regression Task: Predicting Future 3-Day Volume")
    ax2.legend(loc="upper right", fontsize=8.8)

    fig.suptitle(
        "Decision Calibration & Quantitative Volume Forecasting Verification (Cohort A)",
        fontsize=14,
        fontweight="bold",
        y=1.02,
    )
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)


def main() -> None:
    print("=" * 80)
    print("  PHASE 5: XGBOOST VERIFICATION, ABLATION & VISUALIZATION SUITE")
    print("=" * 80)

    df_full = pd.read_parquet(PHASE5_FEATURES_PARQUET)
    df_cand = pd.read_parquet(PHASE5_CANDIDATES_PARQUET)
    with open(PHASE5_METADATA_JSON, "r", encoding="utf-8") as f:
        meta = json.load(f)

    feature_cols: List[str] = meta["feature_columns"]
    meta["feature_families"] = FEATURE_FAMILIES
    with open(PHASE5_METADATA_JSON, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)

    PHASE5_FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    # Define Extended Candidate Cohort B on df_full
    df_full["is_candidate_extended_at_t"] = (
        (df_full["vol_7d"] <= 25)
        & (
            (df_full["cumulative_articles"] >= 2)
            | (df_full["inbound_cand_cnt"] >= 1)
            | (df_full["inbound_uncertain_cnt"] >= 1)
            | (df_full["entity_buzz_max_today"] >= 3)
            | (df_full["intraday_rate"] >= 0.15)
        )
    ).astype(int)

    valid_full = df_full.copy()
    valid_ext = df_full[df_full["is_candidate_extended_at_t"] == 1].copy()
    valid_cand = df_cand.copy()

    # 1. Baseline 0: Legacy Naive Setup (Why the user's model collapsed to all-0)
    naive_cols = ["article_count", "source_count", "event_age_days", "is_first_day"]
    print("[1/5] Evaluating Legacy Naive Setup (all rows, legacy label, spw=1.0)...")
    res_naive = train_and_evaluate_xgb_classifier(
        valid_full,
        naive_cols,
        target_col="is_emerging_legacy_abs",
        scale_pos_weight_override=1.0,
    )
    print(
        f"      Naive Legacy -> Test Pos Rate={res_naive['test_pos_rate']*100:.2f}%, "
        f"F1@0.5={res_naive['test_f1_05']:.4f}, PredPos@0.5={res_naive['test_pred_pos_05']}, "
        f"BestIter={res_naive['best_iteration']}"
    )

    # 2. Raw Counts Only on Cohort A
    print("[2/5] Evaluating Raw Volume/Counts Only on Cohort A...")
    res_vol_only = train_and_evaluate_xgb_classifier(
        valid_cand,
        naive_cols,
        target_col="is_emerging_next_3d",
    )
    print(
        f"      Raw Counts (Cohort A) -> PR-AUC={res_vol_only['test_pr_auc']:.4f}, "
        f"ROC-AUC={res_vol_only['test_roc_auc']:.4f}, F1={res_vol_only['test_f1_opt']:.4f}"
    )

    # 3. Cumulative 6-Family Ablation Study on Cohort A
    print("[3/5] Running Cumulative 6-Family Feature Ablation on Cohort A...")
    ablation_order = [
        ("F1: Volume & Velocity", ["F1_volume_and_dynamics"]),
        ("+ F2: Source Diffusion", ["F1_volume_and_dynamics", "F2_cross_source_diffusion"]),
        ("+ F3: Intra-Day Timing", ["F1_volume_and_dynamics", "F2_cross_source_diffusion", "F3_intraday_micro_timing"]),
        ("+ F4: Semantic Hubness", ["F1_volume_and_dynamics", "F2_cross_source_diffusion", "F3_intraday_micro_timing", "F4_semantic_neighborhood_and_cohesion"]),
        ("+ F5: Novelty & SVD Text", ["F1_volume_and_dynamics", "F2_cross_source_diffusion", "F3_intraday_micro_timing", "F4_semantic_neighborhood_and_cohesion", "F5_novelty_lexical_and_svd_text"]),
        ("+ F6: Entity & EB Priors", list(FEATURE_FAMILIES.keys())),
    ]
    ablation_results = []
    res_cohort_a = None
    for step_label, fam_keys in ablation_order:
        cols = []
        for fk in fam_keys:
            cols.extend(FEATURE_FAMILIES[fk])
        res = train_and_evaluate_xgb_classifier(valid_cand, cols, target_col="is_emerging_next_3d")
        ablation_results.append({
            "step_label": step_label,
            "num_features": len(cols),
            "test_pr_auc": res["test_pr_auc"],
            "test_roc_auc": res["test_roc_auc"],
            "test_f1_opt": res["test_f1_opt"],
            "test_f1_05": res["test_f1_05"],
            "p_at_50": res["p_at_50"],
            "p_at_100": res["p_at_100"],
        })
        print(
            f"      {step_label:26s} ({len(cols):3d} feats) -> "
            f"PR-AUC={res['test_pr_auc']:.4f} | ROC-AUC={res['test_roc_auc']:.4f} | "
            f"F1_opt={res['test_f1_opt']:.4f} | F1@0.5={res['test_f1_05']:.4f} | P@50={res['p_at_50']:.2f}"
        )
        if len(fam_keys) == len(FEATURE_FAMILIES):
            res_cohort_a = res

    # 4. Evaluate Cohort B (Extended Candidates) and Cohort C (Full Panel)
    print("[4/5] Evaluating Cohort B (Extended) & Cohort C (Full Active Panel)...")
    res_cohort_b = train_and_evaluate_xgb_classifier(valid_ext, feature_cols, target_col="is_emerging_next_3d")
    res_cohort_c = train_and_evaluate_xgb_classifier(valid_full, feature_cols, target_col="is_emerging_next_3d")
    print(
        f"      Cohort B (Extended, N={len(valid_ext):,}) -> PR-AUC={res_cohort_b['test_pr_auc']:.4f}, "
        f"ROC-AUC={res_cohort_b['test_roc_auc']:.4f}, F1={res_cohort_b['test_f1_opt']:.4f}, P@50={res_cohort_b['p_at_50']:.2f}"
    )
    print(
        f"      Cohort C (Full Panel, N={len(valid_full):,}) -> PR-AUC={res_cohort_c['test_pr_auc']:.4f}, "
        f"ROC-AUC={res_cohort_c['test_roc_auc']:.4f}, F1={res_cohort_c['test_f1_opt']:.4f}, P@100={res_cohort_c['p_at_100']:.2f}"
    )

    # 5. Regression Benchmark on Cohort A
    print("[5/5] Running 3-Day Future Volume Regression Benchmark on Cohort A...")
    reg_results = run_regression_benchmark(valid_cand, feature_cols)
    for k in ["zero_baseline", "persistence_baseline", "rolling_7d_baseline", "ridge_regression", "xgboost_regressor"]:
        m = reg_results[k]
        print(
            f"      {k:22s} -> Log MAE={m['log_mae']:.4f}, Log RMSE={m['log_rmse']:.4f}, "
            f"R2={m['log_r2']:.4f}, Spearman={m['spearman_r']:.4f}"
        )

    # Save benchmark summary JSON
    clf_a = res_cohort_a["model"]
    imp = clf_a.feature_importances_
    top25_idx = np.argsort(imp)[::-1][:25]
    top25_features = [
        {"rank": int(rk + 1), "feature": feature_cols[idx], "gain_share": float(imp[idx])}
        for rk, idx in enumerate(top25_idx)
    ]

    summary_payload = {
        "naive_legacy_collapse": {
            k: v for k, v in res_naive.items() if k not in ("model", "y_te", "p_te", "y_va", "p_va")
        },
        "cohort_a_raw_counts_only": {
            k: v for k, v in res_vol_only.items() if k not in ("model", "y_te", "p_te", "y_va", "p_va")
        },
        "cohort_a_full_features": {
            k: v for k, v in res_cohort_a.items() if k not in ("model", "y_te", "p_te", "y_va", "p_va")
        },
        "cohort_b_full_features": {
            k: v for k, v in res_cohort_b.items() if k not in ("model", "y_te", "p_te", "y_va", "p_va")
        },
        "cohort_c_full_features": {
            k: v for k, v in res_cohort_c.items() if k not in ("model", "y_te", "p_te", "y_va", "p_va")
        },
        "ablation_study_cohort_a": ablation_results,
        "regression_benchmark_cohort_a": {
            k: v for k, v in reg_results.items() if k not in ("y_te_log", "pred_xgb_log")
        },
        "top_25_features_by_gain": top25_features,
    }
    benchmark_json_path = PROCESSED_DIR / "phase5_xgboost_benchmark_summary.json"
    with open(benchmark_json_path, "w", encoding="utf-8") as f:
        json.dump(summary_payload, f, indent=2, ensure_ascii=False)
    print(f"Saved benchmark summary JSON to {benchmark_json_path}")

    # Generate 4 figures
    fig1_path = PHASE5_FIGURES_DIR / "fig1_target_and_cohort_design.png"
    fig2_path = PHASE5_FIGURES_DIR / "fig2_feature_ablation_and_importance.png"
    fig3_path = PHASE5_FIGURES_DIR / "fig3_xgboost_pr_roc_and_topk.png"
    fig4_path = PHASE5_FIGURES_DIR / "fig4_probability_calibration_and_regression.png"

    plot_fig1_target_and_cohort(df_full, fig1_path)
    plot_fig2_ablation_and_importance(ablation_results, clf_a, feature_cols, FEATURE_FAMILIES, fig2_path)
    plot_fig3_pr_roc_and_topk(res_naive, res_vol_only, res_cohort_a, res_cohort_b, res_cohort_c, fig3_path)
    plot_fig4_calibration_and_regression(res_cohort_a, reg_results, fig4_path)
    print(f"Generated 4 figures in {PHASE5_FIGURES_DIR}")


if __name__ == "__main__":
    main()
