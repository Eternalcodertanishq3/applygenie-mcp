# ApplyGenie MCP Complete Tools Reference 🛠️

ApplyGenie registers **82 MCP tools** (70 model-facing + 12 interactive SEP-1865 MCP App UI/app-only tools), **6 MCP resources**, and **3 guided MCP prompts** across 7 operational pillars. Every tool includes strict parameter type annotations, input validation, `ToolError` signaling, safety auditing, and descriptive docstrings.

---

## 📑 Table of Contents
1. [Desktop Control & Vision Tools](#1-desktop-control--vision-tools-17-tools)
2. [Candidate Profile & Resume Intelligence Tools](#2-candidate-profile--resume-intelligence-tools-9-tools)
3. [Resume-to-Job Matching & Pitch Tools](#3-resume-to-job-matching--pitch-tools-3-tools)
4. [Deep Job Scraping & ATS Extraction Tools](#4-deep-job-scraping--ats-extraction-tools-4-tools)
5. [Stealth Browser & Form Autofill Tools](#5-stealth-browser--form-autofill-tools-19-tools)
6. [Job Application Tracker & Analytics Tools](#6-job-application-tracker--analytics-tools-13-tools)
7. [Mock Interview Preparation Tools](#7-mock-interview-preparation-tools-5-tools)
8. [Interactive MCP Apps, Resources & Prompts](#8-interactive-mcp-apps-resources--prompts)

---

## 1. Desktop Control & Vision Tools (17 Tools)

Tools for OS-level automation on Windows, including display capture, coordinate-aware mouse navigation, human-like typing jitter, and fuzzy window management.

| Tool | Signature | Safety / Hints | Description |
| :--- | :--- | :--- | :--- |
| `screenshot` | `(monitor: int = 0) -> MCPImage` | `readOnly: true`, `idempotent: true` | Captures high-res display screenshot encoded as JPEG image. `0` = all combined monitors, `1` = primary display. |
| `get_screen_size` | `() -> dict[str, Any]` | `readOnly: true`, `idempotent: true` | Enumerates all connected monitors, resolutions, and virtual desktop bounding boxes. |
| `mouse_click` | `(x: int, y: int, button: str = "left", clicks: int = 1) -> str` | `destructive: false`, `idempotent: false` | Clicks mouse cursor at `(x, y)` with DPI-scaling correction and rate limiting. Supports `"left"`, `"right"`, `"middle"`. |
| `mouse_move` | `(x: int, y: int) -> str` | `readOnly: false`, `idempotent: true` | Smoothly moves mouse cursor to target screen coordinates. |
| `mouse_scroll` | `(direction: str = "down", amount: int = 3) -> str` | `readOnly: false`, `idempotent: false` | Scrolls mouse wheel up or down by specified tick increments. |
| `mouse_drag` | `(start_x: int, start_y: int, end_x: int, end_y: int) -> str` | `readOnly: false`, `idempotent: false` | Performs click-and-drag between coordinates with corner failsafe monitoring. |
| `get_mouse_position` | `() -> dict[str, Any]` | `readOnly: true`, `idempotent: true` | Returns current `{"x": int, "y": int}` coordinates of the mouse cursor. |
| `type_text_input` | `(text: str, interval: float = 0.03) -> str` | `readOnly: false`, `idempotent: false` | Types text with randomized inter-keystroke jitter (±30%) to simulate natural human typing cadence. |
| `press_keyboard_key` | `(keys: str) -> str` | `readOnly: false`, `idempotent: false` | Dispatches single key or hotkey combos (e.g. `'enter'`, `'tab'`, `'ctrl+a'`, `'alt+tab'`). Dangerous combos (`alt+f4`) are shielded. |
| `list_open_windows` | `() -> list[dict[str, Any]]` | `readOnly: true`, `idempotent: true` | Returns list of all visible desktop application windows with titles, coordinates, and process handles. |
| `focus_app_window` | `(title: str) -> str` | `readOnly: false`, `idempotent: true` | Brings target window to foreground using fuzzy substring matching. |
| `minimize_app_window`| `(title: str) -> str` | `readOnly: false`, `idempotent: true` | Minimizes a window matching the title. |
| `maximize_app_window`| `(title: str) -> str` | `readOnly: false`, `idempotent: true` | Maximizes target window to full screen. |
| `get_current_window` | `() -> dict[str, Any]` | `readOnly: true`, `idempotent: true` | Inspects currently focused foreground active window. |
| `search_windows` | `(pattern: str) -> list[dict[str, Any]]` | `readOnly: true`, `idempotent: true` | Finds all desktop windows matching a regular expression or substring pattern. |
| `wait_seconds` | `(seconds: float = 1.0) -> str` | `readOnly: false`, `idempotent: true` | Safely pauses automation asynchronously (capped at 30 seconds). |
| `get_action_history` | `(last_n: int = 20) -> list[dict[str, Any]]` | `readOnly: true`, `idempotent: true` | Inspects recent safety audit records and execution timestamps. |

---

## 2. Candidate Profile & Resume Intelligence Tools (9 Tools)

Tools for managing your personal career profile, work experience, education, projects, custom application answer banks, and raw resume text extraction.

| Tool | Signature | Description |
| :--- | :--- | :--- |
| `get_user_profile` | `() -> dict[str, Any]` | Retrieves complete candidate profile from `~/.applygenie/profile.json`. |
| `get_user_profile_summary` | `() -> dict[str, Any]` | Returns high-level summary (candidate name, top skills count, experience count, latest degree). |
| `setup_user_profile` | `(first_name, last_name, email, phone, city, country, ...)` | Initializes or updates the persistent candidate profile with contact info, URLs, and preferences. |
| `update_profile_attribute` | `(field_name: str, value: Any) -> dict[str, Any]` | Updates a specific top-level field (e.g. `notice_period`, `willing_to_relocate`, `linkedin_url`). |
| `add_work_experience` | `(title, company, start_date, end_date, description, skills_used, is_internship)` | Appends a structured employment record to the profile. |
| `add_education_entry` | `(degree, field_of_study, university, graduation_year, gpa)` | Appends academic degree qualification to the profile. |
| `add_project_entry` | `(name, description, tech_stack, url, github_url)` | Appends notable software project portfolio items. |
| `save_portal_custom_answer` | `(question_pattern: str, answer_text: str) -> dict[str, Any]` | Saves reusable answer for recurring open-ended portal questions (e.g. "Why hire you?"). |
| `parse_resume_file` | `(filepath: str) -> dict[str, Any]` | Extracts text, skills, education, and chronology from PDF (`pypdf`), DOCX (`python-docx`), or TXT resumes. |

---

## 3. Resume-to-Job Matching & Pitch Tools (3 Tools)

AI-assisted career matching, skill gap calculation, and tailored outreach generator.

| Tool | Signature | Description |
| :--- | :--- | :--- |
| `import_resume_to_profile` | `(filepath_or_text: str, overwrite: bool = False) -> dict[str, Any]` | Deeply parses a resume file or text, extracts contact info, categorized skills via ontology, education, and work history, and saves it into `~/.applygenie/profile.json`. |
| `match_resume_to_job` | `(job_description: str, resume_path_or_text: str \| None = None) -> dict[str, Any]` | Matches active candidate profile against a job description, JSON, or live URL (auto-scraped via `JobScraperEngine`). Returns overall score (0-100), matched/missing skills, experience gap, strengths, and recommendations. |
| `generate_tailored_pitch` | `(job_description: str, pitch_type: str = "elevator", tone: str = "professional", resume_path_or_text: str \| None = None) -> dict[str, Any]` | Generates targeted outreach copy (`"elevator"`, `"recruiter_dm"`, `"recruiter_outreach"`, `"application_note"`, or `"cover_letter"`), auto-scraping live job URLs when passed. |

---

## 4. Deep Job Scraping & ATS Extraction Tools (4 Tools)

High-performance asynchronous HTTP/2 scrapers that parse ATS job postings into structured Pydantic models.

| Tool | Signature | Description |
| :--- | :--- | :--- |
| `scrape_job_posting` | `(url: str, export_format: str \| None = None) -> dict[str, Any]` | Deeply scrapes a single job posting across Greenhouse, Lever, Workday, Ashby, SmartRecruiters, Taleo, or generic portals. Optionally exports to Markdown/JSON/CSV. |
| `batch_scrape_jobs` | `(urls: list[str], max_concurrency: int = 5, export_to_file: bool = False) -> dict[str, Any]` | Concurrently scrapes multiple job postings with per-domain rate limiting, exponential backoff retry, and optional JSON export to disk. |
| `scrape_career_page` | `(url: str, max_pages: int = 3, deep_scrape: bool = False, max_jobs: int = 20) -> dict[str, Any]` | Discovers job posting links from a career directory with pagination and optional deep-scraping. |
| `extract_job_details` | `(html_or_text: str, source_url: str = "...") -> dict[str, Any]` | Extracts structured job posting information from raw HTML or pasted job description text without network overhead. |

---

## 5. Stealth Browser & Form Autofill Tools (19 Tools)

Playwright-powered browser automation with init-script stealth, discrete GPU profiles, DOM & Shadow DOM field detection, combobox handlers, multi-tab management, network/console/dialog observability, and file upload mechanisms.

| Tool | Signature | Safety / Hints | Description |
| :--- | :--- | :--- | :--- |
| `browser_open` | `(url: str \| None = None, headless: bool = False) -> str` | `openWorld: true` | Launches stealth Chromium/Chrome/Edge browser with hardware fingerprint spoofing. |
| `browser_navigate` | `(url: str) -> str` | `openWorld: true` | Navigates active tab to destination URL and waits for Challenge Radar auto-clear. |
| `browser_get_page_text` | `(max_chars: int \| None = None, file_path: str \| None = None) -> str` | `readOnly: true`, `openWorld: true` | Extracts visible text content from active tab with optional truncation or file export. |
| `browser_get_page_screenshot`| `(full_page: bool = True, file_path: str \| None = None) -> MCPImage` | `readOnly: true`, `openWorld: true` | Captures JPEG screenshot of the browser viewport with optional file export. |
| `browser_get_accessibility_tree` | `() -> Any` | `readOnly: true`, `openWorld: true` | Returns complete ARIA accessibility snapshot to inspect comboboxes and modal dialogs. |
| `browser_detect_form_fields` | `() -> dict[str, Any]` | `readOnly: true`, `openWorld: true` | Parses inputs, textareas, selects, comboboxes, and file fields across main DOM, Shadow DOM, and iframes. |
| `browser_fill_detected_form` | `(kinetic: bool = False) -> dict[str, Any]` | `readOnly: false`, `openWorld: true` | Autonomously maps candidate profile data to detected inputs. With `kinetic=True`, moves mouse and types with human jitter. |
| `browser_advance_wizard_step` | `() -> dict[str, Any]` | `readOnly: false`, `openWorld: true` | Detects and clicks "Next" or "Continue" in multi-step job application wizards. |
| `browser_upload_resume` | `(filepath: str | None = None) -> str` | `readOnly: false`, `openWorld: true` | Uploads resume PDF/DOCX to detected file input or HTML5 dropzone across all frames. |
| `browser_upload_cover_letter`| `(filepath: str | None = None) -> str` | `readOnly: false`, `openWorld: true` | Uploads cover letter file to detected cover letter field. |
| `browser_submit_form` | `(confirm: bool = False) -> str` | `destructive: true`, `openWorld: true` | Submits application. **Requires explicit human approval (`confirm=True`)**. |
| `browser_close` | `() -> str` | `idempotent: true` | Closes browser context and releases resources gracefully. |
| `browser_list_pages` | `() -> list[dict[str, Any]]` | `readOnly: true`, `openWorld: true` | Lists all open tabs with `page_id`, URL, title, and active status. |
| `browser_new_page` | `(url: str \| None = None) -> dict[str, Any]` | `openWorld: true` | Opens a new browser tab, selects it, and optionally navigates to URL. |
| `browser_select_page` | `(page_id: int) -> dict[str, Any]` | `idempotent: true`, `openWorld: true` | Switches active browser tab by `page_id`. |
| `browser_close_page` | `(page_id: int \| None = None) -> str` | `destructive: true`, `openWorld: true` | Closes a browser tab by `page_id` (or active tab if omitted). |
| `browser_list_network_requests` | `(limit: int = 50, resource_type: str \| None = None) -> list[dict[str, Any]]` | `readOnly: true`, `openWorld: true` | Inspects captured HTTP responses and failed network requests. |
| `browser_list_console_messages` | `(limit: int = 50, level: str \| None = None) -> list[dict[str, Any]]` | `readOnly: true`, `openWorld: true` | Inspects captured console messages, warnings, and errors. |
| `browser_handle_dialog` | `(action: str = "dismiss", prompt_text: str \| None = None) -> dict[str, Any]` | `idempotent: true`, `openWorld: true` | Arms alert/confirm/prompt dialog acceptance or dismissal. |

---

## 6. Job Application Tracker & Analytics Tools (13 Tools)

Local SQLite database management with FTS5 virtual tables, timeline history tracking, interview logs, and conversion analytics.

| Tool | Signature | Description |
| :--- | :--- | :--- |
| `track_application` | `(company, role, portal, url, resume_used, ...)` | Records a submitted application in local SQLite database and initializes timeline history. |
| `update_application_progress` | `(application_id: int, status: str, notes: str | None = None) -> str` | Transitions application stage (`screening`, `interview`, `technical`, `offer`, `rejected`, `withdrawn`) and logs timestamped timeline event. |
| `log_application_stage` | `(application_id: int, stage: str, notes: str | None = None)` | Records a stage milestone or interaction in application timeline. |
| `get_application_timeline` | `(application_id: int) -> list[dict[str, Any]]` | Returns chronological lifecycle history of an application. |
| `add_interview_round_notes` | `(application_id, round_name, interviewer_name, feedback_rating, notes, questions_asked)` | Saves notes and feedback for an interview round. |
| `get_tracked_applications` | `(status: str | None = None, company: str | None = None, limit: int = 50)` | Lists logged applications with optional filtering. |
| `search_tracked_applications` | `(query: str) -> list[dict[str, Any]]` | Full-text search across company names, roles, notes, and job descriptions using SQLite FTS5. |
| `export_applications` | `(format: str = "json", filepath: str | None = None, ...)` | Exports tracked applications and timelines to JSON or CSV file. |
| `import_applications_data` | `(filepath_or_data: str, format: str = "json", merge_strategy: str = "skip_existing")` | Imports external applications from JSON or CSV into the tracker database. |
| `get_application_analytics` | `() -> dict[str, Any]` | Calculates funnel conversion rates (Applied -> Screening -> Interview -> Offer), total active roles, and top portals. |
| `delete_application` | `(application_id: int) -> str` | Deletes a tracked job application record by ID. |
| `get_weekly_application_velocity` | `() -> list[dict[str, Any]]` | Groups application submission counts by week for the last 12 weeks. |
| `get_response_time_analytics` | `() -> dict[str, Any]` | Calculates average/median employer response times, time to offer, and flags stagnant applications (> 14 days without update). |

---

## 7. Mock Interview Preparation Tools (5 Tools)

Interactive coaching tools for technical coding, behavioral STAR storytelling, and system design architecture.

| Tool | Signature | Description |
| :--- | :--- | :--- |
| `start_mock_interview` | `(interview_type: str, company: str = "General", difficulty: str = "medium")` | Initiates coding, behavioral, or system design interview session tailored to target employer. |
| `get_coding_hint` | `() -> dict[str, Any]` | Advances through 4-rung Socratic hint ladder (Conceptual -> Algorithmic Approach -> Data Structure Guidance -> Partial Snippet). |
| `analyze_behavioral_star_answer` | `(response_text: str) -> dict[str, Any]` | Evaluates candidate answer for STAR structure and computes the crucial "I" vs "We" individual ownership ratio. |
| `advance_system_design_interview`| `(candidate_response: str) -> dict[str, Any]` | Submits architectural proposal and advances across the 4 design phases. |
| `generate_interview_scorecard` | `(interview_type, score_1, score_2, score_3, score_4, score_5, feedback_notes)` | Produces standardized 1-5 evaluation rubric and final hiring recommendation. |

---

## 8. Interactive MCP Apps, Resources & Prompts

- **UI Entrypoints (`aux_pane` / `global`):** `open_form_review()`, `open_tracker_dashboard()`, `open_interview_board()`.
- **App-Only Tools (`visibility: ["app"]`):** `app_get_form_state`, `app_apply_form_edits`, `app_submit_browser_form`, `app_get_tracker_snapshot`, `app_update_application_status`, `app_start_mock_interview`, `app_request_coding_hint`, `app_analyze_star`, `app_advance_system_design`.
- **MCP Resources (`6`):** `applygenie://profile`, `applygenie://tracker/analytics`, `applygenie://logs/recent`, `ui://applygenie/form-review.html`, `ui://applygenie/tracker-dashboard.html`, `ui://applygenie/interview-board.html`.
- **MCP Prompts (`3`):** `apply_to_job_pipeline`, `mock_interview_session`, `resume_gap_review`.
