"""Central configuration loader for configs/*.yaml."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIGS_DIR = PROJECT_ROOT / "configs"


def load_yaml_config(name: str) -> Dict[str, Any]:
    """Load a YAML config file from `configs/{name}.yaml`."""
    fname = name if name.endswith(".yaml") else f"{name}.yaml"
    cfg_path = CONFIGS_DIR / fname
    if not cfg_path.exists():
        raise FileNotFoundError(f"Config file not found: {cfg_path}")
    with open(cfg_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def get_paths() -> Dict[str, Path]:
    """Return all configured data and report paths resolved relative to PROJECT_ROOT."""
    raw = load_yaml_config("paths")
    resolved: Dict[str, Path] = {}
    for section in ("data", "reports"):
        for key, rel in (raw.get(section) or {}).items():
            resolved[key] = PROJECT_ROOT / rel
    return resolved


def ensure_parent_dir(path: Path) -> Path:
    """Ensure parent directory exists before writing a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    return path
