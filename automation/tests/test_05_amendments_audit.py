"""Suite 05: Data-driven LC Amendments (v1 -> v2) and Immutable Audit Trail tests."""

from __future__ import annotations

import pytest
import requests

from automation.pages.audit_log_page import AuditLogPage
from automation.pages.lc_detail_page import LcDetailPage
from automation.pages.login_page import LoginPage
from automation.utils.data_loader import get_config, get_user_by_role, load_csv

_CFG = get_config()
_AMEND_CASES = load_csv(_CFG["data_files"]["amendments"])


@pytest.mark.parametrize("row", _AMEND_CASES, ids=[r["case_id"] for r in _AMEND_CASES])
def test_lc_amendment_lifecycle(driver, config: dict, messages: dict, row: dict[str, str]) -> None:
    importer = get_user_by_role(config["roles"]["importer"])
    exporter = get_user_by_role(config["roles"]["exporter"])
    manager = get_user_by_role(config["roles"]["manager"])

    login_page = LoginPage(driver, config["base_url"], int(config["timeout_sec"]))
    detail_page = LcDetailPage(driver, config["base_url"], int(config["timeout_sec"]))

    # Importer requests amendment
    login_page.navigate(config["login_path"])
    login_page.sign_in_and_wait_dashboard(importer["email"], importer["password"])
    detail_page.navigate(config["lc_detail_prefix"], row["lc_ref"])
    detail_page.submit_amendment(row["field_name"], row["new_value"], row["remarks"])

    if row["expected_outcome"] == config["tokens"]["outcome_blocked"]:
        assert messages[row["expected_message_key"]] in detail_page.flash_error_text()
        assert detail_page.version_text() == row["expected_version"]
        return

    assert detail_page.latest_amend_status() == messages["amend_pending_exporter"]
    login_page.sign_out_if_logged_in()

    # Exporter accepts amendment
    login_page.sign_in_and_wait_dashboard(exporter["email"], exporter["password"])
    detail_page.navigate(config["lc_detail_prefix"], row["lc_ref"])
    detail_page.exporter_accept_amendment()
    assert detail_page.latest_amend_status() == messages["amend_pending_bank"]
    login_page.sign_out_if_logged_in()

    # Bank Manager approves amendment -> LC increments to v2
    login_page.sign_in_and_wait_dashboard(manager["email"], manager["password"])
    detail_page.navigate(config["lc_detail_prefix"], row["lc_ref"])
    detail_page.manager_approve_amendment()
    assert detail_page.latest_amend_status() == messages["amend_approved"]
    assert detail_page.version_text() == row["expected_version"]
    assert messages[row["expected_message_key"]] in detail_page.flash_success_text()


def test_audit_trail_immutability(driver, config: dict, messages: dict) -> None:
    manager = get_user_by_role(config["roles"]["manager"])
    login_page = LoginPage(driver, config["base_url"], int(config["timeout_sec"]))
    audit_page = AuditLogPage(driver, config["base_url"], int(config["timeout_sec"]))

    login_page.navigate(config["login_path"])
    login_page.sign_in_and_wait_dashboard(manager["email"], manager["password"])
    audit_page.navigate(config["audit_path"])

    # UI must expose zero Edit / Delete controls inside the audit table
    labels = audit_page.button_labels()
    assert messages["audit_edit_label"] not in labels
    assert messages["audit_delete_label"] not in labels

    # Server-side PUT / DELETE against /audit must be rejected with HTTP 403
    cookies = {c["name"]: c["value"] for c in driver.get_cookies()}
    audit_url = f"{config['base_url']}{config['audit_path']}"
    put_resp = requests.put(audit_url, cookies=cookies, timeout=int(config["timeout_sec"]))
    del_resp = requests.delete(audit_url, cookies=cookies, timeout=int(config["timeout_sec"]))
    assert put_resp.status_code == int(config["expected_forbidden_status"])
    assert del_resp.status_code == int(config["expected_forbidden_status"])
