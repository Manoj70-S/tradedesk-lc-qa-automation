"""Generates Excel (.xlsx) external test-data files with exact Decimal oracles."""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.domain import calculate_lc_fees  # noqa: E402

DATA_DIR = ROOT / "data"


def style_header(ws) -> None:
    fill = PatternFill(start_color="0F2544", end_color="0F2544", fill_type="solid")
    font = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = fill
        cell.font = font
    for col in ws.columns:
        width = max(len(str(c.value or "")) for c in col) + 3
        ws.column_dimensions[col[0].column_letter].width = min(width, 40)


def build_lc_applications_xlsx(swift_fee: Decimal) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "LCApplications"

    headers = [
        "case_id",
        "beneficiary",
        "currency",
        "amount",
        "fx_rate",
        "commission_pct",
        "tolerance_pct",
        "latest_ship_date",
        "expiry_date",
        "pol",
        "pod",
        "hs_code",
        "partial_shipment_allowed",
        "expected_outcome",
        "expected_principal_inr",
        "expected_commission_inr",
        "expected_total_inr",
        "expected_message_key",
    ]
    ws.append(headers)

    raw_cases = [
        ("LCAPP-01", "Global Looms Exports Ltd", "USD", "50000.00", "84.25", "1.50", "5.00", "2027-02-20", "2027-03-20", "INNSA1", "NLRTM", "620520", "false", "SUCCESS", "status_submitted"),
        ("LCAPP-02", "Global Looms Exports Ltd", "EUR", "12345.67", "91.33", "1.25", "0.00", "2027-02-18", "2027-03-18", "INMAA1", "DEHAM", "520811", "true", "SUCCESS", "status_submitted"),
        ("LCAPP-03", "Global Looms Exports Ltd", "INR", "9999999.00", "1.00", "0.50", "0.00", "2027-02-10", "2027-03-10", "INNSA1", "SGSIN", "610910", "false", "SUCCESS", "status_submitted"),
        ("LCAPP-04", "Global Looms Exports Ltd", "INR", "10000000.00", "1.00", "0.50", "0.00", "2027-02-10", "2027-03-10", "INNSA1", "AEJEA", "610910", "false", "SUCCESS", "status_submitted"),
        ("LCAPP-05", "Global Looms Exports Ltd", "INR", "10000001.00", "1.00", "0.50", "0.00", "2027-02-10", "2027-03-10", "INNSA1", "AEJEA", "610910", "false", "ERROR", "credit_limit_error"),
        ("LCAPP-06", "Global Looms Exports Ltd", "USD", "0", "84.00", "1.50", "0.00", "2027-02-10", "2027-03-10", "INNSA1", "USNYC", "620520", "false", "ERROR", "amount_positive_error"),
        ("LCAPP-07", "Global Looms Exports Ltd", "USD", "-500.00", "84.00", "1.50", "0.00", "2027-02-10", "2027-03-10", "INNSA1", "USNYC", "620520", "false", "ERROR", "amount_positive_error"),
        ("LCAPP-08", "Global Looms Exports Ltd", "USD", "ABC123", "84.00", "1.50", "0.00", "2027-02-10", "2027-03-10", "INNSA1", "USNYC", "620520", "false", "ERROR", "amount_numeric_error"),
        ("LCAPP-09", "Global Looms Exports Ltd", "USD", "10000.00", "84.00", "1.50", "0.00", "2027-03-15", "2027-03-01", "INNSA1", "USNYC", "620520", "false", "ERROR", "date_order_error"),
    ]

    for row in raw_cases:
        (
            cid, ben, cur, amt, fx, comm, tol, ship_dt, exp_dt,
            pol, pod, hs, partial, outcome, msg_key
        ) = row
        if outcome == "SUCCESS":
            fees = calculate_lc_fees(Decimal(amt), Decimal(fx), Decimal(comm), swift_fee)
            p_inr, c_inr, t_inr = str(fees.principal_inr), str(fees.commission_inr), str(fees.total_inr)
        else:
            p_inr, c_inr, t_inr = "", "", ""
        ws.append([
            cid, ben, cur, amt, fx, comm, tol, ship_dt, exp_dt,
            pol, pod, hs, partial, outcome, p_inr, c_inr, t_inr, msg_key,
        ])

    style_header(ws)
    out = DATA_DIR / "lc_applications.xlsx"
    wb.save(out)
    print(f"Wrote {out}")


def build_lc_discrepancies_xlsx() -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "LCDiscrepancies"

    headers = [
        "case_id",
        "lc_ref",
        "invoice_amount",
        "bl_ship_date",
        "presentation_date",
        "inv_pol",
        "inv_pod",
        "bl_pol",
        "bl_pod",
        "inv_hs_code",
        "partial_flag",
        "expected_status",
        "expected_flags",
        "linked_bug_id",
    ]
    ws.append(headers)

    rows = [
        ("DISC-01", "LC-SEED-D01", "10000.00", "2027-02-10", "2027-02-20", "INNSA1", "NLRTM", "INNSA1", "NLRTM", "620520", "false", "COMPLIANT", "NONE", ""),
        ("DISC-02", "LC-SEED-D02", "10500.00", "2027-02-10", "2027-02-20", "INNSA1", "NLRTM", "INNSA1", "NLRTM", "620520", "false", "COMPLIANT", "NONE", "TDLC-BUG-1"),
        ("DISC-03", "LC-SEED-D03", "10000.01", "2027-02-10", "2027-02-20", "INNSA1", "NLRTM", "INNSA1", "NLRTM", "620520", "false", "DISCREPANT", "AMOUNT_EXCEEDS_LC", ""),
        ("DISC-04", "LC-SEED-D04", "10000.00", "2027-02-15", "2027-02-25", "INNSA1", "NLRTM", "INNSA1", "NLRTM", "620520", "false", "COMPLIANT", "NONE", ""),
        ("DISC-05", "LC-SEED-D05", "10000.00", "2027-02-16", "2027-02-25", "INNSA1", "NLRTM", "INNSA1", "NLRTM", "620520", "false", "DISCREPANT", "LATE_SHIPMENT", "TDLC-BUG-2"),
        ("DISC-06", "LC-SEED-D06", "10000.00", "2027-02-01", "2027-02-25", "INNSA1", "NLRTM", "INNSA1", "NLRTM", "620520", "false", "DISCREPANT", "STALE_PRESENTATION", ""),
        ("DISC-07", "LC-SEED-D07", "10000.00", "2027-02-10", "2027-02-20", " innsa1 ", " nlrtm ", "INNSA1", "NLRTM", "620520", "false", "COMPLIANT", "NONE", "TDLC-BUG-3"),
        ("DISC-08", "LC-SEED-D08", "10000.00", "2027-02-10", "2027-02-20", "INMAA1", "NLRTM", "INNSA1", "NLRTM", "620520", "false", "DISCREPANT", "PORT_MISMATCH", ""),
        ("DISC-09", "LC-SEED-D09", "10000.00", "2027-02-10", "2027-02-20", "INNSA1", "NLRTM", "INNSA1", "NLRTM", "620590", "true", "DISCREPANT", "HS_CODE_MISMATCH,PARTIAL_SHIPMENT_NOT_ALLOWED", ""),
    ]
    for r in rows:
        ws.append(list(r))

    style_header(ws)
    out = DATA_DIR / "lc_discrepancies.xlsx"
    wb.save(out)
    print(f"Wrote {out}")


def main() -> None:
    cfg = json.loads((DATA_DIR / "config.json").read_text(encoding="utf-8"))
    swift_fee = Decimal(str(cfg["swift_fee_inr"]))
    build_lc_applications_xlsx(swift_fee)
    build_lc_discrepancies_xlsx()


if __name__ == "__main__":
    main()
