<div align="center">

<p>
  <img src="assets/banner.png" alt="ApplyGenie MCP — Model Context Protocol Career Copilot" width="780" />
</p>

# ApplyGenie MCP

### Local-First Career Copilot & Autonomous Job Application Engine for AI Agents

**Deep 7-ATS Scraping · Deterministic Resume Ontology · Stealth Shadow-DOM Autofill · Chrome DevTools Parity · SQLite FTS5 Funnel Analytics · Socratic Mock Interviews · 3 Interactive SEP-1865 MCP Apps**

<p>
  <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/python-3.10+-blue.svg" alt="Python 3.10+" /></a>
  <a href="https://modelcontextprotocol.io"><img src="https://img.shields.io/badge/MCP-2025--11--25-orange.svg" alt="MCP Standard" /></a>
  <a href="https://github.com/jlowin/fastmcp"><img src="https://img.shields.io/badge/FastMCP-2.0+-green.svg" alt="FastMCP v2" /></a>
  <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT" /></a>
  <a href="https://pypi.org/project/applygenie-mcp/"><img src="https://img.shields.io/pypi/v/applygenie-mcp.svg" alt="PyPI" /></a>
  <a href="https://pepy.tech/project/applygenie-mcp"><img src="https://img.shields.io/pepy/dt/applygenie-mcp?color=blue&label=total%20downloads" alt="Total Downloads" /></a>
  <a href="https://pypi.org/project/applygenie-mcp/"><img src="https://img.shields.io/pypi/dm/applygenie-mcp.svg?color=blue&label=downloads%2Fmonth" alt="Monthly Downloads" /></a>
  <a href="docs/live_testing.md"><img src="https://img.shields.io/badge/tests-passing-brightgreen.svg" alt="Tests" /></a>
  <a href="https://github.com/astral-sh/ruff"><img src="https://img.shields.io/badge/code%20style-ruff-000000.svg" alt="Code style: ruff" /></a>
</p>

<p>
  <a href="https://mcprush.com/to/applygenie-mcp?ref=badge"><img src="https://mcprush.com/badge/applygenie-mcp/compact.svg" alt="ApplyGenie on MCPRush" /></a>
  <a href="https://m8ven.ai/mcp/eternalcodertanishq3-applygenie-mcp-14u38v?s=readme"><img src="https://m8ven.ai/badge/mcp/eternalcodertanishq3-applygenie-mcp-14u38v" alt="M8ven Score" /></a>
  <a href="https://serverdex.io/server/io-github-eternalcodertanishq3-applygenie-mcp?utm_source=badge"><img src="https://serverdex.io/brand/badge.svg" alt="ApplyGenie — listed on Serverdex" /></a>
  <a href="https://mcpindex.ai/server/io-github-eternalcodertanishq3-applygenie-mcp"><img src="https://mcpindex.ai/api/v1/badge/io-github-eternalcodertanishq3-applygenie-mcp" alt="mcpindex" /></a>
  <a href="https://mcpmarket.com/server/applygenie?utm_source=readme&utm_medium=badge"><img src="https://mcpmarket.com/badge/server/applygenie.svg?style=compact&theme=dark" alt="Listed on MCP Market" /></a>
</p>

<p>
  <a href="#-2-minute-quickstart">Quickstart</a> ·
  <a href="#-why-applygenie">Why ApplyGenie</a> ·
  <a href="#-interactive-mcp-apps-sep-1865--resources">MCP Apps (UI)</a> ·
  <a href="#-what-you-can-ask-your-agent">Example Prompts</a> ·
  <a href="#%EF%B8%8F-tool-catalog-82-tools">82 Tools</a> ·
  <a href="#%EF%B8%8F-architecture">Architecture</a> ·
  <a href="#%EF%B8%8F-safety-security--sovereignty">Security</a>
</p>

</div>

<!-- mcp-name: io.github.Eternalcodertanishq3/applygenie-mcp -->

---

**ApplyGenie MCP** turns **Claude Desktop, Cursor, Google Antigravity, Windsurf, and VS Code / Cline** into an end-to-end, privacy-sovereign career copilot — without uploading your resume, work-authorization details, or application history to third-party SaaS servers.

Out of the box, it exposes **82 MCP tools** (`70` model-facing + `12` interactive SEP-1865 MCP App UI tools), **6 MCP resources**, and **3 guided workflow prompts** over **`stdio`**, **`streamable-http`**, or **`sse`**, with all state stored strictly on your local machine at `~/.applygenie/` (or `$APPLYGENIE_DATA_DIR`).

---

## ✨ Why ApplyGenie?

Most MCP servers either wrap a single job board API, launch a bare browser without ATS form intelligence, or send sensitive candidate PII to cloud browsers. ApplyGenie combines the whole pipeline into one cohesive, local-first engine:

| Capability | Generic Browser MCP | Cloud Autofill Agents | Standalone Job Scrapers | **ApplyGenie MCP (`v0.4.0`)** |
| :--- | :---: | :---: | :---: | :--- |
| **100% Local Data Sovereignty (`~/.applygenie/`, zero telemetry)** | 🟡 Partial | ❌ Cloud PII | ✅ | ✅ **Atomic JSON + SQLite v2 + FTS5** |
| **7-ATS Structured Scraping + Salary/Remote Normalization** | ❌ | ❌ | 🟡 Basic | ✅ **Greenhouse, Lever, Workday, Ashby, SmartRecruiters, Taleo, JSON-LD (HTTP/2)** |
| **Open Shadow DOM (`queryDeep`), Iframes & Categorical Radios** | ❌ | 🟡 Cloud-only | ❌ | ✅ **React/Vue setter dispatch + validation retry + Dropzone `DataTransfer`** |
| **Multi-Tab `pageId`, Network/Console Logs & Dialog Handling** | ✅ | 🟡 | ❌ | ✅ **Full DevTools-parity browser observability + `aria_snapshot()`** |
| **Auto-Scrape Live Job URLs inside Resume Matching & Pitches** | ❌ | ❌ | ❌ | ✅ **Weighted `45/30/15/10` scoring + 4 tailored pitch formats** |
| **Interactive Visual UI inside Chat / Side Pane** | ❌ | ❌ | ❌ | ✅ **3 Bundled SEP-1865 `ui://` MCP Apps + clean JSON fallback** |
| **SQLite Funnel Conversion, Velocity & Socratic Interviews** | ❌ | ❌ | ❌ | ✅ **WoW velocity, stagnant `>14d` alerts, 4-rung hints, STAR ratio** |

---

## 🚀 2-Minute Quickstart

### 1. Run with `uvx` (Recommended — zero manual setup)
```bash
uvx applygenie-mcp
```

### 2. Or install via `pip` / `uv`
```bash
# Core MCP server (HTTP/2 scraper, resume parser, matcher, SQLite tracker, interview coach, MCP Apps)
pip install applygenie-mcp

# Include Playwright browser automation + stealth autofill
pip install "applygenie-mcp[full]"
playwright install chromium   # Optional: ApplyGenie automatically falls back to system Chrome or Edge
```

### 3. Wire into Your MCP Host

<details open>
<summary><b>Claude Desktop / Cursor / Windsurf / VS Code (Cline)</b> — standard <code>uvx</code> config</summary>

- **Claude Desktop:** `%APPDATA%\Claude\claude_desktop_config.json` (Windows) · `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS) · `~/.config/Claude/claude_desktop_config.json` (Linux)
- **Cursor:** `.cursor/mcp.json` (or **Settings → Features → MCP**)
- **Windsurf:** `~/.codeium/windsurf/mcp_config.json`
- **VS Code / Cline:** `mcpSettings.json`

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

</details>

<details>
<summary><b>Google Antigravity</b> — workspace <code>.agents/mcp_config.json</code> or <code>~/.gemini/config/mcp_config.json</code></summary>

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

</details>

<details>
<summary><b>Streamable HTTP / SSE Server Mode</b> — for remote/shared or HTTP MCP clients</summary>

```bash
# Streamable HTTP (default port 8000)
applygenie-mcp --transport streamable-http --host 127.0.0.1 --port 8000

# Legacy SSE transport
applygenie-mcp --transport sse --host 127.0.0.1 --port 8000
```

Ready-to-use client templates are also included in [examples/mcp_client_configs/](examples/mcp_client_configs/).

</details>

---

## 💬 What You Can Ask Your Agent

Once connected, try copy-pasting any of these workflows directly into your AI assistant:

> **1. Parse & Match Against a Live URL**
> *"Import `~/Documents/resume.pdf` into my profile, match it against `https://boards.greenhouse.io/...`, list every missing skill gap, and draft a crisp `recruiter_dm` pitch."*

> **2. Guided Autofill with Pre-Submit Human Review**
> *"Open this Workday application URL, detect all fields (including iframes and Shadow DOM), autofill from my profile with validation recovery, upload my resume PDF, and open the interactive Form Review panel so I can approve before submitting."*

> **3. Funnel Analytics & Socratic Interview Prep**
> *"Open my ApplyGenie Tracker Dashboard, flag any applications stagnant for more than 14 days, and start a hard Meta behavioral + system design mock interview."*

---

## 🖥️ Interactive MCP Apps (SEP-1865), Resources & Prompts

ApplyGenie natively supports **SEP-1865 MCP Apps** (`text/html;profile=mcp-app`) in hosts with UI panes (`aux_pane` & `global`), while returning structured JSON cleanly in terminal/text-only MCP hosts.

### Interactive `ui://` Applications
| App | Launcher Tool | Resource URI | App-Only Actions (`visibility: ["app"]`) | What It Does |
| :--- | :--- | :--- | :--- | :--- |
| **Pre-Submit Form Review** | `open_form_review()` | `ui://applygenie/form-review.html` | `app_get_form_state`, `app_apply_form_edits`, `app_submit_browser_form` | Inspect detected fields, edit values inline, and trigger explicit `confirm=True` submission. |
| **Application Tracker Dashboard** | `open_tracker_dashboard()` | `ui://applygenie/tracker-dashboard.html` | `app_get_tracker_snapshot`, `app_update_application_status` | Explore conversion funnel rates, weekly velocity, response times, and update statuses inline. |
| **Mock Interview Board** | `open_interview_board()` | `ui://applygenie/interview-board.html` | `app_start_mock_interview`, `app_request_coding_hint`, `app_analyze_star`, `app_advance_system_design` | Request progressive coding hints, score STAR `"I"` vs `"We"` ownership, and step through system design phases. |

### Read-Only MCP Resources (`6`) & Guided Prompts (`3`)
- **Data Resources:** `applygenie://profile` (`profile.json`), `applygenie://tracker/analytics` (funnel + velocity + response stats), `applygenie://logs/recent` (desktop safety audit log)
- **UI Bundle Resources:** `ui://applygenie/form-review.html`, `ui://applygenie/tracker-dashboard.html`, `ui://applygenie/interview-board.html`
- **Guided MCP Prompts:** `apply_to_job_pipeline`, `mock_interview_session`, `resume_gap_review`

---

## 🏛️ Architecture

```mermaid
graph LR
    Host["MCP Host<br/>Claude · Cursor · Antigravity · Windsurf · Cline"] <-->|"stdio / streamable-http / sse"| Server["FastMCP 2.0+ Dispatcher<br/>82 Tools · 6 Resources · 3 Prompts · ToolError Guard"]

    subgraph Core["ApplyGenie Subsystems"]
        direction TB
        Scraper["1. JobScraperEngine<br/>HTTP/2 Pool · 7 ATS Parsers · SSRF Guard"]
        Profile["2. Profile & Matcher<br/>95-Skill / 236-Alias Ontology · 45/30/15/10 Score"]
        Browser["3. Stealth Browser Engine<br/>Shadow DOM · Iframes · Multi-Tab · DevTools Parity"]
        Tracker["4. Tracker & Analytics<br/>SQLite v2 · FTS5 Triggers · Funnel Metrics"]
        Interview["5. Interview Coach<br/>4-Rung Socratic Hints · STAR · 4-Phase Design"]
        Desktop["6. Desktop Automation<br/>Multi-Monitor DPI · Key Shield · Failsafe"]
        UI["7. SEP-1865 MCP Apps<br/>Form Review · Tracker Dashboard · Interview Board"]
    end

    Storage[("~/.applygenie/<br/>profile.json (atomic fsync)<br/>applygenie.db (SQLite v2 + FTS5)<br/>browser_data/ · exports/ · resumes/")]

    Server --> Core
    Scraper --> Profile
    Profile <--> Storage
    Browser <--> Storage
    Tracker <--> Storage
    Server <--> UI
```

---

## 🛠️ Tool Catalog (`82` Tools)

At a glance across all subsystems (`70` model-facing tools + `12` UI/app-only tools — see [docs/tools_reference.md](docs/tools_reference.md) for exact parameter schemas):

- **Deep Job Scraping & Career Discovery (`4`):** `scrape_job_posting`, `batch_scrape_jobs`, `scrape_career_page`, `extract_job_details`
- **Candidate Profile & Resume Ontology (`9`):** `get_user_profile`, `get_user_profile_summary`, `setup_user_profile`, `update_profile_attribute`, `add_work_experience`, `add_education_entry`, `add_project_entry`, `save_portal_custom_answer`, `parse_resume_file`
- **Resume Matching & Pitch Synthesis (`3`):** `import_resume_to_profile`, `match_resume_to_job` *(auto-scrapes URLs)*, `generate_tailored_pitch` *(auto-scrapes URLs)*
- **Stealth Browser, Multi-Tab & DevTools Observability (`19`):** `browser_open`, `browser_navigate`, `browser_get_page_text`, `browser_get_page_screenshot`, `browser_get_accessibility_tree`, `browser_detect_form_fields`, `browser_fill_detected_form`, `browser_advance_wizard_step`, `browser_upload_resume`, `browser_upload_cover_letter`, `browser_submit_form`, `browser_close`, `browser_list_pages`, `browser_new_page`, `browser_select_page`, `browser_close_page`, `browser_list_network_requests`, `browser_list_console_messages`, `browser_handle_dialog`
- **Application Tracker & Funnel Analytics (`13`):** `track_application`, `update_application_progress`, `log_application_stage`, `get_application_timeline`, `add_interview_round_notes`, `get_tracked_applications`, `search_tracked_applications`, `export_applications`, `import_applications_data`, `get_application_analytics`, `delete_application`, `get_weekly_application_velocity`, `get_response_time_analytics`
- **Desktop Automation & Vision (`17`):** `screenshot`, `get_screen_size`, `mouse_click`, `mouse_move`, `mouse_scroll`, `mouse_drag`, `get_mouse_position`, `type_text_input`, `press_keyboard_key`, `list_open_windows`, `focus_app_window`, `minimize_app_window`, `maximize_app_window`, `get_current_window`, `search_windows`, `wait_seconds`, `get_action_history`
- **Mock Interview Engine (`5`):** `start_mock_interview`, `get_coding_hint`, `analyze_behavioral_star_answer`, `advance_system_design_interview`, `generate_interview_scorecard`
- **MCP App UI Entrypoints & App-Only Actions (`12`):** `open_form_review`, `open_tracker_dashboard`, `open_interview_board`, plus 9 `app_*` interactive backend tools.

<details>
<summary><b>Click to expand full parameter-level tool reference across all 7 operational pillars</b></summary>

#### 1. Deep Job Scraping & ATS Extraction Tools (`4`)
| Tool | Purpose |
| :--- | :--- |
| `scrape_job_posting(url, export_format)` | Scrapes Greenhouse, Lever, Workday, Ashby, SmartRecruiters, Taleo, or Schema.org JSON-LD pages over pooled HTTP/2; optional Markdown/JSON/CSV formatting. |
| `batch_scrape_jobs(urls, max_concurrency, export_to_file)` | Concurrent batch scraping with per-domain throttling, retries, and optional JSON export to `EXPORTS_DIR`. |
| `scrape_career_page(url, max_pages, deep_scrape, max_jobs)` | Paginates a company career directory to discover job URLs and optionally deep-scrapes listings. |
| `extract_job_details(html_or_text, source_url)` | Offline structured extraction from raw HTML or pasted job description text. |

#### 2. Candidate Profile & Resume Intelligence (`9`)
| Tool | Purpose |
| :--- | :--- |
| `get_user_profile()` / `get_user_profile_summary()` | Inspects full `~/.applygenie/profile.json` or concise candidate summary. |
| `setup_user_profile(..., confirm_overwrite=False)` | Creates/updates contact & preferences while preserving work history, education, projects, and custom answers unless `confirm_overwrite=True`. |
| `update_profile_attribute(field_name, value)` | Updates a Pydantic-validated field on `UserProfile`. |
| `add_work_experience(...)` / `add_education_entry(...)` / `add_project_entry(...)` | Appends structured timeline entries atomically (`os.fsync` + `os.replace`). |
| `save_portal_custom_answer(question_pattern, answer_text)` | Stores reusable word-boundary-matched portal Q&A responses. |
| `parse_resume_file(filepath)` | Extracts skills (95 canonical keys / 236 aliases), education, chronology, and contact info from PDF (`pypdf`), DOCX (`python-docx`), or TXT. |

#### 3. Resume-to-Job Matching & Pitches (`3`)
| Tool | Purpose |
| :--- | :--- |
| `import_resume_to_profile(filepath_or_text, overwrite)` | Parses resume file or raw text and saves/merges structured fields into profile. |
| `match_resume_to_job(job_description, resume_path_or_text)` | Accepts raw JD text, JSON, or a live `http(s)://` URL (auto-scraped via `JobScraperEngine`) and scores match (`45/30/15/10` weights) with zero empty-JD inflation. |
| `generate_tailored_pitch(job_description, pitch_type, tone, resume_path_or_text)` | Synthesizes `"elevator"`, `"recruiter_dm"`, `"application_note"`, or `"cover_letter"` copy from JD text or live job URL. |

#### 4. Stealth Browser Automation, Multi-Tab & DevTools Observability (`19`)
| Tool | Purpose |
| :--- | :--- |
| `browser_open(url, headless)` / `browser_navigate(url)` / `browser_close()` | Persistent/ephemeral Chromium (with automatic system Chrome/Edge fallback), GPU/canvas/audio cloaking, URL validation (`http(s)://` only), and Challenge Radar status. |
| `browser_get_page_text(max_chars, file_path)` / `browser_get_page_screenshot(full_page, file_path)` / `browser_get_accessibility_tree()` | Context-safe text/JPEG outputs with disk export and Playwright `aria_snapshot()` inspection. |
| `browser_detect_form_fields(include_wizard_state)` / `browser_fill_detected_form(kinetic)` / `browser_advance_wizard_step(timeout)` | Main DOM + open Shadow DOM (`queryDeep`) + iframe traversal, React/Vue setter dispatch, categorical radio intelligence, inline validation recovery, and wizard polling. |
| `browser_upload_resume(filepath)` / `browser_upload_cover_letter(filepath)` / `browser_submit_form(confirm=True)` | Standard `<input type="file">` + Dropzone `DataTransfer` fallback + explicit `confirm=True` submit gate. |
| `browser_list_pages()` / `browser_new_page(url)` / `browser_select_page(page_id)` / `browser_close_page(page_id)` | Full multi-tab lifecycle management (`page_id`). |
| `browser_list_network_requests(limit, resource_type)` / `browser_list_console_messages(limit, level)` / `browser_handle_dialog(action, prompt_text)` | DevTools-parity network response inspection, console log capture, and `alert`/`confirm`/`prompt` handling. |

#### 5. Job Application Tracker & Analytics (`13`)
| Tool | Purpose |
| :--- | :--- |
| `track_application(...)` / `update_application_progress(...)` / `log_application_stage(...)` / `delete_application(...)` | Full application lifecycle in SQLite v2 with stage timelines and strict `rowcount` validation. |
| `add_interview_round_notes(...)` / `get_application_timeline(application_id)` | Structured round notes, ratings (`1..5`), and chronological stage history. |
| `get_tracked_applications(...)` / `search_tracked_applications(query)` | Filtered listing and FTS5 search (handles `C++`, `C#`, and hyphenated queries accurately). |
| `export_applications(...)` / `import_applications_data(...)` | Status/company-filtered JSON or CSV export and duplicate-aware import. |
| `get_application_analytics()` / `get_weekly_application_velocity()` / `get_response_time_analytics()` | Single-batch conversion funnel, 12-week velocity, employer turnaround metrics, and stagnant (`>14d`) detection. |

#### 6. Desktop Control & Vision (`17`)
`screenshot`, `get_screen_size`, `mouse_click`, `mouse_move`, `mouse_scroll`, `mouse_drag` (with mid-drag failsafe polling), `get_mouse_position`, `type_text_input` (human jitter), `press_keyboard_key` (canonical key shield), `list_open_windows`, `focus_app_window`, `minimize_app_window`, `maximize_app_window`, `get_current_window`, `search_windows`, `wait_seconds`, `get_action_history`.

#### 7. Mock Interview Preparation (`5`) & UI Entrypoints (`3` + `9`)
`start_mock_interview` (multi-session IDs, company/difficulty routing), `get_coding_hint` (4-rung Socratic ladder), `analyze_behavioral_star_answer` (STAR + `"I"` vs `"We"` ownership ratio + stateless fallback), `advance_system_design_interview` (4 phases), `generate_interview_scorecard` (validated `1..5` rubric); plus `open_form_review`, `open_tracker_dashboard`, `open_interview_board` and 9 `app_*` interactive handlers.

</details>

---

## ⚙️ Environment Configuration

All runtime settings can be customized via environment variables (zero config required by default):

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `APPLYGENIE_DATA_DIR` | `~/.applygenie` | Overrides local storage root (`profile.json`, `applygenie.db`, `browser_data/`, `exports/`). |
| `APPLYGENIE_BROWSER_HEADLESS` | `false` | Runs Playwright Chromium headlessly when set to `true` / `1`. |
| `APPLYGENIE_BROWSER_CHANNEL` | `""` *(auto)* | Preferred browser channel (`chrome`, `msedge`, or blank for automatic fallback). |
| `APPLYGENIE_BROWSER_TIMEOUT` | `30000` | Default browser launch/navigation timeout in milliseconds. |
| `APPLYGENIE_SCRAPER_TIMEOUT` | `20.0` | HTTP request timeout in seconds for `JobScraperEngine`. |
| `APPLYGENIE_SCRAPER_RETRIES` | `3` | Retry count with exponential backoff on HTTP 429/5xx. |
| `APPLYGENIE_SCRAPER_DELAY` | `0.5` | Per-domain rate-limit delay in seconds. |
| `APPLYGENIE_SCRAPER_CONCURRENCY` | `5` | Max concurrent requests in `batch_scrape_jobs`. |
| `APPLYGENIE_ALLOW_PRIVATE_URLS` | `false` | Explicit opt-in for scraping localhost / private LAN URLs (disabled by default for SSRF defense). |

---

## 🛡️ Safety, Security & Sovereignty

- **Explicit Human-in-the-Loop Submit Gate:** `browser_submit_form` strictly refuses to click Submit unless `confirm=True` is explicitly provided, and `browser_fill_detected_form` surfaces the interactive Form Review UI before submission.
- **SSRF & Scheme Guardrails:** `JobScraperEngine` blocks cloud metadata endpoints (`169.254.169.254`) and loopback/private networks by default (`validate_scrape_url`), while `BrowserEngine` restricts navigation to `http(s)://`.
- **Canonical Key-Combo Shield & Failsafe:** Order-independent combo matching blocks dangerous shortcuts (`alt+f4`, `ctrl+alt+del`, `ctrl+alt+delete`), and moving the cursor to `(0, 0)` immediately halts mouse/drag automation via `FailsafeTriggered` (with negative multi-monitor support).
- **Zero Cloud Telemetry:** All resumes, credentials, SQLite records, and browser sessions remain locally inside `~/.applygenie/`.
- **Trust & Provenance:** [Independent trust record for ApplyGenie](https://mcpindex.ai/server/io-github-eternalcodertanishq3-applygenie-mcp) — screening verdict, registry provenance, and contract drift monitoring.

---

## 🧪 Development, Linting & Testing

```bash
# Clone & install in editable dev mode
git clone https://github.com/Eternalcodertanishq3/applygenie-mcp.git
cd applygenie-mcp
uv pip install -e ".[full,dev]"

# Lint
python -m ruff check src/ tests/

# Run core unit & contract suite
python -m pytest tests/ -v

# Run live scraper, MCP tool, and real browser integration suites
APPLYGENIE_ALLOW_PRIVATE_URLS=1 python -m pytest tests/live_test_scraper.py tests/live_test_mcp.py tests/live_test_browser.py -v
```

See the [Live Testing Guide](docs/live_testing.md) for environment notes and isolation details.

---

## 📚 Documentation

- 🏛️ [System Architecture](docs/architecture.md) — Subsystem architecture and design invariants
- 🛠️ [Complete Tools Reference](docs/tools_reference.md) — Full tool catalog, parameters, and return formats
- 🕷️ [Deep Scraping Guide](docs/deep_scraping_guide.md) — ATS extraction engines, compensation normalization, and SSRF controls
- 🧪 [Live Testing Guide](docs/live_testing.md) — Unit, live HTTP, and live Chrome verification
- 🛡️ [Safety & Guardrails](docs/safety.md) — Failsafes, key shields, and human confirmation model
- 📋 [Changelog](CHANGELOG.md) — Release history (`v0.1.0` -> `v0.4.0`)

---

## 📄 License & Support

Licensed under the **MIT License** — see [LICENSE](LICENSE).  
Built by **Tanishq Mangal** (`tanishkmangal3@gmail.com`).

If ApplyGenie helps automate your job search or inspires your own local-first MCP server, consider giving it a **⭐ Star** on GitHub!
