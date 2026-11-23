"""ApplyGenie MCP Server — Your magical AI assistant that grants your job wishes.

This is the main entry point for the ApplyGenie MCP server.
It registers tools across all core operational pillars:
1. Desktop Control (Screenshots, Mouse, Keyboard, Window Management)
2. User Profile & Resume Management (CRUD, Parsing, Skill Ontology, Job Matching, Pitches)
3. Deep Job Scraping Engine (Greenhouse, Lever, Workday, Ashby, SmartRecruiters, Taleo, Generic ATS)
4. Browser Automation & Form Filling (Playwright stealth, form detection, autofill, file upload, wizards)
5. Job Application Tracker & Analytics (SQLite database, FTS5 search, timeline history, interview notes, export/import)
6. Mock Interview Preparation (Coding hint ladders, STAR behavioral coaching, system design)
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
from pathlib import Path
from typing import Any

from fastmcp import FastMCP
from fastmcp.utilities.types import Image as MCPImage

from applygenie.config import (
    APP_NAME,
    APP_VERSION,
    DATA_DIR,
    EXPORTS_DIR,
    SCRAPES_DIR,
    ensure_data_dirs,
)
from applygenie.core.keyboard import press_key, type_text
from applygenie.core.mouse import click, double_click, drag, get_position, move, right_click, scroll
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
    add_skill,
    create_profile,
    get_profile_chronology,
    get_profile_skills_categorized,
    get_profile_summary,
    import_profile_from_resume,
    load_profile,
    save_custom_answer,
    save_profile,
    update_profile_field,
    update_skills,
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
    scrape_job_posting as scraper_scrape_job,
)
from applygenie.scraper.exporter import (
    export_to_csv as scraper_export_csv,
    export_to_json as scraper_export_json,
    export_to_markdown as scraper_export_markdown,
    save_to_file as scraper_save_file,
)
from applygenie.scraper.models import JobPosting, ScrapeBatchResult

# Application Tracker & Analytics
from applygenie.tracker.models import (
    add_interview_note as db_add_interview_note,
    delete_application as db_delete_application,
    export_applications as db_export_applications,
    get_application as db_get_application,
    get_application_timeline as db_get_timeline,
    get_interview_notes as db_get_interview_notes,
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

from applygenie.utils.logging import setup_logging

logger = logging.getLogger(__name__)

# Global singleton browser engine instance (lazy initialized)
_browser_engine = None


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


# Initialize FastMCP server
mcp = FastMCP(
    name="ApplyGenie",
    version=APP_VERSION,
    instructions=(
        "ApplyGenie 🧞‍♂️ — Your magical AI assistant that grants your job wishes. "
        "Desktop automation, deep job scraping across major ATS portals, "
        "automated form detection and filling, resume-to-job matching, application tracking with timelines, "
        "and company-specific mock interview preparation."
    ),
)


# ═══════════════════════════════════════════════════════════
# 1. Desktop Control Tools
# ═══════════════════════════════════════════════════════════


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def screenshot(monitor: int = 0) -> MCPImage:
    """Capture a screenshot of the display.

    Args:
        monitor: Monitor index. 0 = all monitors combined, 1 = primary monitor.
    """
    safety.log_action(ActionType.SCREENSHOT, {"monitor": monitor}, "capturing")
    b64, metadata = capture_screenshot(monitor)
    return MCPImage(data=base64.b64decode(b64), format="jpeg")


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def get_screen_size() -> dict[str, Any]:
    """Get information about all connected monitors including resolutions and bounds."""
    return get_screen_info()


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': False})
def mouse_click(x: int, y: int, button: str = "left", clicks: int = 1) -> str:
    """Click the mouse at specified screen coordinates.

    Args:
        x: X coordinate (pixels from left)
        y: Y coordinate (pixels from top)
        button: "left", "right", or "middle"
        clicks: Number of clicks (1 for single, 2 for double)
    """
    safety.check_failsafe(x, y)
    safety.check_rate_limit()
    safety.enforce_delay()
    result = click(x, y, button, clicks)
    safety.log_action(ActionType.MOUSE_CLICK, {"x": x, "y": y, "button": button, "clicks": clicks}, str(result))
    return str(result)


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def mouse_move(x: int, y: int) -> str:
    """Move the mouse cursor to specific coordinates."""
    safety.check_failsafe(x, y)
    safety.enforce_delay()
    result = move(x, y)
    safety.log_action(ActionType.MOUSE_MOVE, {"x": x, "y": y}, str(result))
    return str(result)


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': False})
def mouse_scroll(direction: str = "down", amount: int = 3) -> str:
    """Scroll the mouse wheel up or down."""
    safety.check_rate_limit()
    result = scroll(direction, amount)
    safety.log_action(ActionType.MOUSE_SCROLL, {"direction": direction, "amount": amount}, str(result))
    return str(result)


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': False})
def mouse_drag(start_x: int, start_y: int, end_x: int, end_y: int) -> str:
    """Click and drag from a start position to an end position."""
    safety.check_failsafe(start_x, start_y)
    safety.check_failsafe(end_x, end_y)
    safety.check_rate_limit()
    safety.enforce_delay()
    result = drag(start_x, start_y, end_x, end_y)
    safety.log_action(ActionType.MOUSE_CLICK, {"start": (start_x, start_y), "end": (end_x, end_y)}, str(result))
    return str(result)


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def get_mouse_position() -> dict[str, Any]:
    """Get the current mouse cursor position coordinates."""
    return get_position()


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': False})
def type_text_input(text: str, interval: float = 0.03) -> str:
    """Type text using simulated keyboard with randomized human-like keystroke delays."""
    safety.check_rate_limit()
    safety.enforce_delay()
    result = type_text(text, interval)
    safety.log_action(ActionType.KEY_TYPE, {"text_length": len(text)}, str(result))
    return str(result)


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': False})
def press_keyboard_key(keys: str) -> str:
    """Press a key or key combination (e.g. 'enter', 'tab', 'ctrl+a', 'alt+tab')."""
    safety.check_rate_limit()
    safety.enforce_delay()
    result = press_key(keys)
    safety.log_action(ActionType.KEY_PRESS, {"keys": keys}, str(result))
    return str(result)


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def list_open_windows() -> list[dict[str, Any]]:
    """List all currently visible desktop windows with titles and geometry."""
    return list_windows()


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def focus_app_window(title: str) -> str:
    """Bring a desktop window to the foreground by its title (fuzzy match supported)."""
    safety.enforce_delay()
    result = focus_window(title)
    safety.log_action(ActionType.WINDOW_FOCUS, {"title": title}, str(result))
    return str(result)


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def minimize_app_window(title: str) -> str:
    """Minimize a window by title."""
    return str(minimize_window(title))


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def maximize_app_window(title: str) -> str:
    """Maximize a window by title."""
    return str(maximize_window(title))


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def get_current_window() -> dict[str, Any]:
    """Get information about the currently active focused window."""
    return get_active_window() or {"title": "Unknown", "is_active": False}


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def search_windows(pattern: str) -> list[dict[str, Any]]:
    """Search for windows matching a regex or substring pattern."""
    return find_windows(pattern)


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
async def wait_seconds(seconds: float = 1.0) -> str:
    """Pause execution for a specified duration (capped at 30 seconds for safety)."""
    seconds = min(max(0.0, float(seconds)), 30.0)
    await asyncio.sleep(seconds)
    return f"Waited {seconds} seconds."


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def get_action_history(last_n: int = 20) -> list[dict[str, Any]]:
    """Inspect recent safety audit log records performed by ApplyGenie."""
    return safety.get_action_log(min(last_n, 100))


# ═══════════════════════════════════════════════════════════
# 2. Profile & Resume Management Tools
# ═══════════════════════════════════════════════════════════


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def get_user_profile() -> dict[str, Any]:
    """Retrieve the saved candidate profile for job applications."""
    profile = load_profile()
    if profile is None:
        return {"status": "not_found", "message": "No profile configured yet. Call setup_user_profile first."}
    return profile.model_dump()


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def get_user_profile_summary() -> dict[str, Any]:
    """Get a concise summary of candidate credentials, skills count, and experiences."""
    return get_profile_summary()


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': True, 'idempotentHint': True, 'openWorldHint': False})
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
) -> dict[str, Any]:
    """Initialize or overwrite the candidate profile data."""
    loc = Location(city=city, state=state, country=country, pin_code=pin_code)
    prof = create_profile(
        first_name=first_name,
        last_name=last_name,
        email=email,
        phone=phone,
        location=loc,
        linkedin_url=linkedin_url,
        github_url=github_url,
        portfolio_url=portfolio_url,
        skills=skills or [],
        notice_period=notice_period,
        willing_to_relocate=willing_to_relocate,
        default_resume_path=default_resume_path,
    )
    return {"status": "success", "profile": prof.model_dump()}


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def update_profile_attribute(field_name: str, value: Any) -> dict[str, Any]:
    """Update a specific top-level field in the candidate profile."""
    prof = update_profile_field(field_name, value)
    return {"status": "updated", "field": field_name, "value": value}


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': False})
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


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': False})
def add_education_entry(
    degree: str,
    field_of_study: str,
    university: str,
    graduation_year: int,
    gpa: float | None = None,
) -> dict[str, Any]:
    """Add an academic degree entry to the candidate profile."""
    edu = Education(
        degree=degree,
        field_of_study=field_of_study,
        university=university,
        graduation_year=graduation_year,
        gpa=gpa,
    )
    prof = add_education(edu)
    return {"status": "success", "total_education": len(prof.education)}


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': False})
def add_project_entry(
    name: str,
    description: str,
    tech_stack: list[str],
    url: str | None = None,
    github_url: str | None = None,
) -> dict[str, Any]:
    """Add a notable project to the candidate profile."""
    proj = Project(
        name=name,
        description=description,
        tech_stack=tech_stack,
        url=url,
        github_url=github_url,
    )
    prof = add_project(proj)
    return {"status": "success", "total_projects": len(prof.projects)}


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def save_portal_custom_answer(question_pattern: str, answer_text: str) -> dict[str, Any]:
    """Save a reusable answer for common portal questions (e.g. 'Why should we hire you?')."""
    prof = save_custom_answer(question_pattern, answer_text)
    return {"status": "saved", "pattern": question_pattern}


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def parse_resume_file(filepath: str) -> dict[str, Any]:
    """Extract and semantically parse text, skills ontology, experience chronology, and metrics from a resume file (PDF, DOCX, TXT).

    Args:
        filepath: Absolute or relative path to the resume file on disk
    """
    path = Path(filepath)
    if not path.exists():
        return {"status": "error", "message": f"Resume file not found at {filepath}"}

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
            "projects_count": len(parsed.projects),
            "trajectory": parsed.trajectory.model_dump() if parsed.trajectory else None,
            "extracted_metrics": parsed.extracted_metrics,
            "summary": parsed.summary,
        }
    except Exception as exc:
        logger.warning(f"Semantic parsing fallback for {filepath}: {exc}")
        raw_text = extract_resume_text(path)
        return {
            "status": "extracted_raw",
            "char_count": len(raw_text),
            "preview": raw_text[:500],
            "message": str(exc),
        }


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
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
            "projects_count": len(prof.projects),
            "profile": prof.model_dump(),
        }
    except Exception as exc:
        logger.error(f"Failed to import profile from resume: {exc}")
        return {"status": "error", "message": str(exc)}


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def match_resume_to_job(
    job_description: str,
    resume_path_or_text: str | None = None,
) -> dict[str, Any]:
    """Compare candidate credentials against a job description to calculate match score, skill overlap %, and missing keywords.

    Performs semantic matching across technical skills, years of experience, education criteria,
    and role title alignment. Highlights strengths, critical gaps, and recommendations for passing ATS filters.

    Args:
        job_description: Plain text job description, job requirements JSON, or scraped job text
        resume_path_or_text: Optional custom resume file path or text. If omitted, uses the saved user profile.
    """
    profile = None
    if resume_path_or_text:
        path = Path(resume_path_or_text)
        if path.exists() and path.is_file():
            profile = parser_parse_resume_file(path)
        else:
            profile = parse_resume_text(resume_path_or_text)
    else:
        profile = load_profile()

    if not profile:
        return {
            "status": "error",
            "message": "No candidate profile found. Please run setup_user_profile, import_resume_to_profile, or provide resume_path_or_text.",
        }

    try:
        # Check if job_description is JSON
        job_input: Any = job_description
        if job_description.strip().startswith("{") and job_description.strip().endswith("}"):
            try:
                job_input = json.loads(job_description)
            except json.JSONDecodeError:
                pass

        result = matcher_match_resume(profile, job_input)
        return {
            "status": "success",
            "match": result.model_dump(),
        }
    except Exception as exc:
        logger.error(f"Error matching resume to job: {exc}")
        return {"status": "error", "message": str(exc)}


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def generate_tailored_pitch(
    job_description: str,
    pitch_type: str = "elevator",
    tone: str = "professional",
    resume_path_or_text: str | None = None,
) -> dict[str, Any]:
    """Generate tailored elevator pitches, recruiter outreach messages, application notes, or full cover letters for a role.

    Args:
        job_description: Plain text job description or job metadata
        pitch_type: Type of pitch: 'elevator' (default), 'recruiter_dm', 'application_note', or 'cover_letter'
        tone: Desired tone for cover letters: 'professional', 'enthusiastic', or 'concise'
        resume_path_or_text: Optional resume path or text (defaults to saved user profile)
    """
    profile = None
    if resume_path_or_text:
        path = Path(resume_path_or_text)
        if path.exists() and path.is_file():
            profile = parser_parse_resume_file(path)
        else:
            profile = parse_resume_text(resume_path_or_text)
    else:
        profile = load_profile()

    if not profile:
        return {
            "status": "error",
            "message": "No profile available. Please run setup_user_profile or provide resume_path_or_text.",
        }

    try:
        job_input: Any = job_description
        if job_description.strip().startswith("{") and job_description.strip().endswith("}"):
            try:
                job_input = json.loads(job_description)
            except json.JSONDecodeError:
                pass

        p_type = pitch_type.lower().strip()
        if p_type == "cover_letter":
            pitch_content = generate_cover_letter(profile, job_input, tone=tone)
        else:
            pitch_content = matcher_generate_pitch(profile, job_input, pitch_type=p_type)

        return {
            "status": "success",
            "pitch_type": p_type,
            "tone": tone if p_type == "cover_letter" else None,
            "content": pitch_content,
        }
    except Exception as exc:
        logger.error(f"Error generating tailored pitch: {exc}")
        return {"status": "error", "message": str(exc)}


# ═══════════════════════════════════════════════════════════
# 3. Deep Job Scraping & Extraction Engine Tools
# ═══════════════════════════════════════════════════════════


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': True})
async def scrape_job_posting(
    url: str,
    export_format: str | None = None,
) -> dict[str, Any]:
    """Deeply scrape a single job posting by URL across Greenhouse, Lever, Workday, Ashby, SmartRecruiters, Taleo, or generic career pages.

    Extracts comprehensive structured data including title, company, location,
    remote policy, salary range, employment type, requirements, skills, benefits,
    and direct application URL.

    Args:
        url: Full URL of the job posting (e.g. 'https://boards.greenhouse.io/company/jobs/12345')
        export_format: Optional output format ('json', 'markdown', 'csv', or None for raw structured dict).
    """
    if not url or not url.startswith("http"):
        return {"status": "error", "message": f"Invalid URL: '{url}'. Must start with http:// or https://"}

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
        return {"status": "error", "message": str(exc), "url": url}


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': True})
async def batch_scrape_jobs(
    urls: list[str],
    max_concurrency: int = 5,
    export_to_file: bool = False,
) -> dict[str, Any]:
    """Concurrently scrape multiple job postings with intelligent per-domain rate limiting and exponential backoff.

    Args:
        urls: List of job posting URLs to scrape
        max_concurrency: Maximum number of concurrent network requests (default: 5, max: 10)
        export_to_file: If True, saves scraped jobs to ~/.applygenie/exports/ directory
    """
    if not urls:
        return {"status": "error", "message": "The urls list cannot be empty."}

    concurrency = min(max(1, int(max_concurrency)), 10)
    clean_urls = [u.strip() for u in urls if u and u.strip().startswith("http")]
    if not clean_urls:
        return {"status": "error", "message": "No valid http/https URLs provided."}

    try:
        batch_res = await scraper_batch_scrape(clean_urls, max_concurrency=concurrency)

        file_saved = None
        if export_to_file and batch_res.jobs:
            from datetime import datetime
            ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            out_file = EXPORTS_DIR / f"batch_jobs_{ts}.json"
            file_saved = scraper_save_file(batch_res.jobs, out_file, format="json")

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
        return {"status": "error", "message": str(exc)}


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def extract_job_details(
    html_or_text: str,
    source_url: str = "https://example.com/job",
) -> dict[str, Any]:
    """Extract structured job information from raw HTML content or pasted plain text job descriptions.

    Useful when job listings are loaded from internal company portals, copied from emails,
    or fetched via headless browsers behind authenticated sessions.

    Args:
        html_or_text: Raw HTML string or plain text of the job description
        source_url: Optional source URL reference for the posting
    """
    if not html_or_text or not html_or_text.strip():
        return {"status": "error", "message": "html_or_text input cannot be empty."}

    try:
        job = scraper_extract_details(html_or_text, source_url)
        return {
            "status": "success",
            "job": job.model_dump(mode="json"),
            "summary": job.summary(),
        }
    except Exception as exc:
        logger.error(f"Error extracting job details: {exc}")
        return {"status": "error", "message": str(exc)}


# ═══════════════════════════════════════════════════════════
# Browser Tool Async Helpers
# ═══════════════════════════════════════════════════════════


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


# ═══════════════════════════════════════════════════════════
# 4. Browser Automation & Form Filling Tools
# ═══════════════════════════════════════════════════════════


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': True})
def browser_open(url: str | None = None, headless: bool = False) -> str:
    """Launch stealth Playwright browser and optionally navigate to an initial URL."""
    engine = _get_browser_engine()
    title = engine.launch(headless=headless)
    if url:
        return engine.navigate(url)
    return f"Stealth browser launched ({title})"


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': True})
def browser_navigate(url: str) -> str:
    """Navigate the active browser to a specific URL."""
    engine = _get_browser_engine()
    return engine.navigate(url)


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': True})
def browser_get_page_text() -> str:
    """Extract visible text content from the current active web page."""
    engine = _get_browser_engine()
    return engine.get_page_text()


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': True})
def browser_get_page_screenshot() -> MCPImage:
    """Capture a screenshot of the current active browser tab."""
    engine = _get_browser_engine()
    b64 = engine.get_page_screenshot()
    return MCPImage(data=base64.b64decode(b64), format="jpeg")


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': True})
def browser_get_accessibility_tree() -> Any:
    """Retrieve accessibility tree snapshot to observe custom comboboxes, ARIA listboxes, and dialogs."""
    engine = _get_browser_engine()
    return engine.get_accessibility_tree()


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': True})
def browser_detect_form_fields(include_wizard_state: bool = True) -> dict[str, Any]:
    """Detect all inputs, textareas, selects, comboboxes, and upload fields on the current page, including multi-step wizard progress.

    Args:
        include_wizard_state: Whether to inspect the DOM for multi-step application wizard steps and next buttons
    """
    engine = _get_browser_engine()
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
                "frame_name": f.frame_name,
            }
            for f in fields
        ],
    }


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': True})
def browser_fill_detected_form(kinetic: bool = False) -> dict[str, Any]:
    """Intelligently map candidate profile data and fill all detected form fields on the current page with validation error recovery.

    Args:
        kinetic: If True, uses human-like biometric typing jitter and micro-delays for bot detection mitigation
    """
    profile = load_profile()
    if not profile:
        return {"error": "No user profile found. Please run setup_user_profile first."}

    engine = _get_browser_engine()
    from applygenie.browser.form_detector import detect_form_fields
    from applygenie.browser.form_filler import fill_form_fields, generate_fill_report

    page = engine.get_page()
    fields = detect_form_fields(page)
    results = fill_form_fields(page, fields, profile, kinetic=kinetic)
    report = generate_fill_report(results)

    safety.log_action(ActionType.FORM_FILL, {"fields_count": len(fields), "kinetic": kinetic}, report)
    return {
        "status": "completed",
        "filled_report": report,
        "total_fields": len(fields),
        "filled_count": sum(1 for r in results if r.filled),
        "recovered_count": sum(1 for r in results if getattr(r, "recovered", False)),
    }


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': True})
def browser_advance_wizard_step(timeout: float = 5.0) -> dict[str, Any]:
    """Click the Next/Continue button in a multi-step job application wizard and advance to the next step.

    Args:
        timeout: Seconds to wait for step transition (default: 5.0)
    """
    engine = _get_browser_engine()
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


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': True})
def browser_upload_resume(filepath: str | None = None) -> str:
    """Upload resume to detected resume/CV file input field or drag-and-drop dropzone.

    Args:
        filepath: Optional custom resume path (defaults to default_resume_path in saved user profile)
    """
    engine = _get_browser_engine()
    profile = load_profile()
    target_path = filepath or (profile.default_resume_path if profile else None)

    if not target_path:
        return "Error: No resume filepath specified and no default set in profile."

    from applygenie.browser.file_uploader import upload_resume
    from applygenie.browser.form_detector import detect_form_fields

    page = engine.get_page()
    fields = detect_form_fields(page)
    res = upload_resume(
        page,
        fields,
        profile or UserProfile(first_name="", last_name="", email="", phone="", location=Location(city="", country="")),
        target_path,
    )
    safety.log_action(ActionType.FILE_UPLOAD, {"file": target_path}, res, success="Successfully" in res)
    return res


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': True})
def browser_upload_cover_letter(filepath: str | None = None) -> str:
    """Upload cover letter document to detected cover letter file input field or dropzone.

    Args:
        filepath: Optional custom cover letter file path (defaults to default_cover_letter_path in profile)
    """
    engine = _get_browser_engine()
    profile = load_profile()
    target_path = filepath or (getattr(profile, "default_cover_letter_path", None) if profile else None)

    if not target_path:
        return "Error: No cover letter filepath specified and no default set in profile."

    from applygenie.browser.file_uploader import upload_cover_letter
    from applygenie.browser.form_detector import detect_form_fields

    page = engine.get_page()
    fields = detect_form_fields(page)
    res = upload_cover_letter(
        page,
        fields,
        profile or UserProfile(first_name="", last_name="", email="", phone="", location=Location(city="", country="")),
        target_path,
    )
    safety.log_action(ActionType.FILE_UPLOAD, {"file": target_path, "type": "cover_letter"}, res, success="Successfully" in res)
    return res


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': True, 'idempotentHint': False, 'openWorldHint': True})
def browser_submit_form(confirm: bool = False) -> str:
    """Submit the current form. REQUIRES explicit confirmation (confirm=True)."""
    if not confirm:
        return (
            "Safety Check: You must pass confirm=True to submit the application form. "
            "Please visually verify all filled values first using browser_get_page_screenshot."
        )

    engine = _get_browser_engine()
    from applygenie.browser.form_detector import detect_submit_button

    page = engine.get_page()
    btn = detect_submit_button(page)
    if not btn:
        return "Could not unambiguously detect the submit button. Please inspect the page."

    # Look across frames to click submit button in the correct frame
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


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def browser_close() -> str:
    """Close the active browser instance."""
    engine = _get_browser_engine()
    engine.close()
    return "Browser closed."


# ═══════════════════════════════════════════════════════════
# 5. Job Application Tracker & Analytics Tools
# ═══════════════════════════════════════════════════════════


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': False})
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


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def update_application_progress(
    application_id: int,
    status: str,
    notes: str | None = None,
) -> str:
    """Update application stage (e.g. 'interview', 'screening', 'technical', 'offer', 'rejected')."""
    return db_update_status(application_id, status, notes)


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': False})
def log_application_stage(
    application_id: int,
    stage: str,
    notes: str | None = None,
    changed_by: str = "user",
) -> dict[str, Any]:
    """Record an application stage transition in its historical timeline.

    Args:
        application_id: Database ID of the application
        stage: New stage (e.g. 'applied', 'screening', 'technical', 'onsite', 'offer', 'rejected')
        notes: Optional context or interviewer feedback for this stage transition
        changed_by: Origin of the update ('user', 'system', 'recruiter')
    """
    try:
        timeline_id = db_log_stage(application_id, stage, notes=notes, changed_by=changed_by)
        return {
            "status": "logged",
            "timeline_id": timeline_id,
            "application_id": application_id,
            "stage": stage,
            "notes": notes,
        }
    except Exception as exc:
        logger.error(f"Error logging stage transition for application #{application_id}: {exc}")
        return {"status": "error", "message": str(exc)}


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def get_application_timeline(application_id: int) -> list[dict[str, Any]]:
    """Retrieve the complete chronological history of stage changes and notes for a specific job application.

    Args:
        application_id: Database ID of the application
    """
    return db_get_timeline(application_id)


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': False})
def add_interview_round_notes(
    application_id: int,
    round_name: str,
    notes: str,
    interviewer_name: str | None = None,
    feedback_rating: int | None = None,
    questions_asked: str | None = None,
    follow_up_tasks: str | None = None,
) -> dict[str, Any]:
    """Record detailed notes, candidate rating, questions asked, and follow-up items for an interview round.

    Args:
        application_id: Database ID of the application
        round_name: Name of the round (e.g. 'Technical Screening', 'System Design Round', 'Bar Raiser')
        notes: Detailed debrief notes and impressions
        interviewer_name: Name of the interviewer(s)
        feedback_rating: Self-assessed rating from 1 (poor) to 5 (excellent)
        questions_asked: Specific technical or behavioral questions encountered
        follow_up_tasks: Next steps (e.g. 'Send thank-you email', 'Review Kafka partitioning')
    """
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
        return {"status": "error", "message": str(exc)}


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def get_tracked_applications(
    status: str | None = None,
    company: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """List tracked applications with optional status or company filters."""
    return db_list_applications(status=status, company=company, limit=limit)


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def search_tracked_applications(query: str) -> list[dict[str, Any]]:
    """Search tracked applications by keyword across company, role, notes, and requirements."""
    return db_search_applications(query)


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def export_applications(
    format: str = "json",
    filepath: str | None = None,
    status: str | None = None,
    company: str | None = None,
    include_timeline: bool = True,
) -> dict[str, Any]:
    """Export tracked job applications with optional status/company filters to JSON or CSV file or string.

    Args:
        format: Export format: 'json' (default) or 'csv'
        filepath: Optional destination filepath. If omitted, writes to ~/.applygenie/exports/
        status: Filter applications by status ('applied', 'interview', 'offer', etc.)
        company: Filter applications by company name
        include_timeline: Include chronological timeline history (supported in JSON export)
    """
    try:
        from datetime import datetime
        target_path = filepath
        if not target_path:
            ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            target_path = str(EXPORTS_DIR / f"applications_{ts}.{format.lower()}")

        out = db_export_applications(
            filepath=target_path,
            format=format,
            include_timeline=include_timeline,
        )

        return {
            "status": "success",
            "format": format.lower(),
            "filepath": target_path,
            "export_summary": f"Applications exported successfully to {target_path}",
        }
    except Exception as exc:
        logger.error(f"Error exporting applications: {exc}")
        return {"status": "error", "message": str(exc)}


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': False})
def import_applications_data(
    filepath_or_data: str,
    format: str = "json",
    merge_strategy: str = "skip_existing",
) -> dict[str, Any]:
    """Import applications from a JSON or CSV file (or string) into the tracker database.

    Args:
        filepath_or_data: Path to JSON/CSV file or raw string data
        format: 'json' (default) or 'csv'
        merge_strategy: 'skip_existing' (default) or 'allow_duplicates'
    """
    try:
        res = db_import_applications(
            filepath_or_data=filepath_or_data,
            format=format,
            merge_strategy=merge_strategy,
        )
        return res
    except Exception as exc:
        logger.error(f"Error importing applications: {exc}")
        return {"status": "error", "message": str(exc)}


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def get_application_analytics() -> dict[str, Any]:
    """Get aggregated statistics: total applications, interview conversion rate, offer rate, top portals."""
    return get_application_stats()


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': True, 'idempotentHint': True, 'openWorldHint': False})
def delete_application(application_id: int) -> str:
    """Delete a tracked job application record by its database ID."""
    return db_delete_application(application_id)


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def get_weekly_application_velocity() -> list[dict[str, Any]]:
    """Get the count of applications submitted grouped by week for the last 12 weeks."""
    return db_get_weekly_velocity()


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def get_response_time_analytics() -> dict[str, Any]:
    """Analyze employer response times, time-to-interview/offer durations, and detect stagnant applications needing follow-up."""
    return get_response_time_metrics()


# ═══════════════════════════════════════════════════════════
# 6. Mock Interview Engine Tools
# ═══════════════════════════════════════════════════════════


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': False})
def start_mock_interview(
    interview_type: str,
    company: str = "General",
    difficulty: str = "medium",
) -> dict[str, Any]:
    """Begin an interactive mock interview session.

    Args:
        interview_type: "coding", "behavioral", or "system_design"
        company: Target company (e.g. "Amazon", "Google", "Meta", "General")
        difficulty: "easy", "medium", or "hard"
    """
    return session_engine.start_session(
        session_type=interview_type,
        company=company,
        difficulty=difficulty,
    )


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def get_coding_hint() -> dict[str, Any]:
    """Request the next Socratic hint rung for an active coding challenge."""
    return session_engine.get_hint()


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def analyze_behavioral_star_answer(response_text: str) -> dict[str, Any]:
    """Analyze a candidate behavioral response for STAR structure, 'I vs We' ownership ratio, and pacing."""
    return session_engine.analyze_behavioral_answer(response_text)


@mcp.tool(annotations={'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': False})
def advance_system_design_interview(candidate_response: str) -> dict[str, Any]:
    """Submit architectural proposal for current system design phase and advance to next phase."""
    return session_engine.advance_system_design(candidate_response)


@mcp.tool(annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})
def generate_interview_scorecard(
    interview_type: str,
    score_1: int,
    score_2: int,
    score_3: int,
    score_4: int,
    score_5: int = 4,
    feedback_notes: str = "",
) -> dict[str, Any]:
    """Generate a standardized 1-5 evaluation rubric and final hiring recommendation.

    Args:
        interview_type: "coding", "behavioral", or "system_design"
        score_1 through score_5: Integer scores between 1 and 5 for respective rubric criteria
        feedback_notes: Detailed coaching feedback for the candidate
    """
    match interview_type.lower():
        case "coding":
            return format_coding_rubric(score_1, score_2, score_3, score_4, feedback_notes)
        case "behavioral":
            return format_behavioral_rubric(score_1, score_2, score_3, score_4, score_5, feedback_notes)
        case "system_design" | "system-design":
            return format_system_design_rubric(score_1, score_2, score_3, score_4, score_5, feedback_notes)
        case _:
            return {"error": f"Unknown interview type: {interview_type}"}


# ═══════════════════════════════════════════════════════════
# Server Entry Point
# ═══════════════════════════════════════════════════════════


def main():
    """Start the ApplyGenie MCP server."""
    ensure_data_dirs()
    setup_logging()
    from applygenie.tracker.database import initialize_database
    initialize_database()
    logger.info(f"Starting {APP_NAME} v{APP_VERSION} (MCP Stdio)")
    mcp.run()


if __name__ == "__main__":
    main()
