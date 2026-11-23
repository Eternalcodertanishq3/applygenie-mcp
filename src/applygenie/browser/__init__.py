"""Browser automation layer for ApplyGenie — form detection, filling, file uploads, and stealth."""

from applygenie.browser.anti_detection import (
    ChallengeStatus,
    HardwareProfile,
    detect_challenge,
    generate_anti_detection_script,
    generate_bezier_curve,
    get_anti_detection_args,
    get_realistic_user_agent,
    get_realistic_viewport,
    human_click,
    human_delay,
    human_mouse_move,
    human_type,
    inject_anti_detection_scripts,
    wait_for_challenge_resolution,
)
from applygenie.browser.engine import BrowserContextPool, BrowserEngine
from applygenie.browser.file_uploader import (
    UploadResult,
    detect_upload_fields,
    simulate_drag_and_drop,
    upload_cover_letter,
    upload_file,
    upload_resume,
    validate_upload_file,
    verify_upload,
)
from applygenie.browser.form_detector import (
    FormField,
    WizardState,
    advance_wizard_step,
    detect_form_fields,
    detect_submit_button,
    detect_wizard_buttons,
    detect_wizard_state,
    get_form_summary,
)
from applygenie.browser.form_filler import (
    FillResult,
    detect_field_validation_error,
    dispatch_form_events,
    fill_form_fields,
    generate_fill_report,
    get_recovery_values,
    get_unfilled_fields,
    match_field_to_profile,
    resolve_profile_value,
)

__all__ = [
    # Engine & Context Pool
    "BrowserEngine",
    "BrowserContextPool",
    # Form Detection & Wizard
    "FormField",
    "WizardState",
    "detect_form_fields",
    "detect_submit_button",
    "detect_wizard_buttons",
    "detect_wizard_state",
    "advance_wizard_step",
    "get_form_summary",
    # Form Filling & Validation Recovery
    "FillResult",
    "fill_form_fields",
    "match_field_to_profile",
    "resolve_profile_value",
    "dispatch_form_events",
    "detect_field_validation_error",
    "get_recovery_values",
    "get_unfilled_fields",
    "generate_fill_report",
    # File Uploader
    "UploadResult",
    "upload_file",
    "upload_resume",
    "upload_cover_letter",
    "detect_upload_fields",
    "validate_upload_file",
    "simulate_drag_and_drop",
    "verify_upload",
    # Anti-Detection & Biometrics
    "ChallengeStatus",
    "HardwareProfile",
    "detect_challenge",
    "wait_for_challenge_resolution",
    "human_click",
    "human_type",
    "human_mouse_move",
    "human_delay",
    "generate_bezier_curve",
    "generate_anti_detection_script",
    "inject_anti_detection_scripts",
    "get_anti_detection_args",
    "get_realistic_user_agent",
    "get_realistic_viewport",
]
