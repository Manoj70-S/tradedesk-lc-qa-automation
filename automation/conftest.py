"""Pytest configuration managing WebDriver lifecycle (Steps 1, 6, 7) and Jira hook."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Generator

import pytest
from selenium.webdriver.remote.webdriver import WebDriver

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from automation.utils.data_loader import get_config, get_messages  # noqa: E402
from automation.utils.driver_factory import create_driver  # noqa: E402
from automation.utils.jira_client import create_jira_bug  # noqa: E402
from automation.utils.report_helper import capture_browser_console, capture_screenshot  # noqa: E402


@pytest.fixture(scope="session")
def config() -> dict:
    return get_config()


@pytest.fixture(scope="session")
def messages() -> dict:
    return get_messages()


@pytest.fixture(scope="function")
def driver(config: dict, request: pytest.FixtureRequest) -> Generator[WebDriver, None, None]:
    # WebDriver Step 1: Create a WebDriver session
    web_driver = create_driver(config)
    request.node._webdriver = web_driver
    try:
        yield web_driver
    finally:
        # WebDriver Step 7: End the session cleanly (guaranteed even on failure)
        web_driver.quit()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo):
    """WebDriver Step 6: Attach screenshots & browser console logs to HTML report."""
    outcome = yield
    report = outcome.get_result()

    if report.when != "call":
        return

    web_driver: WebDriver | None = getattr(item, "_webdriver", None)
    if web_driver is None:
        return

    cfg = get_config()
    pytest_html = item.config.pluginmanager.getplugin("html")
    extras = list(getattr(report, "extras", []))

    if report.failed:
        shot_path, b64_png = capture_screenshot(web_driver, cfg["screenshot_dir"], item.nodeid)
        console_entries = capture_browser_console(web_driver)
        if pytest_html is not None:
            extras.append(pytest_html.extras.png(b64_png, name=f"Failure Screenshot: {shot_path.name}"))
            if console_entries:
                extras.append(
                    pytest_html.extras.text(
                        json.dumps(console_entries, indent=2),
                        name="Browser Console Logs",
                    )
                )
        # Optional Jira REST API auto-bug-filing (active only when env vars are set)
        create_jira_bug(
            config=cfg,
            summary=f"[Automated QA Failure] {item.nodeid}",
            description=(
                f"Test failed: {item.nodeid}\n"
                f"URL: {web_driver.current_url}\n"
                f"Details:\n{report.longreprtext}"
            ),
            screenshot_path=shot_path,
        )

    report.extras = extras
