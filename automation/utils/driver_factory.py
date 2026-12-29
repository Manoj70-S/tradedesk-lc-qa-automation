"""WebDriver Step 1: Create a configured Selenium WebDriver session from config.json."""

from __future__ import annotations

import os
from typing import Any

from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.remote.webdriver import WebDriver


def _resolve_headless(config: dict[str, Any]) -> bool:
    override = os.environ.get("TRADEDESK_HEADLESS", "").strip().lower()
    if override in ("1", "true", "yes"):
        return True
    if override in ("0", "false", "no"):
        return False
    return bool(config["headless"])


def create_driver(config: dict[str, Any]) -> WebDriver:
    """Create a fast Chrome or Edge WebDriver session from external config.json."""
    browser = str(config["browser"]).strip().lower()
    headless = _resolve_headless(config)
    width = int(config["window_width"])
    height = int(config["window_height"])

    if browser == "chrome":
        options = ChromeOptions()
        options.page_load_strategy = "eager"
        if headless:
            options.add_argument("--headless=new")
            options.add_argument(f"--window-size={width},{height}")
        else:
            options.add_argument("--start-maximized")
        options.add_argument("--no-first-run")
        options.add_argument("--no-default-browser-check")
        options.add_argument("--disable-extensions")
        options.add_argument("--disable-background-networking")
        options.add_argument("--disable-sync")
        options.add_argument("--disable-default-apps")
        options.add_argument("--disable-popup-blocking")
        options.add_argument("--disable-features=OptimizationHints,MediaRouter,Translate")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.set_capability("goog:loggingPrefs", {"browser": "ALL"})
        return webdriver.Chrome(options=options)

    if browser == "edge":
        options = EdgeOptions()
        options.page_load_strategy = "eager"
        if headless:
            options.add_argument("--headless=new")
            options.add_argument(f"--window-size={width},{height}")
        else:
            options.add_argument("--start-maximized")
        options.add_argument("--no-first-run")
        options.add_argument("--disable-extensions")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        return webdriver.Edge(options=options)

    raise ValueError(f"Unsupported browser in config.json: {browser}")
