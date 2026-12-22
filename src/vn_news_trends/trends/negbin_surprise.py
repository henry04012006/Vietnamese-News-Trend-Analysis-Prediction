"""Phase 5: Overdispersion-Aware Negative Binomial (NB2) Surprise Detector.

Extends the Poisson expectation-based surprise detector (`poisson_surprise.py`)
to allow extra-Poisson variance in daily news counts:
    Y_o(t) ~ NB2(mu = lambda_o(t), alpha_disp)
    Var(Y_o(t)) = mu + alpha_disp * mu^2
equivalently parameterized by size r = 1 / alpha_disp and p = r / (r + mu).

Computes exact right-tail Negative Binomial surprise:
    S_NB(o, t) = -log10 P(Y >= y_o(t) | Y ~ NB2(max(lambda_hat_o(t), lambda_min), alpha_disp))
with an asymptotic log-PMF fallback for extreme spikes (p < 1e-250) so overflow/inf never occurs.

References:
  - Hilbe, J. M. (2011), "Negative Binomial Regression", 2nd ed., Cambridge University Press.
  - Neill, D. B. (2009), "Expectation-based scan statistics for monitoring spatial time series data",
    International Journal of Forecasting, doi:10.1016/j.ijforecast.2008.12.002.
"""

from __future__ import annotations

from typing import Dict

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import gammaln
from scipy.stats import nbinom

from vn_news_trends.trends.poisson_surprise import poisson_surprise_score

LN10 = np.log(10.0)


def negbin_surprise_score(
    y: np.ndarray,
    expected_lambda: np.ndarray,
    valid_mask: np.ndarray,
    dispersion_alpha: float = 0.1601,
    min_expected_lambda: float = 0.05,
) -> np.ndarray:
    """Compute -log10(right-tail NB2 p-value) elementwise for 1D or 2D arrays.

    When `dispersion_alpha <= 0.0`, reduces identically to `poisson_surprise_score`.

    Returns
    -------
    surprise : np.ndarray (float32, same shape as y)
        NaN where valid_mask is False; 0.0 where y <= 0; non-negative score where y >= 1.
    """
    if dispersion_alpha <= 0.0:
        return poisson_surprise_score(
            y=y,
            expected_lambda=expected_lambda,
            valid_mask=valid_mask,
            min_expected_lambda=min_expected_lambda,
        )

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
        r = 1.0 / float(dispersion_alpha)
        p = r / (r + lam)

        # P(Y >= k) = sf(k - 1; r, p) for integer k >= 1
        pval = nbinom.sf(yk - 1.0, r, p)

        safe = pval > 1e-250
        scores = np.empty_like(yk, dtype=np.float64)
        scores[safe] = -np.log10(pval[safe])

        if np.any(~safe):
            yu = yk[~safe]
            pu = p[~safe]
            qu = 1.0 - pu
            log_pmf = (
                gammaln(yu + r)
                - gammaln(r)
                - gammaln(yu + 1.0)
                + r * np.log(pu)
                + yu * np.log(qu)
            )
            # Upper tail ratio for NB2: P(Y=y+1)/P(Y=y) = ((y+r)/(y+1)) * (1-p)
            ratio = np.minimum(((yu + r) / (yu + 1.0)) * qu, 0.99)
            log_tail = log_pmf - np.log(1.0 - ratio)
            scores[~safe] = np.maximum(0.0, -log_tail / LN10)

        out[pos_mask] = np.maximum(0.0, scores)

    return out.astype(np.float32).reshape(orig_shape)


def fit_nb2_dispersion(
    y: np.ndarray,
    expected_lambda: np.ndarray,
    valid_mask: np.ndarray,
    min_expected_lambda: float = 0.05,
) -> Dict[str, float]:
    """Estimate global NB2 dispersion alpha = 1/r holding expected_lambda fixed.

    Returns both maximum-likelihood (`alpha_mle`, `r_mle`) and method-of-moments
    (`alpha_mom`, `r_mom`) estimates alongside the likelihood-ratio statistic
    `lrt_stat_2dll = 2 * (ll_NB2 - ll_Poisson)`.
    """
    y_flat = np.asarray(y, dtype=np.float64).ravel()
    lam_flat = np.asarray(expected_lambda, dtype=np.float64).ravel()
    v_flat = np.asarray(valid_mask, dtype=bool).ravel() & np.isfinite(y_flat) & np.isfinite(lam_flat)

    yv = y_flat[v_flat]
    mu = np.maximum(lam_flat[v_flat], float(min_expected_lambda))
    gammaln_y1 = gammaln(yv + 1.0)
    pois_nll = float(-np.sum(yv * np.log(mu) - mu - gammaln_y1))

    def nll(log_alpha: float) -> float:
        alpha = np.exp(log_alpha)
        r = 1.0 / alpha
        ll = (
            gammaln(yv + r)
            - gammaln(r)
            - gammaln_y1
            + r * np.log(r / (r + mu))
            + yv * np.log(mu / (r + mu))
        )
        return float(-np.sum(ll))

    res = minimize_scalar(nll, bounds=(-6.0, 3.0), method="bounded")
    alpha_mle = float(np.exp(res.x))
    nb_nll = float(res.fun)
    alpha_mom = float(np.sum((yv - mu) ** 2 - mu) / np.sum(mu ** 2))
    pearson_phi = float(np.mean(((yv - mu) ** 2) / mu))

    return {
        "n_rows": int(len(yv)),
        "mean_y": float(np.mean(yv)),
        "mean_mu": float(np.mean(mu)),
        "alpha_mle": alpha_mle,
        "r_mle": float(1.0 / alpha_mle),
        "alpha_mom": alpha_mom,
        "r_mom": float(1.0 / alpha_mom) if alpha_mom > 0 else float("inf"),
        "pearson_phi": pearson_phi,
        "poisson_nll": pois_nll,
        "nb_nll": nb_nll,
        "lrt_stat_2dll": float(2.0 * (pois_nll - nb_nll)),
    }
