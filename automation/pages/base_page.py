"""BasePage implementing WebDriver Steps 2-4 with explicit WebDriverWait."""

from __future__ import annotations

from selenium.common.exceptions import StaleElementReferenceException, WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait


class BasePage:
    def __init__(self, driver: WebDriver, base_url: str, timeout_sec: int) -> None:
        self.driver = driver
        self.base_url = base_url.rstrip("/")
        self.wait = WebDriverWait(driver, timeout_sec)

    # WebDriver Step 2: Navigate to a web page
    def open(self, path: str) -> None:
        self.driver.get(f"{self.base_url}{path}")

    # WebDriver Step 3: Locate web elements
    def by_testid(self, testid: str) -> tuple[str, str]:
        return (By.CSS_SELECTOR, f"[data-testid='{testid}']")

    def find_visible(self, testid: str) -> WebElement:
        return self.wait.until(EC.visibility_of_element_located(self.by_testid(testid)))

    def find_clickable(self, testid: str) -> WebElement:
        return self.wait.until(EC.element_to_be_clickable(self.by_testid(testid)))

    def exists(self, testid: str) -> bool:
        return len(self.driver.find_elements(*self.by_testid(testid))) > 0

    # WebDriver Step 4: Perform actions on located elements
    def type_text(self, testid: str, value: str) -> None:
        el = self.find_visible(testid)
        el.clear()
        el.send_keys(value)

    def click(self, testid: str) -> None:
        self.find_clickable(testid).click()

    def click_and_wait_reload(self, testid: str) -> None:
        """Click a submit control and wait until the resulting page reload replaces it."""
        el = self.find_clickable(testid)
        el.click()

        def _node_replaced(_driver) -> bool:
            try:
                _ = el.is_enabled()
                return False
            except StaleElementReferenceException:
                return True
            except WebDriverException as exc:
                if "does not belong to the document" in str(exc):
                    return True
                raise

        self.wait.until(_node_replaced)

    def select_value(self, testid: str, value: str) -> None:
        el = self.find_visible(testid)
        Select(el).select_by_value(value)

    def set_checkbox(self, testid: str, checked: bool) -> None:
        el = self.wait.until(EC.presence_of_element_located(self.by_testid(testid)))
        if el.is_selected() != checked:
            el.click()

    def get_text(self, testid: str) -> str:
        return self.find_visible(testid).text.strip()

    def page_text(self) -> str:
        return self.driver.find_element(By.TAG_NAME, "body").text
