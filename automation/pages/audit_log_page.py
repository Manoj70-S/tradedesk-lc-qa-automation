"""Page Object for the immutable Audit Trail page."""

from __future__ import annotations

from selenium.webdriver.common.by import By

from automation.pages.base_page import BasePage


class AuditLogPage(BasePage):
    def navigate(self, audit_path: str) -> None:
        self.open(audit_path)
        self.find_visible("audit-heading")

    def filter_by_lc(self, lc_ref: str) -> None:
        self.type_text("audit-filter-input", lc_ref)
        self.click("audit-filter-btn")

    def table_text(self) -> str:
        return self.get_text("audit-log-table")

    def button_labels(self) -> list[str]:
        return [
            el.text.strip()
            for el in self.driver.find_elements(By.CSS_SELECTOR, "[data-testid='audit-log-table'] button, [data-testid='audit-log-table'] a")
        ]
