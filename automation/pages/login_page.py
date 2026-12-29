"""Page Object for authentication (login / logout)."""

from __future__ import annotations

from automation.pages.base_page import BasePage


class LoginPage(BasePage):
    def navigate(self, login_path: str) -> None:
        self.open(login_path)
        self.find_visible("login-email")

    def sign_in(self, email: str, password: str) -> None:
        self.type_text("login-email", email)
        self.type_text("login-password", password)
        self.click_and_wait_reload("login-submit")

    def sign_in_and_wait_dashboard(self, email: str, password: str) -> None:
        self.sign_in(email, password)
        self.find_visible("dashboard-heading")

    def sign_in_expecting_error(self, email: str, password: str) -> None:
        self.sign_in(email, password)
        self.find_visible("login-error")

    def login_error_text(self) -> str:
        return self.get_text("login-error")

    def sign_out_if_logged_in(self) -> None:
        if self.exists("logout-btn"):
            self.click_and_wait_reload("logout-btn")
            self.find_visible("login-email")
