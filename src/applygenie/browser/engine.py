"""Playwright browser lifecycle management for ApplyGenie.

Manages persistent and ephemeral browser contexts with advanced anti-detection,
biometric capabilities, context pooling, optimized startup, and robust resource cleanup.
"""

import atexit
import base64
from collections import deque
import logging
import os
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

from applygenie import config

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
        self._network_logs: deque[dict[str, Any]] = deque(maxlen=500)
        self._console_logs: deque[dict[str, Any]] = deque(maxlen=500)
        self._dialog_action: dict[str, Any] = {"action": "dismiss", "prompt_text": None, "history": []}
        self._attached_pages: set[int] = set()
        self.last_challenge_status: Optional[ChallengeStatus] = None

    @staticmethod
    def validate_url(url: str) -> None:
        """Restrict browser navigation to http(s) and about:blank (blocks file://, javascript:, metadata IPs)."""
        if not url or not isinstance(url, str):
            raise ValueError(f"Invalid browser URL: {url}")
        cleaned = url.strip()
        if cleaned == "about:blank":
            return
        parsed = urlparse(cleaned)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError(f"Blocked unsupported browser URL scheme: {url}")
        hostname = (parsed.hostname or "").lower().strip("[]")
        if hostname in ("169.254.169.254", "metadata.google.internal", "100.100.100.200"):
            raise ValueError(f"Blocked metadata endpoint URL: {url}")

    def _get_user_data_dir(self) -> Path:
        env_dir = os.getenv("APPLYGENIE_DATA_DIR")
        if env_dir:
            return Path(env_dir) / "browser_data"
        return config.BROWSER_DATA_DIR

    def _attach_page_listeners(self, page: Any) -> None:
        """Attach console, network, and optional dialog observability listeners to a Playwright Page."""
        if page is None or not hasattr(page, "on") or not callable(page.on):
            return
        pid = id(page)
        if pid in self._attached_pages:
            return
        self._attached_pages.add(pid)
        try:
            def _on_console(msg: Any) -> None:
                try:
                    self._console_logs.append({
                        "type": getattr(msg, "type", "log"),
                        "text": getattr(msg, "text", str(msg)),
                    })
                except Exception:
                    pass

            def _on_response(resp: Any) -> None:
                try:
                    req = getattr(resp, "request", None)
                    self._network_logs.append({
                        "url": getattr(resp, "url", ""),
                        "status": getattr(resp, "status", None),
                        "ok": getattr(resp, "ok", None),
                        "method": getattr(req, "method", "GET") if req else "GET",
                        "resource_type": getattr(req, "resource_type", "other") if req else "other",
                    })
                except Exception:
                    pass

            def _on_request_failed(req: Any) -> None:
                try:
                    self._network_logs.append({
                        "url": getattr(req, "url", ""),
                        "status": 0,
                        "ok": False,
                        "method": getattr(req, "method", "GET"),
                        "resource_type": getattr(req, "resource_type", "other"),
                        "failure": getattr(req, "failure", "failed"),
                    })
                except Exception:
                    pass

            page.on("console", _on_console)
            page.on("response", _on_response)
            page.on("requestfailed", _on_request_failed)
        except Exception as e:
            logger.debug(f"Page listener attachment notice: {e}")

    def _launch_with_fallback(self, headless: bool, args: list[str], viewport: dict[str, int], user_agent: str) -> None:
        """Launch Playwright Chromium, automatically falling back across channels and ephemeral contexts."""
        channels_to_try: list[str | None] = []
        if config.BROWSER_CHANNEL:
            channels_to_try.append(config.BROWSER_CHANNEL)
        channels_to_try.extend([None, "chrome", "msedge"])
        # Deduplicate preserving order
        seen: set[str | None] = set()
        unique_channels: list[str | None] = []
        for ch in channels_to_try:
            if ch not in seen:
                seen.add(ch)
                unique_channels.append(ch)

        modes = [True, False] if self.persistent else [False]
        last_err: Exception | None = None

        for use_persistent in modes:
            for channel in unique_channels:
                try:
                    if use_persistent:
                        user_data_dir = self._get_user_data_dir()
                        user_data_dir.mkdir(parents=True, exist_ok=True)
                        kwargs: dict[str, Any] = {
                            "user_data_dir": str(user_data_dir),
                            "headless": headless,
                            "timeout": 20000,
                            "args": args,
                            "user_agent": user_agent,
                            "viewport": viewport,
                            "locale": "en-US",
                            "timezone_id": "America/New_York",
                            "bypass_csp": True,
                        }
                        if channel:
                            kwargs["channel"] = channel
                        self.context = self.playwright.chromium.launch_persistent_context(**kwargs)
                        self.browser = self.context.browser
                    else:
                        launch_kwargs: dict[str, Any] = {
                            "headless": headless,
                            "timeout": 20000,
                            "args": args,
                        }
                        if channel:
                            launch_kwargs["channel"] = channel
                        self.browser = self.playwright.chromium.launch(**launch_kwargs)
                        self.context = self.browser.new_context(
                            viewport=viewport,
                            user_agent=user_agent,
                            locale="en-US",
                            timezone_id="America/New_York",
                            bypass_csp=True,
                        )
                    if not use_persistent and self.persistent:
                        logger.warning("Persistent browser context unavailable; fell back to ephemeral context.")
                    if channel:
                        logger.info(f"Launched browser using system channel='{channel}'")
                    return
                except Exception as exc:
                    last_err = exc
                    err_str = str(exc)
                    err_low = err_str.lower()
                    if channel is None and ("Executable doesn't exist" in err_str or "playwright install" in err_str):
                        logger.warning("Playwright bundled Chromium binary not found; falling back to system Chrome/Edge.")
                        continue
                    if channel is not None and ("Executable doesn't exist" in err_str or "channel" in err_low or "not found" in err_low):
                        continue
                    if use_persistent and (
                        isinstance(exc, TimeoutError)
                        or "timeout" in err_low
                        or "non-default data directory" in err_low
                        or "user data directory" in err_low
                        or "singleton" in err_low
                        or "lock" in err_low
                        or "target page, context or browser has been closed" in err_low
                    ):
                        logger.warning(
                            f"Persistent launch failed for channel={channel or 'chromium'} ({type(exc).__name__}); "
                            "trying fallback..."
                        )
                        continue
                    raise
        if last_err:
            raise last_err

    def launch(self, headless: bool | None = None) -> str:
        if sync_playwright is None:
            raise RuntimeError("playwright is not installed. Run 'uv pip install playwright' and 'playwright install'")

        if self.is_running or self.playwright is not None:
            self.close()

        effective_headless = config.BROWSER_HEADLESS if headless is None else headless
        self._playwright_context = sync_playwright()
        self.playwright = self._playwright_context.start()

        try:
            args = get_anti_detection_args() + PERFORMANCE_OPTIMIZATION_ARGS
            viewport = get_realistic_viewport(self.hardware_profile)
            user_agent = get_realistic_user_agent(self.hardware_profile)

            self._launch_with_fallback(effective_headless, args, viewport, user_agent)

            if self.browser:
                self._pool = BrowserContextPool(
                    browser=self.browser,
                    hardware_profile=self.hardware_profile,
                    max_contexts=self.max_pooled_contexts,
                )

            try:
                inject_anti_detection_scripts(self.context, profile=self.hardware_profile)
            except Exception as e:
                logger.warning(f"Could not inject anti-detection scripts into browser context: {e}")

            if hasattr(self.context, "pages") and len(self.context.pages) > 0:
                self.page = self.context.pages[0]
            elif hasattr(self.context, "new_page"):
                self.page = self.context.new_page()

            if self.page is not None:
                self._attach_page_listeners(self.page)

            if not self._atexit_registered:
                atexit.register(self.close)
                self._atexit_registered = True

            return (self.page.title() if hasattr(self.page, "title") else "") or "Ready"
        except Exception:
            # Never leak an active Playwright asyncio loop on launch failure
            self.close()
            raise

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

    def new_page(self, url: str | None = None) -> Page:
        """Open a new tab in the active context and optionally navigate."""
        if self.context is None:
            self.launch()
        self.page = self.context.new_page()
        self._attach_page_listeners(self.page)
        try:
            inject_anti_detection_scripts(self.page, profile=self.hardware_profile)
        except Exception:
            pass
        if url:
            self.navigate(url)
        return self.page

    def list_pages(self) -> list[Page]:
        """List all active tabs."""
        if self.context and hasattr(self.context, "pages"):
            return [p for p in self.context.pages if not (hasattr(p, "is_closed") and p.is_closed())]
        return [self.page] if self.page else []

    def list_pages_info(self) -> list[dict[str, Any]]:
        """List active tabs with page_id index, URL, title, and selected status."""
        pages = self.list_pages()
        info = []
        for idx, p in enumerate(pages):
            try:
                title = p.title() if hasattr(p, "title") else ""
            except Exception:
                title = ""
            info.append({
                "page_id": idx,
                "url": getattr(p, "url", ""),
                "title": title,
                "is_selected": p == self.page,
            })
        return info

    def select_page(self, page_id: int) -> dict[str, Any]:
        """Select active browser tab by page_id index."""
        pages = self.list_pages()
        if page_id < 0 or page_id >= len(pages):
            raise ValueError(f"Invalid page_id {page_id}. Open pages: 0..{max(0, len(pages) - 1)}")
        self.page = pages[page_id]
        self._attach_page_listeners(self.page)
        try:
            if hasattr(self.page, "bring_to_front"):
                self.page.bring_to_front()
        except Exception:
            pass
        return {
            "page_id": page_id,
            "url": getattr(self.page, "url", ""),
            "title": self.page.title() if hasattr(self.page, "title") else "",
        }

    def close_page(self, page: Optional[Page] = None, page_id: int | None = None) -> None:
        """Close specified page, page_id, or active page."""
        target_page = page
        if target_page is None and page_id is not None:
            pages = self.list_pages()
            if page_id < 0 or page_id >= len(pages):
                raise ValueError(f"Invalid page_id {page_id}")
            target_page = pages[page_id]
        if target_page is None:
            target_page = self.page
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
        self.validate_url(url)
        page = self.get_page()
        self._attach_page_listeners(page)
        try:
            inject_anti_detection_scripts(page, profile=self.hardware_profile)
        except Exception:
            pass

        try:
            page.goto(url, wait_until="domcontentloaded", timeout=config.BROWSER_TIMEOUT)
        except Exception as e:
            raise RuntimeError(f"Navigation failed for {url}: {e}") from e

        self.last_challenge_status = None
        if wait_challenge:
            try:
                challenge = wait_for_challenge_resolution(page, timeout=4.0)
                self.last_challenge_status = challenge
                if challenge.detected and not challenge.resolved:
                    logger.info(f"Active challenge detected on {url}: {challenge.message}")
            except Exception as e:
                logger.debug(f"Challenge radar check notice: {e}")

        return page.title() if hasattr(page, "title") else "Ready"

    def get_network_requests(self, limit: int = 50, resource_type: str | None = None) -> list[dict[str, Any]]:
        """Return captured network responses/failures for the current browser session."""
        items = list(self._network_logs)
        if resource_type:
            rt = resource_type.lower()
            items = [i for i in items if str(i.get("resource_type", "")).lower() == rt]
        return items[-max(1, limit):]

    def get_console_messages(self, limit: int = 50, level: str | None = None) -> list[dict[str, Any]]:
        """Return captured console logs/errors from the browser session."""
        items = list(self._console_logs)
        if level:
            lv = level.lower()
            items = [i for i in items if str(i.get("type", "")).lower() == lv]
        return items[-max(1, limit):]

    def configure_dialog_handler(self, action: str = "dismiss", prompt_text: str | None = None) -> dict[str, Any]:
        """Register dialog handling policy ('accept' or 'dismiss') on active page for alert/confirm/prompt."""
        act = action.lower().strip()
        if act not in ("accept", "dismiss"):
            raise ValueError("action must be 'accept' or 'dismiss'")
        self._dialog_action["action"] = act
        self._dialog_action["prompt_text"] = prompt_text
        page = self.get_page()
        if hasattr(page, "once"):
            def _handle_once(dialog: Any) -> None:
                entry = {
                    "type": getattr(dialog, "type", "alert"),
                    "message": getattr(dialog, "message", ""),
                    "action": act,
                }
                self._dialog_action["history"].append(entry)
                if act == "accept":
                    dialog.accept(prompt_text) if prompt_text is not None else dialog.accept()
                else:
                    dialog.dismiss()
            page.once("dialog", _handle_once)
        return {
            "status": "armed",
            "action": act,
            "prompt_text": prompt_text,
            "recent_dialogs": self._dialog_action["history"][-10:],
        }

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
        self._attached_pages.clear()

    def get_page_text(self, max_chars: int | None = None, file_path: str | None = None) -> str:
        page = self.get_page()
        text = page.evaluate("document.body ? document.body.innerText : ''") or ""
        if file_path:
            out_path = Path(file_path)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(text, encoding="utf-8")
        if max_chars is not None and max_chars > 0 and len(text) > max_chars:
            return text[:max_chars] + f"\n... [truncated {len(text) - max_chars} chars]"
        return text

    def get_page_screenshot(
        self,
        full_page: bool = True,
        file_path: str | None = None,
        image_type: str = "jpeg",
        quality: int = 80,
    ) -> str:
        page = self.get_page()
        kwargs: dict[str, Any] = {"full_page": full_page, "type": image_type}
        if image_type == "jpeg":
            kwargs["quality"] = quality
        screenshot_bytes = page.screenshot(**kwargs)
        if file_path:
            out_path = Path(file_path)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(screenshot_bytes)
        return base64.b64encode(screenshot_bytes).decode("utf-8")

    def get_accessibility_tree(self) -> Any:
        """Get accessibility tree snapshot for observing ARIA roles, comboboxes, and dialogs."""
        page = self.get_page()
        if hasattr(page, "accessibility") and getattr(page, "accessibility", None) is not None and hasattr(page.accessibility, "snapshot"):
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
        if hasattr(page, "locator"):
            try:
                return page.locator("body").aria_snapshot()
            except Exception as e:
                logger.warning(f"locator.aria_snapshot warning: {e}")
        return {}

    @property
    def is_running(self) -> bool:
        return self.context is not None

    def __enter__(self) -> "BrowserEngine":
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()
