"""Phase 5: Poisson Expectation-Based Surprise Detector.

References:
  - Fung et al. (2005), "Parameter Free Bursty Events Detection in Text Streams", VLDB.
  - Neill (2009), "Expectation-based scan statistics for monitoring spatial time series data",
    International Journal of Forecasting, doi:10.1016/j.ijforecast.2008.12.002.

Computes exact right-tail Poisson surprise:
    S_Pois(e, t) = -log10 P(Y >= y_e(t) | Y ~ Poisson(max(lambda_hat_e(t), lambda_min)))
with exact asymptomatic log-PMF fallback for extreme spikes (p < 1e-250) so overflow/inf never occurs.
"""

from __future__ import annotations

import numpy as np
from scipy.special import gammainc, gammaln

LN10 = np.log(10.0)


def poisson_surprise_score(
    y: np.ndarray,
    expected_lambda: np.ndarray,
    valid_mask: np.ndarray,
    min_expected_lambda: float = 0.05,
) -> np.ndarray:
    """Compute -log10(right-tail Poisson p-value) elementwise for 1D or 2D arrays.

    Returns
    -------
    surprise : np.ndarray (float32, same shape as y)
        NaN where valid_mask is False; 0.0 where y <= 0; positive score where y >= 1.
    """
    orig_shape = y.shape
    y_flat = np.asarray(y, dtype=np.float64).ravel()
    lam_flat = np.asarray(expected_lambda, dtype=np.float64).ravel()
    v_flat = np.asarray(valid_mask, dtype=bool).ravel()

    out = np.full(y_flat.shape, np.nan, dtype=np.float64)
    pos_mask = v_flat & np.isfinite(y_flat) & (y_flat >= 1.0)
    zero_mask = v_flat & np.isfinite(y_flat) & (y_flat < 1.0)
    out[zero_mask] = 0.0

    if np.any(pos_mask):
        yk = np.round(y_flat[pos_mask])
        lam = np.maximum(lam_flat[pos_mask], float(min_expected_lambda))

        # Regularized lower incomplete gamma P(k, lam) == P(Y >= k | Y ~ Poisson(lam)) for integer k >= 1
        pval = gammainc(yk, lam)

        # Safe regime vs extreme underflow regime (pval < 1e-250)
        safe = pval > 1e-250
        scores = np.empty_like(yk, dtype=np.float64)
        scores[safe] = -np.log10(pval[safe])

        if np.any(~safe):
            yu = yk[~safe]
            lu = lam[~safe]
            # Upper tail sum is tightly lower-bounded by its leading term PMF(yu; lu)
            # Add geometric series correction 1 / (1 - lu / (yu + 1)) when yu > lu
            ratio = np.minimum(lu / (yu + 1.0), 0.99)
            log_tail = yu * np.log(lu) - lu - gammaln(yu + 1.0) - np.log(1.0 - ratio)
            scores[~safe] = np.maximum(0.0, -log_tail / LN10)

        out[pos_mask] = np.maximum(0.0, scores)

    return out.astype(np.float32).reshape(orig_shape)
