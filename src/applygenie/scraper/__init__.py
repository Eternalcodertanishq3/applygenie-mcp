"""ApplyGenie Scraper Package.

High-performance, deep job scraping and extraction engine supporting major ATS
platforms (Greenhouse, Lever, Workday, Ashby, SmartRecruiters, Taleo) and general career portals.
"""

from applygenie.scraper.engine import (
    DEFAULT_HEADERS,
    JobScraperEngine,
    NetworkScrapeError,
    RateLimitExceededError,
    ScraperException,
    batch_scrape_jobs,
    extract_job_details,
    get_default_engine,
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
    CareerListingsResult,
    EmploymentType,
    JobLocation,
    JobPosting,
    RemotePolicy,
    SalaryInfo,
    ScrapeBatchResult,
)
from applygenie.scraper.parsers import (
    AshbyParser,
    BaseATSParser,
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

__all__ = [
    # Engine & Functions
    "JobScraperEngine",
    "get_default_engine",
    "scrape_job_posting",
    "batch_scrape_jobs",
    "extract_job_details",
    "DEFAULT_HEADERS",
    "ScraperException",
    "NetworkScrapeError",
    "RateLimitExceededError",
    # Models
    "JobPosting",
    "JobLocation",
    "SalaryInfo",
    "EmploymentType",
    "RemotePolicy",
    "ScrapeBatchResult",
    "CareerListingsResult",
    # Exporters
    "export_to_json",
    "export_to_markdown",
    "export_batch_to_markdown",
    "export_to_csv",
    "save_to_file",
    # Parsers & Helpers
    "BaseATSParser",
    "GreenhouseParser",
    "LeverParser",
    "AshbyParser",
    "WorkdayParser",
    "SmartRecruitersParser",
    "TaleoParser",
    "GenericJobParser",
    "detect_ats",
    "get_parser",
    "parse_job_html",
    "parse_career_listings",
    "extract_skills",
    "extract_salary",
    "extract_remote_policy",
    "extract_employment_type",
    "extract_sections",
    "extract_json_ld",
    "clean_text",
    "html_to_clean_markdown",
]
