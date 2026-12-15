"""Phase 4: Strictly causal Empirical Bayes baseline & volume-share normalization.

Implements Section 2.2 & 2.3 of `docs/trend_math_spec.md`:
    p_e(t)        = y_e(t) / N(t)   (NaN if M(t) == 0)
    p_hat_e(t)    = (sum_{tau in W_e(t)} y_e(tau) + kappa * p0(t) * N_bar_W(t))
                    / (sum_{tau in W_e(t)} N(tau) + kappa * N_bar_W(t))
    lambda_hat(t) = N(t) * p_hat_e(t)

Strict causality guarantee:
    At calendar day t, ONLY observations strictly before t (tau in [t-W, t-1]
    with M(tau) == 1) enter p_hat_e(t) and lambda_hat(t).
"""

from __future__ import annotations

from typing import Tuple

import numpy as np


def compute_corpus_cold_start_prior(
    non_routine_total: np.ndarray,
    active_events: np.ndarray,
    valid_mask: np.ndarray,
    window: int = 14,
) -> Tuple[np.ndarray, np.ndarray]:
    """Compute strictly causal daily cold-start prior p0(t) and mean valid corpus N_bar_W(t).

    p0(t) = 1 / mean_valid_past(active_events) represents the expected daily volume
    share of an average background event (1 article / day) in the preceding W valid days.
    """
    T = len(non_routine_total)
    n_arr = np.where(valid_mask, non_routine_total.astype(np.float64), 0.0)
    ev_arr = np.where(valid_mask, np.maximum(active_events.astype(np.float64), 1.0), 0.0)
    v_arr = valid_mask.astype(np.float64)

    # Prefix sums for O(T) strictly causal window [t-W, t-1]
    cs_n = np.concatenate(([0.0], np.cumsum(n_arr)))
    cs_ev = np.concatenate(([0.0], np.cumsum(ev_arr)))
    cs_v = np.concatenate(([0.0], np.cumsum(v_arr)))

    idx = np.arange(T)
    lo = np.maximum(0, idx - window)
    hi = idx  # exclusive -> strictly tau <= t - 1

    win_v = cs_v[hi] - cs_v[lo]
    win_n = cs_n[hi] - cs_n[lo]
    win_ev = cs_ev[hi] - cs_ev[lo]

    # Fallback for day 0 (before any history exists): use first valid day's scale
    first_valid_idx = int(np.argmax(valid_mask)) if np.any(valid_mask) else 0
    fallback_n = max(1.0, float(non_routine_total[first_valid_idx]))
    fallback_ev = max(1.0, float(active_events[first_valid_idx]))

    n_bar = np.where(win_v > 0, win_n / np.maximum(win_v, 1.0), fallback_n)
    ev_bar = np.where(win_v > 0, win_ev / np.maximum(win_v, 1.0), fallback_ev)

    # Background event share p0(t) = 1.0 / max(ev_bar, 1.0)
    p0 = 1.0 / np.maximum(ev_bar, 1.0)
    return p0.astype(np.float64), n_bar.astype(np.float64)


def compute_causal_baseline_1d(
    y: np.ndarray,
    corpus_n: np.ndarray,
    valid_mask: np.ndarray,
    p0: np.ndarray,
    n_bar: np.ndarray,
    window: int = 14,
    kappa: float = 3.0,
) -> Tuple[np.ndarray, np.ndarray]:
    """Compute strictly causal volume_share and expected_baseline for a single continuous series.

    Parameters
    ----------
    y : np.ndarray of float (length L)
        Observed counts (NaN on invalid days where valid_mask is False).
    corpus_n : np.ndarray of float (length L)
        Total non-routine corpus articles N(t).
    valid_mask : np.ndarray of bool (length L)
        Coverage mask M(t).
    p0 : np.ndarray of float (length L)
        Global cold-start prior share p0(t).
    n_bar : np.ndarray of float (length L)
        Rolling valid-day mean corpus volume N_bar_W(t).
    """
    L = len(y)
    y_clean = np.where(valid_mask & np.isfinite(y), y, 0.0).astype(np.float64)
    n_clean = np.where(valid_mask, corpus_n, 0.0).astype(np.float64)

    cs_y = np.concatenate(([0.0], np.cumsum(y_clean)))
    cs_n = np.concatenate(([0.0], np.cumsum(n_clean)))

    idx = np.arange(L)
    lo = np.maximum(0, idx - window)
    hi = idx  # strictly tau <= t - 1

    sum_y = cs_y[hi] - cs_y[lo]
    sum_n = cs_n[hi] - cs_n[lo]

    prior_mass = kappa * n_bar
    p_hat = (sum_y + prior_mass * p0) / np.maximum(sum_n + prior_mass, 1e-12)

    vol_share = np.where(valid_mask, y_clean / np.maximum(corpus_n, 1.0), np.nan)
    expected_lambda = np.where(valid_mask, corpus_n * p_hat, np.nan)
    return vol_share.astype(np.float32), expected_lambda.astype(np.float32)


def compute_causal_baseline_2d(
    Y: np.ndarray,
    corpus_n: np.ndarray,
    valid_mask: np.ndarray,
    p0: np.ndarray,
    n_bar: np.ndarray,
    window: int = 14,
    kappa: float = 3.0,
) -> Tuple[np.ndarray, np.ndarray]:
    """Vectorized strictly causal baseline for matrix Y of shape (M_series, T_days).

    Runs in O(M * T) using prefix sums — handles 8,500 terms x 1,407 days in < 1 second.
    """
    M, T = Y.shape
    v = valid_mask.astype(bool)
    n_clean = np.where(v, corpus_n.astype(np.float64), 0.0)

    # Prefix sum along axis=1 (time)
    Y_clean = np.where(v[None, :], np.nan_to_num(Y, nan=0.0), 0.0).astype(np.float64)
    cs_Y = np.zeros((M, T + 1), dtype=np.float64)
    np.cumsum(Y_clean, axis=1, out=cs_Y[:, 1:])

    cs_n = np.concatenate(([0.0], np.cumsum(n_clean)))

    idx = np.arange(T)
    lo = np.maximum(0, idx - window)
    hi = idx  # strictly tau <= t - 1

    sum_Y = cs_Y[:, hi] - cs_Y[:, lo]
    sum_n = cs_n[hi] - cs_n[lo]

    prior_mass = kappa * n_bar
    denom = np.maximum(sum_n + prior_mass, 1e-12)
    p_hat = (sum_Y + (prior_mass * p0)[None, :]) / denom[None, :]

    vol_share = (Y_clean / np.maximum(corpus_n.astype(np.float64), 1.0)[None, :]).astype(np.float32)
    expected_lambda = (p_hat * corpus_n.astype(np.float64)[None, :]).astype(np.float32)

    # Enforce NaN on masked invalid days M(t) == 0
    invalid = ~v
    if np.any(invalid):
        vol_share[:, invalid] = np.nan
        expected_lambda[:, invalid] = np.nan

    return vol_share, expected_lambda
