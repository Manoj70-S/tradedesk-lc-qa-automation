"""TradeDesk LC — Flask corporate banking web application (UCP 600)."""

from __future__ import annotations

import argparse
import os
import secrets
from decimal import Decimal
from typing import Any

from flask import (
    Flask,
    Response,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from app.config import DB_PATH, get_config, get_messages
from app.db import generate_next_lc_ref, get_connection, init_db, log_audit, utc_now
from app.domain import (
    AMENDABLE_FIELDS,
    AMEND_APPROVED,
    AMEND_PENDING_BANK,
    AMEND_PENDING_EXPORTER,
    AMEND_REJECTED,
    ALLOWED_CURRENCIES,
    PERMISSION_ACCEPT_AMENDMENT,
    PERMISSION_APPROVE_AMENDMENT,
    PERMISSION_BANK_APPROVE,
    PERMISSION_CREATE_LC,
    PERMISSION_OFFICER_REVIEW,
    PERMISSION_PRESENT_DOCS,
    PERMISSION_REQUEST_AMENDMENT,
    PERMISSION_VIEW_ALL_LCS,
    STATUS_COMPLIANT,
    STATUS_DISCREPANT,
    STATUS_ISSUED,
    STATUS_OFFICER_REVIEWED,
    STATUS_REJECTED,
    STATUS_SUBMITTED,
    calculate_lc_fees,
    evaluate_discrepancies,
    format_flags,
    parse_decimal,
    parse_iso_date,
    q2,
    validate_lc_application,
)


def create_app(seed_bugs: bool = False, db_path: Any = None) -> Flask:
    app = Flask(__name__)
    app.secret_key = os.environ.get("TRADEDESK_SECRET_KEY", secrets.token_hex(32))
    app.config["SEED_BUGS"] = seed_bugs
    app.config["DB_PATH"] = db_path or DB_PATH
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["TEMPLATES_AUTO_RELOAD"] = True

    def conn():
        return get_connection(app.config["DB_PATH"])

    def current_user() -> dict[str, Any] | None:
        uid = session.get("user_id")
        if not uid:
            return None
        db = conn()
        try:
            row = db.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
            return dict(row) if row else None
        finally:
            db.close()

    def require_login() -> dict[str, Any] | Response:
        user = current_user()
        if not user:
            return redirect(url_for("login"))
        return user

    def render_forbidden(message: str | None = None) -> tuple[str, int]:
        msgs = get_messages()
        return (
            render_template(
                "error.html",
                user=current_user(),
                code=403,
                title="403 Access Denied",
                message=message or msgs["access_denied"],
            ),
            403,
        )

    @app.context_processor
    def inject_globals() -> dict[str, Any]:
        return {
            "seed_bugs_enabled": app.config["SEED_BUGS"],
            "app_name": "TradeDesk LC",
        }

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "seed_bugs": bool(app.config["SEED_BUGS"])}

    @app.get("/")
    def index():
        if current_user():
            return redirect(url_for("dashboard"))
        return redirect(url_for("login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        msgs = get_messages()
        cfg = get_config()
        max_attempts = int(cfg["max_failed_logins"])

        if request.method == "GET":
            return render_template("login.html", error=None)

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        db = conn()
        try:
            user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
            if not user:
                return render_template("login.html", error=msgs["login_invalid"]), 401

            if int(user["is_locked"]) == 1:
                return render_template("login.html", error=msgs["login_locked"]), 403

            if not check_password_hash(user["password_hash"], password):
                attempts = int(user["failed_attempts"]) + 1
                is_locked = 1 if attempts >= max_attempts else 0
                db.execute(
                    "UPDATE users SET failed_attempts = ?, is_locked = ? WHERE id = ?",
                    (attempts, is_locked, user["id"]),
                )
                log_audit(
                    db,
                    lc_ref="AUTH",
                    actor_email=email,
                    actor_role=user["role"],
                    action="ACCOUNT_LOCKED" if is_locked else "LOGIN_FAILED",
                    old_value=f"attempts={int(user['failed_attempts'])}",
                    new_value=f"attempts={attempts};locked={is_locked}",
                    remarks="Automated lockout policy triggered" if is_locked else "Invalid password",
                )
                db.commit()
                if is_locked:
                    return render_template("login.html", error=msgs["login_locked"]), 403
                return render_template("login.html", error=msgs["login_invalid"]), 401

            db.execute("UPDATE users SET failed_attempts = 0 WHERE id = ?", (user["id"],))
            log_audit(
                db,
                lc_ref="AUTH",
                actor_email=email,
                actor_role=user["role"],
                action="LOGIN_SUCCESS",
                old_value="-",
                new_value="session=active",
                remarks="",
            )
            db.commit()
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("dashboard"))
        finally:
            db.close()

    @app.route("/logout", methods=["GET", "POST"])
    def logout():
        user = current_user()
        if user:
            db = conn()
            try:
                log_audit(
                    db,
                    lc_ref="AUTH",
                    actor_email=user["email"],
                    actor_role=user["role"],
                    action="LOGOUT",
                    old_value="session=active",
                    new_value="session=ended",
                )
                db.commit()
            finally:
                db.close()
        session.clear()
        return redirect(url_for("login"))

    @app.get("/dashboard")
    def dashboard():
        user = require_login()
        if isinstance(user, Response):
            return user

        db = conn()
        try:
            role = user["role"]
            if role in PERMISSION_VIEW_ALL_LCS:
                lcs = db.execute("SELECT * FROM lcs ORDER BY id DESC").fetchall()
            elif role == "Importer":
                lcs = db.execute(
                    "SELECT * FROM lcs WHERE applicant_email = ? ORDER BY id DESC",
                    (user["email"],),
                ).fetchall()
            else:
                lcs = db.execute(
                    "SELECT * FROM lcs WHERE beneficiary_company = ? ORDER BY id DESC",
                    (user["company"],),
                ).fetchall()

            amend_pending = db.execute(
                "SELECT COUNT(*) AS cnt FROM amendments WHERE status IN (?, ?)",
                (AMEND_PENDING_EXPORTER, AMEND_PENDING_BANK),
            ).fetchone()["cnt"]
            audit_count = db.execute("SELECT COUNT(*) AS cnt FROM audit_logs").fetchone()["cnt"]

            lc_rows = [dict(r) for r in lcs]
            counts = {
                "total": len(lc_rows),
                "submitted": sum(1 for r in lc_rows if r["status"] == STATUS_SUBMITTED),
                "reviewed": sum(1 for r in lc_rows if r["status"] == STATUS_OFFICER_REVIEWED),
                "issued": sum(1 for r in lc_rows if r["status"] == STATUS_ISSUED),
                "compliant": sum(1 for r in lc_rows if r["status"] == STATUS_COMPLIANT),
                "discrepant": sum(1 for r in lc_rows if r["status"] == STATUS_DISCREPANT),
                "pending_amendments": int(amend_pending),
                "audit_entries": int(audit_count),
            }
            return render_template("dashboard.html", user=user, lcs=lc_rows, counts=counts)
        finally:
            db.close()

    @app.route("/lc/new", methods=["GET", "POST"])
    def lc_new():
        user = require_login()
        if isinstance(user, Response):
            return user
        if user["role"] not in PERMISSION_CREATE_LC:
            return render_forbidden()

        cfg = get_config()
        swift_fee = Decimal(str(cfg["swift_fee_inr"]))
        msgs = get_messages()

        db = conn()
        try:
            exporters = [
                r["company"]
                for r in db.execute("SELECT DISTINCT company FROM users WHERE role = 'Exporter' ORDER BY company").fetchall()
            ]
            if request.method == "GET":
                return render_template(
                    "lc_new.html",
                    user=user,
                    currencies=ALLOWED_CURRENCIES,
                    exporters=exporters,
                    swift_fee_inr=str(q2(swift_fee)),
                    error=None,
                    form_data={},
                )

            form_data = {k: v for k, v in request.form.items()}
            try:
                cleaned, fees = validate_lc_application(
                    currency=request.form.get("currency", ""),
                    amount_raw=request.form.get("amount", ""),
                    fx_rate_raw=request.form.get("fx_rate", ""),
                    commission_pct_raw=request.form.get("commission_pct", ""),
                    tolerance_pct_raw=request.form.get("tolerance_pct", "0"),
                    latest_ship_date_raw=request.form.get("latest_ship_date", ""),
                    expiry_date_raw=request.form.get("expiry_date", ""),
                    pol=request.form.get("pol", ""),
                    pod=request.form.get("pod", ""),
                    hs_code=request.form.get("hs_code", ""),
                    beneficiary=request.form.get("beneficiary", ""),
                    credit_limit_inr=Decimal(user["credit_limit_inr"]),
                    swift_fee_inr=swift_fee,
                )
            except ValueError as exc:
                return (
                    render_template(
                        "lc_new.html",
                        user=user,
                        currencies=ALLOWED_CURRENCIES,
                        exporters=exporters,
                        swift_fee_inr=str(q2(swift_fee)),
                        error=str(exc),
                        form_data=form_data,
                    ),
                    400,
                )

            lc_ref = generate_next_lc_ref(db)
            partial_allowed = 1 if request.form.get("partial_shipment_allowed", "false").lower() in ("true", "1", "on", "yes") else 0
            now = utc_now()
            db.execute(
                """
                INSERT INTO lcs (
                    lc_ref, applicant_email, applicant_company, beneficiary_company,
                    currency, amount, fx_rate, commission_pct, tolerance_pct,
                    principal_inr, commission_inr, swift_fee_inr, total_inr,
                    latest_ship_date, expiry_date, pol, pod, hs_code,
                    partial_shipment_allowed, status, version, remarks,
                    created_at_utc, updated_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, '', ?, ?)
                """,
                (
                    lc_ref,
                    user["email"],
                    user["company"],
                    cleaned["beneficiary"],
                    cleaned["currency"],
                    str(cleaned["amount"]),
                    str(cleaned["fx_rate"]),
                    str(cleaned["commission_pct"]),
                    str(cleaned["tolerance_pct"]),
                    str(fees.principal_inr),
                    str(fees.commission_inr),
                    str(fees.swift_fee_inr),
                    str(fees.total_inr),
                    cleaned["latest_ship_date"],
                    cleaned["expiry_date"],
                    cleaned["pol"],
                    cleaned["pod"],
                    cleaned["hs_code"],
                    partial_allowed,
                    STATUS_SUBMITTED,
                    now,
                    now,
                ),
            )
            log_audit(
                db,
                lc_ref=lc_ref,
                actor_email=user["email"],
                actor_role=user["role"],
                action="LC_SUBMITTED",
                old_value="-",
                new_value=f"status={STATUS_SUBMITTED};amount={cleaned['amount']} {cleaned['currency']};total_inr={fees.total_inr}",
                remarks="LC application submitted",
            )
            db.commit()
            flash(f"{msgs['lc_submitted_prefix']} {lc_ref}", "success")
            return redirect(url_for("lc_detail", lc_ref=lc_ref))
        finally:
            db.close()

    @app.get("/lc/<lc_ref>")
    def lc_detail(lc_ref: str):
        user = require_login()
        if isinstance(user, Response):
            return user

        db = conn()
        try:
            lc = db.execute("SELECT * FROM lcs WHERE lc_ref = ?", (lc_ref,)).fetchone()
            if not lc:
                abort(404)

            role = user["role"]
            if role == "Importer" and lc["applicant_email"] != user["email"]:
                return render_forbidden()
            if role == "Exporter" and lc["beneficiary_company"] != user["company"]:
                return render_forbidden()

            presentations = [
                dict(r)
                for r in db.execute(
                    "SELECT * FROM presentations WHERE lc_id = ? ORDER BY id DESC", (lc["id"],)
                ).fetchall()
            ]
            amendments = [
                dict(r)
                for r in db.execute(
                    "SELECT * FROM amendments WHERE lc_id = ? ORDER BY id DESC", (lc["id"],)
                ).fetchall()
            ]
            audits = [
                dict(r)
                for r in db.execute(
                    "SELECT * FROM audit_logs WHERE lc_ref = ? ORDER BY id DESC", (lc_ref,)
                ).fetchall()
            ]
            return render_template(
                "lc_detail.html",
                user=user,
                lc=dict(lc),
                presentations=presentations,
                amendments=amendments,
                audits=audits,
                amendable_fields=AMENDABLE_FIELDS,
            )
        finally:
            db.close()

    @app.post("/lc/<lc_ref>/review")
    def lc_review(lc_ref: str):
        user = require_login()
        if isinstance(user, Response):
            return user
        if user["role"] not in PERMISSION_OFFICER_REVIEW:
            return render_forbidden()

        msgs = get_messages()
        decision = request.form.get("decision", "").strip().upper()
        remarks = request.form.get("remarks", "").strip()

        db = conn()
        try:
            lc = db.execute("SELECT * FROM lcs WHERE lc_ref = ?", (lc_ref,)).fetchone()
            if not lc:
                abort(404)
            if lc["status"] != STATUS_SUBMITTED:
                flash(msgs["invalid_state_transition"], "error")
                return redirect(url_for("lc_detail", lc_ref=lc_ref))

            if decision == "REJECT":
                if not remarks:
                    flash(msgs["remarks_required"], "error")
                    return redirect(url_for("lc_detail", lc_ref=lc_ref))
                new_status = STATUS_REJECTED
            elif decision == "APPROVE":
                new_status = STATUS_OFFICER_REVIEWED
            else:
                flash(msgs["invalid_decision"], "error")
                return redirect(url_for("lc_detail", lc_ref=lc_ref))

            db.execute(
                "UPDATE lcs SET status = ?, remarks = ?, updated_at_utc = ? WHERE id = ?",
                (new_status, remarks, utc_now(), lc["id"]),
            )
            log_audit(
                db,
                lc_ref=lc_ref,
                actor_email=user["email"],
                actor_role=user["role"],
                action=f"OFFICER_{decision}",
                old_value=f"status={lc['status']}",
                new_value=f"status={new_status}",
                remarks=remarks,
            )
            db.commit()
            flash(f"{lc_ref} updated to {new_status}", "success")
            return redirect(url_for("lc_detail", lc_ref=lc_ref))
        finally:
            db.close()

    @app.route("/bank/approve", methods=["GET", "POST"])
    def bank_approve_queue():
        user = require_login()
        if isinstance(user, Response):
            return user
        if user["role"] not in PERMISSION_BANK_APPROVE:
            return render_forbidden()

        db = conn()
        try:
            if request.method == "POST":
                lc_ref = request.form.get("lc_ref", "").strip()
                decision = request.form.get("decision", "").strip().upper()
                remarks = request.form.get("remarks", "").strip()
                return _process_bank_approval(db, user, lc_ref, decision, remarks)

            pending_lcs = [
                dict(r)
                for r in db.execute(
                    "SELECT * FROM lcs WHERE status = ? ORDER BY id DESC",
                    (STATUS_OFFICER_REVIEWED,),
                ).fetchall()
            ]
            pending_amendments = [
                dict(r)
                for r in db.execute(
                    "SELECT * FROM amendments WHERE status = ? ORDER BY id DESC",
                    (AMEND_PENDING_BANK,),
                ).fetchall()
            ]
            return render_template(
                "bank_approve.html",
                user=user,
                pending_lcs=pending_lcs,
                pending_amendments=pending_amendments,
            )
        finally:
            db.close()

    @app.post("/lc/<lc_ref>/approve")
    def lc_approve(lc_ref: str):
        user = require_login()
        if isinstance(user, Response):
            return user
        if user["role"] not in PERMISSION_BANK_APPROVE:
            return render_forbidden()

        decision = request.form.get("decision", "").strip().upper()
        remarks = request.form.get("remarks", "").strip()
        db = conn()
        try:
            return _process_bank_approval(db, user, lc_ref, decision, remarks)
        finally:
            db.close()

    def _process_bank_approval(db, user: dict[str, Any], lc_ref: str, decision: str, remarks: str):
        msgs = get_messages()
        lc = db.execute("SELECT * FROM lcs WHERE lc_ref = ?", (lc_ref,)).fetchone()
        if not lc:
            abort(404)
        if lc["status"] != STATUS_OFFICER_REVIEWED:
            flash(msgs["invalid_state_transition"], "error")
            return redirect(url_for("lc_detail", lc_ref=lc_ref))

        if decision == "REJECT":
            if not remarks:
                flash(msgs["remarks_required"], "error")
                return redirect(url_for("lc_detail", lc_ref=lc_ref))
            new_status = STATUS_REJECTED
        elif decision == "APPROVE":
            new_status = STATUS_ISSUED
        else:
            flash(msgs["invalid_decision"], "error")
            return redirect(url_for("lc_detail", lc_ref=lc_ref))

        db.execute(
            "UPDATE lcs SET status = ?, remarks = ?, updated_at_utc = ? WHERE id = ?",
            (new_status, remarks, utc_now(), lc["id"]),
        )
        log_audit(
            db,
            lc_ref=lc_ref,
            actor_email=user["email"],
            actor_role=user["role"],
            action=f"MANAGER_{decision}",
            old_value=f"status={lc['status']}",
            new_value=f"status={new_status}",
            remarks=remarks,
        )
        db.commit()
        flash(f"{lc_ref} updated to {new_status}", "success")
        return redirect(url_for("lc_detail", lc_ref=lc_ref))

    @app.post("/lc/<lc_ref>/present")
    def lc_present_docs(lc_ref: str):
        user = require_login()
        if isinstance(user, Response):
            return user
        if user["role"] not in PERMISSION_PRESENT_DOCS:
            return render_forbidden()

        cfg = get_config()
        msgs = get_messages()
        stale_days = int(cfg["stale_presentation_days"])

        db = conn()
        try:
            lc = db.execute("SELECT * FROM lcs WHERE lc_ref = ?", (lc_ref,)).fetchone()
            if not lc:
                abort(404)
            if lc["beneficiary_company"] != user["company"]:
                return render_forbidden()
            if lc["status"] not in (STATUS_ISSUED, STATUS_DISCREPANT, STATUS_COMPLIANT):
                flash(msgs["invalid_state_transition"], "error")
                return redirect(url_for("lc_detail", lc_ref=lc_ref))

            try:
                inv_amount = parse_decimal(request.form.get("invoice_amount", ""), "Invoice Amount")
                bl_ship_date = parse_iso_date(request.form.get("bl_ship_date", ""), "BL Shipment Date")
                presentation_date = parse_iso_date(request.form.get("presentation_date", ""), "Presentation Date")
            except ValueError as exc:
                flash(str(exc), "error")
                return redirect(url_for("lc_detail", lc_ref=lc_ref))

            inv_pol = request.form.get("inv_pol", "")
            inv_pod = request.form.get("inv_pod", "")
            bl_pol = request.form.get("bl_pol", "")
            bl_pod = request.form.get("bl_pod", "")
            inv_hs_code = request.form.get("inv_hs_code", "")
            partial_flag = request.form.get("partial_flag", "false").lower() in ("true", "1", "on", "yes")

            flags = evaluate_discrepancies(
                lc_amount=Decimal(lc["amount"]),
                tolerance_pct=Decimal(lc["tolerance_pct"]),
                lc_latest_ship_date=parse_iso_date(lc["latest_ship_date"], "Latest Shipment Date"),
                lc_expiry_date=parse_iso_date(lc["expiry_date"], "LC Expiry Date"),
                lc_pol=lc["pol"],
                lc_pod=lc["pod"],
                lc_hs_code=lc["hs_code"],
                partial_shipment_allowed=bool(int(lc["partial_shipment_allowed"])),
                invoice_amount=inv_amount,
                bl_ship_date=bl_ship_date,
                presentation_date=presentation_date,
                inv_pol=inv_pol,
                inv_pod=inv_pod,
                bl_pol=bl_pol,
                bl_pod=bl_pod,
                inv_hs_code=inv_hs_code,
                partial_flag=partial_flag,
                stale_presentation_days=stale_days,
                seed_bugs=bool(app.config["SEED_BUGS"]),
            )
            flags_str = format_flags(flags)
            outcome = STATUS_COMPLIANT if not flags else STATUS_DISCREPANT

            db.execute(
                """
                INSERT INTO presentations (
                    lc_id, lc_ref, presented_by, invoice_amount, bl_ship_date, presentation_date,
                    inv_pol, inv_pod, bl_pol, bl_pod, inv_hs_code, partial_flag,
                    discrepancy_flags, outcome_status, created_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    lc["id"],
                    lc_ref,
                    user["email"],
                    str(q2(inv_amount)),
                    bl_ship_date.isoformat(),
                    presentation_date.isoformat(),
                    inv_pol,
                    inv_pod,
                    bl_pol,
                    bl_pod,
                    inv_hs_code.strip(),
                    1 if partial_flag else 0,
                    flags_str,
                    outcome,
                    utc_now(),
                ),
            )
            old_status = lc["status"]
            db.execute(
                "UPDATE lcs SET status = ?, updated_at_utc = ? WHERE id = ?",
                (outcome, utc_now(), lc["id"]),
            )
            log_audit(
                db,
                lc_ref=lc_ref,
                actor_email=user["email"],
                actor_role=user["role"],
                action="DOCS_PRESENTED",
                old_value=f"status={old_status}",
                new_value=f"status={outcome};flags={flags_str}",
                remarks=f"invoice={q2(inv_amount)}",
            )
            db.commit()
            if outcome == STATUS_COMPLIANT:
                flash(msgs["docs_compliant"], "success")
            else:
                flash(f"{msgs['docs_discrepant_prefix']} {flags_str}", "error")
            return redirect(url_for("lc_detail", lc_ref=lc_ref))
        finally:
            db.close()

    @app.post("/lc/<lc_ref>/amend")
    def lc_request_amendment(lc_ref: str):
        user = require_login()
        if isinstance(user, Response):
            return user
        if user["role"] not in PERMISSION_REQUEST_AMENDMENT:
            return render_forbidden()

        msgs = get_messages()
        field_name = request.form.get("field_name", "").strip()
        new_value_raw = request.form.get("new_value", "").strip()
        remarks = request.form.get("remarks", "").strip()

        db = conn()
        try:
            lc = db.execute("SELECT * FROM lcs WHERE lc_ref = ?", (lc_ref,)).fetchone()
            if not lc:
                abort(404)
            if lc["applicant_email"] != user["email"]:
                return render_forbidden()
            if lc["status"] not in (STATUS_ISSUED, STATUS_COMPLIANT, STATUS_DISCREPANT):
                flash(msgs["invalid_state_transition"], "error")
                return redirect(url_for("lc_detail", lc_ref=lc_ref))
            if field_name not in AMENDABLE_FIELDS:
                flash(msgs["invalid_amend_field"], "error")
                return redirect(url_for("lc_detail", lc_ref=lc_ref))

            old_value = str(lc[field_name])
            try:
                if field_name == "amount":
                    new_amt = parse_decimal(new_value_raw, "New LC Amount")
                    if new_amt <= Decimal("0"):
                        raise ValueError("LC Amount must be greater than zero")
                    new_principal = q2(new_amt * Decimal(lc["fx_rate"]))
                    if new_principal > q2(Decimal(user["credit_limit_inr"])):
                        raise ValueError(msgs["amend_credit_limit_exceeded"])
                    new_value = str(q2(new_amt))
                elif field_name == "expiry_date":
                    new_exp = parse_iso_date(new_value_raw, "New Expiry Date")
                    ship_dt = parse_iso_date(lc["latest_ship_date"], "Latest Shipment Date")
                    if ship_dt > new_exp:
                        raise ValueError("Latest Shipment Date cannot be after LC Expiry Date")
                    new_value = new_exp.isoformat()
                else:
                    new_ship = parse_iso_date(new_value_raw, "New Latest Shipment Date")
                    exp_dt = parse_iso_date(lc["expiry_date"], "LC Expiry Date")
                    if new_ship > exp_dt:
                        raise ValueError("Latest Shipment Date cannot be after LC Expiry Date")
                    new_value = new_ship.isoformat()
            except ValueError as exc:
                flash(str(exc), "error")
                return redirect(url_for("lc_detail", lc_ref=lc_ref))

            now = utc_now()
            db.execute(
                """
                INSERT INTO amendments (
                    lc_id, lc_ref, field_name, old_value, new_value,
                    requested_by, status, remarks, created_at_utc, updated_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    lc["id"],
                    lc_ref,
                    field_name,
                    old_value,
                    new_value,
                    user["email"],
                    AMEND_PENDING_EXPORTER,
                    remarks,
                    now,
                    now,
                ),
            )
            log_audit(
                db,
                lc_ref=lc_ref,
                actor_email=user["email"],
                actor_role=user["role"],
                action="AMENDMENT_REQUESTED",
                old_value=f"{field_name}={old_value}",
                new_value=f"{field_name}={new_value};status={AMEND_PENDING_EXPORTER}",
                remarks=remarks,
            )
            db.commit()
            flash(msgs["amend_requested"], "success")
            return redirect(url_for("lc_detail", lc_ref=lc_ref))
        finally:
            db.close()

    @app.post("/amendment/<int:amend_id>/accept")
    def amendment_accept(amend_id: int):
        user = require_login()
        if isinstance(user, Response):
            return user
        if user["role"] not in PERMISSION_ACCEPT_AMENDMENT:
            return render_forbidden()

        decision = request.form.get("decision", "ACCEPT").strip().upper()
        msgs = get_messages()

        db = conn()
        try:
            amend = db.execute("SELECT * FROM amendments WHERE id = ?", (amend_id,)).fetchone()
            if not amend:
                abort(404)
            lc = db.execute("SELECT * FROM lcs WHERE id = ?", (amend["lc_id"],)).fetchone()
            if lc["beneficiary_company"] != user["company"]:
                return render_forbidden()
            if amend["status"] != AMEND_PENDING_EXPORTER:
                flash(msgs["invalid_state_transition"], "error")
                return redirect(url_for("lc_detail", lc_ref=amend["lc_ref"]))

            new_status = AMEND_PENDING_BANK if decision == "ACCEPT" else AMEND_REJECTED
            db.execute(
                "UPDATE amendments SET status = ?, updated_at_utc = ? WHERE id = ?",
                (new_status, utc_now(), amend_id),
            )
            log_audit(
                db,
                lc_ref=amend["lc_ref"],
                actor_email=user["email"],
                actor_role=user["role"],
                action=f"AMENDMENT_EXPORTER_{decision}",
                old_value=f"status={amend['status']}",
                new_value=f"status={new_status}",
            )
            db.commit()
            flash(f"Amendment #{amend_id} moved to {new_status}", "success")
            return redirect(url_for("lc_detail", lc_ref=amend["lc_ref"]))
        finally:
            db.close()

    @app.post("/amendment/<int:amend_id>/approve")
    def amendment_approve(amend_id: int):
        user = require_login()
        if isinstance(user, Response):
            return user
        if user["role"] not in PERMISSION_APPROVE_AMENDMENT:
            return render_forbidden()

        decision = request.form.get("decision", "APPROVE").strip().upper()
        msgs = get_messages()
        cfg = get_config()
        swift_fee = Decimal(str(cfg["swift_fee_inr"]))

        db = conn()
        try:
            amend = db.execute("SELECT * FROM amendments WHERE id = ?", (amend_id,)).fetchone()
            if not amend:
                abort(404)
            lc = db.execute("SELECT * FROM lcs WHERE id = ?", (amend["lc_id"],)).fetchone()
            if amend["status"] != AMEND_PENDING_BANK:
                flash(msgs["invalid_state_transition"], "error")
                return redirect(url_for("lc_detail", lc_ref=amend["lc_ref"]))

            if decision == "REJECT":
                db.execute(
                    "UPDATE amendments SET status = ?, updated_at_utc = ? WHERE id = ?",
                    (AMEND_REJECTED, utc_now(), amend_id),
                )
                log_audit(
                    db,
                    lc_ref=amend["lc_ref"],
                    actor_email=user["email"],
                    actor_role=user["role"],
                    action="AMENDMENT_MANAGER_REJECT",
                    old_value=f"status={amend['status']}",
                    new_value=f"status={AMEND_REJECTED}",
                )
                db.commit()
                flash(f"Amendment #{amend_id} rejected", "success")
                return redirect(url_for("lc_detail", lc_ref=amend["lc_ref"]))

            applicant = db.execute("SELECT * FROM users WHERE email = ?", (lc["applicant_email"],)).fetchone()
            field_name = amend["field_name"]
            new_val = amend["new_value"]
            new_version = int(lc["version"]) + 1
            now = utc_now()

            if field_name == "amount":
                fees = calculate_lc_fees(
                    Decimal(new_val),
                    Decimal(lc["fx_rate"]),
                    Decimal(lc["commission_pct"]),
                    swift_fee,
                )
                if fees.principal_inr > q2(Decimal(applicant["credit_limit_inr"])):
                    flash(msgs["amend_credit_limit_exceeded"], "error")
                    return redirect(url_for("lc_detail", lc_ref=amend["lc_ref"]))
                db.execute(
                    """
                    UPDATE lcs
                    SET amount = ?, principal_inr = ?, commission_inr = ?, total_inr = ?,
                        version = ?, updated_at_utc = ?
                    WHERE id = ?
                    """,
                    (
                        new_val,
                        str(fees.principal_inr),
                        str(fees.commission_inr),
                        str(fees.total_inr),
                        new_version,
                        now,
                        lc["id"],
                    ),
                )
            elif field_name == "expiry_date":
                db.execute(
                    "UPDATE lcs SET expiry_date = ?, version = ?, updated_at_utc = ? WHERE id = ?",
                    (new_val, new_version, now, lc["id"]),
                )
            elif field_name == "latest_ship_date":
                db.execute(
                    "UPDATE lcs SET latest_ship_date = ?, version = ?, updated_at_utc = ? WHERE id = ?",
                    (new_val, new_version, now, lc["id"]),
                )

            db.execute(
                "UPDATE amendments SET status = ?, updated_at_utc = ? WHERE id = ?",
                (AMEND_APPROVED, now, amend_id),
            )
            log_audit(
                db,
                lc_ref=amend["lc_ref"],
                actor_email=user["email"],
                actor_role=user["role"],
                action="AMENDMENT_APPROVED",
                old_value=f"{field_name}={amend['old_value']};version={lc['version']}",
                new_value=f"{field_name}={new_val};version={new_version}",
                remarks=amend["remarks"],
            )
            db.commit()
            flash(f"{msgs['amend_approved_prefix']} v{new_version}", "success")
            return redirect(url_for("lc_detail", lc_ref=amend["lc_ref"]))
        finally:
            db.close()

    @app.get("/audit")
    def audit_log():
        user = require_login()
        if isinstance(user, Response):
            return user
        lc_filter = request.args.get("lc_ref", "").strip()
        db = conn()
        try:
            if lc_filter:
                rows = db.execute(
                    "SELECT * FROM audit_logs WHERE lc_ref = ? ORDER BY id DESC",
                    (lc_filter,),
                ).fetchall()
            else:
                rows = db.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 200").fetchall()
            return render_template(
                "audit_log.html",
                user=user,
                audits=[dict(r) for r in rows],
                lc_filter=lc_filter,
            )
        finally:
            db.close()

    @app.route("/audit", methods=["PUT", "PATCH", "DELETE"])
    @app.route("/audit/<int:_log_id>", methods=["PUT", "PATCH", "DELETE"])
    def audit_immutable(_log_id: int = 0):
        return {"error": "Audit log records are immutable and cannot be modified or deleted"}, 403

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Run TradeDesk LC local banking server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--seed-bugs", action="store_true", help="Enable 3 seeded UCP 600 QA defects")
    parser.add_argument("--reset-db", action="store_true", help="Reset SQLite database from external seed CSVs")
    args = parser.parse_args()

    init_db(DB_PATH, reset=args.reset_db)
    app = create_app(seed_bugs=args.seed_bugs)
    print(f"TradeDesk LC running at http://{args.host}:{args.port} (seed_bugs={args.seed_bugs})")
    app.run(host=args.host, port=args.port, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
