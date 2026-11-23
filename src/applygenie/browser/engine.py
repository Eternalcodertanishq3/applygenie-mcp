"""Playwright browser lifecycle management for ApplyGenie.

Manages persistent and ephemeral browser contexts with advanced anti-detection,
biometric capabilities, context pooling, optimized startup, and robust resource cleanup.
"""

import atexit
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

# Startup optimization arguments for Chromium
PERFORMANCE_OPTIMIZATION_ARGS = [
    "--disable-background-networking",
    "--disable-background-timer-throttling",
    "--disable-backgrounding-occluded-windows",
    "--disable-breakpad",
    "--disable-component-update",
    "--disable-default-apps",
    "--disable-domain-reliability",
    "--disable-hang-monitor",
    "--disable-ipc-flooding-protection",
    "--disable-renderer-backgrounding",
]


class BrowserContextPool:
    """Manages a pool of isolated browser contexts for high-throughput, leak-free automation."""

    def __init__(
        self,
        browser: Any,
        hardware_profile: Optional[HardwareProfile] = None,
        max_contexts: int = 5,
    ) -> None:
        self.browser = browser
        self.hardware_profile = hardware_profile
        self.max_contexts = max_contexts
        self._available_contexts: list[Any] = []
        self._active_contexts: set[Any] = set()

    def acquire_context(self) -> Any:
        """Acquire an isolated browser context from the pool or create a new one."""
        # Clean up any closed contexts
        self._available_contexts = [
            c for c in self._available_contexts if self._is_context_alive(c)
        ]

        if self._available_contexts:
            ctx = self._available_contexts.pop()
            self._active_contexts.add(ctx)
            return ctx

        if len(self._active_contexts) < self.max_contexts and self.browser is not None:
            viewport = get_realistic_viewport(self.hardware_profile)
            user_agent = get_realistic_user_agent(self.hardware_profile)
            ctx = self.browser.new_context(
                viewport=viewport,
                user_agent=user_agent,
                locale="en-US",
                timezone_id="America/New_York",
                bypass_csp=True,
            )
            try:
                inject_anti_detection_scripts(ctx, profile=self.hardware_profile)
            except Exception as e:
                logger.debug(f"Context injection notice: {e}")
            self._active_contexts.add(ctx)
            return ctx

        # If pool capacity is reached, reuse an active context or fallback
        if self._active_contexts:
            return next(iter(self._active_contexts))

        raise RuntimeError("No available browser context could be acquired.")

    def release_context(self, context: Any) -> None:
        """Return a context to the pool or close it if exceeding capacity."""
        if context in self._active_contexts:
            self._active_contexts.remove(context)
            if self._is_context_alive(context):
                if len(self._available_contexts) < self.max_contexts:
                    # Clear cookies and local storage between acquisitions
                    try:
                        if hasattr(context, "clear_cookies"):
                            context.clear_cookies()
                    except Exception:
                        pass
                    self._available_contexts.append(context)
                else:
                    try:
                        context.close()
                    except Exception:
                        pass

    def acquire_page(self) -> Any:
        """Acquire a clean page from an available context."""
        ctx = self.acquire_context()
        if hasattr(ctx, "pages") and len(ctx.pages) > 0 and self._is_page_alive(ctx.pages[0]):
            return ctx.pages[0]
        return ctx.new_page()

    def release_page(self, page: Any) -> None:
        """Close page and return its context to the pool."""
        if page is None:
            return
        ctx = getattr(page, "context", None)
        try:
            if hasattr(page, "close"):
                page.close()
        except Exception:
            pass
        if ctx:
            self.release_context(ctx)

    def close_all(self) -> None:
        """Close all pooled contexts."""
        for ctx in list(self._active_contexts) + list(self._available_contexts):
            try:
                ctx.close()
            except Exception:
                pass
        self._active_contexts.clear()
        self._available_contexts.clear()

    @staticmethod
    def _is_context_alive(ctx: Any) -> bool:
        try:
            if hasattr(ctx, "is_closed") and callable(ctx.is_closed):
                return not ctx.is_closed()
            return True
        except Exception:
            return False

    @staticmethod
    def _is_page_alive(p: Any) -> bool:
        try:
            if hasattr(p, "is_closed") and callable(p.is_closed):
                return not p.is_closed()
            return True
        except Exception:
            return False


class BrowserEngine:
    def __init__(
        self,
        hardware_profile: Optional[HardwareProfile] = None,
        persistent: bool = True,
        max_pooled_contexts: int = 5,
    ) -> None:
        self.hardware_profile = hardware_profile
        self.persistent = persistent
        self.max_pooled_contexts = max_pooled_contexts
        self.playwright: Optional[Playwright] = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self._playwright_context = None
        self._pool: Optional[BrowserContextPool] = None
        self._atexit_registered = False

    def launch(self, headless: bool = False) -> str:
        if sync_playwright is None:
            raise RuntimeError("playwright is not installed. Run 'uv pip install playwright' and 'playwright install'")

        self._playwright_context = sync_playwright()
        self.playwright = self._playwright_context.start()

        # Combine anti-detection args with performance optimization flags
        args = get_anti_detection_args() + PERFORMANCE_OPTIMIZATION_ARGS
        viewport = get_realistic_viewport(self.hardware_profile)
        user_agent = get_realistic_user_agent(self.hardware_profile)

        if self.persistent:
            user_data_dir = Path.home() / ".applygenie" / "browser_data"
            user_data_dir.mkdir(parents=True, exist_ok=True)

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
        else:
            self.browser = self.playwright.chromium.launch(
                headless=headless,
                args=args,
            )
            self.context = self.browser.new_context(
                viewport=viewport,
                user_agent=user_agent,
                locale="en-US",
                timezone_id="America/New_York",
                bypass_csp=True,
            )

        # Initialize browser context pool
        if self.browser:
            self._pool = BrowserContextPool(
                browser=self.browser,
                hardware_profile=self.hardware_profile,
                max_contexts=self.max_pooled_contexts,
            )

        # Pre-navigation anti-detection: Apply stealth init scripts to context
        try:
            inject_anti_detection_scripts(self.context, profile=self.hardware_profile)
        except Exception as e:
            logger.warning(f"Could not inject anti-detection scripts into browser context: {e}")

        if hasattr(self.context, "pages") and len(self.context.pages) > 0:
            self.page = self.context.pages[0]
        elif hasattr(self.context, "new_page"):
            self.page = self.context.new_page()

        # Register robust automatic cleanup on Python exit
        if not self._atexit_registered:
            atexit.register(self.close)
            self._atexit_registered = True

        return (self.page.title() if hasattr(self.page, "title") else "") or "Ready"

    def get_page(self) -> Page:
        """Get or recreate an active, healthy page."""
        page_dead = False
        if self.page is not None and hasattr(self.page, "is_closed") and callable(self.page.is_closed):
            try:
                res = self.page.is_closed()
                if isinstance(res, bool):
                    page_dead = res
            except Exception:
                page_dead = False

        if self.page is None or page_dead:
            if self.context is None:
                self.launch()
            if self.page is None and self.context is not None:
                self.page = self.context.new_page()
        return self.page

    def new_page(self) -> Page:
        """Open a new tab in the active context."""
        if self.context is None:
            self.launch()
        self.page = self.context.new_page()
        try:
            inject_anti_detection_scripts(self.page, profile=self.hardware_profile)
        except Exception:
            pass
        return self.page

    def list_pages(self) -> list[Page]:
        """List all active tabs."""
        if self.context and hasattr(self.context, "pages"):
            return [p for p in self.context.pages if not (hasattr(p, "is_closed") and p.is_closed())]
        return [self.page] if self.page else []

    def close_page(self, page: Optional[Page] = None) -> None:
        """Close specified page or active page."""
        target_page = page or self.page
        if target_page:
            try:
                target_page.close()
            except Exception:
                pass
            if target_page == self.page:
                pages = self.list_pages()
                self.page = pages[0] if pages else None

    def acquire_pooled_context(self) -> Any:
        """Acquire an isolated context from the pool for concurrent tasks."""
        if not self._pool:
            if not self.is_running:
                self.launch()
            if self.browser:
                self._pool = BrowserContextPool(
                    browser=self.browser,
                    hardware_profile=self.hardware_profile,
                    max_contexts=self.max_pooled_contexts,
                )
        if self._pool:
            return self._pool.acquire_context()
        return self.context

    def release_pooled_context(self, ctx: Any) -> None:
        """Release an acquired pooled context."""
        if self._pool:
            self._pool.release_context(ctx)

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
        """Robust resource teardown closing pools, pages, contexts, browser, and playwright."""
        if self._pool:
            try:
                self._pool.close_all()
            except Exception:
                pass
            self._pool = None

        if self.context:
            try:
                self.context.close()
            except Exception:
                pass
            self.context = None

        if self.browser:
            try:
                self.browser.close()
            except Exception:
                pass
            self.browser = None

        if self.playwright:
            try:
                self.playwright.stop()
            except Exception:
                pass
            self.playwright = None
            self._playwright_context = None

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

    def __enter__(self) -> "BrowserEngine":
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()
