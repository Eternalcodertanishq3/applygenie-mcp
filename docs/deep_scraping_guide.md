# ApplyGenie Deep Job Scraping & ATS Extraction Engine 🕷️

ApplyGenie includes a high-performance, asynchronous job scraping and extraction engine located in `src/applygenie/scraper/`. It deeply parses job postings from major Applicant Tracking Systems (ATS) and generic career pages into structured Pydantic models with automated compensation normalization, skill taxonomy clustering, and multi-format exports (Markdown, JSON, CSV).

---

## 🎯 Key Capabilities

1. **Multi-ATS Deep Parsing**: Purpose-built parsers for **Greenhouse**, **Lever**, **Workday**, **Ashby**, **SmartRecruiters**, **Taleo**, and an adaptive **Generic Web Parser** (with Schema.org JSON-LD support).
2. **Comprehensive Field Extraction**:
   - Job title, hiring organization, department, and team.
   - Structured location (`city`, `state`, `country`) and normalized remote policy (`REMOTE`, `HYBRID`, `ON_SITE`, `UNKNOWN`).
   - Standardized compensation parsing (minimum, maximum, currency, payment frequency).
   - Technical skill extraction powered by ApplyGenie's 100+ skill ontology.
   - Responsibilities, minimum/preferred qualifications, benefits, and application deadlines.
3. **Resilient Network Layer**:
   - Asynchronous HTTP/2 via `httpx.AsyncClient` with connection pooling.
   - Per-domain rate limiting and jittered delays to prevent server throttling.
   - Exponential backoff retry on HTTP 429 (Too Many Requests) and 5xx server errors.
   - Concurrency semaphore control for large batch scrape tasks.
4. **Multi-Format Export Pipeline**:
   - Human-readable individual Markdown reports and batch comparison tables.
   - Machine-readable normalized JSON serialization.
   - Tabular CSV exports formatted for spreadsheet analysis.

---

## 🏢 Supported ATS Platforms & Parsing Strategies

ApplyGenie dynamically detects the ATS platform using URL domain heuristics, meta tags, and DOM markers:

| ATS Platform | Target Domains / Patterns | Extraction Strategy | Key Extracted Fields |
| :--- | :--- | :--- | :--- |
| **Greenhouse** | `boards.greenhouse.io`, `job-boards.greenhouse.io` | Parses Schema.org `JobPosting` JSON-LD script blocks, `div#content`, `.app-title`, `.location`, and qualification bullet points. | Title, Company, Location, Remote Policy, Department, Skills, Requirements, Compensation |
| **Lever** | `jobs.lever.co` | Inspects `.posting-headline`, `.posting-categories`, `.section-wrapper`, and `.posting-requirements`. | Title, Company, Team, Work Type, Location, Description, Requirements |
| **Workday** | `*.myworkdayjobs.com`, `wd1.myworkday.com` | Parses Workday SPA DOM structures, `[data-automation-id='jobPostingDescription']`, and requisition metadata. | Title, Requisition ID, Location, Remote Status, Responsibilities, Qualifications |
| **Ashby** | `jobs.ashbyhq.com` | Extracts embedded JSON data payloads from `#__NEXT_DATA__` and parses structured job blocks. | Title, Department, Employment Type, Compensation Band, Location, Skills |
| **SmartRecruiters** | `jobs.smartrecruiters.com` | Parses `.job-title`, `.job-detail`, `section.job-sections`, and company profiles. | Title, Company, Department, Experience Level, Job Description, Qualifications |
| **Taleo** | `*.taleo.net` | Traverses Oracle Taleo table structures, requisition details, and structured requirements. | Title, Organization, Requisition Number, Location, Job Function, Requirements |
| **Generic Web** | Any company careers page or direct posting URL | Extracts Schema.org `JobPosting` JSON-LD, OpenGraph tags, semantic HTML5 tags (`<main>`, `<article>`), and regex heuristics for salary/skills. | Title, Company, Clean Text, Inferred Salary, Skills, Requirements |

---

## 📊 Structured Data Models (`models.py`)

All scraping operations produce strongly typed Pydantic v2 models:

### `JobPosting`
```python
class JobPosting(BaseModel):
    id: str                                  # Deterministic 16-character SHA256 hash
    url: str                                 # Source posting URL
    title: str                               # Job title
    company: str                             # Company name
    department: str | None = None            # Department (e.g. "Core Infrastructure")
    team: str | None = None                  # Team (e.g. "Data Platform")
    location: JobLocation                    # Structured location details
    employment_type: EmploymentType          # FULL_TIME, PART_TIME, CONTRACT, INTERNSHIP
    description_raw: str                     # Raw HTML content
    description_clean: str                   # Cleaned markdown / text content
    company_overview: str | None = None      # About the company
    requirements: list[str]                  # Required qualifications
    responsibilities: list[str]              # Core job duties
    skills: list[str]                        # Identified technical skills
    benefits: list[str]                      # Perks and benefits
    salary: SalaryInfo | None = None         # Structured compensation
    application_url: str | None = None       # Direct link to apply
    deadline: str | None = None              # Application deadline if specified
    posted_date: str | None = None           # Date posted
    source_ats: str                          # greenhouse, lever, workday, ashby, etc.
    raw_metadata: dict[str, Any]             # Full metadata dictionary
    scraped_at: datetime                     # UTC timestamp
```

### `JobLocation`
```python
class JobLocation(BaseModel):
    city: str | None = None
    state: str | None = None
    country: str | None = None
    raw_location: str | None = None
    remote_policy: RemotePolicy = RemotePolicy.UNKNOWN
    # RemotePolicy: REMOTE, HYBRID, ON_SITE, UNKNOWN
```

### `SalaryInfo`
```python
class SalaryInfo(BaseModel):
    min_amount: float | None = None
    max_amount: float | None = None
    currency: str = "USD"
    period: str = "yearly"  # "yearly", "monthly", "hourly", "weekly"
    raw_text: str | None = None
```

---

## 🛠️ MCP Tools for Job Scraping

ApplyGenie exposes four specialized MCP tools for scraping:

### 1. `scrape_job_posting(url)`
Scrapes a single job posting by URL and returns the complete structured `JobPosting` object.
- **Client Prompt Example**:
  > "Please scrape this job listing: https://boards.greenhouse.io/stripe/jobs/5239401"

### 2. `batch_scrape_jobs(urls, max_concurrency=5, export_to_file=False)`
Concurrently scrapes a list of job URLs with rate limiting and returns a structured batch summary including success/failure metrics, individual postings, and optional JSON file export to `~/.applygenie/exports/`.
- **Client Prompt Example**:
  > "Batch scrape these three postings and summarize their key requirements: [url1, url2, url3]"

### 3. `extract_job_details(html_or_text, url)`
Extracts structured job posting details from raw HTML or pasted text without making an external HTTP network call.
- **Client Prompt Example**:
  > "Extract the skills and requirements from this job description text: [pasted text]"

### 4. `scrape_career_page(url, max_pages=3)`
Discovers job links from a company career portal or search results page, traversing pagination up to `max_pages`.
- **Client Prompt Example**:
  > "Scan the career directory at https://jobs.ashbyhq.com/example and list all active software engineering roles."

---

## 🐍 Python API Usage Examples

You can use the scraper engine directly in Python scripts:

### Single Job Scraping
```python
import asyncio
from applygenie.scraper.engine import scrape_job_posting
from applygenie.scraper.exporter import export_to_markdown

async def main():
    job = await scrape_job_posting("https://boards.greenhouse.io/canonical/jobs/123456")
    
    print(f"Title: {job.title}")
    print(f"Company: {job.company}")
    print(f"Location: {job.location.display_location}")
    print(f"Skills: {', '.join(job.skills)}")
    if job.salary:
        print(f"Salary: {job.salary.formatted}")

    # Generate Markdown report
    md_report = export_to_markdown(job)
    print(md_report)

asyncio.run(main())
```

### Batch Scraping & CSV Export
```python
import asyncio
from applygenie.scraper.engine import batch_scrape_jobs
from applygenie.scraper.exporter import export_to_csv, export_batch_to_markdown

urls = [
    "https://jobs.lever.co/netflix/1111-2222",
    "https://boards.greenhouse.io/figma/jobs/333344",
    "https://jobs.ashbyhq.com/linear/555566",
]

async def run_batch():
    result = await batch_scrape_jobs(urls, max_concurrency=3)
    print(f"Scraped {result.successful}/{result.total} jobs in {result.duration_seconds}s")

    # Export to CSV
    csv_data = export_to_csv(result.jobs, filepath="exports/batch_jobs.csv")
    print(f"Saved CSV export with {len(result.jobs)} listings.")

asyncio.run(run_batch())
```

---

## ⚙️ Configuration & Environment Variables

The scraper behavior can be tuned via environment variables or in `applygenie/config.py`:

| Variable | Default | Description |
| :--- | :--- | :--- |
| `APPLYGENIE_SCRAPER_TIMEOUT` | `20.0` | Network request timeout in seconds. |
| `APPLYGENIE_SCRAPER_RETRIES` | `3` | Maximum number of retry attempts for failed requests. |
| `APPLYGENIE_SCRAPER_DELAY` | `0.5` | Minimum delay in seconds between requests to the same domain. |
| `APPLYGENIE_SCRAPER_CONCURRENCY` | `5` | Maximum concurrent requests during batch scraping. |
| `APPLYGENIE_DATA_DIR` | `~/.applygenie` | Base directory for exports and database storage. |
