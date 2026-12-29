"""SQLite persistence layer with immutable audit-log triggers and external seed loading."""

from __future__ import annotations

import csv
import sqlite3
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from werkzeug.security import generate_password_hash

from app.config import DB_PATH, SEED_LCS_CSV_PATH, USERS_CSV_PATH, get_config
from app.domain import calculate_lc_fees

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    role TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    company TEXT NOT NULL,
    mobile TEXT NOT NULL,
    credit_limit_inr TEXT NOT NULL DEFAULT '0.00',
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    is_locked INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS lcs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lc_ref TEXT NOT NULL UNIQUE,
    applicant_email TEXT NOT NULL,
    applicant_company TEXT NOT NULL,
    beneficiary_company TEXT NOT NULL,
    currency TEXT NOT NULL,
    amount TEXT NOT NULL,
    fx_rate TEXT NOT NULL,
    commission_pct TEXT NOT NULL,
    tolerance_pct TEXT NOT NULL,
    principal_inr TEXT NOT NULL,
    commission_inr TEXT NOT NULL,
    swift_fee_inr TEXT NOT NULL,
    total_inr TEXT NOT NULL,
    latest_ship_date TEXT NOT NULL,
    expiry_date TEXT NOT NULL,
    pol TEXT NOT NULL,
    pod TEXT NOT NULL,
    hs_code TEXT NOT NULL,
    partial_shipment_allowed INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    remarks TEXT NOT NULL DEFAULT '',
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS presentations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lc_id INTEGER NOT NULL,
    lc_ref TEXT NOT NULL,
    presented_by TEXT NOT NULL,
    invoice_amount TEXT NOT NULL,
    bl_ship_date TEXT NOT NULL,
    presentation_date TEXT NOT NULL,
    inv_pol TEXT NOT NULL,
    inv_pod TEXT NOT NULL,
    bl_pol TEXT NOT NULL,
    bl_pod TEXT NOT NULL,
    inv_hs_code TEXT NOT NULL,
    partial_flag INTEGER NOT NULL DEFAULT 0,
    discrepancy_flags TEXT NOT NULL,
    outcome_status TEXT NOT NULL,
    created_at_utc TEXT NOT NULL,
    FOREIGN KEY (lc_id) REFERENCES lcs(id)
);

CREATE TABLE IF NOT EXISTS amendments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lc_id INTEGER NOT NULL,
    lc_ref TEXT NOT NULL,
    field_name TEXT NOT NULL,
    old_value TEXT NOT NULL,
    new_value TEXT NOT NULL,
    requested_by TEXT NOT NULL,
    status TEXT NOT NULL,
    remarks TEXT NOT NULL DEFAULT '',
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL,
    FOREIGN KEY (lc_id) REFERENCES lcs(id)
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lc_ref TEXT NOT NULL,
    actor_email TEXT NOT NULL,
    actor_role TEXT NOT NULL,
    action TEXT NOT NULL,
    old_value TEXT NOT NULL,
    new_value TEXT NOT NULL,
    remarks TEXT NOT NULL DEFAULT '',
    created_at_utc TEXT NOT NULL
);

CREATE TRIGGER IF NOT EXISTS trg_audit_no_update
BEFORE UPDATE ON audit_logs
BEGIN
    SELECT RAISE(ABORT, 'Audit log records are immutable and cannot be updated');
END;

CREATE TRIGGER IF NOT EXISTS trg_audit_no_delete
BEFORE DELETE ON audit_logs
BEGIN
    SELECT RAISE(ABORT, 'Audit log records are immutable and cannot be deleted');
END;
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def log_audit(
    conn: sqlite3.Connection,
    *,
    lc_ref: str,
    actor_email: str,
    actor_role: str,
    action: str,
    old_value: str,
    new_value: str,
    remarks: str = "",
) -> None:
    conn.execute(
        """
        INSERT INTO audit_logs (lc_ref, actor_email, actor_role, action, old_value, new_value, remarks, created_at_utc)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (lc_ref, actor_email, actor_role, action, old_value, new_value, remarks, utc_now()),
    )


def init_db(db_path: Path = DB_PATH, reset: bool = False) -> None:
    """Initialize schema and seed users + baseline LCs from external CSV files."""
    if reset and db_path.exists():
        db_path.unlink()

    db_path.parent.mkdir(parents=True, exist_ok=True)
    cfg = get_config()
    swift_fee = Decimal(str(cfg["swift_fee_inr"]))

    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        _seed_users(conn)
        _seed_lcs(conn, swift_fee)
        conn.commit()
    finally:
        conn.close()


def _seed_users(conn: sqlite3.Connection) -> None:
    with USERS_CSV_PATH.open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            if row.get("seed_account", "true").strip().lower() != "true":
                continue
            email = row["email"].strip().lower()
            existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
            if existing:
                continue
            conn.execute(
                """
                INSERT INTO users (role, email, password_hash, company, mobile, credit_limit_inr)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    row["role"].strip(),
                    email,
                    generate_password_hash(row["password"]),
                    row["company"].strip(),
                    row["mobile"].strip(),
                    str(Decimal(str(row["credit_limit_inr"])).quantize(Decimal("0.01"))),
                ),
            )


def _seed_lcs(conn: sqlite3.Connection, swift_fee: Decimal) -> None:
    if not SEED_LCS_CSV_PATH.exists():
        return
    with SEED_LCS_CSV_PATH.open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            lc_ref = row["lc_ref"].strip()
            existing = conn.execute("SELECT id FROM lcs WHERE lc_ref = ?", (lc_ref,)).fetchone()
            if existing:
                continue
            amount = Decimal(row["amount"])
            fx_rate = Decimal(row["fx_rate"])
            commission_pct = Decimal(row["commission_pct"])
            tolerance_pct = Decimal(row["tolerance_pct"])
            fees = calculate_lc_fees(amount, fx_rate, commission_pct, swift_fee)
            now = utc_now()
            partial_allowed = 1 if row["partial_shipment_allowed"].strip().lower() == "true" else 0
            conn.execute(
                """
                INSERT INTO lcs (
                    lc_ref, applicant_email, applicant_company, beneficiary_company,
                    currency, amount, fx_rate, commission_pct, tolerance_pct,
                    principal_inr, commission_inr, swift_fee_inr, total_inr,
                    latest_ship_date, expiry_date, pol, pod, hs_code,
                    partial_shipment_allowed, status, version, remarks,
                    created_at_utc, updated_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    lc_ref,
                    row["applicant_email"].strip().lower(),
                    row["applicant_company"].strip(),
                    row["beneficiary_company"].strip(),
                    row["currency"].strip().upper(),
                    str(amount.quantize(Decimal("0.01"))),
                    str(fx_rate),
                    str(commission_pct.quantize(Decimal("0.01"))),
                    str(tolerance_pct.quantize(Decimal("0.01"))),
                    str(fees.principal_inr),
                    str(fees.commission_inr),
                    str(fees.swift_fee_inr),
                    str(fees.total_inr),
                    row["latest_ship_date"].strip(),
                    row["expiry_date"].strip(),
                    row["pol"].strip().upper(),
                    row["pod"].strip().upper(),
                    row["hs_code"].strip(),
                    partial_allowed,
                    row["status"].strip().upper(),
                    int(row.get("version", "1")),
                    row.get("remarks", "").strip(),
                    now,
                    now,
                ),
            )
            log_audit(
                conn,
                lc_ref=lc_ref,
                actor_email=row["applicant_email"].strip().lower(),
                actor_role="System Seed",
                action="SEED_LC",
                old_value="-",
                new_value=f"status={row['status'].strip().upper()};amount={amount} {row['currency'].strip().upper()};version=1",
                remarks="Seeded from external seed_lcs.csv",
            )


def generate_next_lc_ref(conn: sqlite3.Connection) -> str:
    row = conn.execute("SELECT COUNT(*) AS cnt FROM lcs").fetchone()
    seq = int(row["cnt"]) + 1
    while True:
        candidate = f"LC-2026-{seq:04d}"
        exists = conn.execute("SELECT 1 FROM lcs WHERE lc_ref = ?", (candidate,)).fetchone()
        if not exists:
            return candidate
        seq += 1


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {k: row[k] for k in row.keys()}
