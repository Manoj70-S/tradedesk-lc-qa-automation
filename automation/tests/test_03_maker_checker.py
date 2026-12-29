"""Suite 03: Data-driven Maker-Checker workflow & mandatory rejection-remarks tests."""

from __future__ import annotations

import pytest

from automation.pages.lc_detail_page import LcDetailPage
from automation.pages.login_page import LoginPage
from automation.utils.data_loader import get_config, get_user_by_role, load_csv

_CFG = get_config()
_WF_CASES = load_csv(_CFG["data_files"]["workflow"])


@pytest.mark.parametrize("row", _WF_CASES, ids=[r["case_id"] for r in _WF_CASES])
def test_maker_checker_workflow(driver, config: dict, messages: dict, row: dict[str, str]) -> None:
    login_page = LoginPage(driver, config["base_url"], int(config["timeout_sec"]))
    detail_page = LcDetailPage(driver, config["base_url"], int(config["timeout_sec"]))

    officer = get_user_by_role(config["roles"]["officer"])
    manager = get_user_by_role(config["roles"]["manager"])
    approve_tok = messages["decision_approve"]
    reject_tok = messages["decision_reject"]
    tokens = config["tokens"]
    stage = row["stage"]

    if stage == tokens["stage_full_approve"]:
        login_page.navigate(config["login_path"])
        login_page.sign_in_and_wait_dashboard(officer["email"], officer["password"])
        detail_page.navigate(config["lc_detail_prefix"], row["lc_ref"])
        detail_page.officer_action(approve_tok, row["remarks"], approve_tok)
        assert detail_page.status_text() == messages["status_officer_reviewed"]
        login_page.sign_out_if_logged_in()

        login_page.sign_in_and_wait_dashboard(manager["email"], manager["password"])
        detail_page.navigate(config["lc_detail_prefix"], row["lc_ref"])
        detail_page.manager_action(approve_tok, row["remarks"], approve_tok)
        assert detail_page.status_text() == row["expected_status"]
        assert messages[row["expected_message_key"]] == detail_page.status_text()

    elif stage == tokens["stage_officer_reject_empty"]:
        login_page.navigate(config["login_path"])
        login_page.sign_in_and_wait_dashboard(officer["email"], officer["password"])
        detail_page.navigate(config["lc_detail_prefix"], row["lc_ref"])
        detail_page.officer_action(reject_tok, row["remarks"], approve_tok)
        assert messages[row["expected_message_key"]] in detail_page.flash_error_text()
        assert detail_page.status_text() == row["expected_status"]

    elif stage == tokens["stage_officer_reject_valid"]:
        login_page.navigate(config["login_path"])
        login_page.sign_in_and_wait_dashboard(officer["email"], officer["password"])
        detail_page.navigate(config["lc_detail_prefix"], row["lc_ref"])
        detail_page.officer_action(reject_tok, row["remarks"], approve_tok)
        assert detail_page.status_text() == row["expected_status"]

    elif stage == tokens["stage_manager_reject_valid"]:
        login_page.navigate(config["login_path"])
        login_page.sign_in_and_wait_dashboard(manager["email"], manager["password"])
        detail_page.navigate(config["lc_detail_prefix"], row["lc_ref"])
        detail_page.manager_action(reject_tok, row["remarks"], approve_tok)
        assert detail_page.status_text() == row["expected_status"]
