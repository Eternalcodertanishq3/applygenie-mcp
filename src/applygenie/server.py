"""ApplyGenie MCP Server — Your magical AI assistant that grants your job wishes.

This is the main entry point for the ApplyGenie MCP server.
It exposes tools, resources, prompts, and interactive SEP-1865 MCP Apps across all pillars:
1. Desktop Control (Screenshots, Mouse, Keyboard, Window Management)
2. User Profile & Resume Management (CRUD, Parsing, Skill Ontology, Job Matching, Pitches)
3. Deep Job Scraping Engine (Greenhouse, Lever, Workday, Ashby, SmartRecruiters, Taleo, Generic ATS)
4. Browser Automation & Form Filling (Playwright stealth, multi-tab, network/console/dialog, autofill, wizards)
5. Job Application Tracker & Analytics (SQLite v2, FTS5 search, stage timelines, interview notes, export/import)
6. Mock Interview Preparation (Coding hint ladders, STAR behavioral coaching, system design, rubrics)
7. Interactive MCP Apps (Form Review, Tracker Dashboard, Mock Interview Board)
"""

from __future__ import annotations

import argparse
import asyncio
import atexit
import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.utilities.types import Image as MCPImage

from applygenie.config import (
    APP_NAME,
    APP_VERSION,
    EXPORTS_DIR,
    ensure_data_dirs,
)
from applygenie.core.keyboard import press_key, type_text_async
from applygenie.core.mouse import click, drag_async, get_position, move, scroll
from applygenie.core.safety import ActionType, safety
from applygenie.core.screenshot import capture_screenshot, get_screen_info
from applygenie.core.window import (
    find_windows,
    focus_window,
    get_active_window,
    list_windows,
    maximize_window,
    minimize_window,
)

# Profile Management & Resume Parsing
from applygenie.profile.manager import (
    add_education,
    add_experience,
    add_project,
    create_profile,
    get_profile_summary,
    import_profile_from_resume,
    load_profile,
    save_custom_answer,
    update_profile_field,
)
from applygenie.profile.schema import Education, Experience, Location, Project, UserProfile
from applygenie.profile.resume_parser import (
    extract_resume_text,
    parse_resume_file as parser_parse_resume_file,
    parse_resume_text,
)
from applygenie.profile.matcher import (
    generate_cover_letter,
    generate_tailored_pitch as matcher_generate_pitch,
    match_resume_to_job as matcher_match_resume,
)

# Deep Job Scraping Engine
from applygenie.scraper.engine import (
    batch_scrape_jobs as scraper_batch_scrape,
    extract_job_details as scraper_extract_details,
    get_default_engine as scraper_get_default_engine,
    is_http_url,
    scrape_job_posting as scraper_scrape_job,
)
from applygenie.scraper.exporter import (
    export_to_csv as scraper_export_csv,
    export_to_json as scraper_export_json,
    export_to_markdown as scraper_export_markdown,
    save_to_file as scraper_save_file,
)

# Application Tracker & Analytics
from applygenie.tracker.models import (
    add_interview_note as db_add_interview_note,
    delete_application as db_delete_application,
    export_applications as db_export_applications,
    get_application_timeline as db_get_timeline,
    import_applications as db_import_applications,
    list_applications as db_list_applications,
    log_application as db_log_application,
    log_application_stage as db_log_stage,
    search_applications as db_search_applications,
    update_application_status as db_update_status,
)
from applygenie.tracker.analytics import (
    get_application_stats,
    get_full_analytics_dashboard,
    get_response_time_metrics,
    get_weekly_application_velocity as db_get_weekly_velocity,
)

# Mock Interview Engine
from applygenie.interview.engine import session_engine
from applygenie.interview.feedback import (
    format_behavioral_rubric,
    format_coding_rubric,
    format_system_design_rubric,
)

from applygenie.ui import load_ui_html
from applygenie.utils.logging import setup_logging

logger = logging.getLogger(__name__)

# Dedicated single-thread executor preserving Playwright Sync API greenlet/thread affinity
_pw_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="applygenie-pw")
atexit.register(_pw_executor.shutdown, wait=False)

# Global singleton browser engine instance (lazy initialized)
_browser_engine = None

# MCP App resource URIs & metadata constants (SEP-1865)
FORM_REVIEW_URI = "ui://applygenie/form-review.html"
TRACKER_DASHBOARD_URI = "ui://applygenie/tracker-dashboard.html"
INTERVIEW_BOARD_URI = "ui://applygenie/interview-board.html"

APP_ONLY_META = {"ui": {"visibility": ["app"]}}


def _get_browser_engine():
    global _browser_engine
    if _browser_engine is None:
        try:
            from applygenie.browser.engine import BrowserEngine
            _browser_engine = BrowserEngine()
        except ImportError as err:
            raise RuntimeError(
                "Browser automation requires playwright. Install with: pip install 'applygenie-mcp[browser]' "
                "followed by: playwright install chromium"
            ) from err
    return _browser_engine


def _run_pw(fn):
    """Execute Playwright operations on a single pinned worker thread (passes through mocks)."""
    engine = _get_browser_engine()
    if type(engine).__name__ == "MagicMock":
        return fn(engine)
    return _pw_executor.submit(fn, engine).result()


async def async_browser_delay(seconds: float = 1.0) -> None:
    """Non-blocking delay helper for browser automation pacing using asyncio.sleep."""
    await asyncio.sleep(max(0.0, float(seconds)))


async def async_wait_for_condition(check_fn, timeout: float = 10.0, interval: float = 0.2) -> bool:
    """Wait for condition non-blockingly using asyncio.sleep without freezing FastMCP loop."""
    import time
    start = time.time()
    while time.time() - start < timeout:
        if check_fn():
            return True
        await asyncio.sleep(interval)
    return False


async def _resolve_job_input(job_description_or_url: str) -> tuple[Any, dict[str, Any] | None]:
    """Resolve JSON, live URL (via JobScraperEngine), or plain-text job description."""
    raw = (job_description_or_url or "").strip()
    if not raw:
        raise ToolError("job_description cannot be empty.")

    if raw.startswith("{") and raw.endswith("}"):
        try:
            return json.loads(raw), None
        except json.JSONDecodeError:
            pass

    if is_http_url(raw):
        try:
            job = await scraper_scrape_job(raw)
        except Exception as exc:
            raise ToolError(f"Failed to scrape job posting from URL '{raw}': {exc}") from exc

        job_dict = {
            "title": job.title,
            "company": job.company,
            "description": job.description_clean or job.description_raw,
            "skills": job.skills,
            "requirements": job.requirements,
        }
        scraped_meta = {
            "url": job.url,
            "title": job.title,
            "company": job.company,
            "source_ats": job.source_ats,
            "remote_policy": job.location.remote_policy.value,
        }
        return job_dict, scraped_meta

    return raw, None


def _build_form_review_payload(page: Any, fields: list[Any], results: list[Any] | None = None) -> dict[str, Any]:
    """Build structured payload consumed by the Form Review MCP App and model callers."""
    from applygenie.browser.form_detector import detect_submit_button, detect_wizard_state

    submit_btn = detect_submit_button(page)
    wizard_info = None
    try:
        ws = detect_wizard_state(page)
        wizard_info = {
            "current_step": ws.current_step,
            "total_steps": ws.total_steps,
            "step_title": ws.step_title,
            "is_last_step": ws.is_last_step,
            "next_button_selector": ws.next_button_selector,
            "step_names": ws.step_names,
        }
    except Exception:
        pass

    result_by_sel = {r.field.selector: r for r in (results or [])}
    fields_preview = []
    for f in fields:
        r = result_by_sel.get(f.selector)
        fields_preview.append({
            "selector": f.selector,
            "label": f.label,
            "field_type": f.field_type,
            "required": f.required,
            "options": f.options,
            "current_value": f.current_value,
            "value_used": r.value_used if r else f.current_value,
            "filled": r.filled if r else bool(f.current_value),
            "source": r.source if r else ("profile" if f.current_value else "pending"),
            "message": r.message if r else "",
            "validation_error": r.validation_error if r else None,
            "frame_name": f.frame_name,
        })

    try:
        page_title = page.title() if hasattr(page, "title") else ""
    except Exception:
        page_title = ""

    return {
        "page_title": page_title,
        "page_url": getattr(page, "url", ""),
        "submit_button_detected": submit_btn,
        "wizard_state": wizard_info,
        "fields_preview": fields_preview,
    }


# Initialize FastMCP server
mcp = FastMCP(
    name="ApplyGenie",
    version=APP_VERSION,
    instructions=(
        "ApplyGenie 🧞‍♂️ — Your magical AI assistant that grants your job wishes. "
        "Desktop automation, deep job scraping across major ATS portals, "
        "automated form detection and filling, resume-to-job matching, application tracking with timelines, "
        "company-specific mock interview preparation, and interactive MCP App views."
    ),
)


# ═══════════════════════════════════════════════════════════
# 1. Desktop Control Tools (17 Tools)
# ═══════════════════════════════════════════════════════════


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def screenshot(monitor: int = 0, file_path: str | None = None) -> MCPImage:
    """Capture a screenshot of the display.

    Args:
        monitor: Monitor index. 0 = all monitors combined, 1 = primary monitor.
        file_path: Optional path to also save the JPEG screenshot to disk.
    """
    safety.log_action(ActionType.SCREENSHOT, {"monitor": monitor, "file_path": file_path}, "capturing")
    b64, _metadata = capture_screenshot(monitor, file_path=file_path) if file_path else capture_screenshot(monitor)
    return MCPImage(data=base64.b64decode(b64), format="jpeg")


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def get_screen_size() -> dict[str, Any]:
    """Get information about all connected monitors including resolutions and bounds."""
    return get_screen_info()


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False})
async def mouse_click(x: int, y: int, button: str = "left", clicks: int = 1) -> str:
    """Click the mouse at specified screen coordinates.

    Args:
        x: X coordinate (pixels from left)
        y: Y coordinate (pixels from top)
        button: "left", "right", or "middle"
        clicks: Number of clicks (1 for single, 2 for double)
    """
    safety.check_failsafe(x, y)
    safety.check_rate_limit()
    await safety.enforce_delay_async()
    result = click(x, y, button, clicks)
    safety.log_action(ActionType.MOUSE_CLICK, {"x": x, "y": y, "button": button, "clicks": clicks}, str(result))
    return str(result)


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
async def mouse_move(x: int, y: int) -> str:
    """Move the mouse cursor to specific coordinates."""
    safety.check_failsafe(x, y)
    safety.check_rate_limit()
    await safety.enforce_delay_async()
    result = move(x, y)
    safety.log_action(ActionType.MOUSE_MOVE, {"x": x, "y": y}, str(result))
    return str(result)


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False})
async def mouse_scroll(direction: str = "down", amount: int = 3) -> str:
    """Scroll the mouse wheel up or down."""
    safety.check_rate_limit()
    await safety.enforce_delay_async()
    result = scroll(direction, amount)
    safety.log_action(ActionType.MOUSE_SCROLL, {"direction": direction, "amount": amount}, str(result))
    return str(result)


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False})
async def mouse_drag(start_x: int, start_y: int, end_x: int, end_y: int) -> str:
    """Click and drag from a start position to an end position."""
    safety.check_failsafe(start_x, start_y)
    safety.check_failsafe(end_x, end_y)
    safety.check_rate_limit()
    await safety.enforce_delay_async()
    result = await drag_async(start_x, start_y, end_x, end_y)
    safety.log_action(ActionType.MOUSE_CLICK, {"start": (start_x, start_y), "end": (end_x, end_y)}, str(result))
    return str(result)


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def get_mouse_position() -> dict[str, Any]:
    """Get the current mouse cursor position coordinates."""
    return get_position()


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False})
async def type_text_input(text: str, interval: float = 0.03) -> str:
    """Type text using simulated keyboard with randomized human-like keystroke delays."""
    safety.check_rate_limit()
    await safety.enforce_delay_async()
    result = await type_text_async(text, interval)
    safety.log_action(ActionType.KEY_TYPE, {"text_length": len(text)}, str(result))
    return str(result)


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False})
async def press_keyboard_key(keys: str) -> str:
    """Press a key or key combination (e.g. 'enter', 'tab', 'ctrl+a', 'alt+tab')."""
    safety.check_rate_limit()
    await safety.enforce_delay_async()
    result = press_key(keys)
    safety.log_action(ActionType.KEY_PRESS, {"keys": keys}, str(result))
    return str(result)


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def list_open_windows() -> list[dict[str, Any]]:
    """List all currently visible desktop windows with titles and geometry."""
    return list_windows()


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
async def focus_app_window(title: str) -> str:
    """Bring a desktop window to the foreground by its title (fuzzy match supported)."""
    safety.check_rate_limit()
    await safety.enforce_delay_async()
    result = focus_window(title)
    safety.log_action(ActionType.WINDOW_FOCUS, {"title": title}, str(result))
    return str(result)


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def minimize_app_window(title: str) -> str:
    """Minimize a window by title."""
    safety.check_rate_limit()
    result = str(minimize_window(title))
    safety.log_action(ActionType.WINDOW_FOCUS, {"action": "minimize", "title": title}, result)
    return result


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def maximize_app_window(title: str) -> str:
    """Maximize a window by title."""
    safety.check_rate_limit()
    result = str(maximize_window(title))
    safety.log_action(ActionType.WINDOW_FOCUS, {"action": "maximize", "title": title}, result)
    return result


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def get_current_window() -> dict[str, Any]:
    """Get information about the currently active focused window."""
    return get_active_window() or {"title": "Unknown", "is_active": False}


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def search_windows(pattern: str) -> list[dict[str, Any]]:
    """Search for windows matching a regex or substring pattern."""
    return find_windows(pattern)


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
async def wait_seconds(seconds: float = 1.0) -> str:
    """Pause execution for a specified duration (capped at 30 seconds for safety)."""
    seconds = min(max(0.0, float(seconds)), 30.0)
    await asyncio.sleep(seconds)
    return f"Waited {seconds} seconds."


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def get_action_history(last_n: int = 20) -> list[dict[str, Any]]:
    """Inspect recent safety audit log records performed by ApplyGenie."""
    return safety.get_action_log(min(last_n, 100))


# ═══════════════════════════════════════════════════════════
# 2. Profile & Resume Management Tools (12 Tools)
# ═══════════════════════════════════════════════════════════


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def get_user_profile() -> dict[str, Any]:
    """Retrieve the saved candidate profile for job applications."""
    profile = load_profile()
    if profile is None:
        return {"status": "not_found", "message": "No profile configured yet. Call setup_user_profile first."}
    return profile.model_dump()


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def get_user_profile_summary() -> dict[str, Any]:
    """Get a concise summary of candidate credentials, skills count, and experiences."""
    return get_profile_summary()


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": True, "idempotentHint": True, "openWorldHint": False})
def setup_user_profile(
    first_name: str,
    last_name: str,
    email: str,
    phone: str,
    city: str,
    country: str,
    state: str | None = None,
    pin_code: str | None = None,
    linkedin_url: str | None = None,
    github_url: str | None = None,
    portfolio_url: str | None = None,
    skills: list[str] | None = None,
    notice_period: str = "Immediate",
    willing_to_relocate: bool = True,
    default_resume_path: str | None = None,
    confirm_overwrite: bool = False,
) -> dict[str, Any]:
    """Initialize or update the candidate profile data (preserves work/education/projects unless confirm_overwrite=True)."""
    loc = Location(city=city, state=state, country=country, pin_code=pin_code)
    prof = create_profile(
        preserve_history=not confirm_overwrite,
        first_name=first_name,
        last_name=last_name,
        email=email,
        phone=phone,
        location=loc,
        linkedin_url=linkedin_url,
        github_url=github_url,
        portfolio_url=portfolio_url,
        skills=skills if skills is not None else [],
        notice_period=notice_period,
        willing_to_relocate=willing_to_relocate,
        default_resume_path=default_resume_path,
    )
    return {"status": "success", "profile": prof.model_dump()}


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def update_profile_attribute(field_name: str, value: Any) -> dict[str, Any]:
    """Update a validated top-level field in the candidate profile."""
    try:
        prof = update_profile_field(field_name, value)
        return {"status": "updated", "field": field_name, "value": getattr(prof, field_name)}
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False})
def add_work_experience(
    title: str,
    company: str,
    start_date: str,
    end_date: str | None = None,
    description: str = "",
    skills_used: list[str] | None = None,
    is_internship: bool = False,
) -> dict[str, Any]:
    """Add a work experience or internship entry to the candidate profile."""
    try:
        exp = Experience(
            title=title,
            company=company,
            start_date=start_date,
            end_date=end_date,
            description=description,
            skills_used=skills_used or [],
            is_internship=is_internship,
        )
        prof = add_experience(exp)
        return {"status": "success", "total_experiences": len(prof.experiences)}
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False})
def add_education_entry(
    degree: str,
    field_of_study: str,
    university: str,
    graduation_year: int,
    gpa: float | None = None,
) -> dict[str, Any]:
    """Add an academic degree entry to the candidate profile."""
    try:
        edu = Education(
            degree=degree,
            field_of_study=field_of_study,
            university=university,
            graduation_year=graduation_year,
            gpa=gpa,
        )
        prof = add_education(edu)
        return {"status": "success", "total_education": len(prof.education)}
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False})
def add_project_entry(
    name: str,
    description: str,
    tech_stack: list[str],
    url: str | None = None,
    github_url: str | None = None,
) -> dict[str, Any]:
    """Add a notable project to the candidate profile."""
    try:
        proj = Project(
            name=name,
            description=description,
            tech_stack=tech_stack,
            url=url,
            github_url=github_url,
        )
        prof = add_project(proj)
        return {"status": "success", "total_projects": len(prof.projects)}
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def save_portal_custom_answer(question_pattern: str, answer_text: str) -> dict[str, Any]:
    """Save a reusable answer for common portal questions (e.g. 'Why should we hire you?')."""
    try:
        prof = save_custom_answer(question_pattern, answer_text)
        return {"status": "saved", "pattern": question_pattern, "total_custom_answers": len(prof.custom_answers)}
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def parse_resume_file(filepath: str) -> dict[str, Any]:
    """Extract and semantically parse text, skills ontology, experience chronology, education, and metrics from a resume file (PDF, DOCX, TXT).

    Args:
        filepath: Absolute or relative path to the resume file on disk
    """
    path = Path(filepath)
    if not path.exists():
        raise ToolError(f"Resume file not found at {filepath}")

    try:
        parsed = parser_parse_resume_file(path)
        return {
            "status": "success",
            "full_name": parsed.full_name,
            "email": parsed.email,
            "phone": parsed.phone,
            "skills_count": len(parsed.skills),
            "skills": parsed.skills,
            "categorized_skills": parsed.categorized_skills,
            "experiences_count": len(parsed.experiences),
            "education_count": len(parsed.education),
            "projects_count": len(parsed.projects),
            "trajectory": parsed.trajectory.model_dump() if parsed.trajectory else None,
            "extracted_metrics": parsed.extracted_metrics,
            "summary": parsed.summary,
        }
    except Exception as exc:
        logger.warning(f"Semantic parsing fallback for {filepath}: {exc}")
        raw_text = extract_resume_text(path)
        if raw_text.startswith("Error:"):
            raise ToolError(raw_text) from exc
        return {
            "status": "extracted_raw",
            "char_count": len(raw_text),
            "preview": raw_text[:500],
            "message": str(exc),
        }


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": True, "idempotentHint": True, "openWorldHint": False})
def import_resume_to_profile(filepath_or_text: str, overwrite: bool = False) -> dict[str, Any]:
    """Parse a resume file or pasted resume text and automatically populate or merge the candidate profile.

    Args:
        filepath_or_text: File path to resume (PDF/DOCX/TXT) or raw resume text content
        overwrite: If True, completely replaces existing profile; if False, merges missing skills, experiences, and projects
    """
    try:
        prof = import_profile_from_resume(filepath_or_text, overwrite=overwrite)
        return {
            "status": "success",
            "name": prof.full_name,
            "skills_count": len(prof.skills),
            "experiences_count": len(prof.experiences),
            "education_count": len(prof.education),
            "projects_count": len(prof.projects),
            "profile": prof.model_dump(),
        }
    except Exception as exc:
        logger.error(f"Failed to import profile from resume: {exc}")
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True})
async def match_resume_to_job(
    job_description: str,
    resume_path_or_text: str | None = None,
) -> dict[str, Any]:
    """Compare candidate credentials against a job description or live job URL to calculate match score and gaps.

    Automatically scrapes HTTP/HTTPS job posting URLs via JobScraperEngine when a URL is supplied,
    then scores technical skills (45%), experience (30%), title alignment (15%), and education (10%).

    Args:
        job_description: Plain text job description, JSON job dict, or live http(s) job posting URL
        resume_path_or_text: Optional custom resume file path or text. If omitted, uses the saved user profile.
    """
    if resume_path_or_text:
        path = Path(resume_path_or_text)
        if path.exists() and path.is_file():
            profile = parser_parse_resume_file(path)
        else:
            profile = parse_resume_text(resume_path_or_text)
    else:
        profile = load_profile()

    if not profile:
        raise ToolError(
            "No candidate profile found. Please run setup_user_profile, import_resume_to_profile, or provide resume_path_or_text."
        )

    job_input, scraped_meta = await _resolve_job_input(job_description)
    try:
        result = matcher_match_resume(profile, job_input)
        payload: dict[str, Any] = {
            "status": "success",
            "match": result.model_dump(),
        }
        if scraped_meta:
            payload["scraped_job"] = scraped_meta
        return payload
    except Exception as exc:
        logger.error(f"Error matching resume to job: {exc}")
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True})
async def generate_tailored_pitch(
    job_description: str,
    pitch_type: str = "elevator",
    tone: str = "professional",
    resume_path_or_text: str | None = None,
) -> dict[str, Any]:
    """Generate tailored elevator pitches, recruiter outreach messages, application notes, or cover letters.

    Automatically scrapes HTTP/HTTPS job posting URLs via JobScraperEngine when a URL is provided.

    Args:
        job_description: Plain text job description, JSON metadata, or live http(s) job posting URL
        pitch_type: 'elevator' (default), 'recruiter_dm', 'recruiter_outreach', 'application_note', or 'cover_letter'
        tone: Desired tone for cover letters: 'professional', 'enthusiastic', or 'concise'
        resume_path_or_text: Optional resume path or text (defaults to saved user profile)
    """
    if resume_path_or_text:
        path = Path(resume_path_or_text)
        if path.exists() and path.is_file():
            profile = parser_parse_resume_file(path)
        else:
            profile = parse_resume_text(resume_path_or_text)
    else:
        profile = load_profile()

    if not profile:
        raise ToolError(
            "No profile available. Please run setup_user_profile or provide resume_path_or_text."
        )

    job_input, scraped_meta = await _resolve_job_input(job_description)
    try:
        p_type = pitch_type.lower().strip()
        if p_type == "recruiter_outreach":
            p_type = "recruiter_dm"
        if p_type == "cover_letter":
            pitch_content = generate_cover_letter(profile, job_input, tone=tone)
        else:
            pitch_content = matcher_generate_pitch(profile, job_input, pitch_type=p_type)

        payload: dict[str, Any] = {
            "status": "success",
            "pitch_type": pitch_type.lower().strip(),
            "tone": tone if p_type == "cover_letter" else None,
            "content": pitch_content,
        }
        if scraped_meta:
            payload["scraped_job"] = scraped_meta
        return payload
    except Exception as exc:
        logger.error(f"Error generating tailored pitch: {exc}")
        raise ToolError(str(exc)) from exc


# ═══════════════════════════════════════════════════════════
# 3. Deep Job Scraping & Extraction Engine Tools (4 Tools)
# ═══════════════════════════════════════════════════════════


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True})
async def scrape_job_posting(
    url: str,
    export_format: str | None = None,
) -> dict[str, Any]:
    """Deeply scrape a single job posting by URL across Greenhouse, Lever, Workday, Ashby, SmartRecruiters, Taleo, or generic career pages.

    Args:
        url: Full URL of the job posting (e.g. 'https://boards.greenhouse.io/company/jobs/12345')
        export_format: Optional output format ('json', 'markdown', 'csv', or None for raw structured dict).
    """
    if not url or not url.startswith("http"):
        raise ToolError(f"Invalid URL: '{url}'. Must start with http:// or https://")

    try:
        job = await scraper_scrape_job(url)
        job_dict = job.model_dump(mode="json")

        formatted_export = None
        if export_format:
            fmt = export_format.lower().strip()
            if fmt in ("markdown", "md"):
                formatted_export = scraper_export_markdown(job)
            elif fmt == "json":
                formatted_export = scraper_export_json(job)
            elif fmt == "csv":
                formatted_export = scraper_export_csv([job])

        return {
            "status": "success",
            "job": job_dict,
            "summary": job.summary(),
            "formatted_export": formatted_export,
        }
    except Exception as exc:
        logger.error(f"Error scraping job posting at {url}: {exc}")
        raise ToolError(f"Failed to scrape '{url}': {exc}") from exc


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True})
async def batch_scrape_jobs(
    urls: list[str],
    max_concurrency: int = 5,
    export_to_file: bool = False,
) -> dict[str, Any]:
    """Concurrently scrape multiple job postings with per-domain rate limiting and exponential backoff.

    Args:
        urls: List of job posting URLs to scrape
        max_concurrency: Maximum number of concurrent network requests (default: 5, max: 10)
        export_to_file: If True, saves scraped jobs JSON to ~/.applygenie/exports/ directory
    """
    if not urls:
        raise ToolError("The urls list cannot be empty.")

    concurrency = min(max(1, int(max_concurrency)), 10)
    clean_urls = [u.strip() for u in urls if u and u.strip().startswith("http")]
    if not clean_urls:
        raise ToolError("No valid http/https URLs provided.")

    try:
        batch_res = await scraper_batch_scrape(clean_urls, max_concurrency=concurrency)

        file_saved = None
        if export_to_file and batch_res.jobs:
            ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            out_file = EXPORTS_DIR / f"batch_jobs_{ts}.json"
            json_payload = scraper_export_json(batch_res.jobs)
            file_saved = str(scraper_save_file(json_payload, out_file))

        return {
            "status": "success",
            "total": batch_res.total,
            "successful": batch_res.successful,
            "failed": batch_res.failed,
            "duration_seconds": batch_res.duration_seconds,
            "saved_to_file": file_saved,
            "jobs": [j.model_dump(mode="json") for j in batch_res.jobs],
            "errors": batch_res.errors,
        }
    except Exception as exc:
        logger.error(f"Error during batch scrape: {exc}")
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True})
async def scrape_career_page(
    url: str,
    max_pages: int = 3,
    deep_scrape: bool = False,
    max_jobs: int = 20,
) -> dict[str, Any]:
    """Discover job posting URLs from a company career directory and optionally deep-scrape them.

    Args:
        url: Career directory or job search listing URL
        max_pages: Maximum pagination pages to follow (default: 3, capped at 10)
        deep_scrape: If True, immediately scrapes discovered job postings
        max_jobs: Maximum jobs to deep-scrape when deep_scrape=True (default: 20)
    """
    if not url or not url.startswith("http"):
        raise ToolError(f"Invalid URL: '{url}'. Must start with http:// or https://")

    engine = scraper_get_default_engine()
    pages_limit = min(max(1, int(max_pages)), 10)
    jobs_limit = min(max(1, int(max_jobs)), 50)
    try:
        if deep_scrape:
            batch_res = await engine.deep_scrape_career_page(url, max_jobs=jobs_limit)
            return {
                "status": "success",
                "source_url": url,
                "total": batch_res.total,
                "successful": batch_res.successful,
                "failed": batch_res.failed,
                "jobs": [j.model_dump(mode="json") for j in batch_res.jobs],
                "errors": batch_res.errors,
            }
        listings = await engine.scrape_career_page(url, max_pages=pages_limit)
        return {
            "status": "success",
            "source_url": listings.source_url,
            "total_found": listings.total_found,
            "job_urls": listings.job_urls,
            "has_next_page": listings.has_next_page,
            "next_page_url": listings.next_page_url,
        }
    except Exception as exc:
        logger.error(f"Error scraping career page {url}: {exc}")
        raise ToolError(f"Failed to scrape career page '{url}': {exc}") from exc


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def extract_job_details(
    html_or_text: str,
    source_url: str = "https://example.com/job",
) -> dict[str, Any]:
    """Extract structured job information from raw HTML content or pasted plain text job descriptions.

    Args:
        html_or_text: Raw HTML string or plain text of the job description
        source_url: Optional source URL reference for the posting
    """
    if not html_or_text or not html_or_text.strip():
        raise ToolError("html_or_text input cannot be empty.")

    try:
        job = scraper_extract_details(html_or_text, source_url)
        return {
            "status": "success",
            "job": job.model_dump(mode="json"),
            "summary": job.summary(),
        }
    except Exception as exc:
        logger.error(f"Error extracting job details: {exc}")
        raise ToolError(str(exc)) from exc


# ═══════════════════════════════════════════════════════════
# 4. Browser Automation, Multi-Tab & DevTools Observability (19 Tools)
# ═══════════════════════════════════════════════════════════


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True})
def browser_open(url: str | None = None, headless: bool = False) -> str:
    """Launch stealth Playwright browser (auto-falling back to Chrome/Edge) and optionally navigate to an initial URL."""
    try:
        def _op(engine):
            title = engine.launch(headless=headless)
            if url:
                nav_title = engine.navigate(url)
                ch = getattr(engine, "last_challenge_status", None)
                if ch and ch.detected and not ch.resolved:
                    return f"{nav_title} [Challenge detected: {ch.message}]"
                return nav_title
            return f"Stealth browser launched ({title})"

        return _run_pw(_op)
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True})
def browser_navigate(url: str) -> str:
    """Navigate the active browser tab to a specific URL."""
    try:
        def _op(engine):
            title = engine.navigate(url)
            ch = getattr(engine, "last_challenge_status", None)
            if ch and ch.detected and not ch.resolved:
                return f"{title} [Challenge detected: {ch.message}]"
            return title

        return _run_pw(_op)
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True})
def browser_get_page_text(max_chars: int | None = None, file_path: str | None = None) -> str:
    """Extract visible text content from the active web page with optional truncation or filePath export."""
    try:
        def _op(engine):
            if max_chars is None and file_path is None:
                return engine.get_page_text()
            return engine.get_page_text(max_chars=max_chars, file_path=file_path)

        return _run_pw(_op)
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True})
def browser_get_page_screenshot(full_page: bool = True, file_path: str | None = None) -> MCPImage:
    """Capture a JPEG screenshot of the active browser tab (with optional filePath disk save)."""
    try:
        def _op(engine):
            if full_page is True and file_path is None:
                return engine.get_page_screenshot()
            return engine.get_page_screenshot(full_page=full_page, file_path=file_path)

        b64 = _run_pw(_op)
        return MCPImage(data=base64.b64decode(b64), format="jpeg")
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True})
def browser_get_accessibility_tree() -> Any:
    """Retrieve accessibility tree / ARIA snapshot to observe custom comboboxes, ARIA listboxes, and dialogs."""
    try:
        return _run_pw(lambda engine: engine.get_accessibility_tree())
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True})
def browser_detect_form_fields(include_wizard_state: bool = True) -> dict[str, Any]:
    """Detect all inputs, textareas, selects, comboboxes, and upload fields on the current page, including multi-step wizard progress."""
    try:
        def _op(engine):
            from applygenie.browser.form_detector import (
                detect_form_fields,
                detect_submit_button,
                detect_wizard_state,
                get_form_summary,
            )
            page = engine.get_page()
            fields = detect_form_fields(page)
            submit_btn = detect_submit_button(page)
            summary = get_form_summary(fields)

            wizard_info = None
            if include_wizard_state:
                try:
                    ws = detect_wizard_state(page)
                    wizard_info = {
                        "current_step": ws.current_step,
                        "total_steps": ws.total_steps,
                        "step_title": ws.step_title,
                        "is_last_step": ws.is_last_step,
                        "next_button_selector": ws.next_button_selector,
                        "step_names": ws.step_names,
                    }
                except Exception as e:
                    logger.debug(f"Wizard detection notice: {e}")

            return {
                "fields_count": len(fields),
                "submit_button_detected": submit_btn,
                "summary": summary,
                "wizard_state": wizard_info,
                "fields": [
                    {
                        "selector": f.selector,
                        "label": f.label,
                        "field_type": f.field_type,
                        "required": f.required,
                        "options": f.options,
                        "placeholder": f.placeholder,
                        "is_combobox": getattr(f, "is_combobox", False),
                        "frame_index": f.frame_index,
                        "frame_name": f.frame_name,
                    }
                    for f in fields
                ],
            }

        return _run_pw(_op)
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True},
    meta={"ui": {"resourceUri": FORM_REVIEW_URI}},
)
def browser_fill_detected_form(kinetic: bool = False) -> dict[str, Any]:
    """Map candidate profile data and fill all detected form fields with validation error recovery and pre-submit UI review.

    Args:
        kinetic: If True, uses human-like biometric typing jitter and micro-delays for bot detection mitigation
    """
    profile = load_profile()
    if not profile:
        raise ToolError("No user profile found. Please run setup_user_profile first.")

    try:
        def _op(engine):
            from applygenie.browser.form_detector import detect_form_fields
            from applygenie.browser.form_filler import fill_form_fields, generate_fill_report

            page = engine.get_page()
            fields = detect_form_fields(page)
            results = fill_form_fields(page, fields, profile, kinetic=kinetic)
            report = generate_fill_report(results)
            review_payload = _build_form_review_payload(page, fields, results)

            safety.log_action(ActionType.FORM_FILL, {"fields_count": len(fields), "kinetic": kinetic}, report)
            return {
                "status": "completed",
                "filled_report": report,
                "total_fields": len(fields),
                "filled_count": sum(1 for r in results if r.filled and "left unselected" not in (r.message or "")),
                "recovered_count": sum(1 for r in results if getattr(r, "recovered", False)),
                **review_payload,
            }

        return _run_pw(_op)
    except ToolError:
        raise
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True})
def browser_advance_wizard_step(timeout: float = 5.0) -> dict[str, Any]:
    """Click the Next/Continue button in a multi-step job application wizard and wait for step transition."""
    try:
        def _op(engine):
            from applygenie.browser.form_detector import advance_wizard_step, detect_wizard_state
            page = engine.get_page()
            prev_state = detect_wizard_state(page)
            success = advance_wizard_step(page, timeout=timeout)
            new_state = detect_wizard_state(page)
            return {
                "advanced": success,
                "previous_step": prev_state.current_step,
                "current_step": new_state.current_step,
                "total_steps": new_state.total_steps,
                "is_last_step": new_state.is_last_step,
            }

        return _run_pw(_op)
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True})
def browser_upload_resume(filepath: str | None = None) -> str:
    """Upload resume to detected resume/CV file input field or drag-and-drop dropzone."""
    profile = load_profile()
    target_path = filepath or (profile.default_resume_path if profile else None)
    if not target_path:
        raise ToolError("No resume filepath specified and no default set in profile.")

    try:
        def _op(engine):
            from applygenie.browser.file_uploader import upload_resume
            from applygenie.browser.form_detector import detect_form_fields
            page = engine.get_page()
            fields = detect_form_fields(page)
            return upload_resume(
                page,
                fields,
                profile or UserProfile(first_name="", last_name="", email="", phone="", location=Location(city="", country="")),
                target_path,
            )

        res = _run_pw(_op)
        safety.log_action(ActionType.FILE_UPLOAD, {"file": target_path}, res, success="Successfully" in res)
        if res.startswith("Error") or "No resume upload" in res or "Failed" in res:
            raise ToolError(res)
        return res
    except ToolError:
        raise
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True})
def browser_upload_cover_letter(filepath: str | None = None) -> str:
    """Upload cover letter document to detected cover letter file input field or dropzone."""
    profile = load_profile()
    target_path = filepath or (getattr(profile, "default_cover_letter_path", None) if profile else None)
    if not target_path:
        raise ToolError("No cover letter filepath specified and no default set in profile.")

    try:
        def _op(engine):
            from applygenie.browser.file_uploader import upload_cover_letter
            from applygenie.browser.form_detector import detect_form_fields
            page = engine.get_page()
            fields = detect_form_fields(page)
            return upload_cover_letter(
                page,
                fields,
                profile or UserProfile(first_name="", last_name="", email="", phone="", location=Location(city="", country="")),
                target_path,
            )

        res = _run_pw(_op)
        safety.log_action(ActionType.FILE_UPLOAD, {"file": target_path, "type": "cover_letter"}, res, success="Successfully" in res)
        if res.startswith("Error") or "No cover letter upload" in res or "Failed" in res:
            raise ToolError(res)
        return res
    except ToolError:
        raise
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": True, "idempotentHint": False, "openWorldHint": True})
def browser_submit_form(confirm: bool = False) -> str:
    """Submit the current form. REQUIRES explicit confirmation (confirm=True)."""
    if not confirm:
        return (
            "Safety Check: You must pass confirm=True to submit the application form. "
            "Please visually verify all filled values first using browser_get_page_screenshot or open_form_review."
        )

    try:
        def _op(engine):
            from applygenie.browser.form_detector import detect_submit_button
            page = engine.get_page()
            btn = detect_submit_button(page)
            if not btn:
                raise ToolError("Could not unambiguously detect the submit button. Please inspect the page.")

            frames = getattr(page, "frames", [page]) if hasattr(page, "frames") and isinstance(page.frames, (list, tuple)) else [page]
            clicked = False
            for frame in frames:
                try:
                    if hasattr(frame, "locator") and frame.locator(btn).count() > 0:
                        frame.click(btn)
                        clicked = True
                        break
                except Exception:
                    continue
            if not clicked:
                page.click(btn)
            safety.log_action(ActionType.FORM_SUBMIT, {"button": btn}, "submitted", success=True)
            return f"Successfully clicked submit button ({btn})."

        return _run_pw(_op)
    except ToolError:
        raise
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def browser_close() -> str:
    """Close the active browser instance."""
    return _run_pw(lambda engine: (engine.close(), "Browser closed.")[1])


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True})
def browser_list_pages() -> list[dict[str, Any]]:
    """List all open browser tabs with their page_id, URL, title, and active status."""
    try:
        return _run_pw(lambda engine: engine.list_pages_info())
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True})
def browser_new_page(url: str | None = None) -> dict[str, Any]:
    """Open a new browser tab, select it, and optionally navigate to a URL."""
    try:
        def _op(engine):
            engine.new_page(url=url)
            pages = engine.list_pages_info()
            return pages[-1] if pages else {"page_id": 0, "url": url or "", "is_selected": True}

        return _run_pw(_op)
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True})
def browser_select_page(page_id: int) -> dict[str, Any]:
    """Switch the active browser tab by its page_id index (from browser_list_pages)."""
    try:
        return _run_pw(lambda engine: engine.select_page(page_id))
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": True, "idempotentHint": False, "openWorldHint": True})
def browser_close_page(page_id: int | None = None) -> str:
    """Close a browser tab by page_id (or close the active tab if omitted)."""
    try:
        def _op(engine):
            engine.close_page(page_id=page_id)
            return f"Closed page {page_id if page_id is not None else 'active'}."

        return _run_pw(_op)
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True})
def browser_list_network_requests(limit: int = 50, resource_type: str | None = None) -> list[dict[str, Any]]:
    """List captured HTTP responses and failed network requests from the browser session."""
    try:
        return _run_pw(lambda engine: engine.get_network_requests(limit=limit, resource_type=resource_type))
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True})
def browser_list_console_messages(limit: int = 50, level: str | None = None) -> list[dict[str, Any]]:
    """List captured console logs, warnings, and errors from the active browser session."""
    try:
        return _run_pw(lambda engine: engine.get_console_messages(limit=limit, level=level))
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True})
def browser_handle_dialog(action: str = "dismiss", prompt_text: str | None = None) -> dict[str, Any]:
    """Arm handler for the next browser alert/confirm/prompt dialog ('accept' or 'dismiss')."""
    try:
        return _run_pw(lambda engine: engine.configure_dialog_handler(action=action, prompt_text=prompt_text))
    except Exception as exc:
        raise ToolError(str(exc)) from exc


# ═══════════════════════════════════════════════════════════
# 5. Job Application Tracker & Analytics Tools (13 Tools)
# ═══════════════════════════════════════════════════════════


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False})
def track_application(
    company: str,
    role: str,
    portal: str | None = None,
    url: str | None = None,
    resume_used: str | None = None,
    cover_letter_used: str | None = None,
    notes: str | None = None,
    salary_range: str | None = None,
    location: str | None = None,
    remote_type: str | None = None,
) -> dict[str, Any]:
    """Record a newly submitted job application in the local tracker database."""
    try:
        app_id = db_log_application(
            company=company,
            role=role,
            portal=portal,
            url=url,
            resume_used=resume_used,
            cover_letter_used=cover_letter_used,
            notes=notes,
            salary_range=salary_range,
            location=location,
            remote_type=remote_type,
        )
        return {"status": "logged", "application_id": app_id, "company": company, "role": role}
    except Exception as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False})
def update_application_progress(
    application_id: int,
    status: str,
    notes: str | None = None,
) -> str:
    """Update application stage (e.g. 'interview', 'screening', 'technical', 'offer', 'rejected')."""
    msg = db_update_status(application_id, status, notes)
    if msg.startswith("Invalid status") or "not found" in msg.lower():
        raise ToolError(msg)
    return msg


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False})
def log_application_stage(
    application_id: int,
    stage: str,
    notes: str | None = None,
    changed_by: str = "user",
) -> dict[str, Any]:
    """Record an application stage transition in its historical timeline."""
    try:
        timeline_entry = db_log_stage(application_id, stage, notes=notes, changed_by=changed_by)
        return {
            "status": "logged",
            "timeline_id": timeline_entry.get("id"),
            "timeline_entry": timeline_entry,
            "application_id": application_id,
            "stage": stage,
            "notes": notes,
        }
    except Exception as exc:
        logger.error(f"Error logging stage transition for application #{application_id}: {exc}")
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def get_application_timeline(application_id: int) -> list[dict[str, Any]]:
    """Retrieve the complete chronological history of stage changes and notes for a specific job application."""
    return db_get_timeline(application_id)


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False})
def add_interview_round_notes(
    application_id: int,
    round_name: str,
    notes: str,
    interviewer_name: str | None = None,
    feedback_rating: int | None = None,
    questions_asked: str | None = None,
    follow_up_tasks: str | None = None,
) -> dict[str, Any]:
    """Record detailed notes, candidate rating (1-5), questions asked, and follow-up items for an interview round."""
    try:
        note_id = db_add_interview_note(
            app_id=application_id,
            round_name=round_name,
            notes=notes,
            interviewer_name=interviewer_name,
            feedback_rating=feedback_rating,
            questions_asked=questions_asked,
            follow_up_tasks=follow_up_tasks,
        )
        return {
            "status": "created",
            "note_id": note_id,
            "application_id": application_id,
            "round_name": round_name,
        }
    except Exception as exc:
        logger.error(f"Error adding interview note: {exc}")
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def get_tracked_applications(
    status: str | None = None,
    company: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """List tracked applications with optional status or company filters."""
    return db_list_applications(status=status, company=company, limit=limit)


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def search_tracked_applications(query: str) -> list[dict[str, Any]]:
    """Search tracked applications by keyword across company, role, notes, and requirements."""
    return db_search_applications(query)


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def export_applications(
    format: str = "json",
    filepath: str | None = None,
    status: str | None = None,
    company: str | None = None,
    include_timeline: bool = True,
) -> dict[str, Any]:
    """Export tracked job applications with optional status/company filters to JSON or CSV file."""
    fmt = format.lower().strip()
    if fmt not in ("json", "csv"):
        raise ToolError(f"Unsupported export format '{format}'. Choose 'json' or 'csv'.")

    try:
        target_path = filepath
        if not target_path:
            ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            target_path = str(EXPORTS_DIR / f"applications_{ts}.{fmt}")

        out = db_export_applications(
            filepath=target_path,
            format=fmt,
            include_timeline=include_timeline,
            status=status,
            company=company,
        )

        return {
            "status": "success",
            "format": fmt,
            "filepath": out,
            "status_filter": status,
            "company_filter": company,
            "export_summary": f"Applications exported successfully to {out}",
        }
    except Exception as exc:
        logger.error(f"Error exporting applications: {exc}")
        raise ToolError(str(exc)) from exc


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False})
def import_applications_data(
    filepath_or_data: str,
    format: str = "json",
    merge_strategy: str = "skip_existing",
) -> dict[str, Any]:
    """Import applications from a JSON or CSV file (or string) into the tracker database."""
    try:
        return db_import_applications(
            filepath_or_data=filepath_or_data,
            format=format,
            merge_strategy=merge_strategy,
        )
    except Exception as exc:
        logger.error(f"Error importing applications: {exc}")
        raise ToolError(str(exc)) from exc


@mcp.tool(
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    meta={"ui": {"resourceUri": TRACKER_DASHBOARD_URI}},
)
def get_application_analytics() -> dict[str, Any]:
    """Get aggregated statistics: total applications, interview conversion rate, offer rate, top portals."""
    return get_application_stats()


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": True, "idempotentHint": True, "openWorldHint": False})
def delete_application(application_id: int) -> str:
    """Delete a tracked job application record by its database ID."""
    msg = db_delete_application(application_id)
    if "not found" in msg.lower():
        raise ToolError(msg)
    return msg


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def get_weekly_application_velocity() -> list[dict[str, Any]]:
    """Get the count of applications submitted grouped by week for the last 12 weeks."""
    return db_get_weekly_velocity()


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def get_response_time_analytics() -> dict[str, Any]:
    """Analyze employer response times, time-to-interview/offer durations, and detect stagnant applications needing follow-up."""
    return get_response_time_metrics()


# ═══════════════════════════════════════════════════════════
# 6. Mock Interview Engine Tools (5 Tools)
# ═══════════════════════════════════════════════════════════


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False})
def start_mock_interview(
    interview_type: str,
    company: str = "General",
    difficulty: str = "medium",
    session_id: str | None = None,
) -> dict[str, Any]:
    """Begin an interactive mock interview session tailored to company and difficulty."""
    res = session_engine.start_session(
        session_type=interview_type,
        company=company,
        difficulty=difficulty,
        session_id=session_id,
    )
    if "error" in res:
        raise ToolError(res["error"])
    return res


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False})
def get_coding_hint(session_id: str | None = None) -> dict[str, Any]:
    """Request the next Socratic hint rung for an active coding challenge."""
    res = session_engine.get_hint(session_id=session_id)
    if "error" in res:
        raise ToolError(res["error"])
    return res


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def analyze_behavioral_star_answer(response_text: str, session_id: str | None = None) -> dict[str, Any]:
    """Analyze a candidate behavioral response for STAR structure, 'I vs We' ownership ratio, and pacing."""
    res = session_engine.analyze_behavioral_answer(response_text, session_id=session_id)
    if "error" in res:
        raise ToolError(res["error"])
    return res


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False})
def advance_system_design_interview(candidate_response: str, session_id: str | None = None) -> dict[str, Any]:
    """Submit architectural proposal for current system design phase and advance to next phase."""
    res = session_engine.advance_system_design(candidate_response, session_id=session_id)
    if "error" in res:
        raise ToolError(res["error"])
    return res


@mcp.tool(
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    meta={"ui": {"resourceUri": INTERVIEW_BOARD_URI}},
)
def generate_interview_scorecard(
    interview_type: str,
    score_1: int,
    score_2: int,
    score_3: int,
    score_4: int,
    score_5: int = 4,
    feedback_notes: str = "",
) -> dict[str, Any]:
    """Generate a standardized 1-5 evaluation rubric and final hiring recommendation."""
    try:
        match interview_type.lower():
            case "coding":
                return format_coding_rubric(score_1, score_2, score_3, score_4, feedback_notes)
            case "behavioral":
                return format_behavioral_rubric(score_1, score_2, score_3, score_4, score_5, feedback_notes)
            case "system_design" | "system-design":
                return format_system_design_rubric(score_1, score_2, score_3, score_4, score_5, feedback_notes)
            case _:
                raise ToolError(f"Unknown interview type: {interview_type}")
    except ToolError:
        raise
    except Exception as exc:
        raise ToolError(str(exc)) from exc


# ═══════════════════════════════════════════════════════════
# 7. Interactive MCP App Entrypoints & App-Only Tools (SEP-1865)
# ═══════════════════════════════════════════════════════════


@mcp.tool(
    title="Form Review",
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
    meta={
        "ui": {"resourceUri": FORM_REVIEW_URI},
        "com.google.antigravity/ui": {
            "entrypoints": [{"type": "aux_pane", "title": "ApplyGenie Form Review"}]
        },
    },
)
def open_form_review() -> dict[str, Any]:
    """Open the interactive pre-submit browser form review & approval UI."""
    try:
        def _op(engine):
            if not engine.is_running:
                return {"fields_preview": [], "status_message": "No active browser session. Launch a portal with browser_open first."}
            from applygenie.browser.form_detector import detect_form_fields
            page = engine.get_page()
            fields = detect_form_fields(page)
            return _build_form_review_payload(page, fields)

        return _run_pw(_op)
    except Exception as exc:
        return {"fields_preview": [], "error": str(exc)}


@mcp.tool(
    title="Tracker Dashboard",
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    meta={
        "ui": {"resourceUri": TRACKER_DASHBOARD_URI},
        "com.google.antigravity/ui": {
            "entrypoints": [
                {"type": "aux_pane", "title": "ApplyGenie Tracker"},
                {"type": "global", "title": "ApplyGenie Tracker"},
            ]
        },
    },
)
def open_tracker_dashboard() -> dict[str, Any]:
    """Open the interactive Job Application Tracker & Funnel Analytics dashboard."""
    return {
        "analytics": get_application_stats(),
        "velocity": db_get_weekly_velocity(),
        "response_metrics": get_response_time_metrics(),
        "applications": db_list_applications(limit=100),
    }


@mcp.tool(
    title="Interview Board",
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    meta={
        "ui": {"resourceUri": INTERVIEW_BOARD_URI},
        "com.google.antigravity/ui": {
            "entrypoints": [
                {"type": "aux_pane", "title": "ApplyGenie Interview"},
                {"type": "global", "title": "ApplyGenie Interview"},
            ]
        },
    },
)
def open_interview_board() -> dict[str, Any]:
    """Open the interactive Mock Interview & Rubric Scorecard board."""
    sess = session_engine.active_session
    if not sess:
        return {"status": "idle"}
    return {
        "status": "active",
        "session_id": sess.get("session_id"),
        "session_type": sess.get("type"),
        "company": sess.get("company"),
        "difficulty": sess.get("difficulty"),
        "prompt": sess.get("prompt"),
    }


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True}, meta=APP_ONLY_META)
def app_get_form_state() -> dict[str, Any]:
    """App-only: inspect live browser form fields for the Form Review UI."""
    return open_form_review()


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True}, meta=APP_ONLY_META)
def app_apply_form_edits(edits: list[dict[str, str]]) -> dict[str, Any]:
    """App-only: apply edited field values from the Form Review UI back to the browser DOM."""
    def _op(engine):
        from applygenie.browser.form_detector import detect_form_fields
        from applygenie.browser.form_filler import dispatch_form_events
        page = engine.get_page()
        fields = detect_form_fields(page)
        field_by_sel = {f.selector: f for f in fields}
        applied = 0
        for edit in edits:
            sel = edit.get("selector", "")
            val = edit.get("value", "")
            f = field_by_sel.get(sel)
            target = page
            if f and getattr(f, "frame_index", 0) > 0 and hasattr(page, "frames") and f.frame_index < len(page.frames):
                target = page.frames[f.frame_index]
            ftype = edit.get("field_type") or (f.field_type if f else "text")
            if ftype == "select":
                target.select_option(sel, label=val)
            else:
                target.fill(sel, val)
            dispatch_form_events(target, sel, val)
            applied += 1
        refreshed = detect_form_fields(page)
        payload = _build_form_review_payload(page, refreshed)
        payload["message"] = f"Applied {applied} field edit(s) to the browser."
        return payload

    return _run_pw(_op)


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": True, "idempotentHint": False, "openWorldHint": True}, meta=APP_ONLY_META)
def app_submit_browser_form(confirm: bool = False) -> dict[str, Any]:
    """App-only: execute form submission after user approval in the Form Review UI."""
    msg = browser_submit_form(confirm=confirm)
    return {"status": "submitted" if confirm else "blocked", "message": msg}


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}, meta=APP_ONLY_META)
def app_get_tracker_snapshot() -> dict[str, Any]:
    """App-only: fetch current tracker analytics, velocity, response metrics, and applications."""
    return open_tracker_dashboard()


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}, meta=APP_ONLY_META)
def app_update_application_status(application_id: int, status: str) -> dict[str, Any]:
    """App-only: update application stage from the Tracker Dashboard UI."""
    msg = update_application_progress(application_id=application_id, status=status)
    return {"status": "updated", "message": msg}


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}, meta=APP_ONLY_META)
def app_start_mock_interview(interview_type: str, company: str = "General", difficulty: str = "medium") -> dict[str, Any]:
    """App-only: start a mock interview session from the Interview Board UI."""
    return start_mock_interview(interview_type=interview_type, company=company, difficulty=difficulty)


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}, meta=APP_ONLY_META)
def app_request_coding_hint(session_id: str | None = None) -> dict[str, Any]:
    """App-only: advance the Socratic hint ladder from the Interview Board UI."""
    return get_coding_hint(session_id=session_id)


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}, meta=APP_ONLY_META)
def app_analyze_star(response_text: str, session_id: str | None = None) -> dict[str, Any]:
    """App-only: evaluate STAR structure and ownership ratio from the Interview Board UI."""
    return analyze_behavioral_star_answer(response_text=response_text, session_id=session_id)


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}, meta=APP_ONLY_META)
def app_advance_system_design(candidate_response: str, session_id: str | None = None) -> dict[str, Any]:
    """App-only: advance system design phase from the Interview Board UI."""
    return advance_system_design_interview(candidate_response=candidate_response, session_id=session_id)


# ═══════════════════════════════════════════════════════════
# 8. MCP Resources & UI Resources (6 Resources)
# ═══════════════════════════════════════════════════════════


@mcp.resource("applygenie://profile", name="Candidate Profile", mime_type="application/json")
def resource_candidate_profile() -> str:
    """Current candidate profile JSON stored locally."""
    profile = load_profile()
    if profile is None:
        return json.dumps({"status": "not_found"}, indent=2)
    return profile.model_dump_json(indent=2)


@mcp.resource("applygenie://tracker/analytics", name="Tracker Analytics Dashboard", mime_type="application/json")
def resource_tracker_analytics() -> str:
    """Comprehensive funnel, velocity, and response-time analytics JSON."""
    return json.dumps(get_full_analytics_dashboard(), indent=2, default=str)


@mcp.resource("applygenie://logs/recent", name="Safety Audit Log", mime_type="application/json")
def resource_recent_logs() -> str:
    """Recent safety audit records from ApplyGenie's SafetyManager."""
    return json.dumps(safety.get_action_log(50), indent=2, default=str)


@mcp.resource(
    FORM_REVIEW_URI,
    name="ApplyGenie Form Review App",
    mime_type="text/html;profile=mcp-app",
    meta={"ui": {"prefersBorder": False}},
)
def resource_form_review_ui() -> str:
    """Self-contained SEP-1865 MCP App for pre-submit browser form review."""
    return load_ui_html("form_review.html")


@mcp.resource(
    TRACKER_DASHBOARD_URI,
    name="ApplyGenie Tracker Dashboard App",
    mime_type="text/html;profile=mcp-app",
    meta={"ui": {"prefersBorder": False}},
)
def resource_tracker_dashboard_ui() -> str:
    """Self-contained SEP-1865 MCP App for job application funnel & velocity analytics."""
    return load_ui_html("tracker_dashboard.html")


@mcp.resource(
    INTERVIEW_BOARD_URI,
    name="ApplyGenie Interview Board App",
    mime_type="text/html;profile=mcp-app",
    meta={"ui": {"prefersBorder": False}},
)
def resource_interview_board_ui() -> str:
    """Self-contained SEP-1865 MCP App for coding, behavioral, and system design practice."""
    return load_ui_html("interview_board.html")


# ═══════════════════════════════════════════════════════════
# 9. MCP Prompts (3 Prompts)
# ═══════════════════════════════════════════════════════════


@mcp.prompt(name="apply_to_job_pipeline", description="End-to-end guided workflow to scrape, match, autofill, review, and track a job application.")
def prompt_apply_to_job_pipeline(job_url: str) -> str:
    return (
        f"Execute the full ApplyGenie application workflow for {job_url}:\n"
        "1. Scrape and normalize the posting with `scrape_job_posting`.\n"
        "2. Check alignment and keyword gaps with `match_resume_to_job` and draft a pitch via `generate_tailored_pitch`.\n"
        "3. Open the application page with `browser_open`, detect fields via `browser_detect_form_fields`, and fill them via `browser_fill_detected_form`.\n"
        "4. Upload resume/cover letter if requested, review the filled form visually (screenshot or Form Review UI), and ask for explicit user confirmation before `browser_submit_form(confirm=True)`.\n"
        "5. Record the submitted application via `track_application`."
    )


@mcp.prompt(name="mock_interview_session", description="Start a tailored Socratic mock interview session with live coaching.")
def prompt_mock_interview_session(company: str = "General", interview_type: str = "coding", difficulty: str = "medium") -> str:
    return (
        f"Run an interactive {difficulty} {interview_type} mock interview tailored for {company}.\n"
        "1. Call `start_mock_interview` and present the problem without giving away the answer.\n"
        "2. For coding, offer progressive hints via `get_coding_hint` only when requested.\n"
        "3. For behavioral, evaluate STAR structure and ownership via `analyze_behavioral_star_answer`.\n"
        "4. For system design, advance phases via `advance_system_design_interview`.\n"
        "5. Conclude by generating a rubric scorecard via `generate_interview_scorecard`."
    )


@mcp.prompt(name="resume_gap_review", description="Audit resume keyword gaps against a target job description or URL.")
def prompt_resume_gap_review(job_description_or_url: str) -> str:
    return (
        f"Compare the candidate's saved profile (`applygenie://profile`) against:\n{job_description_or_url}\n\n"
        "Call `match_resume_to_job`, summarize matched vs missing skills, quantify experience gaps, "
        "and recommend concrete resume bullet improvements."
    )


# ═══════════════════════════════════════════════════════════
# Server Entry Point
# ═══════════════════════════════════════════════════════════


def main():
    """Start the ApplyGenie MCP server (supports stdio and streamable-http/sse)."""
    parser = argparse.ArgumentParser(description="ApplyGenie MCP Server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "streamable-http", "sse"],
        default="stdio",
        help="MCP transport protocol (default: stdio)",
    )
    parser.add_argument("--host", default="127.0.0.1", help="HTTP host when using streamable-http/sse")
    parser.add_argument("--port", type=int, default=8000, help="HTTP port when using streamable-http/sse")
    args, _unknown = parser.parse_known_args()

    ensure_data_dirs()
    setup_logging()
    from applygenie.tracker.database import initialize_database
    initialize_database()
    logger.info(f"Starting {APP_NAME} v{APP_VERSION} ({args.transport})")
    if args.transport == "stdio":
        mcp.run()
    else:
        mcp.run(transport=args.transport, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
