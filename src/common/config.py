"""Load non-secret settings from config/settings.toml.

Precedence (highest first): CLI flag > environment variable > settings.toml.
"""

import os
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SETTINGS_FILE = REPO_ROOT / "config" / "settings.toml"


def load_settings(path: Path = SETTINGS_FILE) -> dict:
    with path.open("rb") as f:  # tomllib wants bytes
        return tomllib.load(f)


def data_dir(settings: dict) -> Path:
    """DATA_DIR env var wins (same variable download.sh uses), else settings.toml."""
    raw = os.environ.get("DATA_DIR") or settings["data"]["dir"]
    path = Path(raw)
    return path if path.is_absolute() else REPO_ROOT / path


def partition(year: int, month: int) -> str:
    """Hive-style partition folder, month zero-padded: year=2026/month=09."""
    return f"year={year:04d}/month={month:02d}"
