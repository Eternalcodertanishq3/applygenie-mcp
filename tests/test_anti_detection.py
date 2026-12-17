"""Unit and integration tests for Advanced Anti-Detection, Biometrics, and Challenge Radar."""

import inspect
from unittest.mock import MagicMock, patch
import pytest

from applygenie.browser.anti_detection import (
    ANTI_DETECTION_INIT_SCRIPT,
    DEFAULT_HARDWARE_PROFILE,
    MACOS_M_SERIES_PROFILE,
    STEALTH_INIT_SCRIPT,
    WINDOWS_INTEL_PROFILE,
    async_human_delay,
    detect_captcha,
    detect_challenge,
    dismiss_cookie_banner,
    generate_anti_detection_script,
    generate_bezier_curve,
    get_anti_detection_args,
    get_realistic_user_agent,
    get_realistic_viewport,
    get_stealth_args,
    human_click,
    human_delay,
    human_mouse_move,
    human_type,
    human_type_delay,
    inject_anti_detection_scripts,
    inject_stealth_scripts,
    wait_for_challenge_resolution,
)
from applygenie.browser.engine import BrowserEngine
from applygenie.browser.form_detector import FormField
from applygenie.browser.form_filler import fill_form_fields
from applygenie.profile.schema import Location, UserProfile


# ═══════════════════════════════════════════════════════════
# 1. Anti-Detection Script Generation & DOM Cloaking Tests
# ═══════════════════════════════════════════════════════════

def test_script_generation_default_profile():
    """Verify default anti-detection script embeds prototype cloaking and NVIDIA WebGL strings."""
    script = generate_anti_detection_script()
    assert "Object.getPrototypeOf(navigator)" in script
    assert "webdriver" in script
    assert "$cdc_asdjflasutopfhvcZLmcfl_" in script
    assert "$chrome_asyncScriptInfo" in script
    assert "window.chrome.runtime" in script
    assert "OnInstalledReason" in script
    assert "Google Inc. (NVIDIA)" in script
    assert "RTX 3080" in script
    assert "PDF Viewer" in script
    assert "Chrome PDF Viewer" in script


def test_script_generation_custom_hardware_profiles():
    """Verify script customization for Intel and Apple Silicon profiles."""
    intel_script = generate_anti_detection_script(WINDOWS_INTEL_PROFILE)
    assert "Iris(R) Xe" in intel_script
    assert "Google Inc. (Intel)" in intel_script

    mac_script = generate_anti_detection_script(MACOS_M_SERIES_PROFILE)
    assert "Apple M2 Pro" in mac_script
    assert "MacIntel" in mac_script


def test_anti_detection_script_injection():
    """Verify script injection on Playwright context or page target."""
    mock_context = MagicMock()
    inject_anti_detection_scripts(mock_context)
    mock_context.add_init_script.assert_called_once_with(ANTI_DETECTION_INIT_SCRIPT)

    mock_target = MagicMock()
    inject_stealth_scripts(mock_target)
    mock_target.add_init_script.assert_called_once_with(STEALTH_INIT_SCRIPT)


def test_anti_detection_startup_args_and_ua():
    """Verify startup flags suppress automation and UA adheres to Chrome 131+."""
    args = get_anti_detection_args()
    assert "--disable-blink-features=AutomationControlled" in args
    assert "--no-first-run" in args
    assert "--disable-popup-blocking" in args

    stealth_args = get_stealth_args()
    assert stealth_args == args

    ua = get_realistic_user_agent()
    assert "Chrome/131" in ua

    vp = get_realistic_viewport()
    assert vp["width"] == 1920
    assert vp["height"] == 1080


# ═══════════════════════════════════════════════════════════
# 2. Biometric Kinetic Motion Tests
# ═══════════════════════════════════════════════════════════

def test_generate_bezier_curve_geometry():
    """Verify cubic Bézier curve calculation, point count, and target convergence."""
    start = (100.0, 100.0)
    end = (500.0, 400.0)
    steps = 20

    points = generate_bezier_curve(start, end, steps=steps)
    assert len(points) >= steps

    # Starting point near start
    assert abs(points[0][0] - start[0]) < 2.0
    assert abs(points[0][1] - start[1]) < 2.0

    # Final point must match target exactly
    assert points[-1] == (round(end[0], 2), round(end[1], 2))

    # Test zero-distance boundary condition
    same_pt = generate_bezier_curve((50.0, 50.0), (50.0, 50.0))
    assert same_pt == [(50.0, 50.0)]


def test_human_mouse_move_dispatch():
    """Verify human_mouse_move dispatches multiple intermediate coordinates to page.mouse."""
    mock_page = MagicMock()
    mock_page.mouse = MagicMock()

    human_mouse_move(mock_page, target_x=300.0, target_y=300.0, start_x=100.0, start_y=100.0, steps=10)
    assert mock_page.mouse.move.call_count >= 10


def test_human_click_with_bounding_box():
    """Verify human_click computes target within element bounding box and performs mouse down/up."""
    mock_page = MagicMock()
    mock_page.mouse = MagicMock()
    mock_locator = MagicMock()
    mock_first = MagicMock()
    mock_first.bounding_box.return_value = {"x": 100.0, "y": 200.0, "width": 80.0, "height": 30.0}
    mock_locator.first = mock_first
    mock_page.locator.return_value = mock_locator

    success = human_click(mock_page, "#submit-btn", button="left")
    assert success is True
    assert mock_page.mouse.move.called
    mock_page.mouse.down.assert_called_once_with(button="left")
    mock_page.mouse.up.assert_called_once_with(button="left")


def test_human_click_fallback():
    """Verify human_click falls back to direct click when bounding box is unavailable."""
    mock_page = MagicMock()
    mock_page.mouse = MagicMock()
    mock_locator = MagicMock()
    mock_first = MagicMock()
    mock_first.bounding_box.return_value = None  # No bounding box
    mock_locator.first = mock_first
    mock_page.locator.return_value = mock_locator

    success = human_click(mock_page, "#hidden-button")
    assert success is True
    mock_first.click.assert_called_once_with(button="left")


def test_human_type_dynamics():
    """Verify human_type activates keyboard with dwell timing and hesitation on punctuation."""
    mock_page = MagicMock()
    mock_page.keyboard = MagicMock()
    mock_locator = MagicMock()
    mock_first = MagicMock()
    mock_locator.first = mock_first
    mock_page.locator.return_value = mock_locator

    with patch("time.sleep") as mock_sleep:
        success = human_type(
            mock_page,
            "#email-input",
            "test@applygenie.ai",
            dwell_range=(0.001, 0.002),
            flight_range=(0.001, 0.002),
        )
        assert success is True
        mock_first.focus.assert_called_once()
        mock_first.fill.assert_called_once_with("")  # Clear first
        assert mock_page.keyboard.down.call_count == len("test@applygenie.ai")
        assert mock_page.keyboard.up.call_count == len("test@applygenie.ai")
        assert mock_sleep.call_count > 0


def test_delays_and_timing_helpers():
    """Verify blocking and async human delay helpers execute properly."""
    assert inspect.iscoroutinefunction(async_human_delay)
    t = human_type_delay()
    assert 0.05 <= t <= 0.15

    with patch("time.sleep") as mock_sleep:
        human_delay(0.5, 1.5)
        mock_sleep.assert_called_once()


# ═══════════════════════════════════════════════════════════
# 3. Challenge Radar & Cookie Banner Tests
# ═══════════════════════════════════════════════════════════

def test_detect_challenge_turnstile_and_recaptcha():
    """Verify challenge radar detects Cloudflare Turnstile and reCAPTCHA correctly."""
    mock_page = MagicMock()

    def locator_side_effect(selector):
        loc = MagicMock()
        if "challenges.cloudflare.com" in selector:
            loc.count.return_value = 1
        elif "cf-turnstile-response" in selector:
            loc.count.return_value = 1
            loc.first.input_value.return_value = "0.abcdefg_token_long_payload_turnstile"
        else:
            loc.count.return_value = 0
        return loc

    mock_page.locator.side_effect = locator_side_effect

    status = detect_challenge(mock_page)
    assert status.detected is True
    assert status.challenge_type == "cloudflare_turnstile"
    assert status.resolved is True


def test_detect_challenge_unresolved():
    """Verify detection of unsolved reCAPTCHA."""
    mock_page = MagicMock()

    def locator_side_effect(selector):
        loc = MagicMock()
        if "recaptcha/api2" in selector:
            loc.count.return_value = 1
        elif "g-recaptcha-response" in selector:
            loc.count.return_value = 1
            loc.first.input_value.return_value = ""  # Empty token, unsolved
        else:
            loc.count.return_value = 0
        return loc

    mock_page.locator.side_effect = locator_side_effect

    status = detect_challenge(mock_page)
    assert status.detected is True
    assert status.challenge_type == "recaptcha"
    assert status.resolved is False


def test_detect_challenge_clean_page():
    """Verify clean page returns detected=False."""
    mock_page = MagicMock()
    mock_loc = MagicMock()
    mock_loc.count.return_value = 0
    mock_page.locator.return_value = mock_loc

    status = detect_challenge(mock_page)
    assert status.detected is False
    assert status.resolved is True
    assert detect_captcha(mock_page) is False


def test_wait_for_challenge_resolution_fast_path():
    """Verify wait_for_challenge_resolution immediately passes on clean page."""
    mock_page = MagicMock()
    mock_loc = MagicMock()
    mock_loc.count.return_value = 0
    mock_page.locator.return_value = mock_loc

    status = wait_for_challenge_resolution(mock_page, timeout=1.0)
    assert status.detected is False
    assert status.resolved is True


def test_dismiss_cookie_banner():
    """Verify dismiss_cookie_banner finds and clicks visible consent button."""
    mock_page = MagicMock()

    def locator_side_effect(selector):
        loc = MagicMock()
        if "Accept All" in selector:
            loc.count.return_value = 1
            btn = MagicMock()
            btn.is_visible.return_value = True
            loc.first = btn
        else:
            loc.count.return_value = 0
        return loc

    mock_page.locator.side_effect = locator_side_effect

    with patch("time.sleep"):
        dismissed = dismiss_cookie_banner(mock_page)
        assert dismissed is True


# ═══════════════════════════════════════════════════════════
# 4. Form Filler Kinetic Integration Tests
# ═══════════════════════════════════════════════════════════

def test_form_filler_kinetic_mode():
    """Verify fill_form_fields supports kinetic=True with biometric typing."""
    mock_page = MagicMock()
    mock_page.frames = [mock_page]
    mock_page.keyboard = MagicMock()

    loc = Location(city="Seattle", country="USA")
    profile = UserProfile(
        first_name="Ada",
        last_name="Lovelace",
        email="ada@genie.ai",
        phone="555-0100",
        location=loc,
    )

    field = FormField(
        selector="#first_name",
        label="First Name",
        field_type="text",
        required=True,
    )

    with patch("time.sleep"):
        results = fill_form_fields(mock_page, [field], profile, kinetic=True)
        assert len(results) == 1
        assert results[0].filled is True
        assert results[0].value_used == "Ada"
        # Keyboard should be used for kinetic typing
        assert mock_page.keyboard.down.called


# ═══════════════════════════════════════════════════════════
# 5. BrowserEngine Anti-Detection Integration Tests
# ═══════════════════════════════════════════════════════════

def test_browser_engine_integration_helpers():
    """Verify BrowserEngine methods check_challenge, wait_for_challenge, human_click, human_type."""
    engine = BrowserEngine(hardware_profile=DEFAULT_HARDWARE_PROFILE)
    mock_page = MagicMock()
    mock_loc = MagicMock()
    mock_loc.count.return_value = 0
    mock_page.locator.return_value = mock_loc
    mock_page.mouse = MagicMock()
    mock_page.keyboard = MagicMock()
    engine.page = mock_page

    # Challenge helpers
    status = engine.check_challenge()
    assert status.detected is False

    wait_status = engine.wait_for_challenge(timeout=1.0)
    assert wait_status.detected is False

    # Kinetic actions
    with patch("time.sleep"):
        click_res = engine.human_click("#test-btn")
        assert click_res is True

        type_res = engine.human_type("#text-input", "ApplyGenie")
        assert type_res is True


# ═══════════════════════════════════════════════════════════
# 6. Edge Cases, Boundary Values & Error Recovery Tests
# ═══════════════════════════════════════════════════════════

def test_anti_detection_edge_cases_and_error_paths():
    """Verify handling of empty inputs, zero steps, missing methods, and exceptions."""
    # 1. Bézier zero steps or negative steps
    assert generate_bezier_curve((0.0, 0.0), (100.0, 100.0), steps=0) == [(100.0, 100.0)]
    assert generate_bezier_curve((0.0, 0.0), (100.0, 100.0), steps=1) == [(100.0, 100.0)]

    # 2. Target without add_init_script (e.g., None or object without method)
    inject_anti_detection_scripts(None)
    inject_anti_detection_scripts(object())
    inject_stealth_scripts(None)

    # 3. mouse_move with invalid page
    human_mouse_move(None, 100.0, 100.0)
    broken_mouse_page = MagicMock()
    broken_mouse_page.mouse.move.side_effect = RuntimeError("Mouse disconnected")
    human_mouse_move(broken_mouse_page, 200.0, 200.0)

    # 4. human_click with failing target
    failing_page = MagicMock()
    failing_page.locator.side_effect = RuntimeError("DOM exploded")
    assert human_click(failing_page, "#broken") is False

    # 5. human_type with empty string
    empty_page = MagicMock()
    empty_page.keyboard = MagicMock()
    with patch("time.sleep"):
        assert human_type(empty_page, "#input", "") is True

    # 6. human_type with failing target
    failing_type_page = MagicMock()
    failing_type_page.locator.side_effect = RuntimeError("Keyboard disconnected")
    assert human_type(failing_type_page, "#broken", "abc") is False

    # 7. detect_challenge with failing page
    failing_challenge_page = MagicMock()
    failing_challenge_page.locator.side_effect = RuntimeError("Frame detached")
    res = detect_challenge(failing_challenge_page)
    assert res.detected is False
    assert res.resolved is True

    # 8. dismiss_cookie_banner with failing page
    assert dismiss_cookie_banner(None) is False
    failing_cookie_page = MagicMock()
    failing_cookie_page.locator.side_effect = RuntimeError("Permission denied")
    assert dismiss_cookie_banner(failing_cookie_page) is False


# ═══════════════════════════════════════════════════════════
# 7. Deep Verification: Determinism, Native Spoofing & Unicode
# ═══════════════════════════════════════════════════════════

def test_native_tostring_and_prototype_checks():
    """Verify generated script embeds native toString protection and boolean webdriver."""
    script = generate_anti_detection_script()
    assert "Function.prototype.toString" in script
    assert "[native code]" in script
    assert "get webdriver" in script
    assert "return false" in script
    assert "PluginArray" in script
    assert "MimeTypeArray" in script
    assert "WEBGL_debug_renderer_info" in script
    assert "getImageData" in script
    assert "getChannelData" in script


def test_canvas_and_audio_seeds_in_profiles():
    """Verify hardware profiles configure deterministic canvas and audio seeds."""
    assert DEFAULT_HARDWARE_PROFILE.canvas_seed == 42
    assert DEFAULT_HARDWARE_PROFILE.audio_seed == 0.0001
    assert WINDOWS_INTEL_PROFILE.canvas_seed == 1337
    assert MACOS_M_SERIES_PROFILE.canvas_seed == 2026


def test_human_type_unicode_currency_fallback():
    """Verify human_type handles non-ASCII currency symbols (e.g. ₹) and unicode without crashing."""
    mock_page = MagicMock()
    mock_page.keyboard = MagicMock()

    # Simulate Playwright throwing Unknown key error on currency symbol
    def mock_down(char):
        if char == "₹":
            raise RuntimeError('Keyboard.down: Unknown key: "\\u20b9"')

    mock_page.keyboard.down.side_effect = mock_down
    mock_loc = MagicMock()
    mock_page.locator.return_value.first = mock_loc

    with patch("time.sleep"):
        success = human_type(mock_page, "#salary", "₹6,00,000")
        assert success is True
        mock_page.keyboard.insert_text.assert_any_call("₹")


def test_human_click_and_mouse_move_iframe_frame_target():
    """Verify human_click and human_mouse_move resolve Playwright Frame to parent Page."""
    mock_page = MagicMock()
    mock_page.mouse = MagicMock()
    mock_page.keyboard = MagicMock()

    mock_frame = MagicMock()
    # A Frame does NOT have mouse or keyboard, but has .page
    del mock_frame.mouse
    del mock_frame.keyboard
    mock_frame.page = mock_page

    mock_loc = MagicMock()
    mock_loc.bounding_box.return_value = {"x": 50.0, "y": 60.0, "width": 100.0, "height": 40.0}
    mock_frame.locator.return_value.first = mock_loc

    with patch("time.sleep"):
        success = human_click(mock_frame, "#frame-btn")
        assert success is True
        assert mock_page.mouse.move.called
        assert mock_page.mouse.down.called
        assert mock_page.mouse.up.called


def test_continuous_cursor_tracking_across_moves():
    """Verify consecutive human_mouse_move calls chain from last known coordinates."""
    mock_page = MagicMock()
    mock_page.mouse = MagicMock()

    with patch("time.sleep"):
        # First move to (200, 200)
        human_mouse_move(mock_page, target_x=200.0, target_y=200.0, start_x=50.0, start_y=50.0)
        # Second move without start_x, start_y: should start from previous (200, 200)
        human_mouse_move(mock_page, target_x=400.0, target_y=400.0)
        assert mock_page.mouse.move.called


def test_bezier_curve_overshoot_order():
    """Verify Bézier curve overshoot occurs prior to final target settling."""
    curve = generate_bezier_curve((0.0, 0.0), (100.0, 100.0), steps=20)
    # The last point must be exact target (100, 100)
    assert curve[-1] == (100.0, 100.0)
    # Distance is > 40px, so second to last point is the overshoot point
    ox, oy = curve[-2]
    assert ox > 100.0 and oy > 100.0


def test_live_browser_anti_detection_evaluation():
    """Live headless browser integration test verifying runtime DOM and prototype cloaking."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        pytest.skip("playwright not installed")

    script = generate_anti_detection_script()
    with sync_playwright() as p:
        browser = None
        for ch in (None, "chrome", "msedge"):
            try:
                kw = {"headless": True} if ch is None else {"headless": True, "channel": ch}
                browser = p.chromium.launch(**kw)
                break
            except Exception:
                continue
        if browser is None:
            pytest.skip("Chromium/Chrome/Edge binary not available")

        page = browser.new_page()
        page.add_init_script(script)
        page.goto("data:text/html,<html><body><canvas id='c' width='50' height='50'></canvas></body></html>")

        res = page.evaluate("""() => {
            const canvas = document.getElementById('c');
            const ctx = canvas.getContext('2d');
            ctx.fillStyle = 'blue';
            ctx.fillRect(5, 5, 20, 20);
            const d1 = ctx.getImageData(0, 0, 50, 50).data;
            const d2 = ctx.getImageData(0, 0, 50, 50).data;
            let canvasDeterministic = true;
            for (let i = 0; i < d1.length; i++) {
                if (d1[i] !== d2[i]) { canvasDeterministic = false; break; }
            }
            return {
                webdriver: navigator.webdriver,
                webdriverType: typeof navigator.webdriver,
                pluginsIsArray: Array.isArray(navigator.plugins),
                pluginsTag: Object.prototype.toString.call(navigator.plugins),
                pluginsLength: navigator.plugins.length,
                plugin0Name: navigator.plugins[0].name,
                plugin0Item: navigator.plugins.item(0).name,
                mimeTypesLength: navigator.mimeTypes.length,
                queryToString: navigator.permissions.query.toString(),
                glToString: WebGLRenderingContext.prototype.getParameter.toString(),
                canvasDeterministic: canvasDeterministic,
                canvasToString: CanvasRenderingContext2D.prototype.getImageData.toString(),
                audioToString: typeof AudioBuffer !== 'undefined' ? AudioBuffer.prototype.getChannelData.toString() : 'n/a'
            };
        }""")

        browser.close()

        assert res["webdriver"] is False
        assert res["webdriverType"] == "boolean"
        assert res["pluginsIsArray"] is False
        assert res["pluginsTag"] == "[object PluginArray]"
        assert res["pluginsLength"] == 5
        assert res["plugin0Name"] == "PDF Viewer"
        assert res["plugin0Item"] == "PDF Viewer"
        assert res["mimeTypesLength"] == 5
        assert "[native code]" in res["queryToString"]
        assert "[native code]" in res["glToString"]
        assert res["canvasDeterministic"] is True
        assert "[native code]" in res["canvasToString"]
        assert "[native code]" in res["audioToString"]



