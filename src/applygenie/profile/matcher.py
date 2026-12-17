"""Resume-to-Job matching engine, keyword gap analysis, and tailored cover letter generator."""

import logging
import re
from typing import Any
from pydantic import BaseModel, Field

from applygenie.profile.schema import (
    Experience,
    ParsedResume,
    Project,
    UserProfile,
)
from applygenie.profile.resume_parser import (
    extract_skills_with_ontology,
    ALIAS_LOOKUP,
)

logger = logging.getLogger(__name__)


class MatchResult(BaseModel):
    """Detailed score breakdown and gap analysis from matching resume to job description."""

    overall_score: float = Field(..., description="Overall match percentage from 0 to 100")
    skill_match_score: float = Field(..., description="Technical skill overlap percentage")
    experience_match_score: float = Field(..., description="Experience years and seniority score")
    education_match_score: float = Field(..., description="Education criteria match score")
    title_match_score: float = Field(..., description="Role title and domain alignment score")
    
    matched_skills: list[str] = Field(default_factory=list, description="Skills present in both resume and job")
    missing_skills: list[str] = Field(default_factory=list, description="Skills required by job but missing in profile")
    bonus_skills: list[str] = Field(default_factory=list, description="Candidate skills that add extra value")
    
    required_years: float | None = Field(default=None, description="Years of experience requested by job")
    candidate_years: float = Field(default=0.0, description="Total years of candidate experience")
    experience_gap_years: float = Field(default=0.0, description="Deficit in years of experience, if any")

    keyword_overlap_percent: float = Field(default=0.0, description="Keyword intersection percentage")
    match_breakdown: dict[str, float] = Field(default_factory=dict, description="Component weight breakdown")
    
    strengths: list[str] = Field(default_factory=list, description="Key candidate strengths for this role")
    gaps: list[str] = Field(default_factory=list, description="Critical missing requirements or weak spots")
    recommendations: list[str] = Field(default_factory=list, description="Actionable tips to improve interview odds")


def _extract_job_data(job: dict[str, Any] | str) -> dict[str, Any]:
    """Normalize input job representation into a standardized dictionary."""
    if isinstance(job, str):
        stripped = job.strip()
        # Heuristic extraction of title and company from unstructured JD text
        inferred_title = ""
        inferred_company = ""
        title_m = re.search(
            r"(?:^|\n)\s*(?:role|title|position|job title)\s*[:\-]\s*([^\n|]{2,80})",
            stripped,
            re.IGNORECASE,
        )
        if title_m:
            inferred_title = title_m.group(1).strip()
        comp_m = re.search(
            r"(?:^|\n)\s*(?:company|organization|employer)\s*[:\-]\s*([^\n|]{2,60})",
            stripped,
            re.IGNORECASE,
        )
        if comp_m:
            inferred_company = comp_m.group(1).strip()
        else:
            at_m = re.search(
                r"\b(?:at|join)\s+([A-Z][A-Za-z0-9&\.\-]*(?:\s+[A-Z][A-Za-z0-9&\.\-]*){0,2})\b",
                stripped,
            )
            if at_m and at_m.group(1).lower() not in {"the", "a", "an", "our"}:
                inferred_company = at_m.group(1).strip()
        return {
            "title": inferred_title,
            "company": inferred_company,
            "description": stripped,
            "skills": [],
            "requirements": [],
        }

    title = job.get("title") or job.get("role") or ""
    company = job.get("company") or job.get("company_name") or ""
    description = job.get("description") or job.get("job_description") or ""
    skills = job.get("skills") or job.get("required_skills") or []
    requirements = job.get("requirements") or []

    if isinstance(requirements, list):
        req_text = "\n".join(str(r) for r in requirements)
    else:
        req_text = str(requirements)

    full_text = f"{title}\n{company}\n{description}\n{req_text}\n"
    if skills:
        full_text += " ".join(skills)

    return {
        "title": title,
        "company": company,
        "description": full_text,
        "raw_description": description,
        "explicit_skills": skills if isinstance(skills, list) else [],
    }


def _extract_profile_skills(profile: UserProfile | ParsedResume | dict[str, Any]) -> set[str]:
    """Extract canonicalized skills set from UserProfile, ParsedResume, or dict."""
    raw_skills: list[str] = []
    if isinstance(profile, (UserProfile, ParsedResume)):
        raw_skills = list(profile.skills)
        # Also include skills from experiences and projects
        for exp in profile.experiences:
            raw_skills.extend(exp.skills_used)
        for proj in profile.projects:
            raw_skills.extend(proj.tech_stack)
    elif isinstance(profile, dict):
        raw_skills = list(profile.get("skills") or [])
        for exp in profile.get("experiences") or []:
            if isinstance(exp, dict):
                raw_skills.extend(exp.get("skills_used") or [])
        for proj in profile.get("projects") or []:
            if isinstance(proj, dict):
                raw_skills.extend(proj.get("tech_stack") or [])

    # Canonicalize skills using ontology
    canonical_skills: set[str] = set()
    for s in raw_skills:
        s_norm = s.strip().lower()
        if s_norm in ALIAS_LOOKUP:
            canonical_skills.add(ALIAS_LOOKUP[s_norm])
        else:
            canonical_skills.add(s.strip())

    return canonical_skills


def _extract_job_skills(job_data: dict[str, Any]) -> set[str]:
    """Extract canonical skills requested in the job posting."""
    job_text = job_data.get("description", "")
    explicit = job_data.get("explicit_skills", [])

    ontology_res = extract_skills_with_ontology(job_text)
    detected_skills = set(ontology_res["all_skills"])

    for s in explicit:
        s_norm = str(s).strip().lower()
        if s_norm in ALIAS_LOOKUP:
            detected_skills.add(ALIAS_LOOKUP[s_norm])
        else:
            detected_skills.add(str(s).strip())

    return detected_skills


def _extract_required_years(text: str) -> float | None:
    """Extract required years of experience mentioned in job description."""
    patterns = [
        r"(\d+(?:\.\d+)?)\s*(?:\+|plus)?\s*(?:-\s*\d+\s*)?years?(?:\s+of)?\s+experience\b",
        r"(?:minimum|at\s+least)\s+(\d+(?:\.\d+)?)\s*years?",
        r"(\d+(?:\.\d+)?)\s*to\s*\d+\s*years?(?:\s+of)?\s+experience\b",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            try:
                return float(m.group(1))
            except ValueError:
                continue
    return None


def match_resume_to_job(
    profile: UserProfile | ParsedResume | dict[str, Any],
    job: dict[str, Any] | str,
) -> MatchResult:
    """Compare candidate profile against job description and return detailed match metrics."""
    job_data = _extract_job_data(job)
    job_desc = job_data["description"]
    if not job_desc.strip():
        raise ValueError("Job description cannot be empty.")

    # 1. Skills Matching
    cand_skills = _extract_profile_skills(profile)
    job_skills = _extract_job_skills(job_data)

    matched = sorted(cand_skills.intersection(job_skills))
    missing = sorted(job_skills - cand_skills)
    bonus = sorted(cand_skills - job_skills)

    if job_skills:
        skill_score = (len(matched) / len(job_skills)) * 100.0
    else:
        skill_score = 0.0  # Honest zero overlap when JD lists no recognized skills

    skill_score = min(round(skill_score, 1), 100.0)

    # 2. Experience & Seniority Matching
    req_years = _extract_required_years(job_desc)

    cand_years = 0.0
    if isinstance(profile, (UserProfile, ParsedResume)):
        cand_years = profile.years_of_experience if hasattr(profile, "years_of_experience") else 0.0
        if not cand_years and profile.experiences:
            cand_years = sum(1.0 for _ in profile.experiences)
    elif isinstance(profile, dict):
        cand_years = float(profile.get("years_of_experience") or 0.0)
        if not cand_years and profile.get("experiences"):
            cand_years = len(profile.get("experiences")) * 1.0

    if req_years is not None and req_years > 0:
        if cand_years >= req_years:
            exp_score = 100.0
            gap_years = 0.0
        else:
            gap_years = round(req_years - cand_years, 1)
            ratio = cand_years / req_years
            exp_score = max(round(ratio * 100.0, 1), 20.0)
    else:
        exp_score = min(60.0 + cand_years * 8.0, 95.0) if cand_years > 0 else 50.0
        gap_years = 0.0

    # 3. Role Title Alignment
    job_title = job_data.get("title", "").lower()
    title_score = 50.0
    if job_title:
        title_words = set(re.findall(r"\w+", job_title))
        cand_titles = []
        if isinstance(profile, (UserProfile, ParsedResume)):
            cand_titles = [e.title.lower() for e in profile.experiences]
        elif isinstance(profile, dict):
            cand_titles = [e.get("title", "").lower() for e in profile.get("experiences", []) if isinstance(e, dict)]

        cand_title_words = set()
        for t in cand_titles:
            cand_title_words.update(re.findall(r"\w+", t))

        common_words = title_words.intersection(cand_title_words)
        if common_words:
            title_score = min(70.0 + len(common_words) * 15.0, 100.0)
        else:
            title_score = 45.0

    # 4. Education Matching
    has_degree = False
    if isinstance(profile, (UserProfile, ParsedResume)) and profile.education:
        has_degree = True
    elif isinstance(profile, dict) and profile.get("education"):
        has_degree = True

    edu_score = 75.0 if has_degree else 50.0
    if "phd" in job_desc.lower() or "doctorate" in job_desc.lower():
        edu_score = 70.0 if not has_degree else 85.0
    elif "master" in job_desc.lower():
        edu_score = 80.0 if not has_degree else 95.0
    elif "bachelor" in job_desc.lower() or "degree" in job_desc.lower():
        edu_score = 80.0 if not has_degree else 100.0

    # 5. Composite Weighted Overall Score
    # Weights: Skills: 45%, Experience: 30%, Title Alignment: 15%, Education: 10%
    overall = (
        skill_score * 0.45
        + exp_score * 0.30
        + title_score * 0.15
        + edu_score * 0.10
    )
    overall_score = round(overall, 1)

    # 6. Strengths, Gaps, and Recommendations
    strengths: list[str] = []
    gaps: list[str] = []
    recommendations: list[str] = []

    if matched:
        strengths.append(f"Strong match on core technical skills: {', '.join(matched[:6])}")
    if cand_years > 0 and (req_years is None or cand_years >= req_years):
        strengths.append(f"Meets or exceeds required experience ({cand_years} years accumulated)")

    if missing:
        top_missing = missing[:5]
        gaps.append(f"Missing required keywords/technologies: {', '.join(top_missing)}")
        recommendations.append(
            f"Incorporate project or course experience highlighting {', '.join(top_missing[:3])} to pass ATS filters."
        )

    if req_years and cand_years < req_years:
        gaps.append(f"Years of experience ({cand_years} yrs) below requested ({req_years} yrs).")
        recommendations.append(
            "Emphasize impact velocity, complexity of past projects, and full ownership of deliverables."
        )

    if not recommendations:
        recommendations.append("Profile shows strong alignment. Emphasize metrics and measurable ROI during interviews.")

    breakdown = {
        "technical_skills_weight": 0.45,
        "technical_skills_score": skill_score,
        "experience_weight": 0.30,
        "experience_score": exp_score,
        "title_alignment_weight": 0.15,
        "title_alignment_score": title_score,
        "education_weight": 0.10,
        "education_score": edu_score,
    }

    overlap_pct = round((len(matched) / max(len(job_skills), 1)) * 100.0, 1)

    return MatchResult(
        overall_score=overall_score,
        skill_match_score=skill_score,
        experience_match_score=exp_score,
        education_match_score=edu_score,
        title_match_score=title_score,
        matched_skills=matched,
        missing_skills=missing,
        bonus_skills=bonus[:8],
        required_years=req_years,
        candidate_years=cand_years,
        experience_gap_years=gap_years,
        keyword_overlap_percent=overlap_pct,
        match_breakdown=breakdown,
        strengths=strengths,
        gaps=gaps,
        recommendations=recommendations,
    )


# ============================================================================
# 9. Customized Cover Letter & Pitch Generator
# ============================================================================

def generate_cover_letter(
    profile: UserProfile | ParsedResume | dict[str, Any],
    job: dict[str, Any] | str,
    tone: str = "professional",
    custom_emphasis: list[str] | None = None,
) -> str:
    """Generate a highly targeted, persuasive cover letter customized to candidate and job requirements."""
    job_data = _extract_job_data(job)
    role_name = job_data.get("title") or "Software Engineer"
    company_name = job_data.get("company") or "the Team"

    # Candidate details
    if isinstance(profile, (UserProfile, ParsedResume)):
        cand_name = profile.full_name or "Candidate"
        email = profile.email or ""
        phone = profile.phone or ""
        latest_exp = profile.latest_experience if hasattr(profile, "latest_experience") else (profile.experiences[0] if profile.experiences else None)
        projects = profile.projects
        skills = profile.skills
    elif isinstance(profile, dict):
        first = profile.get("first_name", "")
        last = profile.get("last_name", "")
        cand_name = f"{first} {last}".strip() or "Candidate"
        email = profile.get("email", "")
        phone = profile.get("phone", "")
        exps = profile.get("experiences") or []
        latest_exp = exps[0] if exps else None
        projects = profile.get("projects") or []
        skills = profile.get("skills") or []
    else:
        cand_name = "Candidate"
        email, phone = "", ""
        latest_exp = None
        projects, skills = [], []

    # Match skills to highlight
    job_skills = _extract_job_skills(job_data)
    cand_skill_set = _extract_profile_skills(profile)
    key_matching = sorted(cand_skill_set.intersection(job_skills))
    if not key_matching and skills:
        key_matching = skills[:4]

    skills_highlight = ", ".join(key_matching[:5]) if key_matching else "modern software engineering and cloud technologies"

    # Latest role mention
    latest_role_phrase = ""
    if latest_exp:
        if isinstance(latest_exp, Experience):
            latest_role_phrase = f"In my recent role as {latest_exp.title} at {latest_exp.company}, "
        elif isinstance(latest_exp, dict):
            latest_role_phrase = f"In my recent role as {latest_exp.get('title', 'Engineer')} at {latest_exp.get('company', 'Organization')}, "

    # Project highlight
    project_phrase = ""
    if projects:
        p = projects[0]
        p_name = p.name if isinstance(p, Project) else p.get("name", "Key Project")
        p_desc = p.description if isinstance(p, Project) else p.get("description", "")
        # First sentence of description
        p_first = p_desc.split(".")[0].strip() if p_desc else ""
        if p_first:
            lowered = p_first if (len(p_first) >= 2 and p_first[:2].isupper()) else (p_first[0].lower() + p_first[1:])
            project_phrase = f"For instance, my work on {p_name} involved {lowered}."

    # Tone adjustments
    if tone.lower() == "enthusiastic":
        opening = f"I am thrilled to apply for the {role_name} position at {company_name}."
        culture_line = f"I have followed {company_name}'s innovation and would be excited to contribute directly to your team's mission."
    elif tone.lower() == "concise":
        opening = f"Please accept this application for the {role_name} position at {company_name}."
        culture_line = "My background directly addresses the key technical competencies you require."
    else:  # professional
        opening = f"I am writing to express my strong interest in the {role_name} opportunity at {company_name}."
        culture_line = f"Given {company_name}'s track record of engineering excellence, I am eager to bring my technical background and problem-solving drive to your team."

    emphasis_line = ""
    if custom_emphasis:
        emphasis_line = f" Specifically, I bring deep domain expertise in {', '.join(custom_emphasis)}."

    paragraphs = [
        f"Dear Hiring Team at {company_name},",
        f"{opening} With extensive hands-on experience in {skills_highlight},{emphasis_line} I am confident in my ability to immediately add value to your initiatives.",
        f"{latest_role_phrase}I focused on architecting resilient solutions, optimizing system performance, and driving developer velocity. {project_phrase}",
        f"{culture_line} I welcome the opportunity to discuss how my experience and technical skill set align with your goals for the {role_name} role.",
        "Thank you for your time and consideration.",
        f"Sincerely,\n{cand_name}\n{email} | {phone}".strip(),
    ]

    return "\n\n".join(paragraphs)


def generate_tailored_pitch(
    profile: UserProfile | ParsedResume | dict[str, Any],
    job: dict[str, Any] | str,
    pitch_type: str = "elevator",
) -> str:
    """Generate concise tailored elevator pitches or recruiter connection messages."""
    job_data = _extract_job_data(job)
    role_name = job_data.get("title") or "Software Engineer"
    company_name = job_data.get("company") or "your company"

    cand_skills = _extract_profile_skills(profile)
    job_skills = _extract_job_skills(job_data)
    matching = sorted(cand_skills.intersection(job_skills))
    matched_str = ", ".join(matching[:4]) if matching else "modern scalable systems"

    if isinstance(profile, (UserProfile, ParsedResume)):
        cand_name = profile.full_name or "Engineer"
        years = profile.years_of_experience if hasattr(profile, "years_of_experience") else 3.0
    elif isinstance(profile, dict):
        first = profile.get("first_name", "")
        last = profile.get("last_name", "")
        cand_name = f"{first} {last}".strip() or "Engineer"
        years = float(profile.get("years_of_experience") or 3.0)
    else:
        cand_name = "Engineer"
        years = 3.0

    if pitch_type.lower() == "recruiter_dm":
        return (
            f"Hi! I noticed the {role_name} role at {company_name}. With {years}+ years of experience "
            f"specializing in {matched_str}, I’ve delivered production systems with high reliability and throughput. "
            f"Would love to connect and share how my background aligns with your team's current milestones!"
        )
    elif pitch_type.lower() == "application_note":
        return (
            f"{cand_name} — {years}+ years building robust systems with {matched_str}. "
            f"Excited about {company_name}'s {role_name} position and ready to drive measurable engineering impact."
        )
    else:  # elevator pitch
        return (
            f"I am a {role_name} with {years}+ years of experience specializing in {matched_str}. "
            f"I focus on shipping resilient, high-performance applications and am excited to bring my technical expertise "
            f"to the {role_name} opening at {company_name}."
        )
