# ApplyGenie MCP 🧞‍♂️

> **Your magical AI assistant that grants your job wishes.**  
> A production-grade [Model Context Protocol (MCP)](https://modelcontextprotocol.io) server for **autonomous deep job scraping**, **candidate profile & resume ontology mapping**, **resume-to-job matching & tailored pitch generation**, **stealth anti-detection form autofill**, **local application tracking with conversion analytics**, and **personalized Socratic AI mock interview preparation**.

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![MCP Protocol](https://img.shields.io/badge/MCP-Standard-orange.svg)](https://modelcontextprotocol.io)
[![FastMCP v2](https://img.shields.io/badge/FastMCP-2.0+-green.svg)](https://github.com/jlowin/fastmcp)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![PyPI](https://img.shields.io/pypi/v/applygenie-mcp.svg)](https://pypi.org/project/applygenie-mcp/)
[![Total Downloads](https://img.shields.io/pepy/dt/applygenie-mcp?color=blue&label=total%20downloads)](https://pepy.tech/project/applygenie-mcp)
[![Monthly Downloads](https://img.shields.io/pypi/dm/applygenie-mcp.svg?color=blue&label=downloads%2Fmonth)](https://pypi.org/project/applygenie-mcp/)
[![Tests](https://img.shields.io/badge/tests-passing-brightgreen.svg)](docs/live_testing.md)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-000000.svg)](https://github.com/astral-sh/ruff)
[![ApplyGenie on MCPRush](https://mcprush.com/badge/applygenie-mcp/compact.svg)](https://mcprush.com/to/applygenie-mcp?ref=badge)
[![M8ven Score](https://m8ven.ai/badge/mcp/eternalcodertanishq3-applygenie-mcp-14u38v)](https://m8ven.ai/mcp/eternalcodertanishq3-applygenie-mcp-14u38v?s=readme)
[![ApplyGenie — listed on Serverdex](https://serverdex.io/brand/badge.svg)](https://serverdex.io/server/io-github-eternalcodertanishq3-applygenie-mcp?utm_source=badge)
[![mcpindex](https://mcpindex.ai/api/v1/badge/io-github-eternalcodertanishq3-applygenie-mcp)](https://mcpindex.ai/server/io-github-eternalcodertanishq3-applygenie-mcp)
[![Listed on MCP Market](https://mcpmarket.com/badge/server/applygenie.svg?style=compact&theme=dark)](https://mcpmarket.com/server/applygenie?utm_source=readme&utm_medium=badge)

<!-- mcp-name: io.github.Eternalcodertanishq3/applygenie-mcp -->

---

## 🌟 What is ApplyGenie?

ApplyGenie is the open-source, local-first bridge between job discovery, application submission, funnel management, and interview readiness. It runs locally on your computer as an MCP server, empowering AI coding agents (**Claude Desktop**, **Cursor**, **Google Antigravity**, **Windsurf**, and **VS Code / Cline**) with **82 MCP tools** (70 model-facing + 12 interactive SEP-1865 MCP App UI/app-only tools), **6 MCP resources**, and **3 guided MCP prompts** across 7 operational pillars:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                               APPLYGENIE MCP PIPELINE                                 │
└────────────────────────────────────────────────────────────────────────────────────────┘
       │
       ▼
 [1. DEEP JOB SCRAPER] ──► Extracts Greenhouse, Lever, Workday, Ashby, SmartRecruiters, Taleo
       │                    Normalizes salary, location, remote policy, skills & perks (HTTP/2)
       ▼
 [2. RESUME ONTOLOGY]  ──► PDF/DOCX/TXT parsing (pypdf / python-docx), 95 canonical skills
       │                    (236 aliases), career trajectory, education & chronology gaps
       ▼
 [3. JOB MATCHER]      ──► Auto-scrapes URLs via JobScraperEngine, scores 45/30/15/10 weights,
       │                    synthesizes customized cover letters & recruiter DMs
       ▼
 [4. STEALTH BROWSER]  ──► Playwright Chromium/Chrome stealth init-scripts, Challenge Radar,
       │                    multi-tab, network/console/dialog tools, Shadow DOM / iframe autofill
       ▼
 [5. APPLICATION DB]   ──► SQLite v2, FTS5 full-text search, stage timelines, interview
       │                    notes, funnel conversion metrics, stagnant application alerts
       ▼
 [6. MOCK INTERVIEWS]  ──► 4-rung Socratic coding ladders, behavioral STAR coaching
       │                    ("I" vs "We" ownership ratio), 4-phase system design state machine
       ▼
 [7. MCP APPS (UI)]    ──► Interactive SEP-1865 Form Review, Tracker Dashboard & Interview Board
```

---

## 🏛️ System Architecture

```mermaid
graph TD
    subgraph Client["MCP Host Clients"]
        Claude["Claude Desktop"]
        Cursor["Cursor IDE"]
        Antigravity["Google Antigravity"]
        Windsurf["Windsurf"]
        Cline["VS Code / Cline"]
    end

    subgraph FastMCPServer["ApplyGenie FastMCP Server (src/applygenie/server.py)"]
        Router["82-Tool / 6-Resource / 3-Prompt MCP Dispatcher & ToolError Guard"]
        Safety["Safety Shield & Human-in-the-Loop Auditor"]
    end

    subgraph Pillars["Core Operational Pillars"]
        P1["1. Deep Scraping Engine<br/>(Greenhouse, Lever, Workday, Ashby, SmartRecruiters, Taleo)"]
        P2["2. Profile & Resume Intelligence<br/>(95-Skill / 236-Alias Ontology, Trajectory, Gaps)"]
        P3["3. Resume-to-Job Matching<br/>(45/30/15/10 Scoring, URL Auto-Scrape, Pitches)"]
        P4["4. Stealth Browser Automation<br/>(Init-Script Stealth, Multi-Tab, DevTools Parity, Autofill)"]
        P5["5. Application Tracker & Analytics<br/>(SQLite v2, FTS5 Search, Funnel Velocity)"]
        P6["6. Mock Interview Engine<br/>(Socratic Ladders, STAR Coaching, Scorecards)"]
        P7["7. Desktop Control & Vision<br/>(Screenshots, DPI Clicks, Windows)"]
    end

    subgraph Storage["Sovereign Local Storage (~/.applygenie/)"]
        ProfileJSON["profile.json<br/>(Atomic JSON Schema)"]
        DB["applygenie.db<br/>(SQLite v2 + FTS5 Indexing)"]
        Resumes["resumes/<br/>(Target PDF/DOCX Resumes)"]
        Exports["exports/<br/>(Markdown, JSON, CSV Reports)"]
        Logs["logs/<br/>(Safety Action Audit Trails)"]
    end

    Client <-->|JSON-RPC Stdio| FastMCPServer
    FastMCPServer --> Router --> Safety --> Pillars
    P1 --> Exports
    P2 <--> ProfileJSON
    P2 <--> Resumes
    P3 <--> P1
    P3 <--> P2
    P4 <--> P2
    P4 --> P5
    P5 <--> DB
    Safety --> Logs
```

For complete technical specifications, see the [System Architecture Guide](docs/architecture.md).

---

## 🚀 Quickstart & Installation

### Option 1: Run directly with `uvx` (Zero manual setup, recommended)
```bash
uvx applygenie-mcp
```

### Option 2: Install via `pip`
```bash
# Core package
pip install applygenie-mcp

# With full browser automation & stealth dependencies:
pip install "applygenie-mcp[full]"
playwright install chromium
```

---

## ⚙️ Configuration for MCP Clients

### 1. Claude Desktop
Add to your Claude configuration file:
- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`
- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Linux**: `~/.config/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "applygenie": {
      "command": "uvx",
      "args": ["applygenie-mcp"]
    }
  }
}
```

### 2. Cursor IDE
Navigate to **Settings > Features > MCP > Add New MCP Server**:
- **Name:** `ApplyGenie`
- **Type:** `command`
- **Command:** `uvx applygenie-mcp`

Or configure `.cursor/mcp.json`:
```json
{
  "mcpServers": {
    "applygenie": {
      "command": "uvx",
      "args": ["applygenie-mcp"]
    }
  }
}
```

### 3. Google Antigravity
Add to your workspace `.agents/mcp_config.json` or `~/.gemini/config/mcp_config.json`:
```json
{
  "mcpServers": {
    "applygenie": {
      "command": "python",
      "args": ["-m", "applygenie.server"]
    }
  }
}
```

### 4. Windsurf
Add to `~/.codeium/windsurf/mcp_config.json`:
```json
{
  "mcpServers": {
    "applygenie": {
      "command": "uvx",
      "args": ["applygenie-mcp"]
    }
  }
}
```

### 5. VS Code (Cline / Roo Code)
Add to your extension's `mcpSettings.json`:
```json
{
  "mcpServers": {
    "applygenie": {
      "command": "uvx",
      "args": ["applygenie-mcp"]
    }
  }
}
```

*(Configuration templates are also located in [examples/mcp_client_configs/](examples/mcp_client_configs/).)*

---

## 🛠️ Complete MCP Tool Reference (82 Tools, 6 Resources, 3 Prompts)

### 1. Deep Job Scraping & ATS Extraction Tools (4 Tools)
*Comprehensive documentation available in the [Deep Scraping Guide](docs/deep_scraping_guide.md).*

| Tool | Description |
| :--- | :--- |
| `scrape_job_posting(url, export_format)` | Deeply scrapes structured job postings from Greenhouse, Lever, Workday, Ashby, SmartRecruiters, Taleo, or generic pages over pooled HTTP/2. Optionally formats as Markdown/JSON/CSV. |
| `batch_scrape_jobs(urls, max_concurrency, export_to_file)` | Concurrently scrapes multiple job postings with per-domain rate limiting, exponential backoff, and optional JSON export to `~/.applygenie/exports/`. |
| `scrape_career_page(url, max_pages, deep_scrape, max_jobs)` | Discovers job posting links from a company career directory with pagination and optional immediate deep-scraping. |
| `extract_job_details(html_or_text, source_url)` | Extracts structured job posting information from raw HTML or pasted job description text without network overhead. |

### 2. Candidate Profile & Resume Intelligence Tools (9 Tools)
| Tool | Description |
| :--- | :--- |
| `get_user_profile()` | Retrieves the complete candidate profile from `~/.applygenie/profile.json`. |
| `get_user_profile_summary()` | Returns concise summary of candidate credentials, skills count, and experiences. |
| `setup_user_profile(..., confirm_overwrite=False)` | Initializes or updates candidate profile data (preserves existing history unless `confirm_overwrite=True`). |
| `update_profile_attribute(field_name, value)` | Updates a validated top-level field (e.g. `notice_period`, `willing_to_relocate`, `linkedin_url`). |
| `add_work_experience(...)` | Appends a structured employment or internship record to candidate profile. |
| `add_education_entry(...)` | Appends academic degree qualification to profile. |
| `add_project_entry(...)` | Appends a software portfolio project to profile. |
| `save_portal_custom_answer(question_pattern, answer_text)` | Saves reusable answer for recurring open-ended portal questions (e.g. "Why should we hire you?"). |
| `parse_resume_file(filepath)` | Extracts and parses text, skills, education, and chronology from PDF (`pypdf`), DOCX (`python-docx`), or TXT resumes. |

### 3. Resume-to-Job Matching & Pitch Tools (3 Tools)
| Tool | Description |
| :--- | :--- |
| `import_resume_to_profile(filepath_or_text, overwrite)` | Parses resume file or pasted text, extracts contact info, categorized skills, education, and career history, and saves/merges to profile. |
| `match_resume_to_job(job_description, resume_path_or_text)` | Scores resume against a plain-text JD, JSON dict, or live job URL (auto-scraped via `JobScraperEngine`) using 45/30/15/10 weights. |
| `generate_tailored_pitch(job_description, pitch_type, tone, resume_path_or_text)` | Generates customized outreach copy (`"elevator"`, `"recruiter_dm"`, `"application_note"`, or `"cover_letter"`), auto-scraping live job URLs when passed. |

### 4. Stealth Browser Automation, Multi-Tab & DevTools Observability (19 Tools)
| Tool | Description |
| :--- | :--- |
| `browser_open(url, headless)` | Launches Playwright Chromium (with automatic system Chrome/Edge fallback), init-script stealth, GPU profiles, and canvas/audio seeding. |
| `browser_navigate(url)` | Navigates active browser tab to target URL with automated Challenge Radar monitoring. |
| `browser_get_page_text(max_chars, file_path)` | Extracts visible text content with optional `max_chars` truncation or `file_path` disk export. |
| `browser_get_page_screenshot(full_page, file_path)` | Captures JPEG screenshot of the browser tab with optional `file_path` disk export. |
| `browser_get_accessibility_tree()` | Retrieves ARIA / accessibility snapshot (`aria_snapshot()` / `accessibility.snapshot()`) to inspect comboboxes, listboxes, and dialogs. |
| `browser_detect_form_fields(include_wizard_state)` | Detects inputs, textareas, selects, comboboxes, and file uploads across main DOM, open Shadow DOM, and iframes. |
| `browser_fill_detected_form(kinetic)` | Maps candidate profile data to detected inputs with validation recovery and launches the interactive **Pre-Submit Form Review** MCP App. |
| `browser_advance_wizard_step(timeout)` | Clicks "Next" or "Continue" in multi-step job application wizards and waits for step transition. |
| `browser_upload_resume(filepath)` | Uploads resume PDF/DOCX to detected file input or HTML5 drag-and-drop dropzone across all frames. |
| `browser_upload_cover_letter(filepath)` | Uploads cover letter file to detected cover letter field. |
| `browser_submit_form(confirm=True)` | Clicks submit button (**Requires explicit confirmation `confirm=True`**). |
| `browser_close()` | Closes browser gracefully and releases resources. |
| `browser_list_pages()` | Lists open browser tabs with `page_id`, `url`, `title`, and `is_selected`. |
| `browser_new_page(url)` | Opens a new browser tab and optionally navigates to a URL. |
| `browser_select_page(page_id)` | Switches active browser tab by `page_id`. |
| `browser_close_page(page_id)` | Closes a browser tab by `page_id` (or active tab if omitted). |
| `browser_list_network_requests(limit, resource_type)` | Lists captured HTTP responses and failed network requests from the browser session. |
| `browser_list_console_messages(limit, level)` | Lists captured console logs, warnings, and errors from the active browser session. |
| `browser_handle_dialog(action, prompt_text)` | Arms an `accept` or `dismiss` handler for alert/confirm/prompt dialogs. |

### 5. Job Application Tracker & Analytics Tools (13 Tools)
| Tool | Description |
| :--- | :--- |
| `track_application(...)` | Records a newly submitted application in local SQLite database and initializes timeline tracking. |
| `update_application_progress(application_id, status, notes)` | Updates status (`applied`, `screening`, `interview`, `technical`, `offer`, `rejected`) and logs timeline event. |
| `log_application_stage(application_id, stage, notes)` | Records a stage milestone or interaction in application timeline. |
| `get_application_timeline(application_id)` | Returns chronological stage transition history of an application. |
| `add_interview_round_notes(...)` | Records notes, questions asked, ratings, and follow-up tasks for an interview round. |
| `get_tracked_applications(status, company, limit)` | Lists logged applications with optional status or company filtering. |
| `search_tracked_applications(query)` | Full-text search across company names, roles, notes, and descriptions using SQLite FTS5. |
| `export_applications(format, filepath, ...)` | Exports tracked applications and timelines to JSON or CSV file. |
| `import_applications_data(filepath_or_data, format, ...)` | Imports external applications from JSON or CSV into the tracker database. |
| `get_application_analytics()` | Calculates funnel conversion rates (Applied -> Screening -> Interview -> Offer), total active roles, and top portals. |
| `delete_application(application_id)` | Deletes a tracked job application record by its database ID. |
| `get_weekly_application_velocity()` | Groups application submission counts by week for the last 12 weeks. |
| `get_response_time_analytics()` | Calculates average/median employer response times, time to offer, and flags stagnant applications (> 14 days). |

### 6. Desktop Control & Vision Tools (17 Tools)
| Tool | Description |
| :--- | :--- |
| `screenshot(monitor=0)` | Captures display screenshot encoded as JPEG image. |
| `get_screen_size()` | Enumerates all connected monitors, resolutions, and virtual desktop bounding boxes. |
| `mouse_click(x, y, button, clicks)` | Clicks mouse with DPI scaling correction and rate limiting. |
| `mouse_move(x, y)` | Smoothly moves mouse cursor to target screen coordinates. |
| `mouse_scroll(direction, amount)` | Scrolls mouse wheel up or down. |
| `mouse_drag(start_x, start_y, end_x, end_y)` | Performs click-and-drag between coordinates with corner failsafe monitoring. |
| `get_mouse_position()` | Returns current mouse cursor coordinates `{"x": int, "y": int}`. |
| `type_text_input(text, interval)` | Types text with randomized inter-keystroke jitter (±30%) to simulate human typing cadence. |
| `press_keyboard_key(keys)` | Executes hotkeys (e.g. `ctrl+a`, `tab`, `enter`). Dangerous combos (`alt+f4`) are shielded. |
| `list_open_windows()` | Returns all visible desktop application windows with titles and geometry. |
| `focus_app_window(title)` | Brings target window to foreground via fuzzy title match. |
| `minimize_app_window(title)` | Minimizes target window. |
| `maximize_app_window(title)` | Maximizes target window. |
| `get_current_window()` | Returns info about currently focused active window. |
| `search_windows(pattern)` | Finds windows matching regex or substring. |
| `wait_seconds(seconds)` | Pauses execution safely (capped at 30s). |
| `get_action_history(last_n)` | Inspects safety audit action logs. |

### 7. Mock Interview Preparation Tools (5 Tools)
| Tool | Description |
| :--- | :--- |
| `start_mock_interview(interview_type, company, difficulty)` | Initiates coding, behavioral, or system design interview session tailored to target employer. |
| `get_coding_hint()` | Advances through 4-rung Socratic hint ladder (Conceptual -> Algorithmic -> Data Structure -> Partial Snippet). |
| `analyze_behavioral_star_answer(response_text)` | Evaluates candidate answer for STAR structure and computes the crucial "I" vs "We" individual ownership ratio. |
| `advance_system_design_interview(candidate_response)` | Submits architectural proposal and advances across the 4 design phases. |
| `generate_interview_scorecard(...)` | Produces standardized 1-5 evaluation rubric and final hiring recommendation. |

### 8. Interactive MCP Apps (SEP-1865), Resources & Prompts
- **Entrypoint Tools (`aux_pane` / `global`):** `open_form_review()`, `open_tracker_dashboard()`, `open_interview_board()`, backed by 9 app-only tools (`app_*`, `visibility: ["app"]`).
- **MCP Resources (`6`):** `applygenie://profile`, `applygenie://tracker/analytics`, `applygenie://logs/recent`, `ui://applygenie/form-review.html`, `ui://applygenie/tracker-dashboard.html`, `ui://applygenie/interview-board.html`.
- **MCP Prompts (`3`):** `apply_to_job_pipeline`, `mock_interview_session`, `resume_gap_review`.

*(For exhaustive schema definitions, parameter types, return values, and prompt examples, see the [Complete Tools Reference Guide](docs/tools_reference.md).)*

---

## 🛡️ Safety & Human-in-the-Loop Architecture

ApplyGenie enforces strict safety guardrails designed for human collaboration:

1. **Human Confirmation on Form Submission**: Form submission (`browser_submit_form`) requires explicit `confirm=True`, and `browser_fill_detected_form` opens the interactive Form Review UI for human inspection before submission.
2. **Screen Corner Failsafe**: Moving the cursor to screen corner `(0, 0)` immediately halts all automation via `FailsafeTriggered`.
3. **Local Sovereignty**: All candidate profile data, resume caches, application tracking records, and logs stay on your local disk at `~/.applygenie/`. Zero cloud telemetry or external third-party sync.
4. **Rate Limiting**: Enforces a maximum action frequency (default: 30 actions/min) and minimum delays to prevent runaway loops.
5. **Key Combo Shield**: Dangerous system combinations (`alt+f4`, `ctrl+alt+del`) are blocked by default.

[Independent trust record for ApplyGenie](https://mcpindex.ai/server/io-github-eternalcodertanishq3-applygenie-mcp) - screening verdict, registry provenance, and contract drift monitoring.

---

## 🧪 Running Tests & Verification

Live verification is mandatory across all ApplyGenie modules. Run the test suite:

```bash
# Run all tests
pytest tests/ -v

# Run scraping engine tests (unit + live HTTP)
pytest tests/test_scraper.py tests/live_test_scraper.py -v

# Run browser automation tests
pytest tests/test_anti_detection.py tests/test_browser_production.py -v

# Run profile & tracker tests
pytest tests/test_profile.py tests/test_tracker.py tests/test_profile_tracker_advanced.py -v

# Run live visual browser form-filling demo
python examples/run_live_browser_demo.py
```

For complete instructions and troubleshooting, see the [Live Testing Guide](docs/live_testing.md).

---

## 📚 Documentation Directory

- 🏛️ [System Architecture](docs/architecture.md) — Comprehensive technical architecture, sequence diagrams, and subsystem breakdown.
- 🛠️ [Complete Tools Reference](docs/tools_reference.md) — Exhaustive reference of ApplyGenie's MCP tools, parameters, return schemas, and prompt examples.
- 🕷️ [Deep Scraping Guide](docs/deep_scraping_guide.md) — Guide to ATS platforms (Greenhouse, Lever, Workday, Ashby, SmartRecruiters, Taleo), compensation parsing, and batch scraping.
- 🧪 [Live Testing & Verification](docs/live_testing.md) — Guide for running unit, live HTTP, and Playwright verification suites.
- 🛡️ [Safety & Guardrails](docs/safety.md) — Safety principles, failsafes, and human-in-the-loop policies.

---

## 📄 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

Developed with ❤️ by **Tanishq Mangal** (`tanishkmangal3@gmail.com`).
