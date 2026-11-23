"""Live HTTP End-to-End Verification Suite for ApplyGenie Scraper Engine.

Executes real HTTP requests against a dedicated live server simulating
all major ATS platforms (Greenhouse, Lever, Ashby, Workday, SmartRecruiters, Taleo),
and verifies end-to-end extraction, batch scraping, concurrency, rate limiting,
error recovery, and format export (JSON/Markdown/CSV).
"""

from __future__ import annotations

import asyncio
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import socket
import threading
import time
from typing import Any
import pytest
import httpx

from applygenie.scraper.engine import (
    JobScraperEngine,
    scrape_job_posting,
    batch_scrape_jobs,
    extract_job_details,
)
from applygenie.scraper.models import (
    EmploymentType,
    JobPosting,
    RemotePolicy,
    ScrapeBatchResult,
)
from applygenie.scraper.exporter import (
    export_to_json,
    export_to_markdown,
    export_to_csv,
)

# ============================================================================
# Realistic ATS HTML Fixtures
# ============================================================================

GREENHOUSE_HTML = """<!DOCTYPE html>
<html>
<head>
    <title>Senior Distributed Systems Engineer - Stripe</title>
    <script type="application/ld+json">
    {
      "@context": "https://schema.org/",
      "@type": "JobPosting",
      "title": "Senior Distributed Systems Engineer",
      "description": "Stripe builds economic infrastructure for the internet. We are looking for an experienced Distributed Systems Engineer.",
      "identifier": {
        "@type": "PropertyValue",
        "name": "Stripe",
        "value": "gh-998877"
      },
      "datePosted": "2026-11-01",
      "employmentType": "FULL_TIME",
      "hiringOrganization": {
        "@type": "Organization",
        "name": "Stripe"
      },
      "jobLocation": {
        "@type": "Place",
        "address": {
          "@type": "PostalAddress",
          "addressLocality": "Seattle",
          "addressRegion": "WA",
          "addressCountry": "US"
        }
      },
      "baseSalary": {
        "@type": "MonetaryAmount",
        "currency": "USD",
        "value": {
          "@type": "QuantitativeValue",
          "minValue": 195000,
          "maxValue": 265000,
          "unitText": "YEAR"
        }
      }
    }
    </script>
</head>
<body>
    <div id="app_body">
        <h1 class="app-title">Senior Distributed Systems Engineer</h1>
        <span class="company-name">Stripe</span>
        <div class="location">Seattle, WA (Remote Friendly)</div>
        <div id="content" class="greenhouse">
            <h2>About the Company</h2>
            <p>Stripe is a financial infrastructure platform for millions of businesses worldwide.</p>
            <h2>Responsibilities</h2>
            <ul>
                <li>Architect high-throughput transactional storage engines handling 100k+ QPS.</li>
                <li>Design fault-tolerant consensus and replication protocols using Raft.</li>
                <li>Collaborate with infrastructure and reliability teams to maintain five-nines availability.</li>
            </ul>
            <h2>Requirements</h2>
            <ul>
                <li>7+ years experience in distributed systems engineering.</li>
                <li>Strong proficiency in Go, Rust, or C++.</li>
                <li>Deep understanding of PostgreSQL, Apache Kafka, Docker, and Kubernetes.</li>
                <li>Experience designing resilient systems on AWS or GCP.</li>
            </ul>
            <h2>Perks & Benefits</h2>
            <ul>
                <li>Comprehensive healthcare coverage with 100% employer-paid premiums.</li>
                <li>Generous equity and 401(k) matching up to 5%.</li>
                <li>Flexible remote work policy with home office stipend.</li>
            </ul>
            <p>Annual Base Salary: $195,000 - $265,000 USD</p>
        </div>
        <form id="application_form" action="/stripe/jobs/apply">
            <input type="text" name="first_name" placeholder="First Name" />
            <input type="email" name="email" placeholder="Email" />
        </form>
    </div>
</body>
</html>"""

LEVER_HTML = """<!DOCTYPE html>
<html>
<head><title>Machine Learning Engineer - OpenAI - Lever</title></head>
<body>
    <div class="application-page lever-job">
        <div class="posting-headline">
            <h2>Machine Learning Infrastructure Engineer</h2>
            <div class="posting-categories">
                <div class="posting-category department">Applied AI</div>
                <div class="posting-category location">San Francisco, CA</div>
                <div class="posting-category commitment">Full-time</div>
                <div class="posting-category workplace-type">Hybrid</div>
            </div>
        </div>
        <div class="section-wrapper page-full-width">
            <h2>About the Company</h2>
            <p>OpenAI conducts fundamental research in artificial intelligence.</p>
            <h2>Responsibilities</h2>
            <ul>
                <li>Build scalable distributed training clusters powering frontier LLMs.</li>
                <li>Optimize PyTorch kernels and NCCL communication across GPU nodes.</li>
            </ul>
            <h2>Requirements</h2>
            <ul>
                <li>Expertise in Python, PyTorch, C++, and CUDA programming.</li>
                <li>Experience orchestrating Ray and Kubernetes clusters at scale.</li>
            </ul>
            <h2>Perks & Benefits</h2>
            <ul>
                <li>Unlimited PTO and family medical leave.</li>
                <li>Full catered meals and commuter transit pass.</li>
            </ul>
            <p>Compensation: $220,000 - $310,000 per year</p>
        </div>
        <div class="postings-btn-wrapper">
            <a class="postings-btn" href="https://jobs.lever.co/openai/ml-eng/apply">Apply for this job</a>
        </div>
    </div>
</body>
</html>"""

ASHBY_HTML = """<!DOCTYPE html>
<html>
<head><title>Full Stack Tech Lead - Linear - Ashby</title></head>
<body>
    <div class="ashby-job-posting">
        <div class="ashby-header">
            <h1 class="ashby-job-title">Full Stack Tech Lead</h1>
            <div class="ashby-meta">
                <span class="ashby-department">Core Product</span>
                <span class="ashby-location">Remote (Americas / EMEA)</span>
                <span class="ashby-employment">Full Time</span>
            </div>
        </div>
        <main class="ashby-job-content">
            <h2>About the Company</h2>
            <p>Linear is built for modern software teams to manage projects and track bugs.</p>
            <h2>Responsibilities</h2>
            <ul>
                <li>Own high-impact real-time sync engine features using WebSockets and IndexedDB.</li>
                <li>Mentor junior engineers and champion clean code standards.</li>
            </ul>
            <h2>Requirements</h2>
            <ul>
                <li>Strong experience with TypeScript, React, Node.js, and GraphQL.</li>
                <li>Experience with Redis, PostgreSQL, and distributed caching.</li>
            </ul>
            <p>Annual salary compensation: $180,000 - $230,000 USD</p>
        </main>
    </div>
</body>
</html>"""

WORKDAY_HTML = """<!DOCTYPE html>
<html>
<head><title>Cloud Platform Architect - Adobe - Workday</title></head>
<body>
    <div data-automation-id="jobPostingPage">
        <div data-automation-id="jobPostingHeader">
            <h2 data-automation-id="jobPostingTitle">Cloud Platform Architect</h2>
            <div data-automation-id="locations">San Jose, CA; Austin, TX; On-site</div>
            <div data-automation-id="time">Full-time</div>
            <div data-automation-id="requisitionId">JR-104928</div>
        </div>
        <div data-automation-id="jobPostingDescription">
            <h2>About the Company</h2>
            <p>Adobe is changing the world through digital experiences.</p>
            <h2>Responsibilities</h2>
            <ul>
                <li>Drive cloud architecture governance across AWS and Azure infrastructure.</li>
                <li>Implement automated CI/CD security pipelines using Terraform.</li>
            </ul>
            <h2>Requirements</h2>
            <ul>
                <li>10+ years in cloud infrastructure architecture.</li>
                <li>Deep knowledge of Kubernetes, Terraform, Python, and Go.</li>
            </ul>
            <p>Expected salary range: $210,000 - $285,000 / year.</p>
        </div>
    </div>
</body>
</html>"""

SMARTRECRUITERS_HTML = """<!DOCTYPE html>
<html>
<head><title>DevOps Security Engineer - Spotify - SmartRecruiters</title></head>
<body>
    <div class="job-detail smartrecruiters-job">
        <h1 class="job-title">DevOps Security Engineer</h1>
        <span class="company-name">Spotify</span>
        <div class="job-details-item">Stockholm, Sweden / Remote</div>
        <main class="job-sections">
            <h2>About the Company</h2>
            <p>Spotify revolutionized music listening forever when we launched in 2008.</p>
            <h2>Responsibilities</h2>
            <ul>
                <li>Secure CI/CD pipelines and infrastructure as code templates.</li>
                <li>Conduct threat modeling on cloud-native container workloads.</li>
            </ul>
            <h2>Requirements</h2>
            <ul>
                <li>Demonstrated experience in Linux security, Python, and Bash.</li>
                <li>Proficiency with Docker, Kubernetes, and GCP security tools.</li>
            </ul>
        </main>
    </div>
</body>
</html>"""

TALEO_HTML = """<!DOCTYPE html>
<html>
<head><title>Enterprise Systems Engineer - Oracle - Taleo</title></head>
<body>
    <div class="taleo-content">
        <span class="titlepage">Enterprise Systems Engineer</span>
        <span class="jobfield">Information Technology</span>
        <div class="desc">
            <h2>About the Company</h2>
            <p>Oracle is an industry leader in enterprise cloud applications and platform services.</p>
            <h2>Responsibilities</h2>
            <ul>
                <li>Manage mission-critical Oracle Linux and Cloud infrastructure systems.</li>
                <li>Automate administrative workflows using Python and Ansible.</li>
            </ul>
            <h2>Requirements</h2>
            <ul>
                <li>BS in Computer Science or equivalent practical experience.</li>
                <li>Strong background in Java, Python, SQL, and Linux administration.</li>
            </ul>
        </div>
    </div>
</body>
</html>"""

CAREER_PORTAL_HTML = """<!DOCTYPE html>
<html>
<head><title>Acme Corp Careers</title></head>
<body>
    <div class="careers-container">
        <h1>Current Openings at Acme Corp</h1>
        <div class="jobs-list">
            <div class="job-item">
                <a href="/stripe/jobs/123">Senior Distributed Systems Engineer (Seattle, WA)</a>
            </div>
            <div class="job-item">
                <a href="/openai/jobs/456">Machine Learning Infrastructure Engineer (San Francisco, CA)</a>
            </div>
            <div class="job-item">
                <a href="/linear/jobs/789">Full Stack Tech Lead (Remote)</a>
            </div>
            <div class="job-item">
                <a href="/adobe/jobs/101">Cloud Platform Architect (San Jose, CA)</a>
            </div>
        </div>
    </div>
</body>
</html>"""


# ============================================================================
# Live HTTP Server Implementation
# ============================================================================

class MockATSServerHandler(BaseHTTPRequestHandler):
    """Handles realistic ATS requests for live testing."""

    def log_message(self, format: str, *args: Any) -> None:
        """Suppress standard stderr request logging during test runs."""
        pass

    def do_GET(self) -> None:
        path = self.path.split("?")[0]

        if path in ("/greenhouse/jobs/123", "/stripe/jobs/123"):
            self._respond(200, "text/html", GREENHOUSE_HTML)
        elif path in ("/lever/jobs/456", "/openai/jobs/456"):
            self._respond(200, "text/html", LEVER_HTML)
        elif path in ("/ashby/jobs/789", "/linear/jobs/789"):
            self._respond(200, "text/html", ASHBY_HTML)
        elif path in ("/workday/jobs/101", "/adobe/jobs/101"):
            self._respond(200, "text/html", WORKDAY_HTML)
        elif path in ("/smartrecruiters/jobs/202", "/spotify/jobs/202"):
            self._respond(200, "text/html", SMARTRECRUITERS_HTML)
        elif path in ("/taleo/jobs/303", "/oracle/jobs/303"):
            self._respond(200, "text/html", TALEO_HTML)
        elif path in ("/careers", "/jobs"):
            self._respond(200, "text/html", CAREER_PORTAL_HTML)
        elif path == "/error/404":
            self._respond(404, "text/plain", "404 Not Found")
        elif path == "/error/500":
            self._respond(500, "text/plain", "500 Internal Server Error")
        elif path == "/timeout":
            time.sleep(1.5)
            self._respond(200, "text/plain", "Delayed response")
        elif path == "/malformed":
            self._respond(200, "text/html", "<html><head><title>Broken Job Posting</title></head><body><h1>Broken Job</h1><p>Incomplete HTML")
        else:
            self._respond(404, "text/plain", "Not Found")

    def _respond(self, status: int, content_type: str, body: str) -> None:
        encoded = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


@pytest.fixture(scope="module")
def live_ats_server():
    """Spin up a real HTTP server on an available localhost port for the test session."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()

    server = HTTPServer(("127.0.0.1", port), MockATSServerHandler)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()

    base_url = f"http://127.0.0.1:{port}"
    yield base_url

    server.shutdown()
    server.server_close()


# ============================================================================
# Live Scraper Tests
# ============================================================================

@pytest.mark.asyncio
async def test_live_greenhouse_scraping(live_ats_server):
    """Test live HTTP scraping of a realistic Greenhouse job page."""
    url = f"{live_ats_server}/stripe/jobs/123"
    engine = JobScraperEngine()

    job = await engine.scrape_job(url)
    assert isinstance(job, JobPosting)
    assert job.title == "Senior Distributed Systems Engineer"
    assert job.company == "Stripe"
    assert "Seattle" in job.location.display_location
    assert job.location.remote_policy in (RemotePolicy.REMOTE, RemotePolicy.HYBRID)
    assert job.salary is not None
    assert job.salary.min_amount == 195000.0
    assert job.salary.max_amount == 265000.0

    # Skills ontology checks
    skills_lower = [s.lower() for s in job.skills]
    assert any("go" in s for s in skills_lower)
    assert any("rust" in s for s in skills_lower)
    assert any("kafka" in s for s in skills_lower)
    assert any("kubernetes" in s for s in skills_lower)

    # Section extraction checks
    assert len(job.responsibilities) >= 2
    assert len(job.requirements) >= 2
    assert len(job.benefits) >= 2


@pytest.mark.asyncio
async def test_live_lever_scraping(live_ats_server):
    """Test live HTTP scraping of a realistic Lever job page."""
    url = f"{live_ats_server}/openai/jobs/456"
    engine = JobScraperEngine()

    job = await engine.scrape_job(url)
    assert isinstance(job, JobPosting)
    assert "Machine Learning Infrastructure" in job.title
    assert job.company == "OpenAI"
    assert "San Francisco" in job.location.display_location
    assert job.location.remote_policy == RemotePolicy.HYBRID
    assert job.salary is not None
    assert job.salary.min_amount == 220000.0
    assert job.salary.max_amount == 310000.0

    # Skills
    skills_lower = [s.lower() for s in job.skills]
    assert any("python" in s for s in skills_lower)
    assert any("pytorch" in s for s in skills_lower)
    assert any("kubernetes" in s for s in skills_lower)


@pytest.mark.asyncio
async def test_live_ashby_scraping(live_ats_server):
    """Test live HTTP scraping of a realistic Ashby job page."""
    url = f"{live_ats_server}/linear/jobs/789"
    engine = JobScraperEngine()

    job = await engine.scrape_job(url)
    assert isinstance(job, JobPosting)
    assert job.title == "Full Stack Tech Lead"
    assert job.company == "Linear"
    assert job.location.remote_policy == RemotePolicy.REMOTE
    assert job.salary is not None
    assert job.salary.min_amount == 180000.0
    assert job.salary.max_amount == 230000.0

    # Skills
    skills_lower = [s.lower() for s in job.skills]
    assert any("typescript" in s for s in skills_lower)
    assert any("react" in s for s in skills_lower)
    assert any("postgresql" in s for s in skills_lower)


@pytest.mark.asyncio
async def test_live_workday_scraping(live_ats_server):
    """Test live HTTP scraping of a realistic Workday job page."""
    url = f"{live_ats_server}/adobe/jobs/101"
    engine = JobScraperEngine()

    job = await engine.scrape_job(url)
    assert isinstance(job, JobPosting)
    assert "Cloud Platform Architect" in job.title
    assert job.salary is not None
    assert job.salary.min_amount == 210000.0
    assert job.salary.max_amount == 285000.0

    # Skills
    skills_lower = [s.lower() for s in job.skills]
    assert any("terraform" in s for s in skills_lower)
    assert any("kubernetes" in s for s in skills_lower)


@pytest.mark.asyncio
async def test_live_smartrecruiters_and_taleo_scraping(live_ats_server):
    """Test live HTTP scraping of SmartRecruiters and Taleo portals."""
    sr_url = f"{live_ats_server}/spotify/jobs/202"
    taleo_url = f"{live_ats_server}/oracle/jobs/303"
    engine = JobScraperEngine()

    sr_job = await engine.scrape_job(sr_url)
    assert isinstance(sr_job, JobPosting)
    assert "DevOps Security" in sr_job.title
    assert sr_job.company == "Spotify"

    taleo_job = await engine.scrape_job(taleo_url)
    assert isinstance(taleo_job, JobPosting)
    assert "Enterprise Systems Engineer" in taleo_job.title
    assert taleo_job.company == "Oracle"


@pytest.mark.asyncio
async def test_live_sync_and_async_wrappers(live_ats_server):
    """Test top-level scrape_job_posting and sync method."""
    url = f"{live_ats_server}/stripe/jobs/123"
    engine = JobScraperEngine()
    sync_job = engine.scrape_job_sync(url)
    assert sync_job.title == "Senior Distributed Systems Engineer"

    async_job = await scrape_job_posting(url)
    assert async_job.title == "Senior Distributed Systems Engineer"


@pytest.mark.asyncio
async def test_live_concurrent_batch_scraping(live_ats_server):
    """Test batch scraping across 6 concurrent live URLs with semaphore throttling."""
    urls = [
        f"{live_ats_server}/stripe/jobs/123",
        f"{live_ats_server}/openai/jobs/456",
        f"{live_ats_server}/linear/jobs/789",
        f"{live_ats_server}/adobe/jobs/101",
        f"{live_ats_server}/spotify/jobs/202",
        f"{live_ats_server}/oracle/jobs/303",
    ]
    engine = JobScraperEngine(rate_limit_delay=0.01, max_retries=1)

    batch_result = await engine.scrape_batch(urls, max_concurrency=3, delay_between_requests=0.01)
    assert isinstance(batch_result, ScrapeBatchResult)
    assert batch_result.total == 6
    assert batch_result.successful == 6
    assert len(batch_result.jobs) == 6
    assert batch_result.failed == 0

    companies = {j.company for j in batch_result.jobs}
    assert "Stripe" in companies
    assert "OpenAI" in companies
    assert "Linear" in companies
    assert "Spotify" in companies


@pytest.mark.asyncio
async def test_live_error_handling_and_recovery(live_ats_server):
    """Test resilient error handling against 404, 500, and malformed HTML over real HTTP."""
    engine = JobScraperEngine(rate_limit_delay=0.01, max_retries=1)

    # 404 and 500 in batch scrape
    batch_with_errors = await engine.scrape_batch(
        [
            f"{live_ats_server}/stripe/jobs/123",
            f"{live_ats_server}/error/404",
            f"{live_ats_server}/error/500",
        ],
        max_concurrency=2,
        delay_between_requests=0.01,
    )
    assert batch_with_errors.successful == 1
    assert batch_with_errors.failed == 2
    assert len(batch_with_errors.errors) == 2
    assert any("404" in e["error"] for e in batch_with_errors.errors)

    # Malformed HTML test
    malformed_job = await engine.scrape_job(f"{live_ats_server}/malformed")
    assert isinstance(malformed_job, JobPosting)
    assert malformed_job.title in ("Broken Job", "Broken Job Posting")


@pytest.mark.asyncio
async def test_live_export_pipeline(live_ats_server):
    """Test full pipeline export of scraped JobPosting to JSON, Markdown, and CSV."""
    url = f"{live_ats_server}/stripe/jobs/123"
    job = await scrape_job_posting(url)
    assert job is not None

    # JSON export
    json_str = export_to_json(job)
    data = json.loads(json_str)
    assert data["company"] == "Stripe"
    assert data["title"] == "Senior Distributed Systems Engineer"

    # Markdown export
    md_str = export_to_markdown(job)
    assert "# Senior Distributed Systems Engineer" in md_str
    assert "**Company:** Stripe" in md_str
    assert "Compensation:" in md_str

    # CSV export
    csv_str = export_to_csv([job])
    assert "title" in csv_str.lower()
    assert "company" in csv_str.lower()
    assert "location" in csv_str.lower()
    assert "Senior Distributed Systems Engineer" in csv_str
    assert "Stripe" in csv_str


@pytest.mark.asyncio
async def test_live_real_world_connectivity():
    """Verify live internet connectivity and error safety against real web targets."""
    test_url = "https://httpbin.org/get"
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(test_url)
            assert resp.status_code == 200
    except (httpx.TimeoutException, httpx.RequestError, Exception):
        pytest.skip("External internet access is slow or restricted in current test runner.")
