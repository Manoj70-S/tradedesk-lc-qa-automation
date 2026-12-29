"""Suite 04: Data-driven UCP 600 Document Discrepancy Engine tests (from Excel)."""

from __future__ import annotations

import pytest

from automation.pages.lc_detail_page import LcDetailPage
from automation.pages.login_page import LoginPage
from automation.utils.data_loader import get_config, get_user_by_role, load_excel

_CFG = get_config()
_DISC_CASES = load_excel(_CFG["data_files"]["discrepancies"])


@pytest.mark.parametrize("row", _DISC_CASES, ids=[r["case_id"] for r in _DISC_CASES])
def test_ucp600_discrepancy_matrix(driver, config: dict, row: dict[str, str]) -> None:
    exporter = get_user_by_role(config["roles"]["exporter"])
    login_page = LoginPage(driver, config["base_url"], int(config["timeout_sec"]))
    detail_page = LcDetailPage(driver, config["base_url"], int(config["timeout_sec"]))

    # Sign in as Exporter (Beneficiary) and present Invoice + Bill of Lading
    login_page.navigate(config["login_path"])
    login_page.sign_in_and_wait_dashboard(exporter["email"], exporter["password"])
    detail_page.navigate(config["lc_detail_prefix"], row["lc_ref"])
    detail_page.present_documents(row)

    # Assert exact UCP 600 status and sorted discrepancy flag codes
    assert detail_page.status_text() == row["expected_status"]
    assert detail_page.latest_discrepancy_flags() == row["expected_flags"]
