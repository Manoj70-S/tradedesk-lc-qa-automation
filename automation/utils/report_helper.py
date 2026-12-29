"""WebDriver Step 6 helper: Capture screenshots and browser console logs."""

from __future__ import annotations

import base64
import re
from datetime import datetime, timezone
from pathlib import Path

from selenium.webdriver.remote.webdriver import WebDriver

from automation.utils.data_loader import PROJECT_ROOT


def _safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("_")[:120]


def capture_screenshot(driver: WebDriver, screenshot_dir_rel: str, test_name: str) -> tuple[Path, str]:
    target_dir = PROJECT_ROOT / screenshot_dir_rel
    target_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = target_dir / f"{_safe_name(test_name)}_{ts}.png"
    png_bytes = driver.get_screenshot_as_png()
    path.write_bytes(png_bytes)
    b64 = base64.b64encode(png_bytes).decode("ascii")
    return path, b64


def capture_browser_console(driver: WebDriver) -> list[dict]:
    try:
        return driver.get_log("browser")
    except Exception:
        return []
