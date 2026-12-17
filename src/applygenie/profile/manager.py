"""User profile manager — CRUD operations on local JSON profile file and resume synchronization."""

import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Any

try:
    from applygenie.config import PROFILE_PATH
except ImportError:
    PROFILE_PATH = Path(os.environ.get("APPLYGENIE_PROFILE_PATH", Path.home() / ".applygenie" / "profile.json"))

from applygenie.profile.schema import (
    UserProfile,
    Education,
    Experience,
    Project,
    Certification,
)
from applygenie.profile.resume_parser import (
    parse_resume_file,
    parse_resume_text,
    extract_skills_with_ontology,
    extract_career_trajectory,
)

logger = logging.getLogger(__name__)


def load_profile() -> UserProfile | None:
    """Load profile from PROFILE_PATH, return None if not exists."""
    path = Path(PROFILE_PATH)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return UserProfile.model_validate(data)
    except Exception as e:
        logger.error(f"Failed to load profile: {e}")
        return None


def save_profile(profile: UserProfile) -> str:
    """Save profile to PROFILE_PATH atomically, return filepath."""
    path = Path(PROFILE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    content = profile.model_dump_json(indent=2)

    tmp_path = None
    try:
        # Write to a temporary file in the same directory to ensure atomic rename
        with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8", suffix=".tmp") as tmp_file:
            tmp_path = Path(tmp_file.name)
            tmp_file.write(content)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path and tmp_path.exists():
            try:
                tmp_path.unlink()
            except Exception:
                pass
        raise
    return str(path)


def create_profile(preserve_history: bool = True, **kwargs) -> UserProfile:
    """Create or update profile from keyword args, optionally preserving existing history."""
    existing = load_profile() if preserve_history else None
    if existing:
        for attr in (
            "education",
            "experiences",
            "projects",
            "certifications",
            "languages",
            "custom_answers",
            "resumes",
            "preferred_locations",
        ):
            if attr not in kwargs or kwargs[attr] is None:
                kwargs[attr] = getattr(existing, attr)
        for opt_attr in (
            "date_of_birth",
            "gender",
            "expected_salary",
            "eeo_data",
            "website_url",
            "default_cover_letter_path",
        ):
            if opt_attr not in kwargs:
                kwargs[opt_attr] = getattr(existing, opt_attr)
        if "skills" not in kwargs or not kwargs["skills"]:
            kwargs["skills"] = existing.skills
    profile = UserProfile(**kwargs)
    save_profile(profile)
    return profile


def update_profile_field(field: str, value: Any) -> UserProfile:
    """Update a validated top-level UserProfile field."""
    profile = load_profile()
    if not profile:
        raise ValueError("Profile not found")
    if field not in UserProfile.model_fields:
        raise ValueError(f"Invalid profile field: '{field}'")
    data = profile.model_dump()
    data[field] = value
    validated = UserProfile.model_validate(data)
    save_profile(validated)
    return validated


def add_education(education: Education) -> UserProfile:
    """Append to education list."""
    profile = load_profile()
    if not profile:
        raise ValueError("Profile not found")
    profile.education.append(education)
    save_profile(profile)
    return profile


def add_experience(experience: Experience) -> UserProfile:
    """Append to experiences list."""
    profile = load_profile()
    if not profile:
        raise ValueError("Profile not found")
    profile.experiences.append(experience)
    save_profile(profile)
    return profile


def add_project(project: Project) -> UserProfile:
    """Append to projects list."""
    profile = load_profile()
    if not profile:
        raise ValueError("Profile not found")
    profile.projects.append(project)
    save_profile(profile)
    return profile


def add_certification(cert: Certification) -> UserProfile:
    """Append to certifications list."""
    profile = load_profile()
    if not profile:
        raise ValueError("Profile not found")
    profile.certifications.append(cert)
    save_profile(profile)
    return profile


def add_skill(skill: str) -> UserProfile:
    """Append to skills list if not present."""
    profile = load_profile()
    if not profile:
        raise ValueError("Profile not found")
    if skill not in profile.skills:
        profile.skills.append(skill)
    save_profile(profile)
    return profile


def update_skills(skills: list[str]) -> UserProfile:
    """Bulk update candidate skills, merging and normalizing with ontology."""
    profile = load_profile()
    if not profile:
        raise ValueError("Profile not found")
    existing_lower = {s.lower(): s for s in profile.skills}
    for sk in skills:
        cleaned = sk.strip()
        if cleaned and cleaned.lower() not in existing_lower:
            profile.skills.append(cleaned)
            existing_lower[cleaned.lower()] = cleaned
    save_profile(profile)
    return profile


def save_custom_answer(question: str, answer: str) -> UserProfile:
    """Save reusable custom answer."""
    profile = load_profile()
    if not profile:
        raise ValueError("Profile not found")
    profile.custom_answers[question] = answer
    save_profile(profile)
    return profile


def import_profile_from_resume(filepath_or_text: str | Path, overwrite: bool = False) -> UserProfile:
    """Parse a resume file or text into an ApplyGenie profile and save it."""
    path = Path(str(filepath_or_text))
    if path.exists() and path.is_file():
        parsed = parse_resume_file(path)
    else:
        parsed = parse_resume_text(str(filepath_or_text))

    existing = load_profile()
    if existing and not overwrite:
        # Merge parsed resume data into existing profile
        if parsed.skills:
            existing_skills = set(existing.skills)
            for s in parsed.skills:
                if s not in existing_skills:
                    existing.skills.append(s)
        if parsed.experiences:
            existing_roles = {(e.company.lower(), e.title.lower()) for e in existing.experiences}
            for e in parsed.experiences:
                if (e.company.lower(), e.title.lower()) not in existing_roles:
                    existing.experiences.append(e)
        if parsed.projects:
            existing_projs = {p.name.lower() for p in existing.projects}
            for p in parsed.projects:
                if p.name.lower() not in existing_projs:
                    existing.projects.append(p)
        save_profile(existing)
        return existing
    else:
        new_prof = parsed.to_user_profile()
        save_profile(new_prof)
        return new_prof


def get_profile_skills_categorized() -> dict[str, list[str]]:
    """Return profile skills organized by ontology category."""
    profile = load_profile()
    if not profile or not profile.skills:
        return {}
    res = extract_skills_with_ontology(" ".join(profile.skills))
    return res["categorized"]


def get_profile_chronology() -> dict[str, Any]:
    """Return detailed career trajectory, timeline, and employment gaps."""
    profile = load_profile()
    if not profile or not profile.experiences:
        return {"total_years": 0.0, "total_companies": 0, "gaps": [], "progression": []}
    traj = extract_career_trajectory(profile.experiences)
    return traj.model_dump()


def get_profile_summary() -> dict[str, Any]:
    """Return a concise summary of the candidate profile."""
    profile = load_profile()
    if not profile:
        return {}
    return {
        "name": profile.full_name,
        "email": profile.email,
        "phone": profile.phone,
        "skills_count": len(profile.skills),
        "experience_count": len(profile.experiences),
        "education_count": len(profile.education),
        "projects_count": len(profile.projects),
        "latest_education": profile.latest_education.degree if profile.latest_education else None,
        "years_of_experience": profile.years_of_experience,
    }


def export_profile_for_form() -> dict[str, Any]:
    """Return flat dict suitable for form field mapping."""
    profile = load_profile()
    if not profile:
        return {}

    flat = {
        "first_name": profile.first_name,
        "last_name": profile.last_name,
        "email": profile.email,
        "phone": profile.phone,
        "city": profile.location.city,
        "state": profile.location.state or "",
        "country": profile.location.country,
        "pin_code": profile.location.pin_code or "",
        "linkedin_url": profile.linkedin_url or "",
        "github_url": profile.github_url or "",
        "portfolio_url": profile.portfolio_url or "",
        "website_url": profile.website_url or "",
        "work_authorization": profile.work_authorization.value,
        "willing_to_relocate": "Yes" if profile.willing_to_relocate else "No",
        "notice_period": profile.notice_period,
    }
    return flat
