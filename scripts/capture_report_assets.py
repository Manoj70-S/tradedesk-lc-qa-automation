"""Captures real high-resolution screenshots of TradeDesk LC pages & HTML test reports."""

from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "report" / "assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)


def load_config() -> dict:
    return json.loads((ROOT / "data" / "config.json").read_text(encoding="utf-8"))


def load_users() -> dict[str, dict[str, str]]:
    out = {}
    with (ROOT / "data" / "users.csv").open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            if row["seed_account"].lower() == "true" and row["expected_login_result"] == "SUCCESS":
                out[row["role"]] = row
    return out


def make_driver(w: int = 1280, h: int = 800) -> webdriver.Chrome:
    opts = Options()
    opts.add_argument("--headless=new")
    opts.add_argument(f"--window-size={w},{h}")
    opts.add_argument("--force-device-scale-factor=1.5")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--no-sandbox")
    return webdriver.Chrome(options=opts)


def wait_id(driver: webdriver.Chrome, testid: str, timeout: int = 10):
    return WebDriverWait(driver, timeout).until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, f"[data-testid='{testid}']"))
    )


def login(driver: webdriver.Chrome, base_url: str, user: dict[str, str]) -> None:
    driver.get(f"{base_url}/login")
    wait_id(driver, "login-email").send_keys(user["email"])
    wait_id(driver, "login-password").send_keys(user["password"])
    btn = wait_id(driver, "login-submit")
    btn.click()
    WebDriverWait(driver, 10).until(EC.staleness_of(btn))
    wait_id(driver, "dashboard-heading")


def logout(driver: webdriver.Chrome) -> None:
    btn = driver.find_elements(By.CSS_SELECTOR, "[data-testid='logout-btn']")
    if btn:
        el = btn[0]
        el.click()
        WebDriverWait(driver, 10).until(EC.staleness_of(el))
        wait_id(driver, "login-email")


def shot(driver: webdriver.Chrome, filename: str) -> None:
    time.sleep(0.15)
    out = ASSETS_DIR / filename
    driver.save_screenshot(str(out))
    print(f"Captured {out.name}")


def main() -> None:
    cfg = load_config()
    base_url = cfg["base_url"].rstrip("/")
    users = load_users()
    driver = make_driver(1280, 820)
    try:
        # 1. Login page
        driver.get(f"{base_url}/login")
        wait_id(driver, "login-email")
        shot(driver, "01_login.png")

        # 2. Importer Dashboard
        login(driver, base_url, users["Importer"])
        shot(driver, "02_dashboard_importer.png")

        # 3. New LC Application form
        driver.get(f"{base_url}/lc/new")
        wait_id(driver, "lc-amount")
        shot(driver, "03_lc_new.png")

        # 4. RBAC 403 Access Denied
        driver.get(f"{base_url}/bank/approve")
        wait_id(driver, "error-403")
        shot(driver, "04_rbac_403.png")

        # 5. LC Detail Compliant (LC-SEED-D01 — post-test-run DB has real presentation + audit trail!)
        driver.get(f"{base_url}/lc/LC-SEED-D01")
        wait_id(driver, "detail-lc-ref")
        shot(driver, "05_lc_detail_compliant.png")

        # 6. LC Detail Discrepant (LC-SEED-D09 — HS_CODE_MISMATCH,PARTIAL_SHIPMENT_NOT_ALLOWED)
        driver.get(f"{base_url}/lc/LC-SEED-D09")
        wait_id(driver, "detail-lc-ref")
        shot(driver, "06_lc_detail_discrepant.png")

        # 7. LC Detail Amended v2 (LC-SEED-A01)
        driver.get(f"{base_url}/lc/LC-SEED-A01")
        wait_id(driver, "detail-lc-ref")
        shot(driver, "07_lc_detail_amended.png")

        # 8. Immutable Audit Trail
        driver.get(f"{base_url}/audit")
        wait_id(driver, "audit-log-table")
        shot(driver, "08_audit_trail.png")

        # 9. Bank Manager Approval Queue
        logout(driver)
        login(driver, base_url, users["Bank Manager"])
        driver.get(f"{base_url}/bank/approve")
        wait_id(driver, "approve-queue-heading")
        shot(driver, "09_bank_manager_queue.png")

        # 10. Clean HTML Test Report (37/37 PASS)
        report_file = (ROOT / "automation" / "reports" / "tradedesk_lc_report.html").resolve()
        driver.get(report_file.as_uri())
        time.sleep(0.3)
        shot(driver, "10_html_report_clean.png")

        # 11. Seeded-Bug HTML Report (DISC-02 / TDLC-BUG-1 failure)
        bug_report_file = (ROOT / "automation" / "reports" / "seed_bugs_report.html").resolve()
        if bug_report_file.exists():
            driver.get(bug_report_file.as_uri())
            time.sleep(0.3)
            shot(driver, "11_html_report_seed_bug.png")
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
