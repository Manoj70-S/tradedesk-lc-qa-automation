"""Page Object for submitting new Letter of Credit applications."""

from __future__ import annotations

from automation.pages.base_page import BasePage


class LcApplicationPage(BasePage):
    def navigate(self, new_lc_path: str) -> None:
        self.open(new_lc_path)
        self.find_visible("lc-amount")

    def submit_application(self, row: dict[str, str]) -> None:
        self.select_value("lc-beneficiary", row["beneficiary"])
        self.select_value("lc-currency", row["currency"])
        self.type_text("lc-amount", row["amount"])
        self.type_text("lc-fx-rate", row["fx_rate"])
        self.type_text("lc-commission-pct", row["commission_pct"])
        self.type_text("lc-tolerance-pct", row["tolerance_pct"])
        self.type_text("lc-latest-ship-date", row["latest_ship_date"])
        self.type_text("lc-expiry-date", row["expiry_date"])
        self.type_text("lc-pol", row["pol"])
        self.type_text("lc-pod", row["pod"])
        self.type_text("lc-hs-code", row["hs_code"])
        partial = row["partial_shipment_allowed"].strip().lower() == "true"
        self.set_checkbox("lc-partial-allowed", partial)
        self.click_and_wait_reload("lc-submit-btn")

    def form_error_text(self) -> str:
        return self.get_text("lc-form-error")
