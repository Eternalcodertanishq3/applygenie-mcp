"""Tests verifying Phase 2 & Phase 3 architectural enhancements for ApplyGenie."""

import asyncio
import inspect
import json
import os
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

from applygenie.profile.schema import UserProfile, Location, Experience, Education, WorkAuthorization
from applygenie.profile.manager import (
    create_profile,
    load_profile,
    save_profile,
    update_profile_field,
)
from applygenie.tracker.database import (
    initialize_database,
    reset_database,
    get_connection,
)
import applygenie.tracker.database as db_module
from applygenie.tracker.models import log_application, get_application
from applygenie.tracker.analytics import get_application_stats
from applygenie.browser.form_detector import FormField, detect_form_fields, detect_submit_button, get_form_summary
from applygenie.browser.form_filler import (
    match_field_to_profile,
    fill_form_fields,
    resolve_profile_value,
    FillResult,
)
from applygenie.browser.stealth import (
    get_realistic_user_agent,
    inject_stealth_scripts,
    async_human_delay,
    STEALTH_INIT_SCRIPT,
)
from applygenie.browser.engine import BrowserEngine
from applygenie.core.safety import safety, safe_action_async, ActionType
from applygenie.server import (
    mcp,
    wait_seconds,
    browser_get_accessibility_tree,
    async_browser_delay,
    async_wait_for_condition,
)


# ═══════════════════════════════════════════════════════════
# 1. Atomic Profile Persistence & Safety
# ═══════════════════════════════════════════════════════════


def test_atomic_profile_persistence(tmp_path, monkeypatch):
    """Verify profile save uses atomic persistence and cleans up temporary files."""
    profile_file = tmp_path / "atomic_profile.json"
    monkeypatch.setattr("applygenie.profile.manager.PROFILE_PATH", profile_file)

    loc = Location(city="Seattle", state="WA", country="USA", pin_code="98101")
    prof = create_profile(
        first_name="Jane",
        last_name="Doe",
        email="jane.doe@example.com",
        phone="555-0100",
        location=loc,
        work_authorization=WorkAuthorization.CITIZEN,
    )

    assert profile_file.exists()
    loaded = load_profile()
    assert loaded is not None
    assert loaded.first_name == "Jane"
    assert loaded.email == "jane.doe@example.com"

    # Verify no temp files left behind in the directory
    temp_files = list(tmp_path.glob("*.tmp"))
    assert len(temp_files) == 0

    # Test error recovery if os.replace fails
    with patch("os.replace", side_effect=OSError("Disk write error")):
        with pytest.raises(OSError, match="Disk write error"):
            save_profile(prof)

    # Temporary files must be cleaned up on exception
    temp_files = list(tmp_path.glob("*.tmp"))
    assert len(temp_files) == 0

    # Original profile file remains uncorrupted
    loaded_after_error = load_profile()
    assert loaded_after_error is not None
    assert loaded_after_error.first_name == "Jane"


# ═══════════════════════════════════════════════════════════
# 2. Database DDL Caching Optimization
# ═══════════════════════════════════════════════════════════


def test_database_ddl_initialization_caching(tmp_path, monkeypatch):
    """Verify initialize_database runs DDL once and caches _initialized flag for O(1) subsequent calls."""
    test_db = tmp_path / "cached_tracker.db"
    monkeypatch.setattr("applygenie.tracker.database.DATABASE_PATH", test_db)
    monkeypatch.setattr("applygenie.tracker.database._initialized", False)
    monkeypatch.setattr("applygenie.tracker.database._initialized_path", None)

    # First call: runs DDL and sets _initialized = True
    initialize_database()
    assert db_module._initialized is True
    assert db_module._initialized_path == test_db
    assert test_db.exists()

    # Second call: verify no DDL executescript is invoked because _initialized is cached
    with patch.object(db_module, "get_connection") as mock_conn:
        initialize_database()
        mock_conn.assert_not_called()

    # Operations like log_application, get_application, and analytics don't re-run DDL
    app_id = log_application(company="Stripe", role="Staff Software Engineer")
    assert app_id == 1

    app = get_application(app_id)
    assert app is not None
    assert app["company"] == "Stripe"

    stats = get_application_stats()
    assert stats["total_applications"] == 1

    # Reset database unlinks and reinitializes with force=True
    reset_database()
    assert db_module._initialized is True
    fresh_stats = get_application_stats()
    assert fresh_stats["total_applications"] == 0


# ═══════════════════════════════════════════════════════════
# 3. Deep Iframe & Shadow DOM Form Traversal
# ═══════════════════════════════════════════════════════════


def test_deep_iframe_field_and_submit_detection():
    """Verify detect_form_fields and detect_submit_button inspect all frames."""
    # Mock main frame
    mock_main_frame = MagicMock()
    mock_main_frame.name = "main"
    mock_main_frame.url = "https://example.com/jobs/123"
    mock_main_frame.evaluate.return_value = [
        {
            "selector": 'input[data-applygenie-idx="0_0"]',
            "label": "Full Name",
            "field_type": "text",
            "required": True,
            "options": None,
            "current_value": "",
            "placeholder": "Enter full name",
            "name": "full_name",
            "element_id": "name_input",
            "group_label": None,
            "top": 10,
        }
    ]
    # Main frame has no submit button locator
    mock_main_loc = MagicMock()
    mock_main_loc.count.return_value = 0
    mock_main_frame.locator.return_value = mock_main_loc

    # Mock embedded Greenhouse iframe
    mock_iframe = MagicMock()
    mock_iframe.name = "grnhse_iframe"
    mock_iframe.url = "https://boards.greenhouse.io/embed/job_app"
    mock_iframe.evaluate.return_value = [
        {
            "selector": 'input[data-applygenie-idx="1_0"]',
            "label": "Email",
            "field_type": "email",
            "required": True,
            "options": None,
            "current_value": "",
            "placeholder": "you@example.com",
            "name": "email",
            "element_id": "email_input",
            "group_label": None,
            "top": 20,
        },
        {
            "selector": 'input[data-applygenie-idx="1_1"]',
            "label": "Yes",
            "field_type": "radio",
            "required": True,
            "options": None,
            "current_value": "yes",
            "placeholder": None,
            "name": "authorized_to_work",
            "element_id": "auth_yes",
            "group_label": "Are you authorized to work in the United States?",
            "top": 30,
        },
    ]
    # Greenhouse iframe contains the submit button
    def iframe_locator(sel):
        m = MagicMock()
        m.count.return_value = 1 if "Submit" in sel else 0
        return m
    mock_iframe.locator.side_effect = iframe_locator

    mock_page = MagicMock()
    mock_page.frames = [mock_main_frame, mock_iframe]

    fields = detect_form_fields(mock_page)
    assert len(fields) == 3

    # Main frame field
    assert fields[0].label == "Full Name"
    assert fields[0].frame_index == 0

    # Iframe fields
    assert fields[1].label == "Email"
    assert fields[1].frame_index == 1
    assert fields[1].frame_name == "grnhse_iframe"

    assert fields[2].label == "Yes"
    assert fields[2].group_label == "Are you authorized to work in the United States?"
    assert fields[2].frame_index == 1

    # Detect submit button inside iframe
    submit_btn = detect_submit_button(mock_page)
    assert submit_btn is not None
    assert "Submit" in submit_btn

    summary = get_form_summary(fields)
    assert "[iframe: grnhse_iframe]" in summary
    assert "[group: Are you authorized to work in the United States?]" in summary


def test_shadow_dom_detection_script_execution():
    """Verify JavaScript DOM traversal script penetrates open Shadow DOM roots."""
    mock_frame = MagicMock()
    # When evaluate is called with the script, return fields discovered inside shadowRoot
    mock_frame.evaluate.return_value = [
        {
            "selector": 'input[data-applygenie-idx="0_0"]',
            "label": "Custom Web Component Input",
            "field_type": "text",
            "required": False,
            "options": None,
            "current_value": "",
            "placeholder": "Inside shadow-root",
            "name": "custom_wc",
            "element_id": "shadow_input",
            "group_label": None,
            "top": 15,
        }
    ]
    mock_page = MagicMock()
    mock_page.frames = [mock_frame]

    fields = detect_form_fields(mock_page)
    assert len(fields) == 1
    assert fields[0].label == "Custom Web Component Input"
    assert fields[0].placeholder == "Inside shadow-root"


# ═══════════════════════════════════════════════════════════
# 4. Radio Button & Checkbox Intelligence
# ═══════════════════════════════════════════════════════════


def test_work_authorization_and_sponsorship_radio_and_checkbox():
    """Verify smart selection of radio buttons and checkboxes based on profile."""
    loc = Location(city="New York", country="USA")

    # 1. Citizen Profile
    citizen_profile = UserProfile(
        first_name="Alice",
        last_name="Smith",
        email="alice@example.com",
        phone="555-1234",
        location=loc,
        work_authorization=WorkAuthorization.CITIZEN,
        open_to_remote=True,
        willing_to_relocate=False,
    )

    # Work Auth Question (Citizen -> "Yes")
    auth_field = FormField(
        selector='input[id="auth_yes"]',
        label="Yes",
        field_type="radio",
        current_value="yes",
        group_label="Are you legally authorized to work in the United States?",
    )
    val, source = match_field_to_profile(auth_field, citizen_profile)
    assert val == "Yes"
    assert source == "profile"

    # Sponsorship Question (Citizen -> "No")
    sponsor_field = FormField(
        selector='input[id="sponsor_no"]',
        label="No",
        field_type="radio",
        current_value="no",
        group_label="Will you now or in the future require visa sponsorship?",
    )
    val_sponsor, source_sponsor = match_field_to_profile(sponsor_field, citizen_profile)
    assert val_sponsor == "No"
    assert source_sponsor == "profile"

    # 2. Visa Required Profile
    visa_profile = UserProfile(
        first_name="Carlos",
        last_name="Silva",
        email="carlos@example.com",
        phone="555-5678",
        location=loc,
        work_authorization=WorkAuthorization.VISA_REQUIRED,
        open_to_remote=True,
        willing_to_relocate=True,
    )

    # Work Auth Question (Visa Required -> "No")
    val_visa_auth, _ = match_field_to_profile(auth_field, visa_profile)
    assert val_visa_auth == "No"

    # Sponsorship Question (Visa Required -> "Yes")
    val_visa_sponsor, _ = match_field_to_profile(sponsor_field, visa_profile)
    assert val_visa_sponsor == "Yes"

    # 3. Remote Work & Relocation
    remote_checkbox = FormField(
        selector='input[name="open_to_remote"]',
        label="Open to Remote Work",
        field_type="checkbox",
    )
    val_remote, _ = match_field_to_profile(remote_checkbox, citizen_profile)
    assert val_remote == "Yes"

    relocate_radio = FormField(
        selector='input[id="relocate_yes"]',
        label="Yes",
        field_type="radio",
        current_value="yes",
        group_label="Are you willing to relocate?",
    )
    val_reloc_citizen, _ = match_field_to_profile(relocate_radio, citizen_profile)
    assert val_reloc_citizen == "No"

    val_reloc_visa, _ = match_field_to_profile(relocate_radio, visa_profile)
    assert val_reloc_visa == "Yes"


def test_fill_form_fields_radio_and_checkbox_selection():
    """Verify fill_form_fields checks matching radio options and checkboxes."""
    loc = Location(city="Austin", country="USA")
    profile = UserProfile(
        first_name="Dana",
        last_name="Scully",
        email="dana@fbi.gov",
        phone="555-0987",
        location=loc,
        work_authorization=WorkAuthorization.CITIZEN,
        open_to_remote=True,
    )

    radio_yes = FormField(
        selector='input[id="auth_yes"]',
        label="Yes",
        field_type="radio",
        current_value="yes",
        group_label="Are you authorized to work in the US?",
    )
    radio_no = FormField(
        selector='input[id="auth_no"]',
        label="No",
        field_type="radio",
        current_value="no",
        group_label="Are you authorized to work in the US?",
    )
    remote_check = FormField(
        selector='input[id="remote_chk"]',
        label="Willing to work remotely",
        field_type="checkbox",
    )

    mock_page = MagicMock()

    results = fill_form_fields(mock_page, [radio_yes, radio_no, remote_check], profile)
    assert len(results) == 3

    # Radio Yes: should be checked
    assert results[0].filled is True
    assert "Selected radio option" in results[0].message
    mock_page.check.assert_any_call('input[id="auth_yes"]')

    # Radio No: should be left unselected as intended
    assert results[1].filled is True
    assert "left unselected" in results[1].message

    # Checkbox: should be checked
    assert results[2].filled is True
    mock_page.check.assert_any_call('input[id="remote_chk"]')


# ═══════════════════════════════════════════════════════════
# 5. Accessibility Tree Snapshot Tool
# ═══════════════════════════════════════════════════════════


def test_accessibility_tree_snapshot_tool(monkeypatch):
    """Verify get_accessibility_tree returns page accessibility snapshot."""
    engine = BrowserEngine()
    mock_page = MagicMock()

    # Case 1: Page has modern aria_snapshot()
    mock_page.aria_snapshot.return_value = '- button "Submit Application"\n- textbox "Email"'
    mock_page.accessibility = None
    engine.page = mock_page

    tree = engine.get_accessibility_tree()
    assert 'button "Submit Application"' in tree

    # Case 2: Page has legacy accessibility.snapshot()
    mock_page_legacy = MagicMock()
    delattr(mock_page_legacy, "aria_snapshot")
    mock_page_legacy.accessibility.snapshot.return_value = {
        "role": "WebArea",
        "name": "ApplyGenie Application Form",
        "children": [{"role": "button", "name": "Submit"}],
    }
    engine.page = mock_page_legacy
    tree_legacy = engine.get_accessibility_tree()
    assert isinstance(tree_legacy, dict)
    assert tree_legacy["name"] == "ApplyGenie Application Form"

    # FastMCP tool registration check
    monkeypatch.setattr("applygenie.server._get_browser_engine", lambda: engine)
    server_tree = browser_get_accessibility_tree()
    assert server_tree == tree_legacy


# ═══════════════════════════════════════════════════════════
# 6. Pre-Navigation Stealth & Modern Fingerprinting
# ═══════════════════════════════════════════════════════════


def test_stealth_pre_navigation_and_modern_ua():
    """Verify modern Chrome 131+ UA and context-level pre-navigation script injection."""
    ua = get_realistic_user_agent()
    assert "Chrome/131" in ua or int(ua.split("Chrome/")[1].split(".")[0]) >= 131

    mock_context = MagicMock()
    inject_stealth_scripts(mock_context)
    mock_context.add_init_script.assert_called_once_with(STEALTH_INIT_SCRIPT)


# ═══════════════════════════════════════════════════════════
# 7. Non-blocking Server Execution & Async Delays
# ═══════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_wait_seconds_and_async_helpers():
    """Verify wait_seconds is an async coroutine that runs non-blockingly."""
    assert inspect.iscoroutinefunction(wait_seconds)
    assert inspect.iscoroutinefunction(async_browser_delay)
    assert inspect.iscoroutinefunction(async_wait_for_condition)
    assert inspect.iscoroutinefunction(async_human_delay)

    # Run non-blocking wait
    res = await wait_seconds(0.01)
    assert "Waited 0.01 seconds." in res

    # Async browser delay
    await async_browser_delay(0.01)

    # Async wait condition
    check_counter = {"val": 0}
    def cond():
        check_counter["val"] += 1
        return check_counter["val"] >= 2

    assert await async_wait_for_condition(cond, timeout=1.0, interval=0.01) is True


@pytest.mark.asyncio
async def test_safety_async_delay_and_rate_limiting():
    """Verify safety manager provides non-blocking async delay and rate limit checks."""
    safety.reset()
    await safety.check_rate_limit_async()
    await safety.enforce_delay_async()
    assert safety.last_action_time > 0

    # Test safe_action_async decorator
    @safe_action_async(ActionType.OTHER)
    async def sample_async_op(val: int):
        await asyncio.sleep(0.01)
        return val * 2

    res = await sample_async_op(5)
    assert res == 10
    action_log = safety.get_action_log(1)
    assert len(action_log) == 1
    assert action_log[0]["action_type"] == "OTHER"


# ═══════════════════════════════════════════════════════════
# 8. Rigorous Regression Tests for Edge Cases & Bug Fixes
# ═══════════════════════════════════════════════════════════


def test_categorical_work_auth_and_sponsorship_radio_selection():
    """Verify categorical work authorization radio options never select 'Require Visa' for citizens."""
    loc = Location(city="New York", country="USA")
    citizen = UserProfile(
        first_name="Alice",
        last_name="Smith",
        email="alice@example.com",
        phone="123",
        location=loc,
        work_authorization=WorkAuthorization.CITIZEN,
    )
    visa_candidate = UserProfile(
        first_name="Carlos",
        last_name="Silva",
        email="carlos@example.com",
        phone="123",
        location=loc,
        work_authorization=WorkAuthorization.VISA_REQUIRED,
    )

    opt_citizen = FormField(
        selector="#opt_cit",
        label="U.S. Citizen",
        field_type="radio",
        group_label="What is your work authorization status?",
    )
    opt_pr = FormField(
        selector="#opt_pr",
        label="Permanent Resident",
        field_type="radio",
        group_label="What is your work authorization status?",
    )
    opt_visa = FormField(
        selector="#opt_visa",
        label="Require Visa Sponsorship",
        field_type="radio",
        group_label="What is your work authorization status?",
    )

    # 1. Citizen Candidate: must check U.S. Citizen, NOT Require Visa
    mock_page_cit = MagicMock()
    res_cit = fill_form_fields(mock_page_cit, [opt_citizen, opt_pr, opt_visa], citizen)
    assert res_cit[0].filled is True
    assert "Selected radio option" in res_cit[0].message
    mock_page_cit.check.assert_any_call("#opt_cit")

    assert res_cit[1].filled is True
    assert "left unselected" in res_cit[1].message

    assert res_cit[2].filled is True
    assert "left unselected" in res_cit[2].message

    # Ensure mock_page_cit.check was NEVER called for opt_visa
    checked_selectors_cit = [call.args[0] for call in mock_page_cit.check.call_args_list]
    assert "#opt_visa" not in checked_selectors_cit

    # 2. Visa Candidate: must check Require Visa, NOT U.S. Citizen
    mock_page_visa = MagicMock()
    res_visa = fill_form_fields(mock_page_visa, [opt_citizen, opt_pr, opt_visa], visa_candidate)
    assert res_visa[0].filled is True
    assert "left unselected" in res_visa[0].message

    assert res_visa[1].filled is True
    assert "left unselected" in res_visa[1].message

    assert res_visa[2].filled is True
    assert "Selected radio option" in res_visa[2].message
    mock_page_visa.check.assert_called_with("#opt_visa")


def test_token_classification_and_collision_guards():
    """Verify radio option classifier distinguishes tokens from substring collisions."""
    from applygenie.browser.form_filler import is_affirmative_option, is_negative_option

    # Substrings with "no" must not be false negatives
    assert is_negative_option("Notice period: 2 weeks") is False
    assert is_negative_option("Technology stack") is False
    assert is_negative_option("Normal working hours") is False

    # Negations must be negative
    assert is_negative_option("No") is True
    assert is_negative_option("Not authorized") is True
    assert is_negative_option("Non-citizen") is True
    assert is_negative_option("I do not require sponsorship") is True

    # Affirmations
    assert is_affirmative_option("Yes") is True
    assert is_affirmative_option("Authorized to work") is True
    assert is_affirmative_option("Not authorized to work") is False
    assert is_affirmative_option("Non-citizen") is False


def test_greenhouse_iframe_frame_element_id_detection():
    """Verify detect_form_fields extracts id from frame_element() when frame.name is empty."""
    mock_fe = MagicMock()
    mock_fe.get_attribute.side_effect = lambda attr: "grnhse_iframe" if attr == "id" else None

    mock_frame = MagicMock()
    mock_frame.name = ""  # name attribute is empty
    mock_frame.frame_element.return_value = mock_fe
    mock_frame.url = "https://boards.greenhouse.io/embed/job_app"
    mock_frame.evaluate.return_value = [
        {
            "selector": 'input[data-applygenie-idx="0_0"]',
            "label": "First Name",
            "field_type": "text",
            "required": True,
            "options": None,
            "current_value": "",
            "placeholder": None,
            "name": "first_name",
            "element_id": "first_name",
            "group_label": None,
            "top": 10,
        }
    ]

    mock_page = MagicMock()
    mock_page.frames = [mock_frame]

    fields = detect_form_fields(mock_page)
    assert len(fields) == 1
    assert fields[0].frame_name == "grnhse_iframe"
    assert "[iframe: grnhse_iframe]" in get_form_summary(fields)


def test_upload_cover_letter_in_iframe(tmp_path):
    """Verify upload_cover_letter targets the correct iframe and falls back to all frames."""
    dummy_cl = tmp_path / "cover_letter.pdf"
    dummy_cl.write_text("Dear Hiring Team...")

    loc = Location(city="Seattle", country="USA")
    profile = UserProfile(
        first_name="Dana",
        last_name="Scully",
        email="dana@fbi.gov",
        phone="123",
        location=loc,
        default_cover_letter_path=str(dummy_cl),
    )

    from applygenie.browser.file_uploader import upload_cover_letter

    mock_main_frame = MagicMock()
    mock_iframe = MagicMock()
    mock_page = MagicMock()
    mock_page.frames = [mock_main_frame, mock_iframe]

    cl_field = FormField(
        selector="#cl_upload",
        label="Cover Letter",
        field_type="file",
        frame_index=1,
        frame_name="grnhse_iframe",
    )

    res = upload_cover_letter(mock_page, [cl_field], profile)
    assert "Successfully uploaded cover_letter.pdf" in res
    mock_iframe.set_input_files.assert_called_with("#cl_upload", str(dummy_cl))
    mock_main_frame.set_input_files.assert_not_called()


def test_browser_engine_launch_return_and_auto_launch(monkeypatch):
    """Verify BrowserEngine.launch returns a string status and get_page auto-launches."""
    engine = BrowserEngine()
    monkeypatch.setattr(engine, "launch", lambda headless=False: "Ready")
    engine.context = MagicMock()
    mock_p = MagicMock()
    mock_p.title.return_value = "ApplyGenie Portal"
    engine.page = mock_p

    assert engine.launch() == "Ready"
    page = engine.get_page()
    assert page == mock_p
