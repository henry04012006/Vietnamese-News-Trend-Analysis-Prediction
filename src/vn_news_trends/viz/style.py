"""Shared publication-grade Matplotlib styling (Okabe-Ito colorblind-safe palette)."""

from __future__ import annotations

import os

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl_cache")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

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

SOURCE_COLORS = {
    "Thanh Niên": "#0072B2",
    "Tuổi Trẻ": "#009E73",
    "VietnamNet": "#E69F00",
}


def apply_pub_style() -> None:
    """Apply clean, consistent publication styling for report figures."""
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
