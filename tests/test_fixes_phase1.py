"""Tests verifying Phase 1 stability fixes across all subsystems."""

import base64
import pytest
from unittest.mock import MagicMock, patch
from pathlib import Path
from pynput.keyboard import Key, KeyCode

from applygenie.core.keyboard import _parse_key
from applygenie.core.screenshot import capture_screenshot
from applygenie.profile.schema import UserProfile, Location, Experience, Education
from applygenie.browser.form_detector import FormField
from applygenie.browser.form_filler import match_field_to_profile, resolve_profile_value
from applygenie.browser.file_uploader import upload_resume
from applygenie.interview.question_bank import SYSTEM_DESIGN_QUESTIONS
from applygenie.interview.system_design import SystemDesignInterviewer
from applygenie.server import mcp, browser_get_page_screenshot, delete_application, get_weekly_application_velocity
from fastmcp.utilities.types import Image as MCPImage


def test_screenshot_indentation_fix():
    """Verify capture_screenshot returns (b64, metadata) even when mss succeeds."""
    b64, metadata = capture_screenshot(monitor=0)
    assert isinstance(b64, str)
    assert len(b64) > 0
    assert isinstance(metadata, dict)
    assert "encoded_width" in metadata
    assert "encoded_height" in metadata
    assert "total_monitors" in metadata
    # Verify b64 is valid base64-encoded image
    decoded = base64.b64decode(b64)
    assert len(decoded) > 0


def test_keyboard_aliases_and_validation():
    """Verify keyboard key aliases and safe multi-character key validation."""
    # Aliases
    assert _parse_key("esc") == Key.esc
    assert _parse_key("del") == Key.delete
    assert _parse_key("caps_lock") == Key.caps_lock
    assert _parse_key("capslock") == Key.caps_lock
    assert _parse_key("win") == Key.cmd
    assert _parse_key("windows") == Key.cmd
    assert _parse_key("enter") == Key.enter
    assert _parse_key("return") == Key.enter

    # Single character
    k = _parse_key("a")
    assert isinstance(k, KeyCode)
    assert k.char == "a"

    # Unsupported multi-character string raises ValueError, not TypeError
    with pytest.raises(ValueError, match="Unsupported key: unknown_key"):
        _parse_key("unknown_key")

    with pytest.raises(ValueError, match="Unsupported key: foobar"):
        _parse_key("foobar")


def test_system_design_phase_advancement_and_proposals():
    """Verify interviewer advances past Phase 4 into debrief case _: and records proposals."""
    q = SYSTEM_DESIGN_QUESTIONS[0]
    interviewer = SystemDesignInterviewer(q)

    # Initially Phase 1
    assert "1. Scope & Requirements" in interviewer.current_phase

    # Advance 1 -> Phase 2
    r1 = interviewer.advance_phase("Clarified 100k QPS and 99.99% SLA.")
    assert "1. Scope & Requirements" in r1["phase_completed"]
    assert "2. High-Level Design" in r1["next_phase"]
    assert r1["is_final_phase"] is False
    assert "acknowledgment" in r1
    assert r1["candidate_proposal"] == "Clarified 100k QPS and 99.99% SLA."

    # Advance 2 -> Phase 3
    r2 = interviewer.advance_phase("Proposed API Gateway + 3 microservices with PostgreSQL.")
    assert "2. High-Level Design" in r2["phase_completed"]
    assert "3. Component Deep Dive" in r2["next_phase"]
    assert r2["is_final_phase"] is False

    # Advance 3 -> Phase 4
    r3 = interviewer.advance_phase("Selected Redis cluster with LRU eviction and Write-Back cache.")
    assert "3. Component Deep Dive" in r3["phase_completed"]
    assert "4. Stress Scenarios" in r3["next_phase"]
    assert r3["is_final_phase"] is False

    # Advance 4 -> Debrief (case _:)
    r4 = interviewer.advance_phase("Handled database failover with read replicas and queue backpressure.")
    assert "4. Stress Scenarios" in r4["phase_completed"]
    assert r4["is_final_phase"] is True
    assert "Ready for holistic architectural debrief" in r4["interviewer_prompt"]
    assert "Debrief" in r4["next_phase"]

    # Verify all 4 proposals were stored
    assert len(interviewer.proposals) == 4
    assert interviewer.proposals[0]["phase"] == "1. Scope & Requirements"
    assert interviewer.proposals[3]["proposal"] == "Handled database failover with read replicas and queue backpressure."


def test_profile_latest_experience_and_years_calc():
    """Verify latest_experience and flexible date parsing for years_of_experience."""
    loc = Location(city="New York", country="USA")

    # Empty experiences
    p0 = UserProfile(first_name="Jane", last_name="Doe", email="j@d.com", phone="123", location=loc)
    assert p0.latest_experience is None
    assert p0.years_of_experience == 0.0

    # Multiple experiences with varied date formats
    exp1 = Experience(
        title="Junior Dev",
        company="OldCo",
        start_date="2020-01",
        end_date="2022-01",
        description="Dev work",
    )
    exp2 = Experience(
        title="Senior Dev",
        company="CurrentCo",
        start_date="01/2022",
        end_date="Present",
        description="Senior work",
    )
    p = UserProfile(
        first_name="Jane",
        last_name="Doe",
        email="j@d.com",
        phone="123",
        location=loc,
        experiences=[exp1, exp2],
    )

    # Active role takes priority as latest_experience
    assert p.latest_experience is not None
    assert p.latest_experience.company == "CurrentCo"
    assert p.latest_experience.title == "Senior Dev"

    # Total years: exp1 is 2.0 years, exp2 is from 2022 to now (> 2 years)
    assert p.years_of_experience >= 4.0

    # Test past experiences sorting when no active role
    exp_past1 = Experience(
        title="Dev 1",
        company="CoA",
        start_date="Jan 2018",
        end_date="Jan 2020",
        description="",
    )
    exp_past2 = Experience(
        title="Dev 2",
        company="CoB",
        start_date="Feb 2020",
        end_date="Feb 2023",
        description="",
    )
    p_past = UserProfile(
        first_name="Jane",
        last_name="Doe",
        email="j@d.com",
        phone="123",
        location=loc,
        experiences=[exp_past1, exp_past2],
    )
    assert p_past.latest_experience.company == "CoB"
    assert p_past.years_of_experience == 5.0


def test_form_filler_guards_and_custom_answers():
    """Verify field mapping collision guards and custom answer exact matching."""
    loc = Location(city="Seattle", state="Washington", country="USA")
    exp = Experience(
        title="Software Engineer",
        company="TechCorp",
        start_date="2022-01",
        end_date=None,
        description="",
    )
    profile = UserProfile(
        first_name="Alice",
        last_name="Smith",
        email="alice@example.com",
        phone="555-1234",
        location=loc,
        experiences=[exp],
        custom_answers={
            "Why do you want to work here?": "I love your mission and tech stack.",
            "notice period": "2 weeks",
        },
    )

    # 1. "city" vs "ethnicity"
    field_ethnicity = FormField(selector="#eth", label="Race / Ethnicity", field_type="select")
    val, source = match_field_to_profile(field_ethnicity, profile)
    assert val != "Seattle"  # Must NOT match location.city
    assert source == "unknown"

    field_city = FormField(selector="#city", label="City", field_type="text")
    val_city, source_city = match_field_to_profile(field_city, profile)
    assert val_city == "Seattle"
    assert source_city == "profile"

    # 2. "state" vs "statement of purpose"
    field_sop = FormField(selector="#sop", label="Statement of Purpose", field_type="textarea")
    val_sop, source_sop = match_field_to_profile(field_sop, profile)
    assert val_sop != "Washington"  # Must NOT match location.state

    field_state = FormField(selector="#st", label="State", field_type="text")
    val_state, source_state = match_field_to_profile(field_state, profile)
    assert val_state == "Washington"
    assert source_state == "profile"

    # 3. "name" vs "company name"
    field_comp_name = FormField(selector="#cname", label="Company Name", field_type="text")
    val_cname, source_cname = match_field_to_profile(field_comp_name, profile)
    assert val_cname == "TechCorp"
    assert val_cname != "Alice Smith"

    field_name = FormField(selector="#name", label="Full Name", field_type="text")
    val_name, source_name = match_field_to_profile(field_name, profile)
    assert val_name == "Alice Smith"

    # 4. Custom answer loose match avoidance:
    # "How did you hear about us?" contains "you", which previously corrupted the answer
    field_hear = FormField(selector="#hear", label="How did you hear about us?", field_type="text")
    val_hear, source_hear = match_field_to_profile(field_hear, profile)
    assert val_hear is None
    assert source_hear == "unknown"

    # Exact custom answer question matching
    field_why = FormField(selector="#why", label="Why do you want to work here?", field_type="textarea")
    val_why, source_why = match_field_to_profile(field_why, profile)
    assert val_why == "I love your mission and tech stack."
    assert source_why == "custom_answer"


def test_file_uploader_direct_fallback_and_custom_path(tmp_path):
    """Verify upload_resume handles direct resume_path argument and hidden input fallback."""
    dummy_pdf = tmp_path / "custom_resume.pdf"
    dummy_pdf.write_text("dummy resume content")

    loc = Location(city="Seattle", country="USA")
    profile = UserProfile(
        first_name="Alice",
        last_name="Smith",
        email="a@s.com",
        phone="123",
        location=loc,
        default_resume_path=None,
    )

    mock_page = MagicMock()
    mock_locator = MagicMock()
    mock_locator.count.return_value = 1
    mock_page.locator.return_value = mock_locator

    # When no resume fields detected in fields list, fall back to locating input[type="file"] directly
    fields: list[FormField] = []
    res = upload_resume(mock_page, fields, profile, resume_path=str(dummy_pdf))
    assert "Successfully uploaded custom_resume.pdf" in res
    mock_page.set_input_files.assert_called_with('input[type="file"][accept*="pdf"]', str(dummy_pdf))


def test_server_browser_screenshot_bytes_and_tracker_tools(tmp_path, monkeypatch):
    """Verify browser_get_page_screenshot returns MCPImage with bytes, and tracker tools work."""
    test_db = tmp_path / "test_tracker.db"
    monkeypatch.setattr("applygenie.tracker.database.DATABASE_PATH", test_db)

    # 1. browser_get_page_screenshot
    fake_png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
    fake_b64 = base64.b64encode(fake_png_bytes).decode("utf-8")

    mock_engine = MagicMock()
    mock_engine.get_page_screenshot.return_value = fake_b64
    monkeypatch.setattr("applygenie.server._get_browser_engine", lambda: mock_engine)

    img = browser_get_page_screenshot()
    assert isinstance(img, MCPImage)
    assert isinstance(img.data, bytes)
    assert img.data == fake_png_bytes

    # 2. delete_application and get_weekly_application_velocity
    from applygenie.tracker.models import log_application
    app_id = log_application(company="Test Corp", role="Eng")
    assert app_id is not None

    vel = get_weekly_application_velocity()
    assert isinstance(vel, list)
    assert len(vel) >= 1

    del_msg = delete_application(app_id)
    assert f"Application #{app_id} deleted" in del_msg


def test_edge_cases_and_error_paths(tmp_path):
    """Verify error paths and boundary conditions across all affected modules."""
    loc = Location(city="Austin", country="USA")
    profile = UserProfile(first_name="Bob", last_name="Lee", email="b@l.com", phone="123", location=loc)

    # 1. upload_resume missing file path
    res_nofile = upload_resume(MagicMock(), [], profile)
    assert "No default resume path found" in res_nofile

    # 2. upload_resume file does not exist
    res_notfound = upload_resume(MagicMock(), [], profile, resume_path="c:/nonexistent/resume.pdf")
    assert "Error: File not found" in res_notfound

    # 3. match_field_to_profile empty field
    empty_field = FormField(selector="#x", label="", field_type="text")
    val, source = match_field_to_profile(empty_field, profile)
    assert val is None
    assert source == "unknown"

    # 4. years_of_experience with bad start date
    bad_exp = Experience(
        title="Unknown",
        company="UnknownCo",
        start_date="unparseable-date",
        end_date=None,
        description="",
    )
    p_bad = UserProfile(
        first_name="Bob",
        last_name="Lee",
        email="b@l.com",
        phone="123",
        location=loc,
        experiences=[bad_exp],
    )
    assert p_bad.years_of_experience == 0.0

    # 5. System design advance_phase beyond final phase continues gracefully
    q = SYSTEM_DESIGN_QUESTIONS[0]
    interviewer = SystemDesignInterviewer(q)
    for i in range(10):
        interviewer.advance_phase(f"Proposal {i}")
    assert interviewer.current_phase_index == 4
    assert interviewer.current_phase == "Debrief & Conclusion"
    assert len(interviewer.proposals) == 10


def test_custom_answers_robust_matching():
    """Verify single words don't match long questions and special characters/punctuation match accurately."""
    loc = Location(city="Boston", country="USA")
    profile = UserProfile(
        first_name="Carol",
        last_name="Danvers",
        email="c@d.com",
        phone="555-9999",
        location=loc,
        custom_answers={
            "Why do you want to work here?": "I love building scalable distributed systems.",
            "Do you have experience with C++?": "Yes, 5 years of systems programming in C++.",
            "Availability to join": "In 2 weeks",
        },
    )

    # 1. Single common words must NOT match the full question
    for single_word in ["work", "you", "why", "here", "to", "do"]:
        f = FormField(selector=f"#{single_word}", label=single_word, field_type="text")
        val, src = match_field_to_profile(f, profile)
        assert val is None, f"Single word '{single_word}' unexpectedly matched '{val}'"
        assert src == "unknown"

    # 2. Open-ended question containing 'you' or 'work' must NOT be corrupted
    f_hear = FormField(selector="#hear", label="How did you hear about this open role?", field_type="text")
    val_hear, src_hear = match_field_to_profile(f_hear, profile)
    assert val_hear is None
    assert src_hear == "unknown"

    # 3. Question with special chars (C++, ?) matches properly even with prefix
    f_cpp = FormField(selector="#cpp", label="Please describe: Do you have experience with C++?", field_type="textarea")
    val_cpp, src_cpp = match_field_to_profile(f_cpp, profile)
    assert val_cpp == "Yes, 5 years of systems programming in C++."
    assert src_cpp == "custom_answer"

    # 4. Phrase match with punctuation difference
    f_avail = FormField(selector="#avail", label="Availability to join:", field_type="text")
    val_avail, src_avail = match_field_to_profile(f_avail, profile)
    assert val_avail == "In 2 weeks"
    assert src_avail == "custom_answer"


def test_form_filler_name_and_title_guards():
    """Verify expanded name and title collision guards prevent false profile mappings."""
    loc = Location(city="", country="USA")  # Empty city
    exp = Experience(
        title="Software Engineer",
        company="MetaCorp",
        start_date="2022-01",
        end_date=None,
        description="",
    )
    profile = UserProfile(
        first_name="Carol",
        last_name="Danvers",
        email="c@d.com",
        phone="555-9999",
        location=loc,
        experiences=[exp],
    )

    # 1. Non-candidate name fields must NOT match candidate full name
    non_candidate_name_fields = [
        "Emergency Contact Name",
        "Reference Name",
        "Supervisor Name",
        "Manager Name",
        "User Name",
        "Username",
    ]
    for lbl in non_candidate_name_fields:
        f = FormField(selector="#x", label=lbl, field_type="text")
        val, src = match_field_to_profile(f, profile)
        assert val != "Carol Danvers", f"Field '{lbl}' should NOT match candidate name"

    # 2. Select field labeled 'Title' with honorific options must NOT match job title
    f_salutation = FormField(
        selector="#title_sel",
        label="Title",
        field_type="select",
        options=["Mr", "Ms", "Mrs", "Dr"],
    )
    val_sal, src_sal = match_field_to_profile(f_salutation, profile)
    assert val_sal != "Software Engineer"
    assert src_sal == "unknown"

    # But regular 'Job Title' field must match
    f_job = FormField(selector="#jt", label="Job Title", field_type="text")
    val_job, src_job = match_field_to_profile(f_job, profile)
    assert val_job == "Software Engineer"
    assert src_job == "profile"

    # 3. Blank profile field (city="") must resolve to None, not empty string
    f_city = FormField(selector="#city", label="City", field_type="text")
    val_city, src_city = match_field_to_profile(f_city, profile)
    assert val_city is None
    assert src_city == "unknown"


def test_date_parsing_seasons_and_active_blank_end_date():
    """Verify seasons and comma/period date parsing, plus blank end_date active role priority."""
    from applygenie.profile.schema import _parse_flexible_date

    # Date parsing
    assert _parse_flexible_date("Summer 2023").month == 6
    assert _parse_flexible_date("Fall 2022").month == 9
    assert _parse_flexible_date("Spring 2021").month == 3
    assert _parse_flexible_date("Winter 2019").month == 12
    assert _parse_flexible_date("June, 2022").month == 6
    assert _parse_flexible_date("Jun. 2022").month == 6

    # Active role with blank end_date ("") takes priority over past role
    loc = Location(city="SF", country="USA")
    exp_past = Experience(
        title="Past Senior Dev",
        company="OldCo",
        start_date="2021-01",
        end_date="2023-01",
        description="",
    )
    exp_active_blank = Experience(
        title="Current Founder",
        company="MyStartup",
        start_date="2020-01",
        end_date="",  # Empty string indicates active role
        description="",
    )
    p = UserProfile(
        first_name="Jane",
        last_name="Doe",
        email="j@d.com",
        phone="123",
        location=loc,
        experiences=[exp_past, exp_active_blank],
    )
    assert p.latest_experience is not None
    assert p.latest_experience.title == "Current Founder"
    assert p.latest_experience.company == "MyStartup"


def test_get_screen_info_fallback():
    """Verify get_screen_info provides safe fallback when display is unavailable."""
    from applygenie.core.screenshot import get_screen_info

    info = get_screen_info()
    assert isinstance(info, dict)
    assert "total_monitors" in info
    assert "monitors" in info
    assert len(info["monitors"]) >= 1

    # Test fallback branch when mss throws
    with patch("applygenie.core.screenshot.mss.mss", side_effect=Exception("No display")):
        with patch("applygenie.core.screenshot.getattr", side_effect=Exception("No display")):
            fallback_info = get_screen_info()
            assert fallback_info["total_monitors"] == 1
            assert fallback_info["monitors"][0]["width"] == 1920


