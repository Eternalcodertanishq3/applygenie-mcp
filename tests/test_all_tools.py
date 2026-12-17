"""Comprehensive Tool, Resource, Prompt, and Annotation Verification Suite.

Validates all 82 registered MCP tools, 6 MCP resources (including 3 SEP-1865 MCP Apps),
3 MCP prompts, and explicit boolean declarations for all 4 modern MCP hints:
1. readOnlyHint
2. destructiveHint
3. idempotentHint
4. openWorldHint
"""

import pytest
from applygenie.server import (
    FORM_REVIEW_URI,
    INTERVIEW_BOARD_URI,
    TRACKER_DASHBOARD_URI,
    mcp,
)

EXPECTED_TOOLS = [
    # 1. Desktop Control (17)
    "screenshot",
    "get_screen_size",
    "mouse_click",
    "mouse_move",
    "mouse_scroll",
    "mouse_drag",
    "get_mouse_position",
    "type_text_input",
    "press_keyboard_key",
    "list_open_windows",
    "focus_app_window",
    "minimize_app_window",
    "maximize_app_window",
    "get_current_window",
    "search_windows",
    "wait_seconds",
    "get_action_history",

    # 2. Profile Management & Resume Matching (12)
    "get_user_profile",
    "get_user_profile_summary",
    "setup_user_profile",
    "update_profile_attribute",
    "add_work_experience",
    "add_education_entry",
    "add_project_entry",
    "save_portal_custom_answer",
    "parse_resume_file",
    "import_resume_to_profile",
    "match_resume_to_job",
    "generate_tailored_pitch",

    # 3. Deep Job Scraping & Extraction (4)
    "scrape_job_posting",
    "batch_scrape_jobs",
    "scrape_career_page",
    "extract_job_details",

    # 4. Browser Automation, Multi-Tab & DevTools Observability (19)
    "browser_open",
    "browser_navigate",
    "browser_get_page_text",
    "browser_get_page_screenshot",
    "browser_get_accessibility_tree",
    "browser_detect_form_fields",
    "browser_fill_detected_form",
    "browser_advance_wizard_step",
    "browser_upload_resume",
    "browser_upload_cover_letter",
    "browser_submit_form",
    "browser_close",
    "browser_list_pages",
    "browser_new_page",
    "browser_select_page",
    "browser_close_page",
    "browser_list_network_requests",
    "browser_list_console_messages",
    "browser_handle_dialog",

    # 5. Application Tracker, Timeline & Analytics (13)
    "track_application",
    "update_application_progress",
    "log_application_stage",
    "get_application_timeline",
    "add_interview_round_notes",
    "get_tracked_applications",
    "search_tracked_applications",
    "export_applications",
    "import_applications_data",
    "get_application_analytics",
    "delete_application",
    "get_weekly_application_velocity",
    "get_response_time_analytics",

    # 6. Mock Interview Engine (5)
    "start_mock_interview",
    "get_coding_hint",
    "analyze_behavioral_star_answer",
    "advance_system_design_interview",
    "generate_interview_scorecard",

    # 7. Interactive SEP-1865 MCP App Entrypoints & App-Only Tools (12)
    "open_form_review",
    "open_tracker_dashboard",
    "open_interview_board",
    "app_get_form_state",
    "app_apply_form_edits",
    "app_submit_browser_form",
    "app_get_tracker_snapshot",
    "app_update_application_status",
    "app_start_mock_interview",
    "app_request_coding_hint",
    "app_analyze_star",
    "app_advance_system_design",
]


@pytest.mark.asyncio
async def test_all_tools_registered():
    tools = await mcp.list_tools()
    tool_names = {t.name for t in tools}
    assert len(tools) == len(EXPECTED_TOOLS), f"Expected {len(EXPECTED_TOOLS)} tools, found {len(tools)}"
    for expected in EXPECTED_TOOLS:
        assert expected in tool_names, f"Missing expected tool: {expected}"


@pytest.mark.asyncio
async def test_all_tools_have_m8ven_annotations():
    tools = await mcp.list_tools()
    for tool in tools:
        assert tool.annotations is not None, f"Tool {tool.name} missing annotations"
        data = tool.annotations.model_dump(by_alias=True)
        for hint in ["readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint"]:
            assert hint in data, f"Tool {tool.name} missing {hint}"
            assert isinstance(data[hint], bool), f"Tool {tool.name} {hint} is not boolean: {data[hint]}"


@pytest.mark.asyncio
async def test_all_tools_have_descriptions():
    tools = await mcp.list_tools()
    for tool in tools:
        assert tool.description and len(tool.description.strip()) > 10, f"Tool {tool.name} lacks meaningful description"


@pytest.mark.asyncio
async def test_resources_prompts_and_mcp_apps_registered():
    resources = await mcp.list_resources()
    res_by_uri = {str(r.uri): r for r in resources}
    expected_uris = {
        "applygenie://profile",
        "applygenie://tracker/analytics",
        "applygenie://logs/recent",
        FORM_REVIEW_URI,
        TRACKER_DASHBOARD_URI,
        INTERVIEW_BOARD_URI,
    }
    assert expected_uris.issubset(set(res_by_uri.keys()))
    for ui_uri in (FORM_REVIEW_URI, TRACKER_DASHBOARD_URI, INTERVIEW_BOARD_URI):
        assert res_by_uri[ui_uri].mime_type == "text/html;profile=mcp-app"

    prompts = await mcp.list_prompts()
    prompt_names = {p.name for p in prompts}
    assert {"apply_to_job_pipeline", "mock_interview_session", "resume_gap_review"}.issubset(prompt_names)
