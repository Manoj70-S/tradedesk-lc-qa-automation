"""Suite 02: Data-driven LC application, FX conversion, rounding, and credit-limit boundary tests."""

from __future__ import annotations

import pytest

from automation.pages.lc_application_page import LcApplicationPage
from automation.pages.lc_detail_page import LcDetailPage
from automation.pages.login_page import LoginPage
from automation.utils.data_loader import get_config, get_user_by_role, load_excel

_CFG = get_config()
_APP_CASES = load_excel(_CFG["data_files"]["applications"])


@pytest.mark.parametrize("row", _APP_CASES, ids=[r["case_id"] for r in _APP_CASES])
def test_lc_application_matrix(driver, config: dict, messages: dict, row: dict[str, str]) -> None:
    importer = get_user_by_role(config["roles"]["importer"])
    login_page = LoginPage(driver, config["base_url"], int(config["timeout_sec"]))
    app_page = LcApplicationPage(driver, config["base_url"], int(config["timeout_sec"]))
    detail_page = LcDetailPage(driver, config["base_url"], int(config["timeout_sec"]))

    # Sign in using external users.csv credentials
    login_page.navigate(config["login_path"])
    login_page.sign_in_and_wait_dashboard(importer["email"], importer["password"])

    # Submit LC application using external lc_applications.xlsx row
    app_page.navigate(config["new_lc_path"])
    app_page.submit_application(row)

    expected_msg = messages[row["expected_message_key"]]
    if row["expected_outcome"] == config["tokens"]["outcome_success"]:
        assert detail_page.status_text() == expected_msg
        assert detail_page.principal_inr() == row["expected_principal_inr"]
        assert detail_page.commission_inr() == row["expected_commission_inr"]
        assert detail_page.total_inr() == row["expected_total_inr"]
    else:
        assert expected_msg in app_page.form_error_text()
