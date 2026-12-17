# ApplyGenie MCP System Architecture 🧞‍♂️

ApplyGenie is a production-grade [Model Context Protocol (MCP)](https://modelcontextprotocol.io) server engineered to automate the end-to-end software job application lifecycle. It bridges the gap between **autonomous job discovery & deep scraping**, **candidate profile & resume ontology mapping**, **resume-to-job matching & tailored pitch generation**, **stealth anti-detection browser form filling**, **local application tracking with conversion analytics**, and **Socratic mock interview coaching**.

---

## 🏛️ High-Level System Architecture

ApplyGenie operates locally on the user's host machine as an MCP stdio server communicating with MCP host clients (Claude Desktop, Cursor, Antigravity, Windsurf, VS Code). All persistent data (profiles, resumes, SQLite application database, safety audit logs, and export artifacts) remains strictly sovereign on the user's local disk at `~/.applygenie/`.

```mermaid
graph TD
    subgraph Host["MCP Client Layer"]
        Claude["Claude Desktop"]
        Cursor["Cursor IDE"]
        Windsurf["Windsurf"]
        Antigravity["Antigravity / Gemini"]
    end

    subgraph Server["ApplyGenie FastMCP Server (src/applygenie/server.py)"]
        Router["FastMCP Tool Router & Schema Validator"]
        SafetyEngine["Safety Guardrails & Action Auditor"]
    end

    subgraph Pillars["Core Operational Pillars"]
        P1["1. Desktop Control & Vision<br/>(mss, pywinauto, pynput)"]
        P2["2. Profile & Resume Intelligence<br/>(Ontology, PDF/DOCX Parser, Trajectory)"]
        P3["3. Deep Job Scraping Engine<br/>(ATS Parsers: Greenhouse, Lever, Workday...)"]
        P4["4. Resume-to-Job Matching<br/>(Gap Analysis, Cover Letter & Pitches)"]
        P5["5. Stealth Browser & Form Autofill<br/>(Playwright, CDP Cloaking, Kinetic Biometrics)"]
        P6["6. Application Tracker & Analytics<br/>(SQLite v2, FTS5 Search, Velocity, Funnel)"]
        P7["7. Mock Interview Preparation<br/>(Socratic Ladder, STAR Analysis, System Design)"]
    end

    subgraph Storage["Local Sovereign Data Store (~/.applygenie/)"]
        ProfileJSON["profile.json<br/>(Atomic JSON Schema)"]
        SQLiteDB["applygenie.db<br/>(FTS5, Timeline, Interview Notes)"]
        ResumesDir["resumes/<br/>(PDF / DOCX Target Files)"]
        AuditLogs["logs/<br/>(Safety Audit Trails)"]
        ExportsDir["exports/<br/>(Markdown, JSON, CSV Reports)"]
    end

    Host <-->|JSON-RPC via Stdio| Server
    Server --> Router
    Router --> SafetyEngine
    SafetyEngine --> Pillars

    P2 <--> ProfileJSON
    P2 <--> ResumesDir
    P3 --> ExportsDir
    P4 <--> P2
    P4 <--> P3
    P5 <--> P2
    P5 --> P6
    P6 <--> SQLiteDB
    SafetyEngine --> AuditLogs
```

---

## 🔄 End-to-End Operational Pipeline

The standard job hunting and application workflow follows an integrated six-stage lifecycle:

```mermaid
sequenceDiagram
    autonumber
    actor User as Candidate / User
    participant LLM as MCP Client (Claude / Cursor)
    participant Server as ApplyGenie FastMCP
    participant Scraper as Deep Scraping Engine
    participant Profile as Profile & Matcher
    participant Browser as Stealth Playwright Engine
    participant Tracker as SQLite Tracker & Analytics

    User->>LLM: "Find and analyze the Senior Backend Engineer role at Stripe"
    LLM->>Server: scrape_job_posting(url)
    Server->>Scraper: Fetch HTML & Parse ATS (Greenhouse/Workday/Lever/etc.)
    Scraper-->>Server: Structured JobPosting (Pydantic model)
    Server-->>LLM: Normalized Job Data (Requirements, Skills, Salary, Benefits)

    LLM->>Server: match_resume_to_job(job_url or job_data)
    Server->>Profile: Compare Candidate Ontology vs Job Requirements
    Profile-->>Server: MatchResult (Overlap %, Missing Skills, Experience Gap)
    Server-->>LLM: Match Scorecard & Recommendations

    opt Generate Tailored Assets
        LLM->>Server: generate_tailored_pitch(pitch_type="recruiter_dm")
        Server->>Profile: Build customized pitch / cover letter
        Profile-->>Server: Formatted Pitch Text
        Server-->>LLM: Display Tailored Pitch to User
    end

    User->>LLM: "Fill out the job application on the portal"
    LLM->>Server: browser_open(url) & browser_detect_form_fields()
    Server->>Browser: Launch Chromium with CDP Cloaking & Analyze DOM/Shadow DOM
    Browser-->>Server: Detected Fields (Labels, Types, Selectors, Iframes, Comboboxes)
    Server-->>LLM: Form Fields Summary

    LLM->>Server: browser_fill_detected_form(kinetic=True)
    Server->>Browser: Map Candidate Profile, dispatch cubic Bézier clicks & human jitter typing
    Browser-->>Server: Form Fill Report (95% populated)
    Server-->>LLM: Status: Awaiting Human Verification

    LLM->>Server: browser_get_page_screenshot()
    Server->>Browser: Capture viewport JPEG
    Browser-->>Server: Base64 Screenshot
    Server-->>LLM: Render visual screenshot in chat

    User->>LLM: "Looks perfect, submit the form!"
    LLM->>Server: browser_submit_form(confirm=True)
    Server->>Browser: Dispatch submit click & verify success message
    Browser-->>Server: Submission Confirmed

    LLM->>Server: track_application(company="Stripe", role="Senior Backend Engineer", status="applied")
    Server->>Tracker: Insert application, log stage in timeline, index in FTS5
    Tracker-->>Server: Application ID #42
    Server-->>LLM: Application logged with timeline tracking
```

---

## 🧩 Subsystem Architecture

### 1. Deep Scraping & ATS Extraction Subsystem (`src/applygenie/scraper/`)

The scraping subsystem is engineered for high throughput, data completeness, and resilience against bot mitigation:
- **Engine (`engine.py`)**: Asynchronous HTTP client using `httpx.AsyncClient` with connection pooling, automated per-domain rate limiting (`_throttle_domain`), exponential backoff retry on HTTP 429 / 5xx responses, and concurrency semaphore control.
- **ATS Parsers (`parsers.py`)**: Specialized heuristic and DOM parsers for the primary applicant tracking systems:
  - **Greenhouse**: Parses embedded JSON-LD, `div#content`, qualification headers, and structured metadata.
  - **Lever**: Parses `.posting-headline`, `.posting-requirements`, `.section-wrapper`, and team metadata.
  - **Workday**: Parses dynamic Workday single-page application markup, job posting descriptions, and requisition IDs.
  - **Ashby**: Extracts embedded JSON data payloads (`__NEXT_DATA__`) and clean Markdown requirements.
  - **SmartRecruiters**: Extracts company sections, role descriptions, and requirements.
  - **Taleo**: Extracts Oracle Taleo enterprise tabular fields and job criteria.
  - **Generic Web Parser**: Universal fallback parser inspecting Schema.org `JobPosting` JSON-LD, OpenGraph tags, semantic HTML5 tags (`<main>`, `<article>`), and regular expression heuristic extraction for salaries, employment types, and remote work policies.
- **Data Models (`models.py`)**: Pydantic v2 models including `JobPosting`, `JobLocation`, `SalaryInfo`, `EmploymentType`, `RemotePolicy`, `ScrapeBatchResult`, and `CareerListingsResult`.
- **Exporters (`exporter.py`)**: Formats scraped jobs into structured Markdown reports, serialized JSON strings, and tabular CSV files.

### 2. Candidate Profile & Resume Intelligence (`src/applygenie/profile/`)

The profile subsystem maintains a unified, extensible schema for candidate career data:
- **Schema (`schema.py`)**: Pydantic v2 schemas defining `UserProfile`, `Experience`, `Education`, `Project`, `Certification`, `Language`, `Location`, `SalaryRange`, `ParsedResume`, `CareerTrajectory`, `ChronologyGap`, and `SkillCategory`.
- **Advanced Resume Parsing (`resume_parser.py`)**:
  - Text extraction from PDF (`pypdf`) and DOCX (`python-docx`).
  - Semantic section extraction (Summary, Experience, Education, Projects, Skills, Certifications).
  - Skill Ontology Mapping: 95 canonical software engineering skills (236 aliases) organized across 7 categories (`languages`, `frameworks`, `databases`, `cloud_devops`, `ai_ml`, `testing_tools`, `methodologies`) with synonym alias resolution.
  - Experience chronology analyzer: Computes total years of experience (merging overlapping intervals), average tenure, promotion progression, and employment gaps (> 3 months).
  - Impact metric extraction: Detects quantified achievements (e.g., "reduced latency by 45%", "managed $2M budget").
- **Profile Manager (`manager.py`)**: Handles atomic JSON reads and writes to `~/.applygenie/profile.json` using temporary file staging to prevent file corruption during power interruptions or concurrent edits.

### 3. Resume-to-Job Matching & Pitch Engine (`src/applygenie/profile/matcher.py`)

A specialized scoring and generative engine that compares candidate credentials against scraped job requirements (including automatic live URL scraping via `JobScraperEngine`):
- **Weighted Multi-Factor Scoring**:
  - **Skill Overlap Score (45% weight)**: Compares required job skills against candidate's profile skills, projects, and experiences using canonical ontology mapping.
  - **Experience & Seniority Score (30% weight)**: Compares candidate years of experience against job requirements and detects seniority keywords (Junior, Mid, Senior, Staff, Principal).
  - **Role & Title Alignment Score (15% weight)**: Evaluates semantic alignment between past job titles and target role.
  - **Education Criteria Score (10% weight)**: Evaluates degree level requirements (Bachelors, Masters, PhD).
- **Gap Analysis & Recommendations**: Identifies exact missing keywords, strengths to emphasize, and actionable suggestions to maximize interview callback probability.
- **Customized Cover Letter Generator**: Generates professional, enthusiastic, or concise cover letters highlighting matching skills and recent achievements.
- **Tailored Pitch Generator**: Synthesizes 30-second elevator pitches, LinkedIn recruiter direct messages, and concise job application notes.

### 4. Anti-Detection Stealth Browser Automation (`src/applygenie/browser/`)

The browser automation subsystem is engineered to execute human-indistinguishable interactions across modern web portals:
- **Stealth & Init-Script Cloaking (`anti_detection.py`)**:
  - Spoofs `navigator.webdriver` with native function wrappers (`markAsNative`).
  - Cleans internal Playwright and automation artifacts (`$cdc_`, `$wdc_`).
  - Reconstructs authentic `window.chrome` runtime and plugin arrays (`PluginArray`, `MimeTypeArray`).
  - WebGL Hardware Profile coherence: Injects realistic unmasked vendor/renderer strings (NVIDIA GeForce RTX 3080, Intel Iris Xe, Apple M2 Pro).
  - Deterministic Canvas and Audio Fingerprint seeding: Avoids erratic noise while preventing bot classification.
  - Challenge Radar: Automatically detects and monitors Cloudflare Turnstile, Cloudflare Interstitials ("Just a moment..."), Google reCAPTCHA, hCaptcha, DataDome, AWS WAF, Akamai, and PerimeterX.
- **Biometric Kinetic Motion**:
  - Simulates natural mouse movements using cubic Bézier curves and Fitts's Law velocity profiles with realistic micro-overshoots.
  - Simulates human keyboard typing with randomized inter-keystroke intervals (±30% jitter) and unicode fallback.
- **Form Detector (`form_detector.py`)**:
  - Traverses standard DOM elements, open Shadow DOM roots, and nested iframes (recursive cross-frame inspection).
  - Detects modern custom UI components: React-Select, Radix Select, Material-UI, and ARIA comboboxes/listboxes.
  - Tracks multi-step application wizards (`WizardState`) and detects Next/Back/Submit buttons.
- **Form Filler (`form_filler.py`)**:
  - Maps detected fields against candidate profile attributes, custom question answer banks, and semantic fallbacks.
  - Dispatches native DOM events (`input`, `change`, `blur`) to ensure modern reactive frameworks (React, Angular, Vue) register state changes.
- **File Uploader (`file_uploader.py`)**:
  - Supports standard file inputs, hidden/stylized inputs, and HTML5 drag-and-drop zones via base64 `DataTransfer` synthesis.
  - Enforces pre-upload file validation (existence, file format, max 10MB limit) and post-upload verification.

### 5. Application Tracker & Analytics Subsystem (`src/applygenie/tracker/`)

A local SQLite-backed operational database for tracking all job applications:
- **Database Engine (`database.py`)**:
  - SQLite v2 schema with WAL (Write-Ahead Logging) mode and connection pooling.
  - **FTS5 Virtual Table (`applications_fts`)**: Full-text search across company names, job titles, portals, locations, salary ranges, and free-form notes with automatic insert/update/delete synchronization triggers.
  - **Timeline History (`application_timeline`)**: Tracks every status transition (applied -> screening -> interview -> offer -> accepted) with timestamps and change originators.
  - **Interview Notes (`interview_notes`)**: Stores detailed logs per interview round (interviewer names, feedback ratings, questions asked, and follow-up tasks).
- **Analytics & Funnel Metrics (`analytics.py`)**:
  - Conversion rates across each funnel stage (Applied -> Screening -> Interview -> Offer).
  - Weekly application velocity and week-over-week trends.
  - Response time metrics: Average and median days to first response, time to interview, time to offer, and detection of stagnant applications (> 14 days without update).
- **Import / Export Utilities (`models.py`)**: Full database export and import in JSON or CSV formats.

### 6. Mock Interview Preparation Subsystem (`src/applygenie/interview/`)

An interactive interview simulation engine designed to prepare candidates for company-specific interview loops:
- **Coding Interview Engine (`coding.py`, `question_bank.py`)**:
  - 4-Rung Socratic Hint Ladder: Advances hints incrementally (Conceptual -> Algorithmic Approach -> Data Structure Guidance -> Partial Code Snippet) without prematurely revealing solutions.
- **Behavioral STAR Coaching (`behavioral.py`)**:
  - Evaluates responses against the STAR framework (Situation, Task, Action, Result).
  - Computes the critical **"I" vs "We" Ownership Ratio**: Flags candidate answers that over-emphasize team accomplishments without demonstrating individual contribution.
- **System Design Engine (`system_design.py`)**:
  - 4-Phase Architectural State Machine: Guides the session sequentially through (1) Requirements & Scope, (2) High-Level Architecture, (3) Deep Dive & Component Design, (4) Scale, Bottlenecks & Failure Modes.
- **Feedback & Scorecards (`feedback.py`)**:
  - Produces standardized 1-5 rubrics across Problem Solving, Code Quality, System Architecture, Communication, and Behavioral Ownership with clear hiring recommendations.

---

## 🛡️ Security, Privacy & Local Sovereignty Architecture

ApplyGenie adheres to uncompromising principles of data sovereignty and human agency:

| Security Vector | Implementation Mechanism |
| :--- | :--- |
| **Data Isolation** | All personal profiles, resume files, SQLite records, and audit logs are stored strictly under `~/.applygenie/`. Zero cloud telemetry or external third-party sync. |
| **Human-in-the-Loop** | Form submission (`browser_submit_form`) requires explicit `confirm=True`. By default, the agent fills the inputs, captures a visual screenshot, and pauses for human approval. |
| **Corner Failsafe** | Moving the mouse cursor to the top-left screen corner `(0, 0)` triggers an immediate, uncatchable `FailsafeTriggered` exception, aborting all automation instantly. |
| **Rate Limiting** | Strict maximum of 30 actions per minute with randomized inter-action delays (minimum 0.5s) to prevent runaway execution loops. |
| **Key Combo Shield** | Destructive OS hotkeys (`alt+f4`, `ctrl+alt+delete`) are blocked at the driver level. |
| **Input Validation** | All MCP tool arguments undergo strict Pydantic schema validation before triggering any local subsystem logic. |
