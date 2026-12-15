"""Phase 7: Human Precision@K & Inter-Annotator Agreement (Cohen's Kappa) Evaluator.

Automatically parses an annotated `phase7_trend_precision_160.csv` (where team
members filled `1` or `0` in `label_primary` and `label_secondary`) and computes:
  - Precision@25, Precision@50, Precision@100 with Wilson 95% confidence intervals
  - Stratified cross-year precision (2023-2026)
  - Raw agreement % and Cohen's Kappa on dual-annotated items
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

import numpy as np
import pandas as pd
from sklearn.metrics import cohen_kappa_score


def wilson_ci_95(successes: int, total: int, z: float = 1.96) -> Tuple[float, float]:
    """Compute 95% Wilson score confidence interval for a binomial proportion."""
    if total <= 0:
        return 0.0, 0.0
    p = successes / total
    denom = 1.0 + (z ** 2) / total
    center = (p + (z ** 2) / (2.0 * total)) / denom
    half = (z * np.sqrt((p * (1.0 - p) + (z ** 2) / (4.0 * total)) / total)) / denom
    return round(max(0.0, float(center - half)), 4), round(min(1.0, float(center + half)), 4)


def _parse_binary_series(s: pd.Series) -> pd.Series:
    """Convert messy Excel/Sheets column to nullable binary {0, 1}."""
    num = pd.to_numeric(s, errors="coerce")
    return num.where(num.isin([0.0, 1.0]))


def evaluate_human_precision_sheet(csv_path_or_df: Any) -> Dict[str, Any]:
    """Evaluate human-labeled Precision@K CSV if labels have been filled."""
    df = (
        pd.read_csv(csv_path_or_df)
        if not isinstance(csv_path_or_df, pd.DataFrame)
        else csv_path_or_df.copy()
    )
    df["y_prim"] = _parse_binary_series(df["label_primary"])
    df["y_sec"] = _parse_binary_series(df["label_secondary"])

    n_total = int(len(df))
    n_filled = int(df["y_prim"].notna().sum())
    n_secondary = int(df["y_sec"].notna().sum())
    disagreement = df['y_prim'].notna() & df['y_sec'].notna() & df['y_prim'].ne(df['y_sec'])
    final = _parse_binary_series(df['label_final']) if 'label_final' in df else pd.Series(np.nan, index=df.index)
    df['y_eval'] = final.combine_first(df['y_prim']).mask(disagreement & final.isna())
    pending_secondary = (df['secondary_annotator'].fillna('').astype(str).str.strip().ne('') & df['y_sec'].isna()) if 'secondary_annotator' in df else pd.Series(False, index=df.index)

    if n_filled == 0:
        return {
            "status": "awaiting_human_labels",
            "total_samples": n_total,
            "filled_primary_labels": 0,
            "filled_secondary_labels": n_secondary,
        }

    head = df[df["sample_pool"].isin(["top_025", "top_050", "top_100"])].sort_values("sample_order")
    p_at_k: Dict[str, Any] = {}
    for k in (25, 50, 100):
        sub = head.head(k)
        valid = sub["y_eval"].dropna()
        if len(valid) > 0:
            succ = int(valid.sum())
            lo, hi = wilson_ci_95(succ, len(valid))
            p_at_k[f"P@{k}"] = {
                "evaluated": int(len(valid)),
                "required": k,
                "status": "complete" if len(sub) == k and len(valid) == k else "incomplete",
                "true_trends": succ,
                "precision": round(float(succ / k), 4) if len(sub) == k and len(valid) == k else None,
                "wilson_95_ci": [lo, hi],
            }

    strat = df[df["sample_pool"].astype(str).str.startswith("stratified_")]
    by_year: Dict[str, Any] = {}
    for yr, grp in strat.groupby("year"):
        v = grp["y_eval"].dropna()
        if len(v) > 0:
            succ = int(v.sum())
            by_year[str(yr)] = {
                "evaluated": int(len(v)),
                "precision": round(float(succ / len(v)), 4),
            }

    # Inter-Annotator Agreement on dual-labeled rows
    dual = df[df["y_prim"].notna() & df["y_sec"].notna()]
    iaa: Dict[str, Any] = {"dual_evaluated_rows": int(len(dual))}
    if len(dual) >= 2:
        a1 = dual["y_prim"].astype(int).to_numpy()
        a2 = dual["y_sec"].astype(int).to_numpy()
        iaa["raw_agreement_pct"] = round(float((a1 == a2).mean() * 100.0), 2)
        if len(np.unique(a1)) == 1 and len(np.unique(a2)) == 1 and a1[0] == a2[0]:
            iaa["cohen_kappa"] = None
            iaa["kappa_note"] = "Undefined: both annotators used only one identical class"
        else:
            iaa["cohen_kappa"] = round(float(cohen_kappa_score(a1, a2)), 4)

    all_v = df["y_eval"].dropna()
    return {
        "status": "complete" if len(all_v) == n_total and not pending_secondary.any() else "partially_annotated",
        "unresolved_disagreements": int((disagreement & final.isna()).sum()),
        "pending_secondary_labels": int(pending_secondary.sum()),
        "total_samples": n_total,
        "filled_primary_labels": n_filled,
        "filled_secondary_labels": n_secondary,
        "overall_sample_precision": round(float(all_v.mean()), 4) if len(all_v) else None,
        "precision_at_k": p_at_k,
        "stratified_tail_by_year": by_year,
        "inter_annotator_agreement": iaa,
    }
