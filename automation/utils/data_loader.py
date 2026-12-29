"""External data loaders for JSON, CSV, and Excel (.xlsx) test-data files."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"


def load_json(filename: str) -> dict[str, Any]:
    path = DATA_DIR / filename
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_csv(filename: str) -> list[dict[str, str]]:
    path = DATA_DIR / filename
    with path.open("r", encoding="utf-8", newline="") as fh:
        return [
            {k: (v if v is not None else "") for k, v in row.items()}
            for row in csv.DictReader(fh)
        ]


def load_excel(filename: str, sheet_name: str | None = None) -> list[dict[str, str]]:
    path = DATA_DIR / filename
    wb = load_workbook(path, data_only=True, read_only=True)
    try:
        ws = wb[sheet_name] if sheet_name else wb.active
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return []
        headers = [str(h).strip() for h in rows[0]]
        records: list[dict[str, str]] = []
        for raw_row in rows[1:]:
            if all(cell is None or str(cell).strip() == "" for cell in raw_row):
                continue
            record: dict[str, str] = {}
            for idx, header in enumerate(headers):
                val = raw_row[idx] if idx < len(raw_row) else None
                record[header] = "" if val is None else str(val)
            records.append(record)
        return records
    finally:
        wb.close()


def get_config() -> dict[str, Any]:
    return load_json("config.json")


def get_messages() -> dict[str, str]:
    return load_json("test_messages.json")


def get_user_by_role(role_label: str) -> dict[str, str]:
    for row in load_csv("users.csv"):
        if row.get("seed_account", "").lower() == "true" and row.get("role") == role_label:
            return row
    raise KeyError(f"Seeded user for role not found: {role_label}")


def get_seed_users() -> list[dict[str, str]]:
    return [r for r in load_csv("users.csv") if r.get("seed_account", "").lower() == "true"]


def get_lc_by_ref(lc_ref: str) -> dict[str, str]:
    for row in load_csv("seed_lcs.csv"):
        if row.get("lc_ref") == lc_ref:
            return row
    raise KeyError(f"Seed LC not found: {lc_ref}")
