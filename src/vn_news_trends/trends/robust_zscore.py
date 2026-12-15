"""Phase 5: Causal Robust MAD Z-Score Detector on Log Volume Share.

Reference:
  - Leys et al. (2013), "Detecting outliers: Do not use standard deviation around
    the mean, use absolute deviation around the median", Journal of Experimental
    Social Psychology, 49(4), 764-766, doi:10.1016/j.jesp.2013.03.013.

Computes strictly causal robust Z-score over past valid window W(t) = [t-W, t-1]:
    x_e(tau)   = ln(p_e(tau) + eps)
    Z_rob(e,t) = (x_e(t) - median(x_W)) / (1.4826 * MAD(x_W) + delta)

For cold-start event windows with fewer than W observed valid history days, pads the
unobserved pre-birth slots in [t-W, t-1] with ln(p0(t) + eps) (corpus background prior).
"""

from __future__ import annotations

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view


def causal_robust_zscore_1d(
    vol_share: np.ndarray,
    valid_mask: np.ndarray,
    p0_prior: np.ndarray,
    window: int = 14,
    mad_scale: float = 1.4826,
    eps: float = 1e-6,
    scale_floor: float = 0.25,
) -> np.ndarray:
    """Compute strictly causal Robust MAD Z-score on a 1D continuous series."""
    L = len(vol_share)
    if L == 0:
        return np.zeros(0, dtype=np.float32)

    v = np.asarray(valid_mask, dtype=bool)
    x = np.log(np.maximum(np.nan_to_num(vol_share, nan=0.0), 0.0) + eps)
    x_prior = np.log(np.maximum(p0_prior, 0.0) + eps)

    # Replace invalid days in history with prior so sliding window stays clean
    x_hist = np.where(v, x, x_prior)
    pad_vals = np.full(window, x_prior[0], dtype=np.float64)
    # Shift by 1: for index t, history window is padded[t : t + window] -> strictly < t!
    padded = np.concatenate([pad_vals, x_hist[:-1]]) if L > 1 else pad_vals.copy()
    win = sliding_window_view(padded, window_shape=window)[:L]  # shape (L, window)

    med = np.median(win, axis=1)
    mad = np.median(np.abs(win - med[:, None]), axis=1)
    denom = mad_scale * mad + scale_floor
    z = (x - med) / denom
    z = np.where(v, z, np.nan)
    return z.astype(np.float32)


def causal_robust_zscore_2d(
    vol_share: np.ndarray,
    valid_mask: np.ndarray,
    p0_prior: np.ndarray,
    window: int = 14,
    mad_scale: float = 1.4826,
    eps: float = 1e-6,
    scale_floor: float = 0.25,
) -> np.ndarray:
    """Vectorized strictly causal Robust MAD Z-score on (M, T) matrix."""
    M, T = vol_share.shape
    v = np.asarray(valid_mask, dtype=bool)
    X = np.log(np.maximum(np.nan_to_num(vol_share, nan=0.0), 0.0) + eps).astype(np.float32)
    x_prior = np.log(np.maximum(p0_prior, 0.0) + eps).astype(np.float32)

    X_hist = np.where(v[None, :], X, x_prior[None, :])
    pad_block = np.full((M, window), x_prior[0], dtype=np.float32)
    padded = np.concatenate([pad_block, X_hist[:, :-1]], axis=1) if T > 1 else pad_block

    # Process in chunks of 1,000 rows to keep peak RAM < 100 MB
    Z = np.empty((M, T), dtype=np.float32)
    chunk_size = 1000
    for start in range(0, M, chunk_size):
        end = min(start + chunk_size, M)
        w_chunk = sliding_window_view(padded[start:end], window_shape=window, axis=1)[:, :T, :]
        med = np.median(w_chunk, axis=2)
        mad = np.median(np.abs(w_chunk - med[:, :, None]), axis=2)
        z_chunk = (X[start:end] - med) / (mad_scale * mad + scale_floor)
        Z[start:end] = z_chunk

    if np.any(~v):
        Z[:, ~v] = np.nan
    return Z
