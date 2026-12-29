"""Page Object for the role-aware Trade Finance Dashboard."""

from __future__ import annotations

from automation.pages.base_page import BasePage


class DashboardPage(BasePage):
    def heading_text(self) -> str:
        return self.get_text("dashboard-heading")

    def current_role(self) -> str:
        return self.get_text("current-user-role")

    def open_new_lc(self) -> None:
        self.click("nav-new-lc")
        self.find_visible("lc-amount")

    def open_lc(self, lc_ref: str) -> None:
        self.click(f"view-lc-{lc_ref}")
        self.find_visible("detail-lc-ref")

    def open_audit(self) -> None:
        self.click("nav-audit")
        self.find_visible("audit-heading")

    def error_403_text(self) -> str:
        return self.get_text("error-403")
