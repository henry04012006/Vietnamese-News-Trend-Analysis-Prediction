"""Phase 3 — Branch B: Extrinsic Clustering Evaluation (B-Cubed & Pairwise F1).

Reference:
    Amigó et al. (2009), "A comparison of extrinsic clustering evaluation metrics
    based on formal constraints", Information Retrieval, doi:10.1007/s10791-008-9066-8.

Ready to run as soon as the 1,356-article manual Ground Truth CSV is placed in
`data/annotations/event_clustering_1356/`.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, Sequence


def bcubed_scores(
    gold_labels: Sequence[str],
    pred_labels: Sequence[str],
) -> Dict[str, float]:
    """Compute B-Cubed Precision, Recall, and F1 (Amigó et al., 2009)."""
    if len(gold_labels) != len(pred_labels):
        raise ValueError("gold_labels and pred_labels must have equal length.")
    n = len(gold_labels)
    if n == 0:
        return {"bcubed_precision": 0.0, "bcubed_recall": 0.0, "bcubed_f1": 0.0}

    gold_clusters: Dict[str, set[int]] = defaultdict(set)
    pred_clusters: Dict[str, set[int]] = defaultdict(set)
    for idx, (g, p) in enumerate(zip(gold_labels, pred_labels)):
        gold_clusters[g].add(idx)
        pred_clusters[p].add(idx)

    prec_sum = 0.0
    rec_sum = 0.0
    for idx, (g, p) in enumerate(zip(gold_labels, pred_labels)):
        g_set = gold_clusters[g]
        p_set = pred_clusters[p]
        inter = len(g_set.intersection(p_set))
        prec_sum += inter / len(p_set)
        rec_sum += inter / len(g_set)

    prec = prec_sum / n
    rec = rec_sum / n
    f1 = (2.0 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    return {
        "bcubed_precision": round(prec, 4),
        "bcubed_recall": round(rec, 4),
        "bcubed_f1": round(f1, 4),
    }


def pairwise_scores(
    gold_labels: Sequence[str],
    pred_labels: Sequence[str],
) -> Dict[str, float]:
    """Compute Pairwise Precision, Recall, and F1 over all unordered item pairs."""
    if len(gold_labels) != len(pred_labels):
        raise ValueError("gold_labels and pred_labels must have equal length.")
    n = len(gold_labels)
    if n < 2:
        return {"pairwise_precision": 0.0, "pairwise_recall": 0.0, "pairwise_f1": 0.0}

    gold_counts: Dict[str, int] = defaultdict(int)
    pred_counts: Dict[str, int] = defaultdict(int)
    pair_counts: Dict[tuple[str, str], int] = defaultdict(int)

    for g, p in zip(gold_labels, pred_labels):
        gold_counts[g] += 1
        pred_counts[p] += 1
        pair_counts[(g, p)] += 1

    tp = sum(c * (c - 1) // 2 for c in pair_counts.values())
    gold_pos = sum(c * (c - 1) // 2 for c in gold_counts.values())
    pred_pos = sum(c * (c - 1) // 2 for c in pred_counts.values())

    prec = (tp / pred_pos) if pred_pos > 0 else 0.0
    rec = (tp / gold_pos) if gold_pos > 0 else 0.0
    f1 = (2.0 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    return {
        "pairwise_precision": round(prec, 4),
        "pairwise_recall": round(rec, 4),
        "pairwise_f1": round(f1, 4),
    }
