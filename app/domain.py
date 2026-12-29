"""Pure domain logic for UCP 600 Letter of Credit calculations, RBAC, and validation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Iterable

TWO_DP = Decimal("0.01")

ROLE_IMPORTER = "Importer"
ROLE_EXPORTER = "Exporter"
ROLE_OFFICER = "Trade Officer"
ROLE_MANAGER = "Bank Manager"

STATUS_SUBMITTED = "SUBMITTED"
STATUS_OFFICER_REVIEWED = "OFFICER_REVIEWED"
STATUS_ISSUED = "ISSUED"
STATUS_REJECTED = "REJECTED"
STATUS_COMPLIANT = "COMPLIANT"
STATUS_DISCREPANT = "DISCREPANT"

AMEND_PENDING_EXPORTER = "PENDING_EXPORTER"
AMEND_PENDING_BANK = "PENDING_BANK"
AMEND_APPROVED = "APPROVED"
AMEND_REJECTED = "REJECTED"

ALLOWED_CURRENCIES = ("USD", "EUR", "INR")
AMENDABLE_FIELDS = ("amount", "expiry_date", "latest_ship_date")

# Explicit RBAC permission matrix
PERMISSION_CREATE_LC = {ROLE_IMPORTER}
PERMISSION_OFFICER_REVIEW = {ROLE_OFFICER}
PERMISSION_BANK_APPROVE = {ROLE_MANAGER}
PERMISSION_PRESENT_DOCS = {ROLE_EXPORTER}
PERMISSION_REQUEST_AMENDMENT = {ROLE_IMPORTER}
PERMISSION_ACCEPT_AMENDMENT = {ROLE_EXPORTER}
PERMISSION_APPROVE_AMENDMENT = {ROLE_MANAGER}
PERMISSION_VIEW_ALL_LCS = {ROLE_OFFICER, ROLE_MANAGER}


def q2(value: Decimal | str | int | float) -> Decimal:
    """Round a numeric value to 2 decimal places using banker-safe ROUND_HALF_UP."""
    return Decimal(str(value)).quantize(TWO_DP, rounding=ROUND_HALF_UP)


def parse_decimal(raw: str | int | float | Decimal, field_label: str) -> Decimal:
    text = str(raw).strip()
    if not text:
        raise ValueError(f"{field_label} is required")
    try:
        return Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"{field_label} must be a valid number") from exc


def parse_iso_date(raw: str, field_label: str) -> date:
    text = str(raw).strip()
    if not text:
        raise ValueError(f"{field_label} is required")
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(f"{field_label} must be in YYYY-MM-DD format") from exc


@dataclass(frozen=True)
class FeeBreakdown:
    principal_inr: Decimal
    commission_inr: Decimal
    swift_fee_inr: Decimal
    total_inr: Decimal


def calculate_lc_fees(
    amount: Decimal,
    fx_rate: Decimal,
    commission_pct: Decimal,
    swift_fee_inr: Decimal,
) -> FeeBreakdown:
    """Compute exact INR conversion, bank commission, SWIFT fee, and total."""
    principal_inr = q2(amount * fx_rate)
    commission_inr = q2(principal_inr * commission_pct / Decimal("100"))
    swift_fee = q2(swift_fee_inr)
    total_inr = q2(principal_inr + commission_inr + swift_fee)
    return FeeBreakdown(
        principal_inr=principal_inr,
        commission_inr=commission_inr,
        swift_fee_inr=swift_fee,
        total_inr=total_inr,
    )


def validate_lc_application(
    *,
    currency: str,
    amount_raw: str,
    fx_rate_raw: str,
    commission_pct_raw: str,
    tolerance_pct_raw: str,
    latest_ship_date_raw: str,
    expiry_date_raw: str,
    pol: str,
    pod: str,
    hs_code: str,
    beneficiary: str,
    credit_limit_inr: Decimal,
    swift_fee_inr: Decimal,
) -> tuple[dict, FeeBreakdown]:
    """Validate an LC application strictly on the server side."""
    cur = str(currency).strip().upper()
    if cur not in ALLOWED_CURRENCIES:
        raise ValueError(f"Unsupported currency: {cur}")

    amount = parse_decimal(amount_raw, "LC Amount")
    if amount <= Decimal("0"):
        raise ValueError("LC Amount must be greater than zero")

    fx_rate = parse_decimal(fx_rate_raw, "FX Rate")
    if fx_rate <= Decimal("0"):
        raise ValueError("FX Rate must be greater than zero")

    commission_pct = parse_decimal(commission_pct_raw, "Commission %")
    if commission_pct < Decimal("0"):
        raise ValueError("Commission % cannot be negative")

    tolerance_pct = parse_decimal(tolerance_pct_raw, "Tolerance %")
    if tolerance_pct < Decimal("0") or tolerance_pct > Decimal("100"):
        raise ValueError("Tolerance % must be between 0 and 100")

    latest_ship_date = parse_iso_date(latest_ship_date_raw, "Latest Shipment Date")
    expiry_date = parse_iso_date(expiry_date_raw, "LC Expiry Date")
    if latest_ship_date > expiry_date:
        raise ValueError("Latest Shipment Date cannot be after LC Expiry Date")

    pol_clean = pol.strip().upper()
    pod_clean = pod.strip().upper()
    hs_clean = hs_code.strip()
    beneficiary_clean = beneficiary.strip()

    if not beneficiary_clean:
        raise ValueError("Beneficiary (Exporter) is required")
    if not pol_clean or not pod_clean:
        raise ValueError("Port of Loading and Port of Discharge are required")
    if not hs_clean or not hs_clean.isdigit() or len(hs_clean) not in (6, 8):
        raise ValueError("HS Code must be 6 or 8 digits")

    fees = calculate_lc_fees(amount, fx_rate, commission_pct, swift_fee_inr)
    if fees.principal_inr > q2(credit_limit_inr):
        raise ValueError(
            f"Credit limit exceeded: principal INR {fees.principal_inr} exceeds limit INR {q2(credit_limit_inr)}"
        )

    cleaned = {
        "currency": cur,
        "amount": q2(amount),
        "fx_rate": Decimal(str(fx_rate)),
        "commission_pct": q2(commission_pct),
        "tolerance_pct": q2(tolerance_pct),
        "latest_ship_date": latest_ship_date.isoformat(),
        "expiry_date": expiry_date.isoformat(),
        "pol": pol_clean,
        "pod": pod_clean,
        "hs_code": hs_clean,
        "beneficiary": beneficiary_clean,
    }
    return cleaned, fees


def evaluate_discrepancies(
    *,
    lc_amount: Decimal,
    tolerance_pct: Decimal,
    lc_latest_ship_date: date,
    lc_expiry_date: date,
    lc_pol: str,
    lc_pod: str,
    lc_hs_code: str,
    partial_shipment_allowed: bool,
    invoice_amount: Decimal,
    bl_ship_date: date,
    presentation_date: date,
    inv_pol: str,
    inv_pod: str,
    bl_pol: str,
    bl_pod: str,
    inv_hs_code: str,
    partial_flag: bool,
    stale_presentation_days: int,
    seed_bugs: bool = False,
) -> list[str]:
    """Evaluate Commercial Invoice + Bill of Lading against an issued LC (UCP 600).

    When ``seed_bugs=True``, intentionally injects 3 classic banking QA defects:
    - BUG-1: Tolerance percentage ignored in AMOUNT_EXCEEDS_LC check.
    - BUG-2: Off-by-one check allows BL shipment date 1 day after Latest Shipment Date.
    - BUG-3: Port codes compared without trim/case normalization.
    """
    flags: list[str] = []

    if seed_bugs:
        # BUG-1: ignores tolerance_pct
        max_allowed = q2(lc_amount)
    else:
        max_allowed = q2(lc_amount * (Decimal("1") + tolerance_pct / Decimal("100")))
    if q2(invoice_amount) > max_allowed:
        flags.append("AMOUNT_EXCEEDS_LC")

    if seed_bugs:
        # BUG-2: off-by-one allows +1 day late shipment
        late_limit = lc_latest_ship_date + timedelta(days=1)
    else:
        late_limit = lc_latest_ship_date
    if bl_ship_date > late_limit:
        flags.append("LATE_SHIPMENT")

    if (presentation_date - bl_ship_date).days > stale_presentation_days or presentation_date > lc_expiry_date:
        flags.append("STALE_PRESENTATION")

    def norm_port(value: str) -> str:
        return value if seed_bugs else value.strip().upper()

    if (
        norm_port(inv_pol) != norm_port(lc_pol)
        or norm_port(inv_pod) != norm_port(lc_pod)
        or norm_port(bl_pol) != norm_port(inv_pol)
        or norm_port(bl_pod) != norm_port(inv_pod)
    ):
        flags.append("PORT_MISMATCH")

    if inv_hs_code.strip() != lc_hs_code.strip():
        flags.append("HS_CODE_MISMATCH")

    if (not partial_shipment_allowed) and partial_flag:
        flags.append("PARTIAL_SHIPMENT_NOT_ALLOWED")

    return sorted(set(flags))


def format_flags(flags: Iterable[str]) -> str:
    sorted_flags = sorted(set(f for f in flags if f))
    return ",".join(sorted_flags) if sorted_flags else "NONE"
