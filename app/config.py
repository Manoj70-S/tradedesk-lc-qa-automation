"""Loads runtime configuration and seed paths from external data/ files."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
CONFIG_PATH = DATA_DIR / "config.json"
MESSAGES_PATH = DATA_DIR / "test_messages.json"
USERS_CSV_PATH = DATA_DIR / "users.csv"
SEED_LCS_CSV_PATH = DATA_DIR / "seed_lcs.csv"
DB_PATH = Path(os.environ.get("TRADEDESK_DB_PATH", str(PROJECT_ROOT / "app" / "tradedesk.db")))


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def get_config() -> dict[str, Any]:
    return load_json(CONFIG_PATH)


def get_messages() -> dict[str, str]:
    return load_json(MESSAGES_PATH)
