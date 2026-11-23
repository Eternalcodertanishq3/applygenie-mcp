"""Exporting utilities for scraped job postings (Markdown, JSON, CSV).

Provides structured formatting and file persistence for single and batch job postings.
"""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any

from applygenie.scraper.models import JobPosting


def export_to_json(jobs: JobPosting | list[JobPosting], indent: int = 2) -> str:
    """Serialize one or more JobPostings to a JSON string."""
    if isinstance(jobs, JobPosting):
        return jobs.model_dump_json(indent=indent)
    
    # List of jobs
    data = [job.model_dump(mode="json") for job in jobs]
    return json.dumps(data, indent=indent, ensure_ascii=False)


def export_to_markdown(job: JobPosting) -> str:
    """Format a single JobPosting into a comprehensive, readable Markdown report."""
    salary_str = job.salary.formatted if job.salary else "Not specified"
    remote_str = job.location.remote_policy.value.replace("_", " ").title()

    lines = [
        f"# {job.title}",
        f"**Company:** {job.company}  ",
        f"**Location:** {job.location.display_location}  ",
        f"**Employment Type:** {job.employment_type.value.replace('_', ' ').title()}  ",
        f"**Remote Policy:** {remote_str}  ",
        f"**Compensation:** {salary_str}  ",
        f"**ATS Source:** {job.source_ats.title()}  ",
        f"**Job URL:** [{job.url}]({job.url})  ",
    ]

    if job.application_url and job.application_url != job.url:
        lines.append(f"**Apply Direct:** [{job.application_url}]({job.application_url})  ")
    if job.posted_date:
        lines.append(f"**Posted Date:** {job.posted_date}  ")
    if job.deadline:
        lines.append(f"**Application Deadline:** {job.deadline}  ")

    lines.append("\n---\n")

    # Skills section
    if job.skills:
        lines.append("## 🛠️ Required Technical Skills\n")
        skills_tags = " ".join([f"`{skill}`" for skill in job.skills])
        lines.append(f"{skills_tags}\n")

    # Overview
    if job.company_overview:
        lines.append("## 🏢 Company Overview\n")
        lines.append(f"{job.company_overview}\n")

    # Responsibilities
    if job.responsibilities:
        lines.append("## 📋 Responsibilities\n")
        for resp in job.responsibilities:
            lines.append(f"- {resp}")
        lines.append("")

    # Requirements
    if job.requirements:
        lines.append("## 🎯 Qualifications & Requirements\n")
        for req in job.requirements:
            lines.append(f"- {req}")
        lines.append("")

    # Benefits
    if job.benefits:
        lines.append("## 🎁 Benefits & Perks\n")
        for ben in job.benefits:
            lines.append(f"- {ben}")
        lines.append("")

    # Full Clean Description
    if job.description_clean:
        lines.append("## 📄 Full Description\n")
        lines.append(job.description_clean)
        lines.append("")

    return "\n".join(lines).strip()


def export_batch_to_markdown(jobs: list[JobPosting]) -> str:
    """Format a collection of jobs into a unified Markdown summary with a comparison table."""
    if not jobs:
        return "# Job Scraping Summary\n\nNo jobs to display."

    lines = [
        f"# Job Listings Report ({len(jobs)} Positions)\n",
        "| # | Job Title | Company | Location | Remote | Type | Compensation | Source |",
        "|---|-----------|---------|----------|--------|------|--------------|--------|",
    ]

    for idx, job in enumerate(jobs, 1):
        salary_str = job.salary.formatted if job.salary else "N/A"
        loc_str = job.location.display_location
        remote_str = job.location.remote_policy.value.title()
        type_str = job.employment_type.value.title()
        source_str = job.source_ats.title()
        title_link = f"[{job.title}]({job.url})"
        lines.append(
            f"| {idx} | {title_link} | {job.company} | {loc_str} | {remote_str} | {type_str} | {salary_str} | {source_str} |"
        )

    lines.append("\n---\n")

    for idx, job in enumerate(jobs, 1):
        lines.append(f"## Position {idx}: {job.title} at {job.company}\n")
        lines.append(export_to_markdown(job))
        lines.append("\n---\n")

    return "\n".join(lines).strip()


def export_to_csv(jobs: list[JobPosting]) -> str:
    """Export a list of JobPosting objects to CSV format."""
    output = io.StringIO()
    writer = csv.writer(output)

    headers = [
        "Title",
        "Company",
        "Location",
        "Employment Type",
        "Remote Policy",
        "Salary Min",
        "Salary Max",
        "Salary Currency",
        "Salary Period",
        "Salary Formatted",
        "Skills",
        "Skills Count",
        "Requirements Count",
        "Responsibilities Count",
        "Benefits Count",
        "Posted Date",
        "Deadline",
        "Source ATS",
        "URL",
        "Application URL",
        "ID",
    ]
    writer.writerow(headers)

    for job in jobs:
        sal_min = job.salary.min_amount if job.salary else ""
        sal_max = job.salary.max_amount if job.salary else ""
        sal_curr = job.salary.currency if job.salary else ""
        sal_per = job.salary.period if job.salary else ""
        sal_fmt = job.salary.formatted if job.salary else ""
        skills_str = "; ".join(job.skills)

        writer.writerow([
            job.title,
            job.company,
            job.location.display_location,
            job.employment_type.value,
            job.location.remote_policy.value,
            sal_min,
            sal_max,
            sal_curr,
            sal_per,
            sal_fmt,
            skills_str,
            len(job.skills),
            len(job.requirements),
            len(job.responsibilities),
            len(job.benefits),
            job.posted_date or "",
            job.deadline or "",
            job.source_ats,
            job.url,
            job.application_url or "",
            job.id,
        ])

    return output.getvalue()


def save_to_file(content: str, filepath: str | Path) -> Path:
    """Write content to a file, ensuring parent directories exist."""
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path
