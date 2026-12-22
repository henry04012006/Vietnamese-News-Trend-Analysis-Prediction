"""Phase 5: Canonical Mathematical Trend Definition (Single Source of Truth).

Implements Section 2.5 of `docs/trend_math_spec.md` & `configs/trend_detection.yaml`:
A valid day t (M(t) == 1) of object e is a confirmed Burst Day (`is_burst_day = True`) iff:
  1. Statistical surprise & state dynamics:
        S_Pois(e, t) >= -log10(alpha)   AND   kleinberg_state(e, t) == 1
  2. Relative lift amplitude:
        Lift_e(t) = y_e(t) / max(lambda_hat_e(t), min_expected_lambda) >= min_lift_ratio
  3. Minimum editorial support & multi-source filter:
        y_e(t) >= min_daily_articles
        AND (cumulative_sources >= min_event_sources for events,
             or source_count >= min_event_sources for terms on peak/episode)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

import numpy as np


@dataclass(frozen=True)
class TrendDefinitionParams:
    alpha: float = 0.001
    min_expected_lambda: float = 0.05
    detector: str = "poisson"  # "poisson" (canonical) or "negbin" (NB2)
    negbin_dispersion_alpha: float = 0.1601
    kleinberg_s: float = 2.5
    kleinberg_gamma: float = 1.0
    zscore_window: int = 14
    zscore_threshold: float = 3.0
    mad_scale: float = 1.4826
    eps: float = 1e-6
    min_lift_ratio: float = 2.5
    min_daily_articles: int = 3
    min_daily_volume_share: float = 0.0075
    min_event_sources: int = 2
    max_bridge_gap_days: int = 1

    @property
    def surprise_threshold(self) -> float:
        return float(-np.log10(self.alpha))

    @classmethod
    def from_yaml_dict(cls, cfg: Dict[str, Any]) -> "TrendDefinitionParams":
        ps = cfg.get("poisson_surprise", {})
        nb = cfg.get("negbin_surprise", {})
        kl = cfg.get("kleinberg", {})
        rz = cfg.get("robust_zscore", {})
        tc = cfg.get("trend_criteria", {})
        use_nb = bool(nb.get("enabled_as_primary", False))
        return cls(
            alpha=float(nb.get("alpha", ps.get("alpha", 0.001)) if use_nb else ps.get("alpha", 0.001)),
            min_expected_lambda=float(
                nb.get("min_expected_lambda", ps.get("min_expected_lambda", 0.05))
                if use_nb
                else ps.get("min_expected_lambda", 0.05)
            ),
            detector="negbin" if use_nb else "poisson",
            negbin_dispersion_alpha=float(nb.get("dispersion_alpha", 0.1601)),
            kleinberg_s=float(kl.get("s", 2.5)),
            kleinberg_gamma=float(kl.get("gamma", 1.0)),
            zscore_window=int(rz.get("window_days", 14)),
            zscore_threshold=float(rz.get("threshold", 3.0)),
            mad_scale=float(rz.get("mad_scale", 1.4826)),
            eps=float(rz.get("eps", 1e-6)),
            min_lift_ratio=float(tc.get("min_lift_ratio", 2.5)),
            min_daily_articles=int(tc.get("min_daily_articles", 3)),
            min_daily_volume_share=float(tc.get("min_daily_volume_share", 0.0075)),
            min_event_sources=int(tc.get("min_event_sources", 2)),
            max_bridge_gap_days=int(tc.get("max_bridge_gap_days", 1)),
        )


def compute_lift_ratio(
    y: np.ndarray,
    expected_lambda: np.ndarray,
    valid_mask: np.ndarray,
    min_expected_lambda: float = 0.05,
) -> np.ndarray:
    """Compute relative lift y_e(t) / max(lambda_hat_e(t), min_expected_lambda)."""
    v = np.asarray(valid_mask, dtype=bool)
    denom = np.maximum(np.nan_to_num(expected_lambda, nan=min_expected_lambda), min_expected_lambda)
    lift = np.where(v, np.nan_to_num(y, nan=0.0) / denom, np.nan)
    return lift.astype(np.float32)


def evaluate_burst_day_criteria(
    y: np.ndarray,
    vol_share: np.ndarray,
    lift_ratio: np.ndarray,
    surprise_score: np.ndarray,
    kleinberg_state: np.ndarray,
    sources_reached: np.ndarray,
    valid_mask: np.ndarray,
    params: TrendDefinitionParams,
    *,
    omit_gate: str | None = None,
) -> np.ndarray:
    """Apply the 3 simultaneous mathematical criteria for `is_burst_day`."""
    v = np.asarray(valid_mask, dtype=bool)
    y_val = np.nan_to_num(y, nan=0.0)
    vs_val = np.nan_to_num(vol_share, nan=0.0)
    lift_val = np.nan_to_num(lift_ratio, nan=0.0)
    surp_val = np.nan_to_num(surprise_score, nan=0.0)
    src_val = np.nan_to_num(sources_reached, nan=0.0)

    if omit_gate is not None and omit_gate not in {
        "poisson", "negbin", "surprise", "kleinberg", "lift", "volume_share", "multisource"
    }:
        raise ValueError(f"Unknown burst gate: {omit_gate}")

    is_burst = (
        v
        & (True if omit_gate in {"poisson", "negbin", "surprise"} else surp_val >= params.surprise_threshold)
        & (True if omit_gate == "kleinberg" else kleinberg_state == 1)
        & (True if omit_gate == "lift" else lift_val >= params.min_lift_ratio)
        & (y_val >= params.min_daily_articles)
        & (True if omit_gate == "volume_share" else vs_val >= params.min_daily_volume_share)
        & (True if omit_gate == "multisource" else src_val >= params.min_event_sources)
    )
    return is_burst.astype(bool)
