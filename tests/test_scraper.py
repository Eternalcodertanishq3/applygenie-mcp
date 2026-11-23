"""Comprehensive unit and integration tests for the ApplyGenie scraping engine."""

from datetime import datetime
import json
from pathlib import Path
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
import httpx

from applygenie.scraper.engine import (
    JobScraperEngine,
    NetworkScrapeError,
    batch_scrape_jobs,
    extract_job_details,
    scrape_job_posting,
)
from applygenie.scraper.exporter import (
    export_batch_to_markdown,
    export_to_csv,
    export_to_json,
    export_to_markdown,
    save_to_file,
)
from applygenie.scraper.models import (
    EmploymentType,
    JobLocation,
    JobPosting,
    RemotePolicy,
    SalaryInfo,
    ScrapeBatchResult,
)
from applygenie.scraper.parsers import (
    AshbyParser,
    GenericJobParser,
    GreenhouseParser,
    LeverParser,
    SmartRecruitersParser,
    TaleoParser,
    WorkdayParser,
    clean_text,
    detect_ats,
    extract_employment_type,
    extract_json_ld,
    extract_remote_policy,
    extract_salary,
    extract_sections,
    extract_skills,
    get_parser,
    html_to_clean_markdown,
    parse_career_listings,
    parse_job_html,
)
from bs4 import BeautifulSoup


# ============================================================================
# 1. Model Tests
# ============================================================================

def test_salary_info_formatting():
    # Range
    s1 = SalaryInfo(min_amount=120000, max_amount=150000, currency="USD", period="yearly")
    assert "120,000 - 150,000" in s1.formatted
    assert "yearly" in s1.formatted

    # Min only
    s2 = SalaryInfo(min_amount=80000, currency="USD", period="yearly")
    assert "80,000+" in s2.formatted

    # Max only
    s3 = SalaryInfo(max_amount=95000, currency="EUR", period="yearly")
    assert "Up to EUR 95,000" in s3.formatted

    # Raw text
    s4 = SalaryInfo(raw_text="Competitive salary + equity")
    assert s4.formatted == "Competitive salary + equity"


def test_job_location_display():
    loc1 = JobLocation(city="San Francisco", state="CA", country="USA", remote_policy=RemotePolicy.HYBRID)
    assert "San Francisco, CA, USA (Hybrid)" == loc1.display_location

    loc2 = JobLocation(raw_location="Remote, US", remote_policy=RemotePolicy.REMOTE)
    assert "Remote, US" in loc2.display_location

    loc3 = JobLocation(remote_policy=RemotePolicy.REMOTE)
    assert loc3.display_location == "Remote"


def test_job_posting_creation_and_summary():
    job = JobPosting(
        url="https://boards.greenhouse.io/acme/jobs/123",
        title="Senior Python Engineer",
        company="Acme Corp",
        location=JobLocation(city="New York", country="USA", remote_policy=RemotePolicy.REMOTE),
        employment_type=EmploymentType.FULL_TIME,
        skills=["Python", "FastAPI", "Docker", "AWS"],
        salary=SalaryInfo(min_amount=150000, max_amount=180000, currency="USD"),
        source_ats="greenhouse",
    )

    assert len(job.id) == 16
    summary = job.summary()
    assert "**Senior Python Engineer** at **Acme Corp**" in summary
    assert "Remote" in summary
    assert "150,000 - 180,000" in summary
    assert "FastAPI" in summary


# ============================================================================
# 2. Heuristic & Extraction Tests
# ============================================================================

def test_extract_salary():
    # Standard USD yearly range
    s1 = extract_salary("The expected salary is $130,000 - $160,000 per year plus equity.")
    assert s1 is not None
    assert s1.min_amount == 130000.0
    assert s1.max_amount == 160000.0
    assert s1.currency == "USD"
    assert s1.period == "yearly"

    # 'k' shorthand
    s2 = extract_salary("Compensation: $140k - $175k / yr")
    assert s2 is not None
    assert s2.min_amount == 140000.0
    assert s2.max_amount == 175000.0

    # Hourly rate
    s3 = extract_salary("Hourly rate: $55.00 - $75.00 / hr")
    assert s3 is not None
    assert s3.min_amount == 55.0
    assert s3.max_amount == 75.0
    assert s3.period == "hourly"

    # Single value
    s4 = extract_salary("Starting salary: $95,000 / year")
    assert s4 is not None
    assert s4.min_amount == 95000.0

    # Non-salary text
    s5 = extract_salary("We offer standard health insurance and 401(k) matching.")
    assert s5 is None


def test_extract_remote_policy():
    assert extract_remote_policy("This is a 100% remote position.", "") == RemotePolicy.REMOTE
    assert extract_remote_policy("Work from home anywhere in the US.", "") == RemotePolicy.REMOTE
    assert extract_remote_policy("We have a hybrid schedule with 2 days in office.", "") == RemotePolicy.HYBRID
    assert extract_remote_policy("Candidates must work on-site at our Seattle office.", "") == RemotePolicy.ON_SITE
    assert extract_remote_policy("Role based in Boston", "Boston, MA") == RemotePolicy.UNKNOWN


def test_extract_employment_type():
    assert extract_employment_type("This is a full-time permanent role.") == EmploymentType.FULL_TIME
    assert extract_employment_type("Summer software engineering internship.") == EmploymentType.INTERNSHIP
    assert extract_employment_type("6-month contract role (W2/C2C).") == EmploymentType.CONTRACT
    assert extract_employment_type("Part-time position, 20 hours/week.") == EmploymentType.PART_TIME


def test_extract_skills():
    text = """
    We are seeking a Backend Engineer with strong expertise in Python, FastAPI, and PostgreSQL.
    Experience with Docker, Kubernetes, and deploying to AWS or GCP is highly desirable.
    Familiarity with React, TypeScript, and Redis is a plus.
    Candidate should have knowledge of Microservices, CI/CD, and Pytest.
    """
    skills = extract_skills(text)
    expected_subset = {"Python", "FastAPI", "PostgreSQL", "Docker", "Kubernetes", "AWS", "GCP", "React", "TypeScript", "Redis", "Microservices", "CI/CD", "Pytest"}
    for exp in expected_subset:
        assert exp in skills

    # Verify no false positives on small words
    text_small_words = "We are going to celebrate good cats and run fast."
    skills_small = extract_skills(text_small_words)
    assert "Go" not in skills_small
    assert "C" not in skills_small
    assert "R" not in skills_small


def test_extract_sections():
    sample_html = """
    <div>
        <h2>About Us</h2>
        <p>Acme Corp is an AI-first pioneer transforming the global job search landscape.</p>
        
        <h2>Responsibilities</h2>
        <ul>
            <li>Design and maintain scalable microservices in Python.</li>
            <li>Collaborate with frontend engineers on REST and GraphQL APIs.</li>
            <li>Optimize PostgreSQL query performance.</li>
        </ul>

        <h2>Qualifications & Requirements</h2>
        <ul>
            <li>5+ years of software development experience.</li>
            <li>Proficiency in Python and modern async frameworks.</li>
            <li>Experience with Docker and Kubernetes in production.</li>
        </ul>

        <h2>Benefits & Perks</h2>
        <ul>
            <li>Comprehensive medical, dental, and vision insurance.</li>
            <li>Unlimited PTO policy.</li>
            <li>Annual learning and development stipend.</li>
        </ul>
    </div>
    """
    soup = BeautifulSoup(sample_html, "html.parser")
    clean_desc = html_to_clean_markdown(soup)
    sections = extract_sections(soup, clean_desc)

    assert "Acme Corp is an AI-first pioneer" in (sections["company_overview"] or "")
    assert len(sections["responsibilities"]) == 3
    assert any("microservices in Python" in r for r in sections["responsibilities"])
    assert len(sections["requirements"]) == 3
    assert any("5+ years" in r for r in sections["requirements"])
    assert len(sections["benefits"]) == 3
    assert any("Unlimited PTO" in b for b in sections["benefits"])


# ============================================================================
# 3. ATS Parser Tests with Realistic HTML
# ============================================================================

def test_greenhouse_parser():
    greenhouse_html = """
    <html>
        <head><title>Staff Engineer at Stripe</title></head>
        <body>
            <div id="app_body">
                <h1 class="app-title">Staff Infrastructure Engineer</h1>
                <span class="company-name">Stripe</span>
                <div class="location">San Francisco, CA / Remote</div>
                <div id="content">
                    <h2>About the Company</h2>
                    <p>Stripe is a financial infrastructure platform for businesses.</p>
                    <h2>What You'll Do</h2>
                    <ul>
                        <li>Lead architectural decisions across core storage systems.</li>
                        <li>Scale distributed systems with high availability.</li>
                    </ul>
                    <h2>Requirements</h2>
                    <ul>
                        <li>Experience with Go, Rust, or Java.</li>
                        <li>Deep knowledge of Kubernetes, Docker, and AWS.</li>
                    </ul>
                    <p>Salary range: $180,000 - $240,000 / year.</p>
                </div>
                <form id="application_form" action="/apply/stripe-123"></form>
            </div>
        </body>
    </html>
    """
    url = "https://boards.greenhouse.io/stripe/jobs/456789"
    assert detect_ats(url, greenhouse_html) == "greenhouse"

    job = parse_job_html(greenhouse_html, url)
    assert job.title == "Staff Infrastructure Engineer"
    assert job.company == "Stripe"
    assert "San Francisco" in job.location.display_location
    assert job.location.remote_policy in (RemotePolicy.REMOTE, RemotePolicy.HYBRID)
    assert job.salary is not None
    assert job.salary.min_amount == 180000.0
    assert job.salary.max_amount == 240000.0
    assert "Go" in job.skills
    assert "Kubernetes" in job.skills
    assert len(job.responsibilities) == 2
    assert len(job.requirements) == 2
    assert "apply/stripe-123" in (job.application_url or "")


def test_lever_parser():
    lever_html = """
    <html>
        <body>
            <div class="posting-headline">
                <h2>Senior Backend Engineer</h2>
                <div class="posting-categories">
                    <span class="location">New York, NY (Hybrid)</span>
                    <span class="department">Engineering</span>
                </div>
            </div>
            <div class="section-wrapper page-full-width">
                <h2>About Us</h2>
                <p>Datadog builds world-class observability software.</p>
                <h2>Responsibilities</h2>
                <ul>
                    <li>Develop high-throughput telemetry pipelines.</li>
                </ul>
                <h2>Requirements</h2>
                <ul>
                    <li>Hands-on experience with Python, Go, and Apache Kafka.</li>
                </ul>
                <p>Base pay: $160,000 - $195,000 annually.</p>
            </div>
            <a class="postings-btn" href="https://jobs.lever.co/datadog/apply/12345">Apply Now</a>
        </body>
    </html>
    """
    url = "https://jobs.lever.co/datadog/abc-def-123"
    assert detect_ats(url, lever_html) == "lever"

    job = parse_job_html(lever_html, url)
    assert job.title == "Senior Backend Engineer"
    assert job.company == "Datadog"
    assert job.department == "Engineering"
    assert job.location.remote_policy == RemotePolicy.HYBRID
    assert job.salary is not None
    assert job.salary.min_amount == 160000.0
    assert "Apache Kafka" in job.skills
    assert job.application_url == "https://jobs.lever.co/datadog/apply/12345"


def test_ashby_parser_with_next_data():
    ashby_json = {
        "props": {
            "pageProps": {
                "organization": {"name": "Linear"},
                "jobPosting": {
                    "id": "linear-dev-99",
                    "title": "Full Stack Engineer",
                    "departmentName": "Product",
                    "locationName": "Remote - Worldwide",
                    "isRemote": True,
                    "employmentType": "Full-Time",
                    "descriptionHtml": "<p>Build delightful product features.</p><h2>Requirements</h2><ul><li>TypeScript, React, Node.js, and GraphQL experience.</li></ul><p>Salary: $140,000 - $175,000 / year.</p>",
                }
            }
        }
    }
    ashby_html = f"""
    <html>
        <head>
            <script id="__NEXT_DATA__" type="application/json">{json.dumps(ashby_json)}</script>
        </head>
        <body><main>Ashby App</main></body>
    </html>
    """
    url = "https://jobs.ashbyhq.com/linear/linear-dev-99"
    assert detect_ats(url, ashby_html) == "ashby"

    job = parse_job_html(ashby_html, url)
    assert job.title == "Full Stack Engineer"
    assert job.company == "Linear"
    assert job.location.remote_policy == RemotePolicy.REMOTE
    assert job.salary is not None
    assert job.salary.min_amount == 140000.0
    assert "TypeScript" in job.skills
    assert "React" in job.skills
    assert "GraphQL" in job.skills


def test_workday_parser():
    workday_html = """
    <html>
        <body>
            <h1 data-automation-id="jobPostingHeader">Cloud Infrastructure Architect</h1>
            <div data-automation-id="locations">Austin, TX</div>
            <div data-automation-id="jobPostingDescription">
                <h2>Role Overview</h2>
                <p>Join Walmart Global Tech building multi-cloud architectures.</p>
                <h2>Qualifications</h2>
                <ul>
                    <li>Proficiency with Terraform, AWS, Azure, and Linux.</li>
                </ul>
                <p>Expected salary: $170k - $210k per year.</p>
            </div>
        </body>
    </html>
    """
    url = "https://walmart.myworkdayjobs.com/en-US/WalmartCareers/job/Cloud-Architect"
    assert detect_ats(url, workday_html) == "workday"

    job = parse_job_html(workday_html, url)
    assert job.title == "Cloud Infrastructure Architect"
    assert job.company == "Walmart"
    assert "Austin, TX" in job.location.display_location
    assert "Terraform" in job.skills
    assert "AWS" in job.skills
    assert job.salary is not None
    assert job.salary.min_amount == 170000.0


def test_smartrecruiters_parser():
    sr_html = """
    <html>
        <body>
            <h1 class="job-title">Machine Learning Research Engineer</h1>
            <span class="company-name">Spotify</span>
            <div class="job-sections">
                <h2>What you will do</h2>
                <ul><li>Train large multimodal models using PyTorch.</li></ul>
                <h2>Requirements</h2>
                <ul><li>Experience in Deep Learning, PyTorch, and NLP.</li></ul>
                <p>Compensation: $165,000 - $220,000 / year. Remote friendly.</p>
            </div>
        </body>
    </html>
    """
    url = "https://jobs.smartrecruiters.com/spotify/ml-engineer"
    assert detect_ats(url, sr_html) == "smartrecruiters"

    job = parse_job_html(sr_html, url)
    assert job.title == "Machine Learning Research Engineer"
    assert job.company == "Spotify"
    assert "PyTorch" in job.skills
    assert "Deep Learning" in job.skills
    assert job.location.remote_policy == RemotePolicy.REMOTE


def test_generic_json_ld_parser():
    json_ld_data = {
        "@context": "https://schema.org",
        "@type": "JobPosting",
        "title": "Principal Security Engineer",
        "hiringOrganization": {"@type": "Organization", "name": "Cloudflare"},
        "jobLocation": {
            "@type": "Place",
            "address": {
                "@type": "PostalAddress",
                "addressLocality": "London",
                "addressCountry": "UK",
            }
        },
        "baseSalary": {
            "@type": "MonetaryAmount",
            "currency": "GBP",
            "value": {
                "@type": "QuantitativeValue",
                "minValue": 95000,
                "maxValue": 130000,
                "unitText": "YEAR",
            }
        },
        "employmentType": "FULL_TIME",
        "description": "Lead security engineering initiatives. Requires expertise in Rust, Linux, and Cloudflare.",
        "datePosted": "2026-10-01",
    }
    html = f"""
    <html>
        <head>
            <script type="application/ld+json">{json.dumps(json_ld_data)}</script>
        </head>
        <body><main>Job text</main></body>
    </html>
    """
    url = "https://boards.genericcareers.com/postings/security-eng"
    job = parse_job_html(html, url)
    assert job.title == "Principal Security Engineer"
    assert job.company == "Cloudflare"
    assert job.location.city == "London"
    assert job.salary is not None
    assert job.salary.currency == "GBP"
    assert job.salary.min_amount == 95000.0
    assert job.salary.max_amount == 130000.0
    assert "Rust" in job.skills
    assert "Linux" in job.skills


def test_career_listings_and_pagination():
    listings_html = """
    <html>
        <body>
            <div class="jobs-list">
                <a href="/jobs/senior-backend-engineer">Senior Backend Engineer</a>
                <a href="/jobs/frontend-engineer">Frontend Engineer</a>
                <a href="https://boards.greenhouse.io/company/jobs/999">DevOps Lead</a>
                <a href="/privacy-policy">Privacy</a>
            </div>
            <div class="pagination">
                <a rel="next" href="/careers?page=2">Next Page</a>
            </div>
        </body>
    </html>
    """
    res = parse_career_listings(listings_html, "https://company.com/careers")
    assert res.total_found == 3
    assert "https://company.com/jobs/senior-backend-engineer" in res.job_urls
    assert res.has_next_page is True
    assert res.next_page_url == "https://company.com/careers?page=2"


# ============================================================================
# 4. Exporter Tests (JSON, Markdown, CSV)
# ============================================================================

def test_exporters():
    job1 = JobPosting(
        url="https://jobs.example.com/1",
        title="Backend Developer",
        company="TechInc",
        location=JobLocation(city="Austin", state="TX", country="USA", remote_policy=RemotePolicy.HYBRID),
        skills=["Python", "FastAPI", "PostgreSQL"],
        salary=SalaryInfo(min_amount=130000, max_amount=155000),
        requirements=["3+ years Python experience"],
        responsibilities=["Build backend microservices"],
        benefits=["401k match", "Health insurance"],
    )
    job2 = JobPosting(
        url="https://jobs.example.com/2",
        title="Frontend Developer",
        company="WebCorp",
        location=JobLocation(remote_policy=RemotePolicy.REMOTE),
        skills=["React", "TypeScript", "Tailwind CSS"],
        salary=SalaryInfo(min_amount=110000, max_amount=135000),
    )

    # JSON export
    json_out = export_to_json(job1)
    parsed = json.loads(json_out)
    assert parsed["title"] == "Backend Developer"
    assert parsed["company"] == "TechInc"

    json_list_out = export_to_json([job1, job2])
    assert len(json.loads(json_list_out)) == 2

    # Markdown single export
    md_single = export_to_markdown(job1)
    assert "# Backend Developer" in md_single
    assert "`Python`" in md_single
    assert "401k match" in md_single

    # Markdown batch export
    md_batch = export_batch_to_markdown([job1, job2])
    assert "| # | Job Title | Company |" in md_batch
    assert "Backend Developer" in md_batch
    assert "Frontend Developer" in md_batch

    # CSV export
    csv_out = export_to_csv([job1, job2])
    assert "Title,Company,Location" in csv_out
    assert "TechInc" in csv_out
    assert "WebCorp" in csv_out


def test_save_to_file(tmp_path: Path):
    target = tmp_path / "subdir" / "job.md"
    content = "# Test Markdown"
    saved = save_to_file(content, target)
    assert saved.exists()
    assert saved.read_text(encoding="utf-8") == content


# ============================================================================
# 5. Engine Tests (Batch, Throttling, Error Resilience)
# ============================================================================

@pytest.mark.asyncio
async def test_engine_scrape_job_mocked():
    engine = JobScraperEngine()
    fake_html = """
    <html>
        <body>
            <h1>Senior AI Engineer</h1>
            <p>Welcome to Anthropic. Work on LLMs, Python, and PyTorch.</p>
            <p>Salary: $200k - $280k / year. Remote.</p>
        </body>
    </html>
    """

    with patch.object(engine, "fetch_html", new_callable=AsyncMock) as mock_fetch:
        mock_fetch.return_value = fake_html
        job = await engine.scrape_job("https://example.com/job/ai-eng")

        assert job.title == "Senior AI Engineer"
        assert "LLMs" in job.skills
        assert "PyTorch" in job.skills
        assert job.salary is not None
        assert job.salary.min_amount == 200000.0


@pytest.mark.asyncio
async def test_engine_scrape_batch():
    engine = JobScraperEngine()

    def fake_job_html(title: str):
        return f"<html><body><h1>{title}</h1><p>Python developer role. Salary: $120,000 / year.</p></body></html>"

    async def mock_fetch(url: str):
        if "error" in url:
            raise NetworkScrapeError(f"HTTP 404 for {url}")
        return fake_job_html("Software Engineer")

    with patch.object(engine, "fetch_html", side_effect=mock_fetch):
        urls = [
            "https://test.com/job1",
            "https://test.com/job2",
            "https://test.com/error-job",
        ]
        result: ScrapeBatchResult = await engine.scrape_batch(urls, max_concurrency=2, delay_between_requests=0.01)

        assert result.total == 3
        assert result.successful == 2
        assert result.failed == 1
        assert len(result.jobs) == 2
        assert len(result.errors) == 1
        assert "404" in result.errors[0]["error"]


def test_extract_job_details_raw_text():
    raw_text = """
    Title: Senior Lead Backend Engineer
    Company: Snowflake
    Location: San Mateo, CA (Hybrid)
    Compensation: $175,000 - $225,000 / year

    About the Role:
    We are looking for a Senior Lead Backend Engineer to build core cloud data warehousing infrastructure.

    Requirements:
    - 6+ years experience with Go, Rust, or C++
    - Strong distributed systems, Docker, and Kubernetes background
    - Experience with AWS and GCP
    """
    job = extract_job_details(raw_text)
    assert "Senior Lead Backend Engineer" in job.title or "Backend" in job.title
    assert "Go" in job.skills
    assert "Kubernetes" in job.skills
    assert job.salary is not None
    assert job.salary.min_amount == 175000.0


def test_taleo_parser():
    taleo_html = """
    <html>
        <body>
            <span id="requisitionTitle">Senior Systems Analyst</span>
            <div id="requisitionDescription">
                <h2>Overview</h2>
                <p>Maintain mission-critical enterprise systems.</p>
                <h2>Requirements</h2>
                <ul>
                    <li>Extensive experience with Oracle SQL, Java, and Linux.</li>
                </ul>
                <p>Compensation: $110,000 - $135,000 annually. On-site role.</p>
            </div>
        </body>
    </html>
    """
    url = "https://boeing.taleo.net/careersection/jobdetail.ftl?job=12345"
    assert detect_ats(url, taleo_html) == "taleo"

    job = parse_job_html(taleo_html, url)
    assert job.title == "Senior Systems Analyst"
    assert job.company == "Boeing"
    assert "Java" in job.skills
    assert "SQL" in job.skills
    assert job.location.remote_policy == RemotePolicy.ON_SITE
    assert job.salary is not None
    assert job.salary.min_amount == 110000.0


def test_currencies_and_periods():
    # INR
    s_inr = extract_salary("Salary range: ₹18,00,000 - ₹28,00,000 per annum")
    assert s_inr is not None
    assert s_inr.currency == "INR"

    # EUR
    s_eur = extract_salary("Gehalt: €65,000 - €85,000 / year")
    assert s_eur is not None
    assert s_eur.currency == "EUR"

    # Monthly
    s_mo = extract_salary("Stipend: $6,000 - $8,000 per month")
    assert s_mo is not None
    assert s_mo.period == "monthly"
    assert s_mo.min_amount == 6000.0


def test_json_ld_with_graph():
    graph_data = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebSite",
                "name": "Tech Corp"
            },
            {
                "@type": "JobPosting",
                "title": "Staff ML Scientist",
                "hiringOrganization": {"name": "Tech Corp"},
                "employmentType": "CONTRACT",
                "description": "Build cutting-edge LLMs and computer vision models with PyTorch.",
                "jobLocationType": "TELECOMMUTE",
            }
        ]
    }
    html = f"""
    <html>
        <head>
            <script type="application/ld+json">{json.dumps(graph_data)}</script>
        </head>
        <body><main>Fallback text</main></body>
    </html>
    """
    job = parse_job_html(html, "https://techcorp.com/careers/ml")
    assert job.title == "Staff ML Scientist"
    assert job.company == "Tech Corp"
    assert job.employment_type == EmploymentType.CONTRACT
    assert job.location.remote_policy == RemotePolicy.REMOTE
    assert "PyTorch" in job.skills
    assert "LLMs" in job.skills


def test_scrape_job_sync():
    engine = JobScraperEngine()
    fake_html = "<html><body><h1>Site Reliability Engineer</h1><p>Kubernetes and AWS role.</p></body></html>"
    with patch.object(engine, "fetch_html", new_callable=AsyncMock) as mock_fetch:
        mock_fetch.return_value = fake_html
        job = engine.scrape_job_sync("https://example.com/job/sre")
        assert job.title == "Site Reliability Engineer"
        assert "Kubernetes" in job.skills


@pytest.mark.asyncio
async def test_deep_scrape_career_page_mocked():
    engine = JobScraperEngine()
    listings_html = """
    <html>
        <body>
            <a href="/jobs/job-1">Job 1</a>
            <a href="/jobs/job-2">Job 2</a>
        </body>
    </html>
    """
    single_job_html = "<html><body><h1>Software Engineer</h1><p>Python role.</p></body></html>"

    async def mock_fetch(url: str):
        if "careers" in url:
            return listings_html
        return single_job_html

    with patch.object(engine, "fetch_html", side_effect=mock_fetch):
        batch_res = await engine.deep_scrape_career_page("https://example.com/careers", max_jobs=2)
        assert batch_res.total == 2
        assert batch_res.successful == 2
        assert len(batch_res.jobs) == 2


def test_malformed_html_and_empty_inputs():
    # Empty string
    job = extract_job_details("")
    assert job is not None
    assert job.title in ("Job Position", "Job Posting")

    # Malformed HTML
    garbage = "<div><<>><b><<<broken html>>></div>"
    job_garb = extract_job_details(garbage)
    assert job_garb is not None

