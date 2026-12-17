"""Regression tests covering all audit P0-P2 fixes, JobScraperEngine URL integration, and SEP-1865 MCP Apps."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import socket
import threading
from unittest.mock import patch

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from applygenie.core.keyboard import press_key
from applygenie.core.mouse import FailsafeError, _check_failsafe, drag
from applygenie.interview.engine import InterviewSessionEngine
from applygenie.interview.feedback import format_coding_rubric
from applygenie.profile.manager import create_profile, load_profile
from applygenie.profile.matcher import match_resume_to_job as raw_match_resume
from applygenie.profile.resume_parser import parse_resume_text
from applygenie.profile.schema import Experience, Location
from applygenie.scraper.engine import JobScraperEngine, validate_scrape_url
from applygenie.scraper.parsers import extract_salary, parse_job_html
from applygenie.server import (
    FORM_REVIEW_URI,
    INTERVIEW_BOARD_URI,
    TRACKER_DASHBOARD_URI,
    mcp,
    setup_user_profile,
    update_profile_attribute,
)
from applygenie.tracker.database import initialize_database
from applygenie.tracker.models import (
    delete_application,
    export_applications,
    log_application,
    search_applications,
)
from applygenie.ui import load_ui_html


def _parse_call_result(res):
    if hasattr(res, "structured_content") and res.structured_content:
        return res.structured_content
    if hasattr(res, "content") and res.content:
        txt = getattr(res.content[0], "text", "")
        try:
            return json.loads(txt)
        except Exception:
            return txt
    return None


def test_keyboard_shield_blocks_aliases_and_reordered_combos():
    with patch("applygenie.core.keyboard.keyboard"):
        for blocked in ("alt+f4", "f4+alt", "alt + f4", "ctrl+alt+delete", "ctrl+alt+del", "del+ctrl+alt"):
            with pytest.raises(ValueError, match="Blocked key combo"):
                press_key(blocked)
        res = press_key("ctrl+a")
        assert "Successfully pressed" in res


def test_mouse_negative_multimonitor_and_drag_endpoint_failsafe():
    # Negative multi-monitor coordinates must NOT trigger corner failsafe
    _check_failsafe(-500, 300)
    _check_failsafe(-10, -10)

    # (0,0) corner box MUST trigger failsafe
    with pytest.raises(FailsafeError):
        _check_failsafe(2, 3)

    # drag() must reject (0,0) end coordinates too
    with patch("applygenie.core.mouse.mouse"):
        with pytest.raises(FailsafeError):
            drag(100, 100, 0, 0, duration=0.05)


def test_profile_setup_preserves_history_and_validates_updates(tmp_path, monkeypatch):
    prof_path = tmp_path / "profile.json"
    monkeypatch.setattr("applygenie.profile.manager.PROFILE_PATH", prof_path)

    create_profile(
        preserve_history=False,
        first_name="Ada",
        last_name="Lovelace",
        email="ada@example.com",
        phone="555-0100",
        location=Location(city="London", country="UK"),
        experiences=[Experience(title="Mathematician", company="Analytical", start_date="2020-01", description="Math")],
        skills=["Python"],
    )
    # Re-calling setup_user_profile updates contact info without wiping experiences
    setup_user_profile(
        first_name="Ada",
        last_name="Lovelace",
        email="ada@example.com",
        phone="555-0100",
        city="Cambridge",
        country="UK",
    )
    loaded = load_profile()
    assert loaded is not None
    assert loaded.location.city == "Cambridge"
    assert len(loaded.experiences) == 1

    # Invalid attribute update raises ToolError
    with pytest.raises(ToolError):
        update_profile_attribute("nonexistent_field", "abc")


def test_resume_parser_extracts_education_and_all_skills():
    sample = """
    Jane Doe
    jane@example.com | San Francisco, CA
    TECHNICAL SKILLS
    Languages: Python, Go
    Frameworks: React, FastAPI
    EXPERIENCE
    Backend Engineer at Acme
    Jan 2021 - Present
    - Built microservices with Docker and PostgreSQL.
    EDUCATION
    Bachelor of Science in Computer Science
    Stanford University
    2016 - 2020 | GPA: 3.9 / 4.0
    """
    parsed = parse_resume_text(sample)
    assert "React" in parsed.skills
    assert "Docker" in parsed.skills
    assert len(parsed.education) == 1
    assert parsed.education[0].graduation_year == 2020
    assert parsed.location is not None
    assert parsed.location.country == "USA"


def test_matcher_rejects_empty_jd_and_does_not_inflate_missing_skills():
    prof = parse_resume_text("Jane Doe\njane@example.com\nSKILLS\nPython")
    with pytest.raises(ValueError):
        raw_match_resume(prof, "")

    res = raw_match_resume(prof, "Looking for a generalist team member to coordinate logistics.")
    assert res.skill_match_score == 0.0
    assert res.overall_score < 50.0


def test_extract_salary_no_false_positive_on_years_and_workday_localhost_company():
    assert extract_salary("3 - 5 years of experience in distributed systems") is None
    assert extract_salary("Employment from 2022 - 2024") is None

    html = """
    <html>
      <head>
        <script type="application/ld+json">
          {"@type": "JobPosting", "title": "Platform Engineer", "hiringOrganization": {"name": "CloudScale Inc"}}
        </script>
      </head>
      <body>
        <h1 data-automation-id="jobPostingHeader">Platform Engineer</h1>
        <div data-automation-id="jobPostingDescription"><p>Python and Kubernetes</p></div>
      </body>
    </html>
    """
    job = parse_job_html(html, "http://127.0.0.1:9000/workday/job")
    assert job.source_ats == "workday"
    assert job.company == "CloudScale Inc"


def test_ssrf_blocks_metadata_and_private_when_disabled(monkeypatch):
    monkeypatch.setenv("APPLYGENIE_ALLOW_PRIVATE_URLS", "false")
    monkeypatch.setattr("applygenie.config.SCRAPER_ALLOW_PRIVATE_URLS", False)
    with pytest.raises(ValueError, match="Blocked"):
        validate_scrape_url("http://169.254.169.254/latest/meta-data/", allow_private=False)
    with pytest.raises(ValueError, match="Blocked"):
        validate_scrape_url("http://127.0.0.1:8080/internal", allow_private=False)
    with pytest.raises(ValueError, match="scheme"):
        validate_scrape_url("file:///etc/passwd", allow_private=False)


def test_tracker_fts5_cpp_and_export_filters_and_delete(tmp_path, monkeypatch):
    db_path = tmp_path / "tracker.db"
    monkeypatch.setattr("applygenie.tracker.database.DATABASE_PATH", db_path)
    initialize_database(force=True)

    id1 = log_application(company="Stripe", role="Systems Engineer", notes="C++ and distributed systems")
    id2 = log_application(company="Cloudflare", role="Edge Engineer", notes="Rust and Go only")

    cpp_hits = search_applications("C++")
    assert [r["company"] for r in cpp_hits] == ["Stripe"]

    out_file = tmp_path / "filtered.json"
    export_applications(filepath=out_file, format="json", company="Stripe")
    exported = json.loads(out_file.read_text(encoding="utf-8"))
    assert len(exported) == 1
    assert exported[0]["company"] == "Stripe"

    assert "not found" in delete_application(999999).lower()
    assert "deleted" in delete_application(id2).lower()
    assert "deleted" in delete_application(id1).lower()


def test_interview_engine_multisession_company_selection_and_validation():
    eng = InterviewSessionEngine()
    s1 = eng.start_session("behavioral", company="Meta", difficulty="hard")
    s2 = eng.start_session("system_design", company="Netflix", difficulty="hard")

    assert "Move Fast" in s1["framework"]
    assert s2["difficulty"] == "hard"

    # Concurrent session isolation via session_id
    r1 = eng.analyze_behavioral_answer("I led the migration and reduced latency by 40%.", session_id=s1["session_id"])
    assert r1["ownership_ratio"]["i_count"] == 1
    r2 = eng.advance_system_design("Define 50M DAU SLA.", session_id=s2["session_id"])
    assert "2. High-Level Design" in r2["next_phase"]

    with pytest.raises(ValueError):
        format_coding_rubric(99, 4, 4, 4, "Invalid")


@pytest.mark.asyncio
async def test_mcp_url_matching_batch_export_and_apps(tmp_path, monkeypatch):
    monkeypatch.setattr("applygenie.config.EXPORTS_DIR", tmp_path)
    monkeypatch.setattr("applygenie.server.EXPORTS_DIR", tmp_path)
    monkeypatch.setattr("applygenie.profile.manager.PROFILE_PATH", tmp_path / "prof.json")
    monkeypatch.setattr("applygenie.tracker.database.DATABASE_PATH", tmp_path / "app.db")
    initialize_database(force=True)

    html = """<!DOCTYPE html>
    <html>
      <head><title>Senior Python Engineer - Stripe</title></head>
      <body>
        <div id="app_body">
          <h1 class="app-title">Senior Python Engineer</h1>
          <span class="company-name">Stripe</span>
          <div id="content"><p>Requires Python, FastAPI, Docker, and Kubernetes. 3+ years of experience.</p></div>
        </div>
      </body>
    </html>"""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            body = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    srv = HTTPServer(("127.0.0.1", port), Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()

    try:
        await mcp.call_tool("setup_user_profile", {
            "first_name": "Ada",
            "last_name": "Lovelace",
            "email": "ada@example.com",
            "phone": "555-0100",
            "city": "SF",
            "country": "USA",
            "skills": ["Python", "FastAPI", "Docker"],
        })

        # 1. Auto-scraping URL inside match_resume_to_job & generate_tailored_pitch
        job_url = f"http://127.0.0.1:{port}/stripe/jobs/1"
        m_res = await mcp.call_tool("match_resume_to_job", {"job_description": job_url})
        assert not m_res.is_error
        m_data = _parse_call_result(m_res)
        assert m_data["scraped_job"]["company"] == "Stripe"
        assert "Python" in m_data["match"]["matched_skills"]

        p_res = await mcp.call_tool("generate_tailored_pitch", {"job_description": job_url, "pitch_type": "cover_letter"})
        assert not p_res.is_error
        p_data = _parse_call_result(p_res)
        assert "Stripe" in p_data["content"]

        # 2. batch_scrape_jobs with export_to_file=True no longer crashes
        b_res = await mcp.call_tool("batch_scrape_jobs", {"urls": [job_url], "export_to_file": True})
        assert not b_res.is_error
        b_data = _parse_call_result(b_res)
        assert b_data["successful"] == 1
        assert b_data["saved_to_file"] is not None

        # 3. SEP-1865 MCP App HTML resources & entrypoints
        for uri, filename in (
            (FORM_REVIEW_URI, "form_review.html"),
            (TRACKER_DASHBOARD_URI, "tracker_dashboard.html"),
            (INTERVIEW_BOARD_URI, "interview_board.html"),
        ):
            bundle = load_ui_html(filename)
            assert "@modelcontextprotocol" in bundle or "ui/initialize" in bundle
            assert len(bundle) < 10 * 1024 * 1024

        dash = await mcp.call_tool("open_tracker_dashboard", {})
        assert not dash.is_error
        dash_data = _parse_call_result(dash)
        assert "analytics" in dash_data

        # 4. ToolError raises in direct mcp.call_tool and sets is_error=True over MCP Client
        with pytest.raises(ToolError):
            await mcp.call_tool("parse_resume_file", {"filepath": "Z:/does_not_exist_12345.pdf"})
        async with Client(mcp) as client:
            err_res = await client.call_tool("parse_resume_file", {"filepath": "Z:/does_not_exist_12345.pdf"}, raise_on_error=False)
            assert err_res.is_error
    finally:
        await JobScraperEngine().aclose()
        srv.shutdown()
        srv.server_close()
