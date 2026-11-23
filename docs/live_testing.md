# ApplyGenie Live Testing & Verification Guide 🧪

In ApplyGenie, **live verification is mandatory**. While isolated unit tests verify individual functions and edge cases, only end-to-end live testing confirms that the MCP tool router, real HTTP scraper network connections, Playwright headless/headed browser sessions, SQLite FTS5 virtual tables, and resume matching engines operate harmoniously in real-world scenarios.

---

## 🎯 Verification Architecture & Test Suites

The test suite in `tests/` is structured into three tiers:

```mermaid
graph TD
    subgraph Tier1["Tier 1: Unit & Schema Tests"]
        T1["tests/test_scraper.py<br/>tests/test_profile.py<br/>tests/test_tracker.py<br/>tests/test_safety.py<br/>tests/test_interview.py"]
    end

    subgraph Tier2["Tier 2: Production Subsystem Tests"]
        T2["tests/test_profile_tracker_advanced.py<br/>tests/test_browser_production.py<br/>tests/test_anti_detection.py"]
    end

    subgraph Tier3["Tier 3: Live Verification Harnesses"]
        T3A["tests/live_test_scraper.py<br/>(Real ATS HTML parsing & batch execution)"]
        T3B["tests/live_test_browser.py<br/>(Real Playwright sessions & form filling)"]
        T3C["examples/run_live_browser_demo.py<br/>(Visual headed demo on local ATS portal)"]
    end

    Tier1 --> Tier2 --> Tier3
```

---

## 📋 Prerequisites & Environment Setup

### 1. Python Environment
Ensure Python 3.10+ is installed and active in your virtual environment:
```bash
python --version
```

### 2. Install Dependencies
Install all package dependencies including browser automation extras:
```bash
# Install ApplyGenie with full browser support in editable mode
pip install -e ".[full,dev]"

# Install Chromium browser binaries for Playwright
playwright install chromium
```

### 3. Isolated Test Storage (Optional)
To run tests against an isolated temporary data directory rather than modifying your real candidate profile at `~/.applygenie/`:
```bash
# On Windows PowerShell:
$env:APPLYGENIE_DATA_DIR = "$PWD\.test_applygenie"

# On Linux / macOS:
export APPLYGENIE_DATA_DIR="$PWD/.test_applygenie"
```

---

## 🚀 Running Test Suites

### 1. Run Complete Test Suite
Execute the entire test suite with verbose output:
```bash
pytest tests/ -v
```

### 2. Run Scraping Engine Tests
Verify ATS parsers (Greenhouse, Lever, Workday, Ashby, SmartRecruiters, Taleo), salary normalization, rate limiting, and exporters:
```bash
pytest tests/test_scraper.py tests/live_test_scraper.py -v
```

### 3. Run Browser Automation & Anti-Detection Tests
Verify CDP cloaking, Challenge Radar, DOM & Shadow DOM field detection, combobox handlers, and file upload mechanisms:
```bash
pytest tests/test_anti_detection.py tests/test_browser_production.py tests/live_test_browser.py -v
```

### 4. Run Profile, Resume & Tracker Tests
Verify resume parsing, skill ontology matching, career trajectory gaps, SQLite FTS5 search indexing, and funnel conversion analytics:
```bash
pytest tests/test_profile.py tests/test_tracker.py tests/test_profile_tracker_advanced.py -v
```

### 5. Run Mock Interview & Safety Tests
Verify desktop failsafes, mouse corner guardrails, rate limiting, and Socratic hint ladder logic:
```bash
pytest tests/test_safety.py tests/test_interview.py -v
```

---

## 🌐 Live Interactive Demonstrations

### 1. Visual Headed Browser Form Filling Demo
ApplyGenie includes a live visual demonstration script that launches Chromium in **visible mode** (`headless=False`), navigates to a realistic local ATS job portal (`examples/test_job_portal.html`), detects all inputs across tabs and nested frames, autofills candidate data with human typing jitter, uploads a resume, and halts for human-in-the-loop review:

```bash
# Step 1: Populate sample candidate profile
python examples/populate_tanishq_profile.py

# Step 2: Run the live browser automation demo
python examples/run_live_browser_demo.py
```

### 2. Live Job Scraping & Matching Pipeline
Run an end-to-end workflow scraping a live posting, scoring resume alignment, generating a tailored pitch, and logging to the tracker:
```bash
python examples/workflow_end_to_end_job_search.py
```

---

## 🔍 Verification Checklist

Before deploying or submitting changes to ApplyGenie, confirm every item on this checklist passes:

- [ ] **No Mock Illusions**: All critical paths are tested against real DOM structures and real Pydantic validation models.
- [ ] **FastMCP Tool Integrity**: Server starts cleanly with `python -m applygenie.server` without import errors.
- [ ] **Stealth Coherence**: `anti_detection.py` successfully conceals `navigator.webdriver`, preserves `.toString()` native function signatures, and passes basic bot radar checks.
- [ ] **File Upload Verification**: PDF and DOCX uploads properly populate file input locators and trigger change events across iframes.
- [ ] **FTS5 Virtual Table Support**: SQLite database gracefully initializes full-text search indexes with fallback if SQLite was compiled without FTS5.
- [ ] **Safety Corner Failsafe**: Moving the cursor to screen coordinate `(0, 0)` triggers `FailsafeTriggered`.
- [ ] **Human Confirmation Guardrail**: Calling `browser_submit_form()` without `confirm=True` returns an advisory prompt rather than submitting.

---

## 🛠️ Troubleshooting Common Issues

### Issue 1: `Executable doesn't exist at .../playwright/chromium`
- **Cause**: Playwright browser binaries are not installed.
- **Solution**: Run `playwright install chromium`.

### Issue 2: `sqlite3.OperationalError: no such module: fts5`
- **Cause**: The host Python installation uses a SQLite binary built without FTS5 support.
- **Resolution**: ApplyGenie automatically catches this exception during `initialize_database()` and falls back to standard B-Tree indexing.

### Issue 3: `RuntimeError: asyncio.run() cannot be called from a running event loop`
- **Cause**: FastMCP runs inside an active asyncio event loop. Calling synchronous wrappers inside async tools can trigger nested loop errors.
- **Resolution**: Use `await engine.scrape_job(url)` or `nest_asyncio.apply()` as implemented in `engine.py`.

### Issue 4: Windows DPI Scaling Coordinate Shift
- **Cause**: High-DPI Windows displays scale screen coordinates, causing mouse clicks to hit offset positions.
- **Resolution**: ApplyGenie's `mouse.py` automatically normalizes DPI scaling using `ctypes.windll.user32.GetDpiForWindow` / `SetProcessDPIAware`.
