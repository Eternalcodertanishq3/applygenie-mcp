"""ApplyGenie End-to-End Job Search, Matching & Application Workflow.

This script demonstrates the complete programmatic pipeline:
1. Parsing candidate resume & loading structured profile
2. Deeply scraping a job posting (or extracting details)
3. Matching candidate credentials against job requirements
4. Generating tailored outreach & cover letters
5. Logging the application in the SQLite database with timeline tracking
6. Inspecting funnel analytics and application velocity
"""

import asyncio
import json
from pathlib import Path

from applygenie.profile.manager import load_profile, create_profile
from applygenie.profile.schema import Location, Education, Experience, Project
from applygenie.profile.matcher import match_resume_to_job, generate_cover_letter, generate_tailored_pitch
from applygenie.scraper.engine import extract_job_details
from applygenie.scraper.exporter import export_to_markdown
from applygenie.tracker.models import log_application, get_application, update_application_status
from applygenie.tracker.analytics import get_application_stats, get_full_analytics_dashboard


# Sample job posting HTML for offline deterministic execution
SAMPLE_JOB_HTML = """
<html>
<head><title>Senior Distributed Systems Engineer - Stripe</title></head>
<body>
    <main>
        <h1>Senior Distributed Systems Engineer</h1>
        <div class="company">Stripe</div>
        <div class="location">Seattle, WA (Remote Friendly)</div>
        <div class="salary">$180,000 - $230,000 per year</div>
        <div class="job-description">
            <h2>About the Role</h2>
            <p>We are seeking an experienced software engineer to architect high-throughput financial ledgers.</p>
            <h2>Responsibilities</h2>
            <ul>
                <li>Architect scalable distributed payment ledgers processing 50k transactions/sec.</li>
                <li>Design fault-tolerant APIs and event-driven data pipelines.</li>
                <li>Mentor junior engineers and maintain high availability SLAs.</li>
            </ul>
            <h2>Requirements</h2>
            <ul>
                <li>5+ years of software development experience with Python, Go, or Rust.</li>
                <li>Deep expertise in PostgreSQL, Redis, Kafka, and Kubernetes.</li>
                <li>Strong background in distributed consensus, concurrency, and transaction isolation.</li>
                <li>Experience with AWS cloud infrastructure and Terraform.</li>
            </ul>
            <h2>Benefits</h2>
            <ul>
                <li>Comprehensive health, dental, and vision insurance.</li>
                <li>Competitive equity package and 401(k) matching.</li>
                <li>Annual learning and development stipend.</li>
            </ul>
        </div>
    </main>
</body>
</html>
"""


def setup_demo_profile():
    """Ensure a rich candidate profile exists for demonstration."""
    prof = load_profile()
    if prof:
        return prof

    return create_profile(
        first_name="Alex",
        last_name="Mercer",
        email="alex.mercer@example.com",
        phone="+1 206-555-0149",
        location=Location(city="Seattle", state="WA", country="USA"),
        linkedin_url="https://linkedin.com/in/alex-mercer-dev",
        github_url="https://github.com/alex-mercer",
        skills=["Python", "Go", "PostgreSQL", "Redis", "Kafka", "Docker", "Kubernetes", "AWS", "gRPC"],
        notice_period="2 weeks",
        willing_to_relocate=False,
    )


def main():
    print("=" * 70)
    print("🧞‍♂️ APPLYGENIE END-TO-END JOB SEARCH & MATCHING WORKFLOW 🧞‍♂️")
    print("=" * 70)

    # 1. Candidate Profile Setup
    print("\n[Step 1/6] Loading Candidate Profile...")
    profile = setup_demo_profile()
    print(f"  ✓ Candidate: {profile.full_name} ({profile.email})")
    print(f"  ✓ Skills: {', '.join(profile.skills[:6])}...")

    # 2. Deep Job Scraping & Parsing
    print("\n[Step 2/6] Deeply Scraping & Parsing Job Posting...")
    job = extract_job_details(SAMPLE_JOB_HTML, url="https://stripe.com/jobs/distributed-systems-senior")
    print(f"  ✓ Extracted Title: {job.title}")
    print(f"  ✓ Extracted Company: {job.company}")
    print(f"  ✓ Remote Policy: {job.location.remote_policy.value}")
    if job.salary:
        print(f"  ✓ Normalized Compensation: {job.salary.formatted}")
    print(f"  ✓ Extracted Skills: {', '.join(job.skills)}")

    # 3. Resume-to-Job Matching & Score Breakdown
    print("\n[Step 3/6] Computing Resume-to-Job Match Score...")
    match = match_resume_to_job(profile, job.model_dump())
    print(f"  🎯 Overall Match Score: {match.overall_score:.1f}%")
    print(f"  ✓ Skill Overlap: {match.skill_match_score:.1f}%")
    print(f"  ✓ Matched Skills: {', '.join(match.matched_skills)}")
    if match.missing_skills:
        print(f"  ⚠️ Missing Skills: {', '.join(match.missing_skills)}")
    print(f"  ✓ Key Strength: {match.strengths[0] if match.strengths else 'Strong match'}")

    # 4. Tailored Outreach & Pitch Generation
    print("\n[Step 4/6] Generating Tailored Recruiter Note & Pitch...")
    pitch = generate_tailored_pitch(profile, job.model_dump(), pitch_type="recruiter_dm")
    print("  --- RECRUITER OUTREACH NOTE ---")
    print(f"  \"{pitch}\"")

    cover_letter = generate_cover_letter(profile, job.model_dump(), tone="professional")
    print("\n  --- CUSTOMIZED COVER LETTER (EXCERPT) ---")
    print("  " + "\n  ".join(cover_letter.split("\n\n")[:2]))

    # 5. Application Tracking & Timeline Initialization
    print("\n[Step 5/6] Recording Application in Local SQLite Database...")
    app_id = log_application(
        company=job.company,
        role=job.title,
        portal="Stripe Careers",
        url=job.url,
        resume_used="Alex_Mercer_Backend_Resume.pdf",
        salary_range=job.salary.formatted if job.salary else None,
        location=job.location.display_location,
        remote_type=job.location.remote_policy.value,
        notes="Applied via ApplyGenie automated workflow.",
    )
    print(f"  ✓ Application successfully logged with ID #{app_id}")

    # Transition stage to screening
    update_msg = update_application_status(app_id, "screening", notes="Recruiter reached out via email.")
    print(f"  ✓ {update_msg}")

    # 6. Funnel Analytics & Reporting
    print("\n[Step 6/6] Querying Search Funnel Analytics...")
    stats = get_application_stats()
    print(f"  ✓ Total Tracked Applications: {stats['total_applications']}")
    print(f"  ✓ Interview Conversion Rate: {stats['interview_rate']}")
    print(f"  ✓ Funnel Applied -> Screening: {stats['funnel_conversion']['applied_to_screening_rate']}")

    print("\n" + "=" * 70)
    print("✨ End-to-end workflow completed successfully!")
    print("=" * 70)


if __name__ == "__main__":
    main()
