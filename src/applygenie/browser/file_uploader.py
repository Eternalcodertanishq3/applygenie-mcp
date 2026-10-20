"""File upload handling for job application portals.

Handles various upload mechanisms:
1. Standard <input type='file'> elements
2. Drag-and-drop upload zones
3. Custom upload buttons
"""

import logging
from pathlib import Path
from typing import Any

from applygenie.browser.form_detector import FormField

logger = logging.getLogger(__name__)

def upload_file(page: Any, selector: str, filepath: str) -> str:
    path = Path(filepath)
    if not path.exists():
        return f"Error: File not found at {filepath}"
        
    try:
        # Standard input type=file
        page.set_input_files(selector, str(path))
        return f"Successfully uploaded {path.name}"
    except Exception as e:
        logger.error(f"Failed to upload file {filepath} using selector {selector}: {e}")
        return f"Error uploading file: {e}"

def upload_resume(page: Any, fields: list[FormField], profile: Any, resume_path: str | None = None) -> str:
    target_path = resume_path or getattr(profile, "default_resume_path", None)
    if not target_path:
        return "No default resume path found in profile"
        
    path = Path(target_path)
    if not path.exists():
        return f"Error: File not found at {target_path}"
        
    upload_fields = detect_upload_fields(fields)
    resume_fields = upload_fields.get("resume", [])
    
    # 1. If detected in visible fields, attempt upload
    first_res = None
    if resume_fields:
        target_field = resume_fields[0]
        target_page = page
        if hasattr(page, "frames") and isinstance(page.frames, (list, tuple)) and getattr(target_field, "frame_index", 0) > 0:
            if target_field.frame_index < len(page.frames):
                target_page = page.frames[target_field.frame_index]
        first_res = upload_file(target_page, target_field.selector, str(path))
        if "Successfully" in first_res:
            return first_res

    # 2. Modern ATS fallback: Locate input[type="file"] directly (even if hidden by CSS) across frames
    candidate_selectors = [
        'input[type="file"][accept*="pdf"]',
        'input[type="file"][id*="resume" i]',
        'input[type="file"][name*="resume" i]',
        'input[type="file"][aria-label*="resume" i]',
        'input[type="file"]',
    ]
    frames = getattr(page, "frames", [page]) if hasattr(page, "frames") and isinstance(page.frames, (list, tuple)) else [page]
    for frame in frames:
        for sel in candidate_selectors:
            try:
                if hasattr(frame, "locator"):
                    loc = frame.locator(sel)
                    if loc.count() > 0:
                        frame.set_input_files(sel, str(path))
                        return f"Successfully uploaded {path.name}"
                elif hasattr(frame, "set_input_files"):
                    frame.set_input_files(sel, str(path))
                    return f"Successfully uploaded {path.name}"
            except Exception as e:
                logger.debug(f"Direct file input upload failed with selector '{sel}': {e}")
                continue

    if not resume_fields:
        return "No resume upload field detected"
        
    return first_res or f"Failed to upload resume to detected field {resume_fields[0].selector}"

def upload_cover_letter(page: Any, fields: list[FormField], profile: Any, cover_letter_path: str | None = None) -> str:
    target_path = cover_letter_path or getattr(profile, "default_cover_letter_path", None)
    if not target_path:
        return "No default cover letter path found in profile"
        
    path = Path(target_path)
    if not path.exists():
        return f"Error: File not found at {target_path}"
        
    upload_fields = detect_upload_fields(fields)
    cl_fields = upload_fields.get("cover_letter", [])
    
    first_res = None
    if cl_fields:
        target_field = cl_fields[0]
        target_page = page
        if hasattr(page, "frames") and isinstance(page.frames, (list, tuple)) and getattr(target_field, "frame_index", 0) > 0:
            if target_field.frame_index < len(page.frames):
                target_page = page.frames[target_field.frame_index]
        first_res = upload_file(target_page, target_field.selector, str(path))
        if "Successfully" in first_res:
            return first_res
            
    # Direct input fallback across frames
    candidate_selectors = [
        'input[type="file"][id*="cover" i]',
        'input[type="file"][name*="cover" i]',
        'input[type="file"][aria-label*="cover" i]',
        'input[type="file"][id*="letter" i]',
    ]
    frames = getattr(page, "frames", [page]) if hasattr(page, "frames") and isinstance(page.frames, (list, tuple)) else [page]
    for frame in frames:
        for sel in candidate_selectors:
            try:
                if hasattr(frame, "locator"):
                    loc = frame.locator(sel)
                    if loc.count() > 0:
                        frame.set_input_files(sel, str(path))
                        return f"Successfully uploaded {path.name}"
                elif hasattr(frame, "set_input_files"):
                    frame.set_input_files(sel, str(path))
                    return f"Successfully uploaded {path.name}"
            except Exception as e:
                logger.debug(f"Direct cover letter upload failed with selector '{sel}': {e}")
                continue
            
    if not cl_fields:
        return "No cover letter upload field detected"
        
    return first_res or f"Failed to upload cover letter to detected field {cl_fields[0].selector}"

def detect_upload_fields(fields: list[FormField]) -> dict[str, list[FormField]]:
    categorized: dict[str, list[FormField]] = {
        "resume": [],
        "cover_letter": [],
        "other": []
    }
    
    file_fields = [f for f in fields if f.field_type == "file"]
    
    for field in file_fields:
        label = (field.label or field.name or "").lower()
        if "resume" in label or "cv" in label or "curriculum vitae" in label:
            categorized["resume"].append(field)
        elif "cover" in label and "letter" in label:
            categorized["cover_letter"].append(field)
        else:
            categorized["other"].append(field)
            
    return categorized
