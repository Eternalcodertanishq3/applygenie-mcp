"""User profile data models for ApplyGenie.

Pydantic v2 models representing all data needed to fill any job application form,
parse resumes, and analyze career trajectories.
"""

from datetime import date, datetime
from pydantic import BaseModel, Field
from enum import Enum
import re
from typing import Any


class WorkAuthorization(str, Enum):
    CITIZEN = "CITIZEN"
    PERMANENT_RESIDENT = "PERMANENT_RESIDENT"
    VISA_REQUIRED = "VISA_REQUIRED"
    OTHER = "OTHER"


class Proficiency(str, Enum):
    BEGINNER = "BEGINNER"
    INTERMEDIATE = "INTERMEDIATE"
    ADVANCED = "ADVANCED"
    EXPERT = "EXPERT"
    NATIVE = "NATIVE"


class SkillCategory(str, Enum):
    LANGUAGES = "languages"
    FRAMEWORKS = "frameworks"
    DATABASES = "databases"
    CLOUD_DEVOPS = "cloud_devops"
    AI_ML = "ai_ml"
    TESTING_TOOLS = "testing_tools"
    METHODOLOGIES = "methodologies"
    OTHER = "other"


class Location(BaseModel):
    city: str
    state: str | None = None
    country: str
    pin_code: str | None = None


class SalaryRange(BaseModel):
    min_amount: int
    max_amount: int
    currency: str = "INR"
    period: str = "yearly"


class Education(BaseModel):
    degree: str
    field_of_study: str
    university: str
    graduation_year: int
    gpa: float | None = None
    gpa_scale: float = 10.0


class Experience(BaseModel):
    title: str
    company: str
    location: str | None = None
    start_date: str
    end_date: str | None = None
    description: str
    skills_used: list[str] = Field(default_factory=list)
    highlights: list[str] = Field(default_factory=list)
    is_internship: bool = False


class Project(BaseModel):
    name: str
    description: str
    tech_stack: list[str] = Field(default_factory=list)
    highlights: list[str] = Field(default_factory=list)
    metrics: list[str] = Field(default_factory=list)
    url: str | None = None
    github_url: str | None = None
    start_date: str | None = None
    end_date: str | None = None


class Certification(BaseModel):
    name: str
    issuer: str
    date_obtained: str | None = None
    credential_id: str | None = None
    url: str | None = None


class Language(BaseModel):
    language: str
    proficiency: Proficiency


class EEOData(BaseModel):
    gender: str | None = None
    race_ethnicity: str | None = None
    veteran_status: str | None = None
    disability_status: str | None = None


class CategorizedSkill(BaseModel):
    name: str
    category: SkillCategory = SkillCategory.OTHER
    proficiency: Proficiency | None = None
    years_of_experience: float | None = None
    aliases: list[str] = Field(default_factory=list)


class ParsedSection(BaseModel):
    section_type: str
    heading: str
    content: str
    line_start: int = 0
    line_end: int = 0


class ChronologyGap(BaseModel):
    start_date: str
    end_date: str
    duration_months: int
    previous_company: str | None = None
    next_company: str | None = None


class CareerTrajectory(BaseModel):
    total_years: float = 0.0
    total_companies: int = 0
    current_or_latest_role: str | None = None
    current_or_latest_company: str | None = None
    role_progression: list[str] = Field(default_factory=list)
    gaps: list[ChronologyGap] = Field(default_factory=list)
    avg_tenure_months: float = 0.0


def _parse_flexible_date(date_str: str | None) -> datetime | None:
    """Parse flexible date strings into datetime objects."""
    if not date_str:
        return None
    cleaned = date_str.strip()
    if cleaned.lower() in ("present", "current", "now", "ongoing"):
        return datetime.now()

    # Normalize punctuation and extra spaces: 'June, 2022' -> 'June 2022', 'Jun. 2022' -> 'Jun 2022'
    norm = re.sub(r"[,.]", " ", cleaned).strip()
    norm = " ".join(norm.split())

    # Check season patterns (e.g. 'Summer 2023', 'Fall 2022')
    season_match = re.match(r"^(spring|summer|fall|autumn|winter)\s+(\d{4})$", norm, re.IGNORECASE)
    if season_match:
        season, year = season_match.groups()
        season_months = {"spring": 3, "summer": 6, "fall": 9, "autumn": 9, "winter": 12}
        return datetime(int(year), season_months[season.lower()], 1)

    formats = [
        "%b %Y",       # Jun 2025
        "%B %Y",       # June 2025
        "%Y-%m",       # 2025-06
        "%Y-%m-%d",    # 2025-06-01
        "%m/%Y",       # 06/2025
        "%m/%d/%Y",    # 06/01/2025
        "%d/%m/%Y",    # 01/06/2025
        "%m-%Y",       # 06-2025
        "%Y/%m",       # 2025/06
        "%Y",          # 2025
    ]
    for fmt in formats:
        try:
            return datetime.strptime(norm, fmt)
        except ValueError:
            continue
    return None


class UserProfile(BaseModel):
    first_name: str
    last_name: str
    email: str
    phone: str
    location: Location
    date_of_birth: date | None = None
    gender: str | None = None
    linkedin_url: str | None = None
    github_url: str | None = None
    portfolio_url: str | None = None
    website_url: str | None = None
    education: list[Education] = Field(default_factory=list)
    experiences: list[Experience] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    certifications: list[Certification] = Field(default_factory=list)
    languages: list[Language] = Field(default_factory=list)
    work_authorization: WorkAuthorization = WorkAuthorization.CITIZEN
    willing_to_relocate: bool = True
    preferred_locations: list[str] = Field(default_factory=list)
    notice_period: str = "Immediate"
    expected_salary: SalaryRange | None = None
    open_to_remote: bool = True
    travel_domestically: bool = True
    travel_internationally: bool = False
    default_resume_path: str | None = None
    default_cover_letter_path: str | None = None
    resumes: dict[str, str] = Field(default_factory=dict)
    custom_answers: dict[str, str] = Field(default_factory=dict)
    eeo_data: EEOData | None = None

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def full_address(self) -> str:
        parts = [self.location.city]
        if self.location.state:
            parts.append(self.location.state)
        parts.append(self.location.country)
        if self.location.pin_code:
            parts.append(self.location.pin_code)
        return ", ".join(parts)

    @property
    def latest_experience(self) -> Experience | None:
        """Return the most recent work experience entry."""
        if not self.experiences:
            return None

        # Active roles (end_date is None, empty, or 'present'/'current'/'now'/'ongoing') take priority
        active_roles = [
            exp for exp in self.experiences
            if exp.end_date is None or (
                isinstance(exp.end_date, str) and (
                    not exp.end_date.strip() or
                    exp.end_date.strip().lower() in ("present", "current", "now", "ongoing")
                )
            )
        ]
        if active_roles:
            return max(active_roles, key=lambda exp: _parse_flexible_date(exp.start_date) or datetime.min)

        # Otherwise sort by parsed end_date or start_date descending
        def _experience_date_key(exp: Experience) -> datetime:
            end_dt = _parse_flexible_date(exp.end_date)
            if end_dt:
                return end_dt
            start_dt = _parse_flexible_date(exp.start_date)
            if start_dt:
                return start_dt
            return datetime.min

        return max(self.experiences, key=_experience_date_key)

    @property
    def years_of_experience(self) -> float:
        total_months = 0.0
        for exp in self.experiences:
            start = _parse_flexible_date(exp.start_date)
            if not start:
                continue

            end = _parse_flexible_date(exp.end_date) if exp.end_date else datetime.now()
            if not end:
                end = datetime.now()

            months = (end.year - start.year) * 12 + (end.month - start.month)
            if months > 0:
                total_months += months
        return round(total_months / 12, 1)

    @property
    def latest_education(self) -> Education | None:
        if not self.education:
            return None
        return max(self.education, key=lambda e: e.graduation_year)

    def get_custom_answer(self, question: str) -> str | None:
        """Find matching custom answer using exact phrase or word-boundary matching."""
        if not question:
            return None

        # Clean target question: lowercase, strip punctuation, collapse whitespace
        target_norm = " ".join(re.sub(r"[^\w\s]", " ", question).lower().split())
        if not target_norm:
            return None

        for q, a in self.custom_answers.items():
            if not q:
                continue
            q_norm = " ".join(re.sub(r"[^\w\s]", " ", q).lower().split())
            if not q_norm:
                continue

            # 1. Exact normalized phrase match
            if q_norm == target_norm:
                return a

            # 2. Key phrase appears as complete words in target question
            if re.search(rf"\b{re.escape(q_norm)}\b", target_norm):
                return a

            # 3. Target question appears as complete phrase in stored question
            # (only if target question has at least 3 words to avoid single-word collisions like 'work' or 'you')
            if len(target_norm.split()) >= 3 and re.search(rf"\b{re.escape(target_norm)}\b", q_norm):
                return a

        return None


class ParsedResume(BaseModel):
    """Structured parsed resume data with semantic extraction and chronology."""

    full_name: str = ""
    first_name: str | None = None
    last_name: str | None = None
    email: str | None = None
    phone: str | None = None
    location: Location | None = None
    linkedin_url: str | None = None
    github_url: str | None = None
    portfolio_url: str | None = None
    website_url: str | None = None
    summary: str | None = None
    skills: list[str] = Field(default_factory=list)
    categorized_skills: dict[str, list[str]] = Field(default_factory=dict)
    experiences: list[Experience] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    education: list[Education] = Field(default_factory=list)
    certifications: list[Certification] = Field(default_factory=list)
    languages: list[Language] = Field(default_factory=list)
    sections: dict[str, str] = Field(default_factory=dict)
    trajectory: CareerTrajectory | None = None
    extracted_metrics: list[str] = Field(default_factory=list)

    def to_user_profile(
        self,
        work_authorization: WorkAuthorization = WorkAuthorization.CITIZEN,
        notice_period: str = "Immediate",
        expected_salary: SalaryRange | None = None,
    ) -> UserProfile:
        """Convert parsed resume into an ApplyGenie UserProfile instance."""
        f_name = self.first_name
        l_name = self.last_name
        if not f_name or not l_name:
            parts = (self.full_name or "Applicant").split()
            f_name = parts[0] if parts else "Applicant"
            l_name = " ".join(parts[1:]) if len(parts) > 1 else ""

        loc = self.location or Location(city="Remote", country="India")

        return UserProfile(
            first_name=f_name,
            last_name=l_name,
            email=self.email or "candidate@example.com",
            phone=self.phone or "+1 555-0100",
            location=loc,
            linkedin_url=self.linkedin_url,
            github_url=self.github_url,
            portfolio_url=self.portfolio_url,
            website_url=self.website_url,
            education=self.education,
            experiences=self.experiences,
            projects=self.projects,
            skills=self.skills,
            certifications=self.certifications,
            languages=self.languages,
            work_authorization=work_authorization,
            notice_period=notice_period,
            expected_salary=expected_salary,
        )
