"""Suite 01: Data-driven authentication, account lockout, and RBAC HTTP 403 tests."""

from __future__ import annotations

import pytest
import requests

from automation.pages.dashboard_page import DashboardPage
from automation.pages.login_page import LoginPage
from automation.utils.data_loader import get_config, get_seed_users, load_csv

_CFG = get_config()
_USERS = load_csv(_CFG["data_files"]["users"])
_LOGIN_CASES = [r for r in _USERS if r["test_login"].strip().lower() == "true"]
_NON_MANAGER_ROLES = [
    r for r in get_seed_users()
    if r["role"] != _CFG["roles"]["manager"]
    and r["expected_login_result"] == _CFG["tokens"]["login_success"]
]


@pytest.mark.parametrize("row", _LOGIN_CASES, ids=[r["case_id"] for r in _LOGIN_CASES])
def test_login_data_driven(driver, config: dict, messages: dict, row: dict[str, str]) -> None:
    login_page = LoginPage(driver, config["base_url"], int(config["timeout_sec"]))
    dash_page = DashboardPage(driver, config["base_url"], int(config["timeout_sec"]))

    # Step 2 -> 3 -> 4: Navigate, locate fields, perform login from external users.csv
    login_page.navigate(config["login_path"])
    # Step 5: Assert outcome strictly against external data oracle
    if row["expected_login_result"] == config["tokens"]["login_success"]:
        login_page.sign_in_and_wait_dashboard(row["email"], row["password"])
        assert dash_page.current_role() == row["role"]
        assert dash_page.heading_text() != ""
        login_page.sign_out_if_logged_in()
    else:
        login_page.sign_in_expecting_error(row["email"], row["password"])
        expected_msg = messages[row["expected_message_key"]]
        assert expected_msg in login_page.login_error_text()


@pytest.mark.parametrize("row", _NON_MANAGER_ROLES, ids=[f"RBAC-{r['case_id']}" for r in _NON_MANAGER_ROLES])
def test_direct_bank_approve_forbidden(driver, config: dict, messages: dict, row: dict[str, str]) -> None:
    login_page = LoginPage(driver, config["base_url"], int(config["timeout_sec"]))
    dash_page = DashboardPage(driver, config["base_url"], int(config["timeout_sec"]))

    login_page.navigate(config["login_path"])
    login_page.sign_in_and_wait_dashboard(row["email"], row["password"])
    assert dash_page.current_role() == row["role"]

    # Direct URL navigation to restricted Bank Manager endpoint
    dash_page.open(config["bank_approve_path"])
    assert messages["access_denied"] in dash_page.error_403_text()

    # Confirm actual server-side HTTP 403 status using the active browser session cookie
    cookies = {c["name"]: c["value"] for c in driver.get_cookies()}
    resp = requests.get(
        f"{config['base_url']}{config['bank_approve_path']}",
        cookies=cookies,
        timeout=int(config["timeout_sec"]),
    )
    assert resp.status_code == int(config["expected_forbidden_status"])


def test_account_lockout_policy(driver, config: dict, messages: dict) -> None:
    rows = load_csv(config["data_files"]["users"])
    lock_target = next(r for r in rows if r["expected_login_result"] == config["tokens"]["login_lock_target"])
    wrong_pw = next(r for r in rows if r["expected_login_result"] == config["tokens"]["login_fail"])["password"]
    max_attempts = int(config["max_failed_logins"])

    login_page = LoginPage(driver, config["base_url"], int(config["timeout_sec"]))
    for _ in range(max_attempts):
        login_page.navigate(config["login_path"])
        login_page.sign_in_expecting_error(lock_target["email"], wrong_pw)

    expected_locked = messages[lock_target["expected_message_key"]]
    assert expected_locked in login_page.login_error_text()

    # Even valid password must remain blocked after lockout
    login_page.navigate(config["login_path"])
    login_page.sign_in_expecting_error(lock_target["email"], lock_target["password"])
    assert expected_locked in login_page.login_error_text()
