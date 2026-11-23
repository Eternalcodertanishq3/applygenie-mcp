"""Comprehensive tests for advanced profile parsing, job matching, SQLite FTS5, timeline tracking, and analytics."""

import json
from pathlib import Path
import pytest

from applygenie.profile.schema import (
    Education,
    Experience,
    Location,
    ParsedResume,
    Project,
    SkillCategory,
    UserProfile,
    WorkAuthorization,
)
from applygenie.profile.resume_parser import (
    extract_resume_text,
    extract_sections,
    extract_contact_info,
    extract_skills_with_ontology,
    extract_experience_chronology,
    extract_career_trajectory,
    extract_project_highlights,
    extract_metrics_from_text,
    parse_resume_text,
    parse_resume_to_profile,
    ALIAS_LOOKUP,
    SKILL_ONTOLOGY,
)
from applygenie.profile.matcher import (
    match_resume_to_job,
    generate_cover_letter,
    generate_tailored_pitch,
    MatchResult,
)
from applygenie.profile.manager import (
    create_profile,
    load_profile,
    save_profile,
    update_skills,
    import_profile_from_resume,
    get_profile_skills_categorized,
    get_profile_chronology,
)
from applygenie.tracker.database import initialize_database
from applygenie.tracker.models import (
    log_application,
    update_application_status,
    get_application,
    list_applications,
    search_applications,
    log_application_stage,
    get_application_timeline,
    add_interview_note,
    get_interview_notes,
    update_interview_note,
    delete_interview_note,
    export_applications,
    import_applications,
)
from applygenie.tracker.analytics import (
    get_application_stats,
    get_weekly_application_velocity,
    get_response_time_metrics,
    get_full_analytics_dashboard,
)


SAMPLE_RESUME_TEXT = """
Sarah Jenkins
sarah.jenkins@example.com | (415) 890-1234 | San Francisco, CA | https://linkedin.com/in/sarahjenkins | https://github.com/sarahjenkins

PROFESSIONAL SUMMARY
Senior Full-Stack Engineer with 5+ years of experience designing high-throughput distributed architectures using Python, FastAPI, React, and Kubernetes.

TECHNICAL SKILLS
Languages: Python, TypeScript, Go, SQL, Bash
Frameworks: FastAPI, Django, React, Next.js, Node.js
Databases: PostgreSQL, Redis, MongoDB, Snowflake
DevOps & Cloud: AWS, Docker, Kubernetes, Terraform, CI/CD, GitHub Actions
Testing: Pytest, Playwright, Jest

WORK EXPERIENCE
Senior Backend Engineer at Stripe
Jan 2022 - Present
- Architected payment reconciliation microservices processing $40M daily volume with FastAPI and PostgreSQL.
- Reduced API endpoint p99 response times from 350ms to 45ms (87% latency reduction).
- Led Kubernetes container orchestration across 6 AWS regions.

Software Engineer at Deliverr
Jun 2019 - Dec 2021
- Built automated inventory allocation engine using Python, Celery, and Redis.
- Implemented CI/CD deployment pipelines cutting build times by 40%.

PROJECTS
CloudScale | Python, FastAPI, Docker
- Open-source autoscaling framework with 1.5k GitHub stars.
- Decreased idle cloud compute costs by $25k/month across 500+ microservices.

EDUCATION
Bachelor of Science in Computer Science
University of California, Berkeley
2015 - 2019 | GPA: 3.8 / 4.0
"""


def test_resume_semantic_parsing_and_ontology():
    parsed = parse_resume_text(SAMPLE_RESUME_TEXT)

    assert parsed.full_name == "Sarah Jenkins"
    assert parsed.email == "sarah.jenkins@example.com"
    assert parsed.phone == "(415) 890-1234"
    assert parsed.linkedin_url == "https://linkedin.com/in/sarahjenkins"
    assert parsed.github_url == "https://github.com/sarahjenkins"

    # Skills ontology
    assert "Python" in parsed.skills
    assert "FastAPI" in parsed.skills
    assert "Kubernetes" in parsed.skills
    assert "PostgreSQL" in parsed.skills
    assert "React" in parsed.skills

    # Category checks
    assert "Python" in parsed.categorized_skills[SkillCategory.LANGUAGES.value]
    assert "FastAPI" in parsed.categorized_skills[SkillCategory.FRAMEWORKS.value]
    assert "Kubernetes" in parsed.categorized_skills[SkillCategory.CLOUD_DEVOPS.value]
    assert "PostgreSQL" in parsed.categorized_skills[SkillCategory.DATABASES.value]

    # Experience Chronology
    assert len(parsed.experiences) == 2
    stripe_exp = parsed.experiences[0]
    assert stripe_exp.company == "Stripe"
    assert stripe_exp.title == "Senior Backend Engineer"
    assert len(stripe_exp.highlights) >= 2

    # Career trajectory
    assert parsed.trajectory is not None
    assert parsed.trajectory.total_years >= 4.0
    assert parsed.trajectory.current_or_latest_company == "Stripe"

    # Project highlights & metrics
    assert len(parsed.projects) >= 1
    p = parsed.projects[0]
    assert p.name == "CloudScale"
    assert any("25k" in m or "1.5k" in m or "%" in m for m in parsed.extracted_metrics)

    # Convert to UserProfile
    prof = parsed.to_user_profile()
    assert isinstance(prof, UserProfile)
    assert prof.first_name == "Sarah"
    assert prof.last_name == "Jenkins"
    assert prof.email == "sarah.jenkins@example.com"


def test_resume_to_job_matching_and_content_generation():
    parsed = parse_resume_text(SAMPLE_RESUME_TEXT)

    job_posting = {
        "title": "Senior Distributed Systems Engineer",
        "company": "Supabase",
        "description": """
        Supabase is seeking a Senior Backend Engineer (4+ years experience) to scale our database platform.
        You will work on our global real-time backend infrastructure.
        Requirements:
        - Deep expertise in Python, Go, and PostgreSQL.
        - Experience with Kubernetes, Docker, and AWS.
        - Familiarity with Rust and Kafka is a huge plus.
        - Proven record optimizing high-throughput distributed systems.
        """,
    }

    match = match_resume_to_job(parsed, job_posting)
    assert isinstance(match, MatchResult)
    assert match.overall_score >= 60.0
    assert "PostgreSQL" in match.matched_skills
    assert "Python" in match.matched_skills
    assert "Kubernetes" in match.matched_skills

    # Missing keywords identified
    assert "Rust" in match.missing_skills or "Kafka" in match.missing_skills
    assert len(match.strengths) >= 1
    assert len(match.recommendations) >= 1

    # Cover letter generation
    cl = generate_cover_letter(parsed, job_posting, tone="professional")
    assert "Supabase" in cl
    assert "Senior Distributed Systems Engineer" in cl
    assert "Sarah Jenkins" in cl
    assert "Stripe" in cl

    # Tailored pitch generation
    pitch = generate_tailored_pitch(parsed, job_posting, pitch_type="recruiter_dm")
    assert "Supabase" in pitch
    assert "Senior Distributed Systems Engineer" in pitch


def test_profile_manager_advanced_helpers(tmp_path, monkeypatch):
    test_prof_file = tmp_path / "test_prof_adv.json"
    monkeypatch.setattr("applygenie.profile.manager.PROFILE_PATH", test_prof_file)

    prof = create_profile(
        first_name="Alex",
        last_name="Mercer",
        email="alex@example.com",
        phone="555-0144",
        location=Location(city="Austin", country="USA"),
        skills=["Python", "FastAPI"],
    )

    # Bulk update skills
    updated = update_skills(["Docker", "PostgreSQL", "React"])
    assert "Docker" in updated.skills
    assert "PostgreSQL" in updated.skills

    # Categorized skills
    cat = get_profile_skills_categorized()
    assert SkillCategory.LANGUAGES.value in cat
    assert "Python" in cat[SkillCategory.LANGUAGES.value]

    # Import profile from resume text
    merged = import_profile_from_resume(SAMPLE_RESUME_TEXT, overwrite=False)
    assert "Kubernetes" in merged.skills
    assert len(merged.experiences) >= 2


def test_tracker_timeline_and_fts_search(tmp_path, monkeypatch):
    test_db = tmp_path / "test_tracker_adv.db"
    monkeypatch.setattr("applygenie.tracker.database.DATABASE_PATH", test_db)
    initialize_database()

    app_id = log_application(
        company="Anthropic",
        role="Research Engineer - Agentic Alignment",
        portal="Lever",
        url="https://jobs.lever.co/anthropic/123",
        notes="Tailored prompt engineering and PyTorch resume.",
        salary_range="$220k - $300k",
        location="San Francisco, CA",
    )

    # Timeline initialized
    timeline = get_application_timeline(app_id)
    assert len(timeline) >= 1
    assert timeline[0]["stage"] == "applied"

    # Stage transitions
    log_application_stage(app_id, "screening", "Passed recruiter screen.")
    log_application_stage(app_id, "interview", "Technical architecture round scheduled.")

    updated_timeline = get_application_timeline(app_id)
    assert len(updated_timeline) == 3
    assert updated_timeline[-1]["stage"] == "interview"

    # FTS5 search
    results = search_applications("Anthropic")
    assert len(results) == 1
    assert results[0]["company"] == "Anthropic"

    # Prefix search
    res_prefix = search_applications("Align*")
    assert len(res_prefix) == 1
    assert res_prefix[0]["role"] == "Research Engineer - Agentic Alignment"


def test_tracker_interview_notes(tmp_path, monkeypatch):
    test_db = tmp_path / "test_tracker_iv.db"
    monkeypatch.setattr("applygenie.tracker.database.DATABASE_PATH", test_db)
    initialize_database()

    app_id = log_application(company="OpenAI", role="System Engineer")

    note_id = add_interview_note(
        app_id=app_id,
        round_name="Technical Round 1",
        interviewer_name="Dr. Smith",
        interviewer_title="Principal Architect",
        feedback_rating=5,
        notes="Detailed discussion on distributed key-value store architecture.",
        questions_asked=["How does Raft consensus handle network partitions?", "Explain WAL checkpointing."],
        follow_up_tasks="Send code sample for custom LRU cache.",
    )

    notes = get_interview_notes(app_id)
    assert len(notes) == 1
    assert notes[0]["round_name"] == "Technical Round 1"
    assert notes[0]["interviewer_name"] == "Dr. Smith"
    assert isinstance(notes[0]["questions_asked"], list)
    assert len(notes[0]["questions_asked"]) == 2

    # Update note
    ok = update_interview_note(note_id, notes="Updated: Strong performance on concurrency.")
    assert ok is True
    updated_notes = get_interview_notes(app_id)
    assert "concurrency" in updated_notes[0]["notes"]

    # Delete note
    deleted = delete_interview_note(note_id)
    assert deleted is True
    assert len(get_interview_notes(app_id)) == 0


def test_tracker_export_and_import(tmp_path, monkeypatch):
    test_db = tmp_path / "test_tracker_exp.db"
    monkeypatch.setattr("applygenie.tracker.database.DATABASE_PATH", test_db)
    initialize_database()

    app_id = log_application(company="Databricks", role="Core Engine Developer", portal="Greenhouse")
    log_application_stage(app_id, "interview", "System design stage")
    add_interview_note(app_id, "Architecture", notes="Excellent feedback")

    # Export to JSON
    json_path = tmp_path / "export.json"
    export_res = export_applications(filepath=json_path, format="json")
    assert json_path.exists()
    assert "Databricks" in json_path.read_text(encoding="utf-8")

    # Export to CSV
    csv_str = export_applications(format="csv")
    assert "Databricks" in csv_str
    assert "Core Engine Developer" in csv_str

    # Test Import into fresh DB
    test_db2 = tmp_path / "test_tracker_imp.db"
    monkeypatch.setattr("applygenie.tracker.database.DATABASE_PATH", test_db2)
    initialize_database()

    imp_res = import_applications(json_path)
    assert imp_res["status"] == "success"
    assert imp_res["imported"] == 1

    imported_apps = list_applications(company="Databricks")
    assert len(imported_apps) == 1
    imp_timeline = get_application_timeline(imported_apps[0]["id"])
    assert len(imp_timeline) >= 1


def test_tracker_analytics_and_conversion_rates(tmp_path, monkeypatch):
    test_db = tmp_path / "test_tracker_analytics.db"
    monkeypatch.setattr("applygenie.tracker.database.DATABASE_PATH", test_db)
    initialize_database()

    # Create cohort of applications
    id1 = log_application(company="Company A", role="Role 1", portal="Greenhouse")
    update_application_status(id1, "screening")
    update_application_status(id1, "interview")
    update_application_status(id1, "offer")
    update_application_status(id1, "accepted")

    id2 = log_application(company="Company B", role="Role 2", portal="Lever")
    update_application_status(id2, "screening")
    update_application_status(id2, "interview")
    update_application_status(id2, "rejected")

    id3 = log_application(company="Company C", role="Role 3", portal="LinkedIn")
    # Left at 'applied'

    stats = get_application_stats()
    assert stats["total_applications"] == 3
    assert stats["funnel_conversion"]["screening_count"] == 2
    assert stats["funnel_conversion"]["interview_count"] == 2
    assert stats["funnel_conversion"]["offer_count"] == 1
    assert stats["funnel_conversion"]["accepted_count"] == 1

    # Velocity
    velocity = get_weekly_application_velocity(weeks=4)
    assert len(velocity) >= 1
    assert velocity[0]["count"] == 3

    # Response times
    resp_metrics = get_response_time_metrics()
    assert resp_metrics is not None
    assert "average_response_days" in resp_metrics

    # Full Dashboard
    dashboard = get_full_analytics_dashboard()
    assert "overview" in dashboard
    assert "funnel" in dashboard
    assert "velocity" in dashboard
    assert "response_metrics" in dashboard
