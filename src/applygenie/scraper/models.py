"""Data models for ApplyGenie job scraping and extraction engine.

Pydantic v2 models representing deeply scraped and normalized job postings,
locations, compensation, ATS metadata, and batch scraping results.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
import hashlib
from typing import Any
from pydantic import BaseModel, Field


class EmploymentType(str, Enum):
    FULL_TIME = "FULL_TIME"
    PART_TIME = "PART_TIME"
    CONTRACT = "CONTRACT"
    INTERNSHIP = "INTERNSHIP"
    TEMPORARY = "TEMPORARY"
    OTHER = "OTHER"


class RemotePolicy(str, Enum):
    REMOTE = "REMOTE"
    HYBRID = "HYBRID"
    ON_SITE = "ON_SITE"
    UNKNOWN = "UNKNOWN"


class SalaryInfo(BaseModel):
    """Normalized compensation information."""
    min_amount: float | None = None
    max_amount: float | None = None
    currency: str = "USD"
    period: str = "yearly"  # "yearly", "monthly", "hourly", "weekly"
    raw_text: str | None = None

    @property
    def formatted(self) -> str:
        """User-friendly string representation of salary."""
        if self.raw_text and not (self.min_amount or self.max_amount):
            return self.raw_text
        if self.min_amount is not None and self.max_amount is not None:
            return f"{self.currency} {self.min_amount:,.0f} - {self.max_amount:,.0f} / {self.period}"
        elif self.min_amount is not None:
            return f"{self.currency} {self.min_amount:,.0f}+ / {self.period}"
        elif self.max_amount is not None:
            return f"Up to {self.currency} {self.max_amount:,.0f} / {self.period}"
        return self.raw_text or "Not specified"


class JobLocation(BaseModel):
    """Structured location and remote work policy."""
    city: str | None = None
    state: str | None = None
    country: str | None = None
    raw_location: str | None = None
    remote_policy: RemotePolicy = RemotePolicy.UNKNOWN

    @property
    def display_location(self) -> str:
        """Formatted location description including remote policy."""
        parts = [p.strip() for p in (self.city, self.state, self.country) if p and p.strip()]
        loc_str = ", ".join(parts) if parts else (self.raw_location or "Unspecified")
        
        policy_label = {
            RemotePolicy.REMOTE: "Remote",
            RemotePolicy.HYBRID: "Hybrid",
            RemotePolicy.ON_SITE: "On-site",
            RemotePolicy.UNKNOWN: "",
        }.get(self.remote_policy, "")

        if policy_label and policy_label.lower() not in loc_str.lower():
            if loc_str == "Unspecified":
                return policy_label
            return f"{loc_str} ({policy_label})"
        return loc_str


class JobPosting(BaseModel):
    """Comprehensive structured job posting produced by deep scraping."""
    id: str = Field(default="")
    url: str
    title: str
    company: str
    department: str | None = None
    team: str | None = None
    location: JobLocation = Field(default_factory=JobLocation)
    employment_type: EmploymentType = EmploymentType.FULL_TIME
    description_raw: str = ""
    description_clean: str = ""
    company_overview: str | None = None
    requirements: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    benefits: list[str] = Field(default_factory=list)
    salary: SalaryInfo | None = None
    application_url: str | None = None
    deadline: str | None = None
    posted_date: str | None = None
    source_ats: str = "general"  # greenhouse, lever, workday, ashby, smartrecruiters, taleo, general
    raw_metadata: dict[str, Any] = Field(default_factory=dict)
    scraped_at: datetime = Field(default_factory=datetime.utcnow)

    def model_post_init(self, __context: Any) -> None:
        """Ensure id is populated if missing."""
        if not self.id:
            raw_id = f"{self.company}:{self.title}:{self.url}"
            self.id = hashlib.sha256(raw_id.encode("utf-8")).hexdigest()[:16]

    def summary(self) -> str:
        """Markdown formatted quick summary."""
        salary_str = self.salary.formatted if self.salary else "Not specified"
        skills_str = ", ".join(self.skills[:8]) if self.skills else "None specified"
        return (
            f"**{self.title}** at **{self.company}**\n"
            f"- Location: {self.location.display_location}\n"
            f"- Type: {self.employment_type.value}\n"
            f"- Salary: {salary_str}\n"
            f"- Top Skills: {skills_str}\n"
            f"- Source: {self.source_ats.title()} ({self.url})"
        )


class ScrapeBatchResult(BaseModel):
    """Results and metrics from a multi-URL batch scrape."""
    total: int = 0
    successful: int = 0
    failed: int = 0
    jobs: list[JobPosting] = Field(default_factory=list)
    errors: list[dict[str, str]] = Field(default_factory=list)
    duration_seconds: float = 0.0


class CareerListingsResult(BaseModel):
    """Result of scraping a career listing / search results page."""
    source_url: str
    company: str | None = None
    total_found: int = 0
    job_urls: list[str] = Field(default_factory=list)
    has_next_page: bool = False
    next_page_url: str | None = None
