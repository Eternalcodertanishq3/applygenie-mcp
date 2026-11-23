"""Comprehensive 10x production-grade test suite for ApplyGenie Browser Automation Layer."""

import os
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

from applygenie.browser import (
    BrowserContextPool,
    BrowserEngine,
    ChallengeStatus,
    FillResult,
    FormField,
    HardwareProfile,
    UploadResult,
    WizardState,
    advance_wizard_step,
    detect_challenge,
    detect_field_validation_error,
    detect_form_fields,
    detect_submit_button,
    detect_upload_fields,
    detect_wizard_buttons,
    detect_wizard_state,
    dispatch_form_events,
    fill_form_fields,
    generate_anti_detection_script,
    get_anti_detection_args,
    get_form_summary,
    get_recovery_values,
    human_click,
    human_type,
    simulate_drag_and_drop,
    upload_cover_letter,
    upload_file,
    upload_resume,
    validate_upload_file,
    verify_upload,
    wait_for_challenge_resolution,
)
from applygenie.profile.schema import Location, UserProfile, WorkAuthorization


# ═══════════════════════════════════════════════════════════
# 1. Enhanced Form & Dynamic Combobox Detection Tests
# ═══════════════════════════════════════════════════════════

def test_form_detector_combobox_and_shadow_dom_collection():
    """Verify detect_form_fields processes dynamic comboboxes, custom selects, and shadow DOM elements."""
    mock_page = MagicMock()
    mock_frame = MagicMock()
    mock_frame.evaluate.return_value = [
        {
            "selector": "div[data-applygenie-idx='0_0']",
            "label": "Country / Region",
            "field_type": "combobox",
            "required": True,
            "options": ["United States", "Canada", "India", "United Kingdom"],
            "current_value": "United States",
            "is_combobox": True,
            "is_hidden": False,
            "step_index": 1,
        },
        {
            "selector": "input[data-applygenie-idx='0_1']",
            "label": "Resume / CV",
            "field_type": "file",
            "required": True,
            "options": None,
            "current_value": None,
            "is_combobox": False,
            "is_hidden": True,  # Stylized / hidden by portal CSS
            "step_index": 1,
        },
    ]
    mock_page.frames = [mock_frame]

    fields = detect_form_fields(mock_page)
    assert len(fields) == 2
    
    cb_field = fields[0]
    assert cb_field.field_type == "combobox"
    assert cb_field.is_combobox is True
    assert cb_field.required is True
    assert "India" in (cb_field.options or [])
    assert cb_field.current_value == "United States"

    file_field = fields[1]
    assert file_field.field_type == "file"
    assert file_field.is_hidden is True  # Preserved even though styled as hidden


def test_form_summary_with_combobox_and_steps():
    """Verify get_form_summary includes step index and combobox indicators."""
    cb = FormField(
        selector="div.custom-select",
        label="Years of Experience",
        field_type="combobox",
        required=True,
        options=["0-1", "2-5", "5+"],
        is_combobox=True,
        step_index=2,
    )
    summary = get_form_summary([cb])
    assert "Years of Experience" in summary
    assert "(combobox)" in summary
    assert "[step 2]" in summary
    assert "[required]" in summary


# ═══════════════════════════════════════════════════════════
# 2. Multi-Step Job Application Wizard Tests
# ═══════════════════════════════════════════════════════════

def test_detect_wizard_state_progress_detection():
    """Verify detect_wizard_state identifies step index, total steps, and navigation buttons."""
    mock_page = MagicMock()
    mock_page.evaluate.return_value = {
        "current_step": 3,
        "total_steps": 5,
        "step_title": "Work Experience",
        "step_names": ["Personal Info", "Education", "Work Experience", "Disclosures", "Review"],
    }
    
    def locator_side_effect(selector):
        loc = MagicMock()
        if "Save and Continue" in selector:
            loc.count.return_value = 1
        elif "Back" in selector:
            loc.count.return_value = 1
        else:
            loc.count.return_value = 0
        return loc

    mock_page.locator.side_effect = locator_side_effect
    mock_page.frames = [mock_page]

    state = detect_wizard_state(mock_page)
    assert state.current_step == 3
    assert state.total_steps == 5
    assert state.step_title == "Work Experience"
    assert state.is_last_step is False
    assert state.next_button_selector is not None
    assert state.prev_button_selector is not None


def test_detect_wizard_buttons_categorization():
    """Verify detect_wizard_buttons separates Next, Prev, and Submit actions."""
    mock_page = MagicMock()
    def locator_side_effect(selector):
        loc = MagicMock()
        if "Next Step" in selector:
            loc.count.return_value = 1
        elif "Submit Application" in selector:
            loc.count.return_value = 1
        else:
            loc.count.return_value = 0
        return loc

    mock_page.locator.side_effect = locator_side_effect
    mock_page.frames = [mock_page]

    buttons = detect_wizard_buttons(mock_page)
    assert buttons["next"] == "button:has-text('Next Step')"
    assert buttons["submit"] == "button:has-text('Submit Application')"


def test_advance_wizard_step():
    """Verify advance_wizard_step invokes human_click on detected Next button."""
    mock_page = MagicMock()
    mock_page.evaluate.return_value = {
        "current_step": 1,
        "total_steps": 3,
        "step_title": "Contact Details",
    }
    def locator_side_effect(selector):
        loc = MagicMock()
        if "Next" in selector:
            loc.count.return_value = 1
        else:
            loc.count.return_value = 0
        return loc

    mock_page.locator.side_effect = locator_side_effect
    mock_page.frames = [mock_page]

    with patch("applygenie.browser.anti_detection.human_click", return_value=True) as mock_click, \
         patch("time.sleep"):
        success = advance_wizard_step(mock_page)
        assert success is True
        mock_click.assert_called_once()


# ═══════════════════════════════════════════════════════════
# 3. Precision Typing, Event Triggering & Validation Recovery
# ═══════════════════════════════════════════════════════════

def test_dispatch_form_events_execution():
    """Verify dispatch_form_events executes prototype setter and dispatches input/change/blur."""
    mock_target = MagicMock()
    dispatch_form_events(mock_target, "input[name='email']", "ada@example.com")
    assert mock_target.evaluate.called
    args = mock_target.evaluate.call_args[0]
    script = args[0]
    assert "dispatchEvent" in script
    assert "input" in script
    assert "change" in script
    assert "blur" in script


def test_validation_error_detection_and_recovery_values():
    """Verify detection of inline validation error and generation of formatted recovery candidates."""
    mock_target = MagicMock()
    mock_target.evaluate.return_value = "Please enter a valid phone number format: (xxx) xxx-xxxx"

    err = detect_field_validation_error(mock_target, "input[name='phone']")
    assert err is not None
    assert "valid phone number" in err

    phone_field = FormField(selector="input[name='phone']", label="Phone Number", field_type="tel")
    candidates = get_recovery_values(phone_field, "5551234567")
    assert "(555) 123-4567" in candidates
    assert "555-123-4567" in candidates
    assert "+15551234567" in candidates

    # Date recovery
    date_field = FormField(selector="input[name='grad_date']", label="Graduation Date", field_type="date")
    date_candidates = get_recovery_values(date_field, "2024-05-15")
    assert "05/15/2024" in date_candidates

    # Salary recovery
    salary_field = FormField(selector="input[name='salary']", label="Expected Salary", field_type="text")
    salary_candidates = get_recovery_values(salary_field, "$140,000 / year")
    assert "140000" in salary_candidates


def test_fill_form_fields_combobox_and_validation_recovery():
    """Verify fill_form_fields handles comboboxes and executes error recovery loop."""
    loc = Location(city="New York", country="USA")
    profile = UserProfile(
        first_name="Grace",
        last_name="Hopper",
        email="grace@navy.mil",
        phone="5559876543",
        location=loc,
    )

    phone_field = FormField(selector="#phone", label="Phone", field_type="tel")
    cb_field = FormField(
        selector="#city_combobox",
        label="City",
        field_type="combobox",
        is_combobox=True,
    )

    mock_page = MagicMock()
    mock_page.frames = [mock_page]

    # Phone triggers a mock error on raw digits, then clears on formatted
    eval_call_count = {"count": 0}
    def mock_eval(script, *args):
        if "validity" in script or "aria-invalid" in script:
            eval_call_count["count"] += 1
            # First check fails, second check (after recovery candidate) passes
            if eval_call_count["count"] == 1:
                return "Phone format invalid"
            return None
        return None

    mock_page.evaluate.side_effect = mock_eval

    with patch("time.sleep"):
        results = fill_form_fields(mock_page, [phone_field, cb_field], profile)
        assert len(results) == 2
        # Phone should have attempted recovery
        assert results[0].filled is True
        assert results[0].recovered is True
        assert results[0].retries >= 1

        # Combobox should be filled
        assert results[1].filled is True
        assert "Selected combobox option" in results[1].message


# ═══════════════════════════════════════════════════════════
# 4. Fortified Anti-Detection & Expanded Radar Tests
# ═══════════════════════════════════════════════════════════

def test_anti_detection_script_geometry_and_network_spoofing():
    """Verify anti-detection script embeds outerWidth/outerHeight, connection, and WebGL limits."""
    script = generate_anti_detection_script()
    assert "outerWidth" in script
    assert "outerHeight" in script
    assert "navigator.connection" in script
    assert "maxTouchPoints" in script
    assert "pdfViewerEnabled" in script
    assert "MAX_TEXTURE_SIZE" in script


def test_expanded_challenge_radar():
    """Verify radar identifies interstitial Cloudflare page title and new challenge types."""
    mock_page = MagicMock()
    mock_page.locator.return_value.count.return_value = 0
    mock_page.title.return_value = "Just a moment... | Cloudflare"

    status = detect_challenge(mock_page)
    assert status.detected is True
    assert status.challenge_type == "cloudflare_interstitial"
    assert status.resolved is False


def test_challenge_radar_akamai_and_datadome():
    """Verify Akamai and DataDome iframe detection."""
    mock_page = MagicMock()
    def locator_side_effect(selector):
        loc = MagicMock()
        if "datadome" in selector:
            loc.count.return_value = 1
        else:
            loc.count.return_value = 0
        return loc

    mock_page.locator.side_effect = locator_side_effect
    status = detect_challenge(mock_page)
    assert status.detected is True
    assert status.challenge_type == "datadome"


# ═══════════════════════════════════════════════════════════
# 5. Browser Context Pooling, Startup & Teardown Tests
# ═══════════════════════════════════════════════════════════

def test_browser_context_pool_lifecycle():
    """Verify BrowserContextPool acquires, releases, and recycles isolated contexts."""
    mock_browser = MagicMock()
    mock_ctx1 = MagicMock()
    mock_ctx1.is_closed.return_value = False
    mock_browser.new_context.return_value = mock_ctx1

    pool = BrowserContextPool(browser=mock_browser, max_contexts=3)
    
    # 1. Acquire first context
    c1 = pool.acquire_context()
    assert c1 == mock_ctx1
    assert len(pool._active_contexts) == 1

    # 2. Release context back to pool
    pool.release_context(c1)
    assert len(pool._active_contexts) == 0
    assert len(pool._available_contexts) == 1
    assert mock_ctx1.clear_cookies.called

    # 3. Re-acquire recycled context without creating new one
    mock_browser.new_context.reset_mock()
    c2 = pool.acquire_context()
    assert c2 == mock_ctx1
    assert not mock_browser.new_context.called

    # 4. Close all
    pool.close_all()
    assert len(pool._active_contexts) == 0
    assert len(pool._available_contexts) == 0


def test_browser_engine_context_manager_and_page_management():
    """Verify BrowserEngine context manager and tab management methods."""
    engine = BrowserEngine(persistent=False)
    mock_ctx = MagicMock()
    mock_page1 = MagicMock()
    mock_page1.is_closed.return_value = False
    mock_page2 = MagicMock()
    mock_page2.is_closed.return_value = False

    mock_ctx.pages = [mock_page1]
    mock_ctx.new_page.return_value = mock_page2
    engine.context = mock_ctx
    engine.page = mock_page1

    # 1. Tab listing
    pages = engine.list_pages()
    assert len(pages) == 1

    # 2. New page
    new_p = engine.new_page()
    assert new_p == mock_page2

    # 3. Context manager __enter__ and __exit__
    with patch.object(engine, "close") as mock_close:
        with engine as e:
            assert e == engine
        mock_close.assert_called_once()


# ═══════════════════════════════════════════════════════════
# 6. File Uploader Validation, Drag & Drop, and ATS Selectors
# ═══════════════════════════════════════════════════════════

def test_file_validation_rules(tmp_path):
    """Verify validate_upload_file enforces existence, extension, and file size limit."""
    # 1. Non-existent file
    v1, msg1 = validate_upload_file(tmp_path / "ghost_resume.pdf")
    assert v1 is False
    assert "not found" in msg1.lower()

    # 2. Unsupported extension
    exe_file = tmp_path / "resume.exe"
    exe_file.write_text("malicious payload")
    v2, msg2 = validate_upload_file(exe_file)
    assert v2 is False
    assert "unsupported" in msg2.lower()

    # 3. Valid PDF
    valid_pdf = tmp_path / "candidate_resume.pdf"
    valid_pdf.write_bytes(b"%PDF-1.4 sample content")
    v3, msg3 = validate_upload_file(valid_pdf)
    assert v3 is True
    assert msg3 == "Valid"


def test_simulate_drag_and_drop_and_verify_upload(tmp_path):
    """Verify simulate_drag_and_drop evaluates synthetic drag events and verify_upload inspects DOM."""
    test_file = tmp_path / "portfolio.pdf"
    test_file.write_bytes(b"%PDF-1.5 test")

    mock_target = MagicMock()
    mock_target.evaluate.return_value = True

    dnd_res = simulate_drag_and_drop(mock_target, ".dropzone", str(test_file))
    assert dnd_res is True
    assert mock_target.evaluate.called

    # verify_upload
    mock_page = MagicMock()
    mock_loc = MagicMock()
    mock_loc.count.return_value = 1
    mock_page.locator.return_value = mock_loc
    mock_page.frames = [mock_page]

    verified = verify_upload(mock_page, "portfolio.pdf")
    assert verified is True
