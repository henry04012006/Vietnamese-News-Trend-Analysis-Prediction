"""Phase 6: Shift-Invariant Spectral Shape Clustering (K-SC / k-Shape).

References:
  - Yang, J., & Leskovec, J. (2011), "Patterns of Temporal Variation in Online Media",
    Proceedings of ACM WSDM 2011, doi:10.1145/1935826.1935863.
  - Paparrizos, J., & Gravano, L. (2015), "k-Shape: Efficient and Accurate Clustering
    of Time Series", Proceedings of ACM SIGMOD 2015, doi:10.1145/2723372.2737793.

Implements shift- and scale-invariant K-Spectral Centroid / k-Shape clustering on
unit-L2 non-negative temporal trajectories:
  - Distance:
        d_SBD(x, c) = 1 - max_{|shift| <= max_shift} <x, shift(c)>
    (exact cosine/cross-correlation shape distance on unit-L2 series, bounded in [0, 1]).
  - Centroid extraction (Rayleigh-quotient spectral step):
        Given phase-aligned cluster members X_k, the optimal unit-L2 centroid maximizing
        sum_{i in C_k} <x_i_aligned, c>^2 is the top eigenvector of M_k = X_k^T X_k
        (non-negative by Perron-Frobenius theorem).
  - Unsupervised model selection over K in {3, 4, 5, 6} via Silhouette Score &
    Davies-Bouldin Index.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

import numpy as np
from scipy.linalg import eigh
from sklearn.metrics import (
    davies_bouldin_score,
    silhouette_samples,
    silhouette_score,
)


def shift_series_1d(arr: np.ndarray, shift: int) -> np.ndarray:
    """Zero-padded integer shift of a 1D array (renormalized to unit L2)."""
    L = len(arr)
    if shift == 0:
        out = arr.copy()
    elif shift > 0:
        out = np.zeros(L, dtype=np.float64)
        if shift < L:
            out[shift:] = arr[: L - shift]
    else:
        s = -shift
        out = np.zeros(L, dtype=np.float64)
        if s < L:
            out[: L - s] = arr[s:]
    nrm = np.linalg.norm(out, ord=2)
    return out / nrm if nrm > 1e-12 else out


def align_and_distance_to_centroids(
    X: np.ndarray,
    centroids: np.ndarray,
    max_shift: int = 1,
) -> Tuple[np.ndarray, np.ndarray]:
    """Compute shift-invariant shape distance (N, K) and best integer shifts (N, K)."""
    N, L = X.shape
    K = centroids.shape[0]
    shifts = list(range(-max_shift, max_shift + 1))

    # Build shifted centroid bank of shape (len(shifts), K, L)
    shifted_bank = np.zeros((len(shifts), K, L), dtype=np.float64)
    for s_i, sh in enumerate(shifts):
        for k in range(K):
            shifted_bank[s_i, k] = shift_series_1d(centroids[k], sh)

    # Similarity tensor: (len(shifts), N, K)
    sims = np.einsum("nl,skl->snk", X, shifted_bank)
    best_s_idx = np.argmax(sims, axis=0)  # (N, K)
    max_sim = np.take_along_axis(sims, best_s_idx[None, :, :], axis=0)[0]
    dists = np.maximum(0.0, 1.0 - max_sim)
    best_shifts = np.array(shifts, dtype=np.int32)[best_s_idx]
    return dists, best_shifts


def pairwise_sbd_matrix(X: np.ndarray, max_shift: int = 1) -> np.ndarray:
    """Compute exact symmetric pairwise shift-invariant distance matrix (N, N)."""
    N, L = X.shape
    shifts = list(range(-max_shift, max_shift + 1))
    max_sim = np.zeros((N, N), dtype=np.float64)
    for sh in shifts:
        if sh == 0:
            X_sh = X
        else:
            X_sh = np.array([shift_series_1d(X[i], sh) for i in range(N)])
        sim = np.einsum("il,jl->ij", X, X_sh)
        max_sim = np.maximum(max_sim, sim)
    D = np.maximum(0.0, 1.0 - max_sim)
    # Enforce exact symmetry and zero diagonal
    D = 0.5 * (D + D.T)
    np.fill_diagonal(D, 0.0)
    return D


def _spectral_centroid(X_aligned: np.ndarray) -> np.ndarray:
    """Extract principal Perron-Frobenius eigenvector of X_aligned^T X_aligned."""
    M = np.einsum("ni,nj->ij", X_aligned, X_aligned)
    eigvals, eigvecs = eigh(M)
    c = eigvecs[:, -1]
    # Enforce non-negative orientation
    if c.sum() < 0:
        c = -c
    c = np.maximum(0.0, c)
    nrm = np.linalg.norm(c, ord=2)
    return c / nrm if nrm > 1e-12 else np.ones(len(c), dtype=np.float64) / np.sqrt(len(c))


def _ksc_plusplus_init(
    X: np.ndarray,
    K: int,
    rng: np.random.Generator,
    max_shift: int = 1,
) -> np.ndarray:
    """k-means++ style seeding under shift-invariant shape distance."""
    N, L = X.shape
    centroids = np.zeros((K, L), dtype=np.float64)
    first_idx = int(rng.integers(0, N))
    centroids[0] = X[first_idx]

    for k in range(1, K):
        dists, _ = align_and_distance_to_centroids(X, centroids[:k], max_shift=max_shift)
        min_d2 = np.min(dists, axis=1) ** 2
        total = float(min_d2.sum())
        if total <= 1e-12:
            nxt = int(rng.integers(0, N))
        else:
            probs = min_d2 / total
            nxt = int(rng.choice(N, p=probs))
        centroids[k] = X[nxt]
    return centroids


def fit_ksc_single_k(
    X: np.ndarray,
    K: int,
    n_init: int = 10,
    max_iter: int = 60,
    max_shift: int = 1,
    random_state: int = 42,
) -> Dict[str, Any]:
    """Fit K-SC / k-Shape for a fixed number of clusters K with multiple restarts."""
    N, L = X.shape
    rng = np.random.default_rng(random_state)

    best_inertia = np.inf
    best_labels = np.zeros(N, dtype=np.int32)
    best_centroids = np.zeros((K, L), dtype=np.float64)

    for _ in range(n_init):
        centroids = _ksc_plusplus_init(X, K, rng, max_shift=max_shift)
        labels = np.full(N, -1, dtype=np.int32)

        for _it in range(max_iter):
            dists, shifts = align_and_distance_to_centroids(X, centroids, max_shift=max_shift)
            new_labels = np.argmin(dists, axis=1).astype(np.int32)

            if np.array_equal(new_labels, labels):
                break
            labels = new_labels

            for k in range(K):
                members = np.flatnonzero(labels == k)
                if len(members) == 0:
                    # Re-seed empty cluster with farthest sample
                    farthest = int(np.argmax(np.min(dists, axis=1)))
                    centroids[k] = X[farthest]
                    labels[farthest] = k
                else:
                    # Align member series toward centroid k (shift member by -best_shift_of_centroid)
                    aligned_members = np.array([
                        shift_series_1d(X[idx], -int(shifts[idx, k])) for idx in members
                    ])
                    centroids[k] = _spectral_centroid(aligned_members)

        dists, _ = align_and_distance_to_centroids(X, centroids, max_shift=max_shift)
        inertia = float(np.sum(np.min(dists, axis=1) ** 2))
        if inertia < best_inertia:
            best_inertia = inertia
            best_labels = labels.copy()
            best_centroids = centroids.copy()

    return {
        "K": int(K),
        "labels": best_labels,
        "centroids": best_centroids,
        "inertia": round(best_inertia, 4),
    }


def select_and_fit_lifecycle_clusters(
    X: np.ndarray,
    k_candidates: List[int],
    n_init: int = 10,
    max_shift: int = 1,
    random_state: int = 42,
) -> Dict[str, Any]:
    """Evaluate K candidates via Silhouette & Davies-Bouldin and select best model."""
    D = pairwise_sbd_matrix(X, max_shift=max_shift)
    eval_table: List[Dict[str, Any]] = []
    models_by_k: Dict[int, Dict[str, Any]] = {}

    for K in k_candidates:
        if len(X) <= K:
            continue
        res = fit_ksc_single_k(
            X, K=K, n_init=n_init, max_shift=max_shift, random_state=random_state + K
        )
        labels = res["labels"]
        n_unique = len(np.unique(labels))
        if n_unique < 2:
            continue
        sil = float(silhouette_score(D, labels, metric="precomputed"))
        dbi = float(davies_bouldin_score(X, labels))
        min_cluster_pct = float(np.bincount(labels).min() / len(X) * 100.0)

        res["silhouette_score"] = round(sil, 4)
        res["davies_bouldin_index"] = round(dbi, 4)
        res["silhouette_samples"] = silhouette_samples(D, labels, metric="precomputed").astype(np.float32)
        models_by_k[K] = res

        eval_table.append({
            "K": int(K),
            "silhouette_score": round(sil, 4),
            "davies_bouldin_index": round(dbi, 4),
            "inertia": res["inertia"],
            "smallest_cluster_pct": round(min_cluster_pct, 2),
        })

    # Prefer K=4 when K>=4 has non-trivial clusters and competitive silhouette, else max silhouette
    # Specifically: among candidates with smallest_cluster_pct >= 3.0% and K >= 4 (richer taxonomy
    # than trivial binary/ternary spike vs non-spike), pick highest silhouette; fallback to overall best.
    rich_cands = [r for r in eval_table if r["K"] >= 4 and r["smallest_cluster_pct"] >= 3.0]
    if rich_cands:
        # Compare best rich K>=4 against K=3: if K>=4 is within 0.06 silhouette of K=3 (or higher),
        # choose best rich K>=4 for interpretable multi-archetype lifecycle taxonomy; else overall max.
        best_rich = max(rich_cands, key=lambda r: r["silhouette_score"])
        best_overall = max(eval_table, key=lambda r: r["silhouette_score"])
        chosen_k = (
            best_rich["K"]
            if (best_overall["silhouette_score"] - best_rich["silhouette_score"]) <= 0.06
            else best_overall["K"]
        )
    else:
        chosen_k = max(eval_table, key=lambda r: r["silhouette_score"])["K"]

    best_model = models_by_k[chosen_k]
    return {
        "selected_K": int(chosen_k),
        "k_evaluation_table": eval_table,
        "best_model": best_model,
    }
