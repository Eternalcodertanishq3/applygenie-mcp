"""File upload handling for job application portals.

Handles various upload mechanisms across major ATS portals (Workday, Greenhouse, Lever, Ashby, Taleo):
1. Standard <input type='file'> elements (including hidden/stylized inputs)
2. Drag-and-drop upload zones via synthetic DataTransfer/DragEvent dispatch
3. Custom upload buttons and file picker triggers
4. Pre-upload file validation (existence, file size <= 10MB, allowed MIME types)
5. Post-upload verification (DOM filename chips, success checkmarks, remove buttons)
"""

import base64
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from applygenie.browser.form_detector import FormField

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt", ".rtf"}
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10MB common ATS limit

RESUME_CANDIDATE_SELECTORS = [
    'input[type="file"][accept*="pdf"]',
    'input[type="file"][id*="resume" i]',
    'input[type="file"][name*="resume" i]',
    'input[type="file"][aria-label*="resume" i]',
    'input[type="file"][data-qa*="resume" i]',
    'input[type="file"][data-testid*="resume" i]',
    'input[type="file"]',
]

COVER_LETTER_CANDIDATE_SELECTORS = [
    'input[type="file"][id*="cover" i]',
    'input[type="file"][name*="cover" i]',
    'input[type="file"][aria-label*="cover" i]',
    'input[type="file"][id*="letter" i]',
    'input[type="file"][data-qa*="cover" i]',
    'input[type="file"][data-testid*="cover" i]',
]

DROPZONE_SELECTORS = [
    'div[class*="dropzone" i]',
    'div[class*="file-upload" i]',
    'div[data-testid*="upload" i]',
    'div[data-qa*="upload" i]',
    '[aria-label*="drop" i]',
    'div:has-text("Drag and drop")',
]


@dataclass
class UploadResult:
    """Detailed result of an upload operation."""
    success: bool
    filename: str
    message: str
    target_selector: Optional[str] = None
    verification_status: str = "unverified"  # "verified", "failed", "unverified"


def validate_upload_file(filepath: str | Path) -> tuple[bool, str]:
    """Validate file existence, size, and extension before upload."""
    path = Path(filepath)
    if not path.exists():
        return False, f"File not found at {filepath}"
    if not path.is_file():
        return False, f"Path is not a regular file: {filepath}"
    if path.suffix.lower() not in ALLOWED_EXTENSIONS:
        return False, f"Unsupported file type '{path.suffix}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
    try:
        size = path.stat().st_size
        if size == 0:
            return False, f"File is empty (0 bytes): {filepath}"
        if size > MAX_FILE_SIZE_BYTES:
            return False, f"File exceeds 10MB limit ({size / (1024*1024):.1f}MB): {filepath}"
    except Exception as e:
        return False, f"Could not inspect file {filepath}: {e}"
    return True, "Valid"


def simulate_drag_and_drop(target: Any, dropzone_selector: str, filepath: str) -> bool:
    """Simulate HTML5 drag-and-drop on a dropzone element using base64 payload."""
    path = Path(filepath)
    if not path.exists():
        return False
    try:
        content_bytes = path.read_bytes()
        b64_content = base64.b64encode(content_bytes).decode("utf-8")
        filename = path.name
        mime_type = "application/pdf" if path.suffix.lower() == ".pdf" else "application/octet-stream"

        dnd_script = """
        ([sel, b64, fname, mtype]) => {
            function queryDeep(root, selector) {
                const direct = root.querySelector(selector);
                if (direct) return direct;
                const all = root.querySelectorAll('*');
                for (const node of all) {
                    if (node.shadowRoot) {
                        const hit = queryDeep(node.shadowRoot, selector);
                        if (hit) return hit;
                    }
                }
                return null;
            }
            const dropzone = queryDeep(document, sel);
            if (!dropzone) return false;
            
            const byteChars = atob(b64);
            const byteNums = new Array(byteChars.length);
            for (let i = 0; i < byteChars.length; i++) {
                byteNums[i] = byteChars.charCodeAt(i);
            }
            const byteArray = new Uint8Array(byteNums);
            const file = new File([byteArray], fname, { type: mtype });
            
            const dt = new DataTransfer();
            dt.items.add(file);
            
            dropzone.dispatchEvent(new DragEvent('dragenter', { bubbles: true, cancelable: true, dataTransfer: dt }));
            dropzone.dispatchEvent(new DragEvent('dragover', { bubbles: true, cancelable: true, dataTransfer: dt }));
            dropzone.dispatchEvent(new DragEvent('drop', { bubbles: true, cancelable: true, dataTransfer: dt }));
            return true;
        }
        """
        if hasattr(target, "evaluate"):
            res = target.evaluate(dnd_script, [dropzone_selector, b64_content, filename, mime_type])
            return bool(res)
        return False
    except Exception as e:
        logger.debug(f"Drag-and-drop simulation notice: {e}")
        return False


def verify_upload(page: Any, filename: str) -> bool:
    """Verify in the DOM that the uploaded file appears in an input[type=file] or upload chip."""
    try:
        verify_selectors = [
            f".file-upload-success:has-text('{filename}')",
            f"[data-testid*='file-card']:has-text('{filename}')",
            "button:has-text('Remove')",
            "button:has-text('Delete')",
            "[aria-label*='Remove' i]",
            "[aria-label*='Delete' i]",
            ".file-upload-success",
            "[data-testid*='file-card']",
        ]
        frames = getattr(page, "frames", [page]) if hasattr(page, "frames") and isinstance(page.frames, (list, tuple)) else [page]
        for frame in frames:
            if hasattr(frame, "evaluate"):
                try:
                    has_file = frame.evaluate(
                        "(fname) => Array.from(document.querySelectorAll('input[type=\"file\"]')).some(el => el.files && Array.from(el.files).some(f => f.name === fname))",
                        filename,
                    )
                    if has_file:
                        return True
                except Exception:
                    pass
            for sel in verify_selectors:
                if hasattr(frame, "locator"):
                    loc = frame.locator(sel)
                    if hasattr(loc, "count") and loc.count() > 0:
                        return True
        return False
    except Exception:
        return False


def upload_file(page: Any, selector: str, filepath: str) -> str:
    """Upload a file using Playwright set_input_files with fallback to drag-and-drop."""
    valid, msg = validate_upload_file(filepath)
    if not valid:
        return f"Error: {msg}"
        
    path = Path(filepath)
    try:
        # 1. Standard input type=file
        page.set_input_files(selector, str(path))
        return f"Successfully uploaded {path.name}"
    except Exception as e:
        logger.debug(f"Standard set_input_files failed on {selector}: {e}. Trying drag-and-drop fallback...")
        if simulate_drag_and_drop(page, selector, filepath):
            return f"Successfully uploaded {path.name} via dropzone"
        logger.error(f"Failed to upload file {filepath} using selector {selector}: {e}")
        return f"Error uploading file: {e}"


def upload_resume(
    page: Any,
    fields_or_path: Any = None,
    profile: Any = None,
    resume_path: str | Path | None = None,
) -> Any:
    """Locate resume upload target and upload file across main frame, iframes, and dropzones."""
    caller_wants_bool = False
    target_path = None
    fields = []

    if isinstance(fields_or_path, (str, Path)):
        target_path = str(fields_or_path)
        caller_wants_bool = True
    elif isinstance(fields_or_path, list):
        fields = fields_or_path
        target_path = str(resume_path) if resume_path else getattr(profile, "default_resume_path", None)
    else:
        target_path = str(resume_path) if resume_path else (str(fields_or_path) if fields_or_path else getattr(profile, "default_resume_path", None))

    if not target_path:
        err = "No default resume path found in profile"
        return False if caller_wants_bool else err
        
    valid, msg = validate_upload_file(target_path)
    if not valid:
        err = f"Error: {msg}"
        return False if caller_wants_bool else err
        
    path = Path(target_path)
    upload_fields = detect_upload_fields(fields)
    resume_fields = upload_fields.get("resume", [])
    
    # 1. If detected in form fields, attempt upload
    first_res = None
    if resume_fields:
        target_field = resume_fields[0]
        target_page = page
        if hasattr(page, "frames") and isinstance(page.frames, (list, tuple)) and getattr(target_field, "frame_index", 0) > 0:
            if target_field.frame_index < len(page.frames):
                target_page = page.frames[target_field.frame_index]
        first_res = upload_file(target_page, target_field.selector, str(path))
        if "Successfully" in first_res:
            return True if caller_wants_bool else first_res

    # 2. Modern ATS fallback: Locate input[type="file"] directly across frames
    frames = getattr(page, "frames", [page]) if hasattr(page, "frames") and isinstance(page.frames, (list, tuple)) else [page]
    for frame in frames:
        for sel in RESUME_CANDIDATE_SELECTORS:
            try:
                if hasattr(frame, "locator"):
                    loc = frame.locator(sel)
                    cnt = loc.count()
                    if cnt == 1:
                        frame.set_input_files(sel, str(path))
                        return True if caller_wants_bool else f"Successfully uploaded {path.name}"
                    if cnt > 1:
                        loc.first.set_input_files(str(path))
                        return True if caller_wants_bool else f"Successfully uploaded {path.name}"
                elif hasattr(frame, "set_input_files"):
                    frame.set_input_files(sel, str(path))
                    return True if caller_wants_bool else f"Successfully uploaded {path.name}"
            except Exception as e:
                logger.debug(f"Direct file input upload failed with selector '{sel}': {e}")
                continue

    # 3. Custom Dropzone Simulation Fallback
    for frame in frames:
        for drop_sel in DROPZONE_SELECTORS:
            try:
                if hasattr(frame, "locator") and frame.locator(drop_sel).count() > 0:
                    if simulate_drag_and_drop(frame, drop_sel, str(path)):
                        return True if caller_wants_bool else f"Successfully uploaded {path.name} via dropzone"
            except Exception:
                continue

    if caller_wants_bool:
        return False

    if not resume_fields:
        return "No resume upload field detected"
        
    return first_res or f"Failed to upload resume to detected field {resume_fields[0].selector}"


def upload_cover_letter(
    page: Any,
    fields_or_path: Any = None,
    profile: Any = None,
    cover_letter_path: str | Path | None = None,
) -> Any:
    """Locate cover letter upload target and upload file across main frame and iframes."""
    caller_wants_bool = False
    target_path = None
    fields = []

    if isinstance(fields_or_path, (str, Path)):
        target_path = str(fields_or_path)
        caller_wants_bool = True
    elif isinstance(fields_or_path, list):
        fields = fields_or_path
        target_path = str(cover_letter_path) if cover_letter_path else getattr(profile, "default_cover_letter_path", None)
    else:
        target_path = str(cover_letter_path) if cover_letter_path else (str(fields_or_path) if fields_or_path else getattr(profile, "default_cover_letter_path", None))

    if not target_path:
        err = "No default cover letter path found in profile"
        return False if caller_wants_bool else err
        
    valid, msg = validate_upload_file(target_path)
    if not valid:
        err = f"Error: {msg}"
        return False if caller_wants_bool else err
        
    path = Path(target_path)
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
            return True if caller_wants_bool else first_res
            
    # Direct input fallback across frames
    frames = getattr(page, "frames", [page]) if hasattr(page, "frames") and isinstance(page.frames, (list, tuple)) else [page]
    for frame in frames:
        for sel in COVER_LETTER_CANDIDATE_SELECTORS:
            try:
                if hasattr(frame, "locator"):
                    loc = frame.locator(sel)
                    cnt = loc.count()
                    if cnt == 1:
                        frame.set_input_files(sel, str(path))
                        return True if caller_wants_bool else f"Successfully uploaded {path.name}"
                    if cnt > 1:
                        loc.first.set_input_files(str(path))
                        return True if caller_wants_bool else f"Successfully uploaded {path.name}"
                elif hasattr(frame, "set_input_files"):
                    frame.set_input_files(sel, str(path))
                    return True if caller_wants_bool else f"Successfully uploaded {path.name}"
            except Exception as e:
                logger.debug(f"Direct cover letter upload failed with selector '{sel}': {e}")
                continue

    if caller_wants_bool:
        return False
            
    if not cl_fields:
        return "No cover letter upload field detected"
        
    return first_res or f"Failed to upload cover letter to detected field {cl_fields[0].selector}"


def detect_upload_fields(fields: list[FormField]) -> dict[str, list[FormField]]:
    """Categorize detected file fields into resume, cover letter, or other attachments."""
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
