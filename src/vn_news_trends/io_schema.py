"""Parquet I/O helpers with explicit Data Contract schema validation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List

import pandas as pd

from vn_news_trends.config import ensure_parent_dir


def validate_columns(df: pd.DataFrame, required: Iterable[str], name: str) -> None:
    """Raise ValueError if any required column is missing from DataFrame."""
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(f"[{name}] Missing required columns: {missing}")


def write_parquet_checked(
    df: pd.DataFrame,
    path: Path,
    required_columns: List[str],
    primary_key: List[str] | None = None,
    name: str = "dataset",
) -> Path:
    """Validate schema & optional primary key uniqueness, then save Parquet."""
    validate_columns(df, required_columns, name)
    if primary_key:
        dups = int(df.duplicated(subset=primary_key).sum())
        if dups > 0:
            raise ValueError(f"[{name}] Found {dups} duplicate rows on key {primary_key}")
    ensure_parent_dir(path)
    df.to_parquet(path, index=False, compression="snappy")
    return path


def write_json(payload: Dict[str, Any], path: Path) -> Path:
    """Write formatted UTF-8 JSON."""
    ensure_parent_dir(path)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    return path
