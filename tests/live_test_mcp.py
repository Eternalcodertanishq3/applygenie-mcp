"""Live MCP Tool Invocation Verification Suite.

Tests actual live FastMCP tool invocations across all 6 operational pillars:
1. Candidate Profile & Resume Matching MCP tools
2. Deep Job Scraping & Extraction MCP tools
3. Application Tracker, Stage History, Interview Notes & Analytics MCP tools
4. Browser Automation & Form Handling MCP tools
5. Mock Interview Preparation MCP tools
6. Desktop Diagnostics MCP tools

Verifies parameter validation, error handling, structured responses, and state persistence.
"""

from __future__ import annotations

import json
import os
import pytest

from applygenie.server import mcp


def parse_result(result):
    """Extract string content or structured data from a FastMCP CallToolResult."""
    if hasattr(result, "structured_content") and result.structured_content:
        return result.structured_content
    if hasattr(result, "content") and result.content:
        first = result.content[0]
        if hasattr(first, "text"):
            text = first.text
            try:
                return json.loads(text)
            except Exception:
                return text
    return str(result)


# ============================================================================
# 1. Profile & Resume Matching MCP Tools
# ============================================================================

@pytest.mark.asyncio
async def test_mcp_profile_tools():
    """Live test profile setup, retrieval, summary, and updates via FastMCP."""
    setup_res = await mcp.call_tool("setup_user_profile", {
        "first_name": "Alex",
        "last_name": "Mercer",
        "email": "alex.mercer@example.com",
        "phone": "+1-555-019-2831",
        "city": "San Francisco",
        "state": "CA",
        "country": "USA",
        "skills": ["Python", "Go", "Distributed Systems", "Kubernetes", "Docker", "PostgreSQL"],
    })
    assert not setup_res.is_error

    # Summary
    res = await mcp.call_tool("get_user_profile_summary", {})
    assert not res.is_error
    data = parse_result(res)
    assert isinstance(data, dict)
    assert "email" in data
    assert "name" in data

    # Update profile attribute (using valid field 'notice_period')
    res_update = await mcp.call_tool("update_profile_attribute", {
        "field_name": "notice_period",
        "value": "30 days"
    })
    assert not res_update.is_error

    # Custom portal answer
    res_custom = await mcp.call_tool("save_portal_custom_answer", {
        "question_pattern": "What is your primary programming language?",
        "answer_text": "Python and Go"
    })
    assert not res_custom.is_error


@pytest.mark.asyncio
async def test_mcp_job_matching_and_tailored_pitch():
    """Live test resume-to-job matching and pitch generation via FastMCP."""
    job_desc = """
    Staff Systems Engineer at Stripe.
    We are seeking a senior infrastructure engineer with deep expertise in Python, Go, Distributed Systems,
    Kubernetes, Docker, and PostgreSQL. Experience scaling transactional databases is required.
    """

    # Match resume to job
    match_res = await mcp.call_tool("match_resume_to_job", {
        "job_description": job_desc
    })
    assert not match_res.is_error
    data = parse_result(match_res)
    assert isinstance(data, dict)
    match_data = data.get("match", data)
    assert "overall_score" in match_data or "match_score" in match_data
    assert "matched_skills" in match_data

    # Generate tailored pitch (cover letter)
    cl_res = await mcp.call_tool("generate_tailored_pitch", {
        "job_description": job_desc,
        "pitch_type": "cover_letter",
        "tone": "confident"
    })
    assert not cl_res.is_error
    cl_data = parse_result(cl_res)
    assert "pitch" in cl_data or len(str(cl_data)) > 50

    # Generate tailored pitch (recruiter outreach)
    outreach_res = await mcp.call_tool("generate_tailored_pitch", {
        "job_description": job_desc,
        "pitch_type": "recruiter_outreach",
        "tone": "conversational"
    })
    assert not outreach_res.is_error
    outreach_data = parse_result(outreach_res)
    assert "pitch" in outreach_data or len(str(outreach_data)) > 30


# ============================================================================
# 2. Deep Job Scraping & Extraction MCP Tools
# ============================================================================

@pytest.mark.asyncio
async def test_mcp_extract_job_details():
    """Live test extracting structured job details from text via FastMCP."""
    raw_text = """
    Title: Senior Cloud Infrastructure Architect
    Company: Snowflake
    Location: San Mateo, CA (Hybrid)
    Compensation: $190,000 - $260,000 / year

    About the Role:
    Snowflake is revolutionizing cloud data warehousing. We need an architect to scale core clusters.

    Requirements:
    - 7+ years of experience with Go, Rust, or Python.
    - Deep knowledge of Kubernetes, Docker, and AWS.
    - Experience with high throughput distributed caching.

    Benefits:
    - Comprehensive health benefits.
    - Generous equity grants.
    """
    res = await mcp.call_tool("extract_job_details", {
        "html_or_text": raw_text,
        "source_url": "https://snowflake.com/jobs/arch"
    })
    assert not res.is_error
    data = parse_result(res)
    job = data.get("job", data)
    assert isinstance(job, dict)
    assert "Architect" in job["title"] or "Senior Cloud" in job["title"]
    assert job["company"] == "Snowflake"
    assert len(job.get("skills", [])) >= 2


@pytest.mark.asyncio
async def test_mcp_scrape_job_posting_error_handling():
    """Test error handling when passing invalid URL to scrape_job_posting."""
    from fastmcp import Client
    async with Client(mcp) as client:
        res = await client.call_tool("scrape_job_posting", {"url": "not-a-valid-url"}, raise_on_error=False)
        result_text = str(parse_result(res)).lower()
        assert res.is_error or "invalid" in result_text or "error" in result_text or "failed" in result_text


# ============================================================================
# 3. Application Tracker, Timeline, Notes & Analytics MCP Tools
# ============================================================================

@pytest.mark.asyncio
async def test_mcp_tracker_full_lifecycle():
    """Live test tracking an application, logging timeline stages, adding interview notes, and analytics."""
    company_test_name = "Anthropic_Live_Test_Corp"

    # 1. Track Application
    res = await mcp.call_tool("track_application", {
        "company": company_test_name,
        "role": "AI Research Platform Engineer",
        "portal": "Greenhouse",
        "url": "https://boards.greenhouse.io/anthropic/jobs/101",
        "notes": "Applied via live MCP tool call",
        "salary_range": "$220,000 - $300,000",
        "location": "San Francisco, CA"
    })
    assert not res.is_error
    track_data = parse_result(res)
    app_id = track_data.get("id") or track_data.get("application_id", 1) if isinstance(track_data, dict) else 1

    try:
        # 2. Update Progress
        res_up = await mcp.call_tool("update_application_progress", {
            "application_id": app_id,
            "status": "screening",
            "notes": "Recruiter scheduled initial screening"
        })
        assert not res_up.is_error

        # 3. Log Stage History
        res_stage = await mcp.call_tool("log_application_stage", {
            "application_id": app_id,
            "stage": "interview",
            "notes": "Passed technical screening round",
            "changed_by": "user"
        })
        assert not res_stage.is_error

        # 4. Timeline verification
        res_tl = await mcp.call_tool("get_application_timeline", {
            "application_id": app_id
        })
        assert not res_tl.is_error
        data_tl = parse_result(res_tl)
        timeline = data_tl.get("result", data_tl.get("timeline", data_tl)) if isinstance(data_tl, dict) else data_tl
        assert isinstance(timeline, list)
        assert len(timeline) >= 2

        # 5. Add Interview Round Notes
        res_notes = await mcp.call_tool("add_interview_round_notes", {
            "application_id": app_id,
            "round_name": "Distributed Systems Technical",
            "notes": "Designed consistent hashing and Raft consensus",
            "interviewer_name": "Dave",
            "feedback_rating": 5,
            "questions_asked": "How do you handle split-brain?",
            "follow_up_tasks": "Send code repo link"
        })
        assert not res_notes.is_error

        # 6. Search Tracked Applications (FTS5)
        res_search = await mcp.call_tool("search_tracked_applications", {
            "query": company_test_name
        })
        assert not res_search.is_error
        search_data = parse_result(res_search)
        assert company_test_name in str(search_data)

        # 7. Get Analytics & Response Times
        res_analytics = await mcp.call_tool("get_application_analytics", {})
        assert not res_analytics.is_error
        analytics_data = parse_result(res_analytics)
        assert "total_applications" in analytics_data or "stats" in analytics_data

        res_resp = await mcp.call_tool("get_response_time_analytics", {})
        assert not res_resp.is_error

        # 8. Export Applications (JSON)
        res_export = await mcp.call_tool("export_applications", {
            "format": "json"
        })
        assert not res_export.is_error
        export_content = parse_result(res_export)
        assert isinstance(export_content, dict)
        assert export_content.get("status") == "success"
        exported_file = export_content.get("filepath")
        assert exported_file and os.path.exists(exported_file)
        with open(exported_file, "r", encoding="utf-8") as f:
            file_text = f.read()
        assert company_test_name in file_text

    finally:
        # Cleanup created application
        await mcp.call_tool("delete_application", {"application_id": app_id})


# ============================================================================
# 4. Mock Interview Preparation MCP Tools
# ============================================================================

@pytest.mark.asyncio
async def test_mcp_interview_tools():
    """Live test mock interview session, coding hints, and STAR behavioral coaching."""
    # 1. Start coding interview
    res_start = await mcp.call_tool("start_mock_interview", {
        "interview_type": "coding",
        "company": "Stripe",
        "difficulty": "medium"
    })
    assert not res_start.is_error
    session = parse_result(res_start)
    assert isinstance(session, dict)
    assert session.get("status") == "started"

    # 2. Get Hint ladder
    res_hint = await mcp.call_tool("get_coding_hint", {})
    assert not res_hint.is_error
    hint_data = parse_result(res_hint)
    assert "hint" in str(hint_data).lower() or "prompt" in str(hint_data).lower()

    # 3. Analyze STAR behavioral answer
    star_answer = (
        "Situation: In my previous role at Stripe, our storage cluster experienced high latency spikes under 100k QPS. "
        "Task: I was responsible for diagnosing the bottleneck and restoring the SLA. "
        "Action: I profiled the locking contention, implemented partition sharding, and tuned the Raft replication buffers. "
        "Result: Latency dropped by 80% and we maintained 99.999% availability throughout Black Friday."
    )
    res_star = await mcp.call_tool("analyze_behavioral_star_answer", {
        "response_text": star_answer
    })
    assert not res_star.is_error
    star_feedback = parse_result(res_star)
    assert isinstance(star_feedback, dict)

    # 4. Generate scorecard
    res_card = await mcp.call_tool("generate_interview_scorecard", {
        "interview_type": "coding",
        "score_1": 4,
        "score_2": 5,
        "score_3": 4,
        "score_4": 5
    })
    assert not res_card.is_error


# ============================================================================
# 5. Desktop Diagnostics MCP Tools
# ============================================================================

@pytest.mark.asyncio
async def test_mcp_desktop_diagnostics():
    """Live test non-destructive screen and diagnostics queries via FastMCP."""
    # Screen size
    size_res = await mcp.call_tool("get_screen_size", {})
    assert not size_res.is_error
    size_data = parse_result(size_res)
    assert "monitors" in size_data or "total_monitors" in size_data

    # Mouse position
    pos_res = await mcp.call_tool("get_mouse_position", {})
    assert not pos_res.is_error
    pos_data = parse_result(pos_res)
    assert "x" in pos_data and "y" in pos_data

    # Action history
    hist_res = await mcp.call_tool("get_action_history", {"last_n": 5})
    assert not hist_res.is_error
