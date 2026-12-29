"""Page Object for LC detail, Maker-Checker reviews, UCP 600 doc checks, and amendments."""

from __future__ import annotations

from automation.pages.base_page import BasePage


class LcDetailPage(BasePage):
    def navigate(self, lc_detail_prefix: str, lc_ref: str) -> None:
        self.open(f"{lc_detail_prefix}{lc_ref}")
        self.find_visible("detail-lc-ref")

    def status_text(self) -> str:
        return self.get_text("detail-lc-status")

    def version_text(self) -> str:
        return self.get_text("detail-lc-version")

    def principal_inr(self) -> str:
        return self.get_text("detail-principal-inr")

    def commission_inr(self) -> str:
        return self.get_text("detail-commission-inr")

    def total_inr(self) -> str:
        return self.get_text("detail-total-inr")

    def flash_error_text(self) -> str:
        return self.get_text("flash-error")

    def flash_success_text(self) -> str:
        return self.get_text("flash-success")

    def officer_action(self, decision: str, remarks: str, approve_token: str) -> None:
        self.type_text("officer-remarks", remarks)
        if decision == approve_token:
            self.click_and_wait_reload("officer-approve-btn")
        else:
            self.click_and_wait_reload("officer-reject-btn")

    def manager_action(self, decision: str, remarks: str, approve_token: str) -> None:
        self.type_text("manager-remarks", remarks)
        if decision == approve_token:
            self.click_and_wait_reload("manager-approve-btn")
        else:
            self.click_and_wait_reload("manager-reject-btn")

    def present_documents(self, row: dict[str, str]) -> None:
        self.type_text("doc-invoice-amount", row["invoice_amount"])
        self.type_text("doc-bl-ship-date", row["bl_ship_date"])
        self.type_text("doc-presentation-date", row["presentation_date"])
        self.type_text("doc-inv-pol", row["inv_pol"])
        self.type_text("doc-inv-pod", row["inv_pod"])
        self.type_text("doc-bl-pol", row["bl_pol"])
        self.type_text("doc-bl-pod", row["bl_pod"])
        self.type_text("doc-inv-hs-code", row["inv_hs_code"])
        partial = row["partial_flag"].strip().lower() == "true"
        self.set_checkbox("doc-partial-flag", partial)
        self.click_and_wait_reload("doc-submit-btn")

    def latest_discrepancy_flags(self) -> str:
        return self.get_text("latest-discrepancy-flags")

    def submit_amendment(self, field_name: str, new_value: str, remarks: str) -> None:
        self.select_value("amend-field", field_name)
        self.type_text("amend-new-value", new_value)
        self.type_text("amend-remarks", remarks)
        self.click_and_wait_reload("amend-submit-btn")

    def exporter_accept_amendment(self) -> None:
        self.click_and_wait_reload("amend-accept-btn")

    def manager_approve_amendment(self) -> None:
        self.click_and_wait_reload("amend-manager-approve-btn")

    def latest_amend_status(self) -> str:
        return self.get_text("latest-amend-status")

    def audit_table_text(self) -> str:
        return self.get_text("lc-audit-table")
