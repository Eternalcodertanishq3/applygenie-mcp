"""Playwright browser lifecycle management for ApplyGenie.

Manages persistent browser contexts with advanced anti-detection and biometric capabilities.
"""

import base64
import logging
import os
from pathlib import Path
from typing import Any, Optional

try:
    from playwright.sync_api import sync_playwright, Page, Browser, BrowserContext, Playwright
except ImportError:
    sync_playwright = None

from applygenie.browser.anti_detection import (
    ChallengeStatus,
    HardwareProfile,
    detect_challenge,
    get_anti_detection_args,
    get_realistic_user_agent,
    get_realistic_viewport,
    human_click,
    human_type,
    inject_anti_detection_scripts,
    wait_for_challenge_resolution,
)

logger = logging.getLogger(__name__)


class BrowserEngine:
    def __init__(self, hardware_profile: Optional[HardwareProfile] = None) -> None:
        self.hardware_profile = hardware_profile
        self.playwright: Optional[Playwright] = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self._playwright_context = None

    def launch(self, headless: bool = False) -> str:
        if sync_playwright is None:
            raise RuntimeError("playwright is not installed. Run 'uv pip install playwright' and 'playwright install'")

        self._playwright_context = sync_playwright()
        self.playwright = self._playwright_context.start()

        user_data_dir = Path.home() / ".applygenie" / "browser_data"
        user_data_dir.mkdir(parents=True, exist_ok=True)

        args = get_anti_detection_args()
        viewport = get_realistic_viewport(self.hardware_profile)
        user_agent = get_realistic_user_agent(self.hardware_profile)

        self.context = self.playwright.chromium.launch_persistent_context(
            user_data_dir=str(user_data_dir),
            headless=headless,
            args=args,
            user_agent=user_agent,
            viewport=viewport,
            locale="en-US",
            timezone_id="America/New_York",
            bypass_csp=True,
        )
        self.browser = self.context.browser

        # Pre-navigation anti-detection: Apply stealth init scripts to context before navigating to any URL
        try:
            inject_anti_detection_scripts(self.context, profile=self.hardware_profile)
        except Exception as e:
            logger.warning(f"Could not inject anti-detection scripts into browser context: {e}")

        if len(self.context.pages) > 0:
            self.page = self.context.pages[0]
        else:
            self.page = self.context.new_page()

        return (self.page.title() if hasattr(self.page, "title") else "") or "Ready"

    def get_page(self) -> Page:
        if self.page is None:
            if self.context is None:
                self.launch()
            if self.page is None and self.context is not None:
                self.page = self.context.new_page()
        return self.page

    def navigate(self, url: str, wait_challenge: bool = True) -> str:
        page = self.get_page()
        try:
            inject_anti_detection_scripts(page, profile=self.hardware_profile)
        except Exception:
            pass

        try:
            page.goto(url, wait_until="domcontentloaded", timeout=25000)
        except Exception as e:
            logger.warning(f"Navigation warning: {e}")

        if wait_challenge:
            try:
                challenge = wait_for_challenge_resolution(page, timeout=4.0)
                if challenge.detected and not challenge.resolved:
                    logger.info(f"Active challenge detected on {url}: {challenge.message}")
            except Exception as e:
                logger.debug(f"Challenge radar check notice: {e}")

        return page.title() if hasattr(page, "title") else "Ready"

    def check_challenge(self) -> ChallengeStatus:
        """Inspect active page for bot detection challenges (Cloudflare, reCAPTCHA, etc.)."""
        page = self.get_page()
        return detect_challenge(page)

    def wait_for_challenge(self, timeout: float = 12.0) -> ChallengeStatus:
        """Wait for background challenge resolution on active page."""
        page = self.get_page()
        return wait_for_challenge_resolution(page, timeout=timeout)

    def human_click(self, selector: str, button: str = "left") -> bool:
        """Perform biometric kinetic click with Bézier trajectory on active page."""
        page = self.get_page()
        return human_click(page, selector, button=button)

    def human_type(self, selector: str, text: str) -> bool:
        """Type into an input with realistic keystroke dynamics and jitter."""
        page = self.get_page()
        return human_type(page, selector, text)

    def close(self) -> None:
        if self.context:
            self.context.close()
            self.context = None
        if self.playwright:
            self.playwright.stop()
            self.playwright = None
            self._playwright_context = None
        self.browser = None
        self.page = None

    def get_page_text(self) -> str:
        page = self.get_page()
        return page.evaluate("document.body.innerText")

    def get_page_screenshot(self) -> str:
        page = self.get_page()
        screenshot_bytes = page.screenshot(full_page=True)
        return base64.b64encode(screenshot_bytes).decode("utf-8")

    def get_accessibility_tree(self) -> Any:
        """Get accessibility tree snapshot for observing ARIA roles, comboboxes, and dialogs."""
        page = self.get_page()
        if hasattr(page, "accessibility") and hasattr(page.accessibility, "snapshot"):
            try:
                snap = page.accessibility.snapshot()
                if snap is not None:
                    return snap
            except Exception as e:
                logger.warning(f"accessibility.snapshot warning: {e}")
        if hasattr(page, "aria_snapshot"):
            try:
                return page.aria_snapshot()
            except Exception as e:
                logger.warning(f"aria_snapshot warning: {e}")
        return {}

    @property
    def is_running(self) -> bool:
        return self.context is not None
