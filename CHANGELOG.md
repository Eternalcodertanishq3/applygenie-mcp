# Changelog

All notable changes to **ApplyGenie MCP** (`applygenie-mcp`) will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [0.4.0] - 2026-12-17

### Tier-1 Hardening, Live URL Matching, DevTools Parity & Interactive MCP Apps

#### Added
* **Interactive SEP-1865 MCP Apps (`src/applygenie/ui/`):** Added three bundled single-file MCP App views (`ui://applygenie/form-review.html`, `ui://applygenie/tracker-dashboard.html`, `ui://applygenie/interview-board.html`) launched via `open_form_review`, `open_tracker_dashboard`, and `open_interview_board` with nine app-only backend tools (`app_*`).
* **MCP Resources & Prompts (`server.py`):** Registered `applygenie://profile`, `applygenie://tracker/analytics`, and `applygenie://logs/recent` resources plus `apply_to_job_pipeline`, `mock_interview_session`, and `resume_gap_review` prompts.
* **Chrome DevTools Browser Parity (`browser/engine.py`, `server.py`):** Added multi-tab management (`browser_list_pages`, `browser_new_page`, `browser_select_page`, `browser_close_page`), observability (`browser_list_network_requests`, `browser_list_console_messages`, `browser_handle_dialog`), JPEG screenshots, `max_chars` / `file_path` outputs, and Playwright `aria_snapshot()` support.
* **Live URL Auto-Scraping & Career Discovery (`server.py`, `scraper/`):** Wired `JobScraperEngine` automatically into `match_resume_to_job` and `generate_tailored_pitch`, registered `scrape_career_page`, enabled HTTP/2 connection pooling (`httpx[http2]`), and added SSRF URL validation (`validate_scrape_url`, `validate_url`) plus configurable `APPLYGENIE_ALLOW_PRIVATE_URLS`.

#### Fixed
* **Browser Launch & Shadow DOM Reliability:** Added Chrome/Edge and ephemeral fallback with bounded timeouts in `_launch_with_fallback`, `APPLYGENIE_DATA_DIR`-aware `browser_data`, Shadow DOM `queryDeep` traversal across form events, validation errors, and drag-and-drop uploads, and removed hardcoded salary defaults.
* **Scraper, Matcher & Profile Bugs:** Fixed `batch_scrape_jobs(..., export_to_file=True)` `TypeError`, `"3 - 5 years"` salary false positives, `WorkdayParser` hostname extraction when JSON-LD company metadata is present, empty-JD matcher score inflation, `setup_user_profile` history preservation, and Pydantic validation in `update_profile_attribute`.
* **Desktop Safety, Tracker & Interview Precision:** Fixed `ctrl+alt+del` / `f4+alt` key-shield bypasses, negative multi-monitor mouse failsafes, mid-drag failsafe polling, async desktop delays, FTS5 `"C++"` query mangling, `export_applications` status/company filters, `rowcount == 0` checks, multi-session + stateless interview handling, strict `1..5` rubric validation, and `ToolError` protocol responses.

---

## [0.3.0] - 2026-11-23

### 🧞‍♂️ 10x Enhancement: Deep Scraping, Resume Ontology, Stealth Browser & FTS5 Tracker

#### Added
* **Deep ATS Job Scraper (`src/applygenie/scraper/`):** Full deterministic parsing engine with native ATS extractors for Greenhouse, Lever, Workday, Ashby, Taleo, and SmartRecruiters, plus generic JSON-LD microdata fallback.
* **Resume Ontology & Intelligence (`src/applygenie/profile/`):** PDF (`pypdf`) and DOCX (`python-docx`) text extraction with a 95-skill / 236-alias technical taxonomy, career chronology detection, and experience gap analysis (`resume_parser.py`).
* **Weighted Job Matcher & Pitch Synthesizer (`matcher.py`):** Calculates multi-variable overlap scores (45/30/15/10 weights) between candidates and job requirements, identifies missing skills, and synthesizes tailored recruiter DMs and cover letters.
* **Enhanced Stealth Browser Automation (`src/applygenie/browser/`):** Dynamic form field detection across Shadow DOM, nested iframes, custom comboboxes, and file uploaders (`form_detector.py`, `form_filler.py`, `file_uploader.py`).
* **Sovereign Application Tracker v2 (`src/applygenie/tracker/`):** Upgraded SQLite schema with FTS5 full-text indexing, funnel conversion metrics, weekly velocity analytics, and timeline logs.
* **Architecture Blueprints & Client Configs:** Comprehensive system documentation (`docs/architecture.md`, `docs/tools_reference.md`) and pre-built MCP client configuration files for Claude Desktop, Cursor, Antigravity, and Windsurf.
* **Automated Test Coverage:** Expanded unit and integration test suite covering all 62 initial tools.

---

## [0.2.0] - 2026-10-20

### 🚀 Major Architectural Enhancements & Intelligence Upgrade

#### Added
* **Deep Iframe Traversal:** `detect_form_fields()` now recursively inspects all `page.frames`, discovering inputs inside embedded job application iframes (Greenhouse `<iframe id="grnhse_iframe">`, Lever, Workday).
* **Open Shadow DOM Traversal:** DOM discovery scripts now recursively traverse `element.shadowRoot`, extracting inputs inside modern web components and custom design systems.
* **Accessibility Tree Snapshot Tool:** Registered `@mcp.tool() def browser_get_accessibility_tree() -> dict`, allowing calling LLMs to inspect full ARIA trees (comboboxes, listboxes, dialogs) that bypass standard HTML inputs.
* **Categorical Radio & Checkbox Intelligence:** Implemented token-based option classification in `form_filler.py`. Correctly handles affirmative/negative options, work authorization categories (e.g. "U.S. Citizen" vs "Require Visa Sponsorship"), and safe checkbox state toggling.
* **Deep CDP & DOM Anti-Detection Cloaking:** Created `src/applygenie/browser/anti_detection.py` featuring prototype-level `navigator.webdriver` concealment (`false` boolean), native code `.toString()` spoofing across all hooked functions, scrubbing of `$cdc_` and `$chrome_asyncScriptInfo` artifacts, structured `window.chrome` runtime (`OnInstalledReason`, `PlatformArch`, `csi`, `loadTimes`), authentic `PluginArray` and `MimeTypeArray` prototype instances (`Array.isArray === false`), and notification permissions reconciliation.
* **Hardware & WebGL Coherence with Extension Spoofing:** Configured deterministic GPU renderer spoofing (e.g. `Google Inc. (NVIDIA)` / `ANGLE Direct3D11 NVIDIA GeForce RTX 3080`) with `WEBGL_debug_renderer_info` extension interception, synchronized with `hardwareConcurrency` (8), `deviceMemory` (8GB), and aligned language headers.
* **Deterministic Canvas & Audio Fingerprint Protection:** Built deterministic, seed-based pixel and audio sample hashing for `CanvasRenderingContext2D.prototype.getImageData` and `AudioBuffer.prototype.getChannelData`, eliminating SwiftShader flags without triggering erratic noise detectors.
* **Biometric Kinetic Motion Engine:** Implemented Fitts's Law cubic Bézier trajectory generation (`generate_bezier_curve`, `human_mouse_move`, `human_click`) with continuous cursor tracking, pre-settling micro-overshoot, and realistic keystroke dynamics (`human_type`) featuring variable dwell/flight jitter and resilient unicode/currency symbol fallback (`₹`, symbols, emojis), while preserving fast direct Playwright execution.
* **Iframe-Aware Kinetic Interactions:** Enhanced `human_click`, `human_mouse_move`, and `human_type` with automatic `Frame` -> parent `Page` resolution, allowing seamless biometric interaction inside embedded job portal iframes.
* **Challenge Radar & Auto-Wait:** Implemented automated detection and polling for Cloudflare Turnstile (`challenges.cloudflare.com`, `.cf-turnstile`), Google reCAPTCHA, hCaptcha, DataDome, and AWS WAF, returning structured `ChallengeStatus` reports and auto-clearing background verifications.
* **Seamless Backwards Compatibility Facade:** Retained `src/applygenie/browser/stealth.py` as an alias layer re-exporting all anti-detection symbols, ensuring 100% backwards compatibility with existing callers and tests.
* **Kinetic Form Filling Option:** Added `kinetic: bool = False` parameter to `browser_fill_detected_form` and `fill_form_fields`, allowing LLM agents to select human-like biometric typing and clicking when applying on aggressive anti-bot job portals.
* **Pre-Navigation Anti-Bot Stealth:** Injected stealth scripts via `context.add_init_script()` on browser creation *before* navigation starts, bypassing Cloudflare Turnstile and DataDome detection flags on initial load.
* **Registered Missing MCP Tools:** Added `@mcp.tool()` wrappers for `delete_application(application_id: int)` and `get_weekly_application_velocity()`.
* **Dynamic Latest Experience Property:** Added `@property def latest_experience` on `UserProfile` to dynamically resolve active positions (`end_date is None` or `"Present"`).
* **Comprehensive Test Suite Expansion:** Expanded automated test suite to 62 passing tests with 0 warnings, including live headless Chromium DOM/prototype evaluation in `tests/test_anti_detection.py`.

#### Fixed
* **Desktop Screenshot Indentation Trap:** Fixed a critical indentation bug in `src/applygenie/core/screenshot.py` where downscaling, JPEG encoding, and return statements were indented under `except Exception as e:`, causing `capture_screenshot()` to return `None` on active displays.
* **FastMCP `MCPImage` Serialization Crash:** Fixed `browser_get_page_screenshot()` passing raw base64 `str` to `MCPImage`, which triggered `TypeError: a bytes-like object is required, not 'str'`. Now decodes bytes before packaging.
* **Catastrophic Custom Answer Keyword Collisions:** Rewrote custom question matching in `form_filler.py` using word-boundary regexes (`\bword\b`), preventing short tokens (e.g., `"you"`, `"work"`) from corrupting open-ended questions like *"How did you hear about us?"*.
* **Discarded Resume Filepath:** Fixed `browser_upload_resume()` in `server.py` discarding the `filepath` argument and failing when `profile.default_resume_path` was unset.
* **Keyboard Key Alias `ord()` Crash:** Added explicit mappings for `"esc"`, `"del"`, `"caps_lock"`, `"win"`, and `"windows"`. Replaced unhandled multi-character `KeyCode.from_char()` crashes with a descriptive `ValueError`.
* **System Design State Machine Loop:** Fixed phase index clamping in `src/applygenie/interview/system_design.py` so the interview advances into the debrief phase, and recorded candidate architecture proposals in `self.candidate_proposals`.
* **Resume & Cover Letter Iframe Uploads:** Enhanced file uploaders to discover and upload documents to hidden or iframe-embedded file inputs.

#### Performance & Optimization
* **Non-Blocking FastMCP Event Loop:** Converted `wait_seconds` and safety rate-limiters from blocking `time.sleep()` to non-blocking `asyncio.sleep()`, preventing concurrent tool call freezes.
* **Cached Database DDL:** Optimized SQLite initialization in `database.py` with an `_initialized` cache flag, eliminating redundant `CREATE TABLE` and index checks on every CRUD operation.
* **Atomic Profile Writes:** Rewrote `save_profile()` to write JSON to a temporary file via `tempfile.NamedTemporaryFile` with `fsync` before performing an atomic `os.replace`, eliminating file corruption risks on sudden shutdown.
* **Deprecated Library Call Modernization:** Replaced deprecated `mss.mss()` calls with `getattr(mss, "MSS", mss.mss)()`.

---

## [0.1.3] - 2026-09-19

### Added
* Integration with FastMCP 2.0 protocol specifications.
* Socratic coding hint ladders with 4 progressive hint levels.
* Behavioral interview STAR coaching analyzing candidate ownership framing.

### Changed
* Refactored application tracker to use local SQLite database with normalized schema.
* Updated default user agent configurations.

---

## [0.1.0] - 2026-09-14

### Initial Release
* **Desktop Automation:** Native screenshots, mouse movement, click/drag, human-like typing jitter, and Windows window management.
* **Browser Automation:** Headless/headful Chromium navigation, basic DOM input detection, and form filling.
* **User Profile:** JSON profile management for education, experience, skills, and work authorization.
* **Application Tracker:** Basic application logging and status progression tracking.
* **Mock Interviews:** Initial 8-question technical and behavioral interview simulation.
