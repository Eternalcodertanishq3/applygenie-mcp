"""Intelligent form filling with user profile mapping.

Maps detected form fields to user profile data using:
1. Hardcoded common field mappings (fast path)
2. Semantic label matching via LLM (fallback for unknown fields)
"""

import logging
import re
from dataclasses import dataclass
from typing import Any

from applygenie.browser.form_detector import FormField
from applygenie.profile.schema import UserProfile

logger = logging.getLogger(__name__)

@dataclass
class FillResult:
    field: FormField
    value_used: str | None
    filled: bool
    source: str  # "profile", "custom_answer", "user_input_needed", "skipped"
    message: str
    validation_error: str | None = None
    recovered: bool = False
    retries: int = 0

COMMON_FIELD_MAP = {
    "first name": "first_name",
    "last name": "last_name",
    "full name": "full_name",
    "name": "full_name",
    "email": "email",
    "phone": "phone",
    "mobile": "phone",
    "linkedin": "linkedin_url",
    "github": "github_url",
    "portfolio": "portfolio_url",
    "website": "website_url",
    "city": "location.city",
    "state": "location.state",
    "country": "location.country",
    "zip": "location.pin_code",
    "pin code": "location.pin_code",
    "postal code": "location.pin_code",
    "university": "latest_education.university",
    "college": "latest_education.university",
    "school": "latest_education.university",
    "degree": "latest_education.degree",
    "gpa": "latest_education.gpa",
    "graduation year": "latest_education.graduation_year",
    "current company": "latest_experience.company",
    "company name": "latest_experience.company",
    "company": "latest_experience.company",
    "current title": "latest_experience.title",
    "job title": "latest_experience.title",
    "title": "latest_experience.title",
    "notice period": "notice_period",
    "relocate": "willing_to_relocate",
    "relocation": "willing_to_relocate",
    "work authorization": "work_authorization_display",
    "authorized to work": "work_authorization_display",
    "visa sponsorship": "visa_sponsorship_display",
    "require sponsorship": "visa_sponsorship_display",
    "open to remote": "open_to_remote_display",
    "remote work": "open_to_remote_display",
    "expected salary": "expected_salary_display",
    "expected ctc": "expected_salary_display",
    "compensation": "expected_salary_display",
    "ctc": "expected_salary_display",
}

def resolve_profile_value(profile: UserProfile, field_path: str) -> str | None:
    # Special computed values
    if field_path == "work_authorization_display":
        from applygenie.profile.schema import WorkAuthorization
        if profile.work_authorization in (WorkAuthorization.CITIZEN, WorkAuthorization.PERMANENT_RESIDENT):
            return "Yes"
        return "No"

    if field_path == "visa_sponsorship_display":
        from applygenie.profile.schema import WorkAuthorization
        if profile.work_authorization in (WorkAuthorization.CITIZEN, WorkAuthorization.PERMANENT_RESIDENT):
            return "No"
        return "Yes"

    if field_path == "open_to_remote_display":
        return "Yes" if profile.open_to_remote else "No"

    if field_path == "expected_salary_display":
        if profile.expected_salary:
            return f"{profile.expected_salary.currency} {profile.expected_salary.min_amount:,} - {profile.expected_salary.max_amount:,}"
        # Check custom answers bank
        ans = profile.get_custom_answer("expected ctc") or profile.custom_answers.get("expected ctc")
        if ans:
            return ans
        return None

    parts = field_path.split('.')
    current: Any = profile
    
    try:
        for part in parts:
            if hasattr(current, part):
                current = getattr(current, part)
            elif isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return None
                
        if current is None:
            return None
            
        # Convert boolean to Yes/No for form selects
        if isinstance(current, bool):
            return "Yes" if current else "No"
            
        val_str = str(current).strip()
        if not val_str:
            return None

        return str(current)
    except Exception:
        return None

def is_affirmative_option(text: str) -> bool:
    """Check if an option text represents an affirmative choice (Yes, True, Agree, etc.)."""
    if not text:
        return False
    clean = text.lower().strip()
    if clean in ("yes", "y", "true", "1", "agree", "i agree"):
        return True
    has_negation = bool(re.search(r"\b(?:no|not|non|never|disagree|without|unauthorized|decline)\b", clean))
    if has_negation:
        return False
    return bool(re.search(r"\b(?:yes|true|agree|authorized|eligible)\b", clean))


def is_negative_option(text: str) -> bool:
    """Check if an option text represents a negative choice (No, False, Disagree, etc.)."""
    if not text:
        return False
    clean = text.lower().strip()
    if clean in ("no", "n", "false", "0", "disagree", "i disagree"):
        return True
    if bool(re.search(r"\b(?:notice|normal|nonprofit|novel)\b", clean)):
        return False
    return bool(re.search(r"\b(?:no|not|never|disagree|unauthorized|decline|without)\b", clean)) or clean.startswith("non-")


def match_field_to_profile(field: FormField, profile: UserProfile) -> tuple[str | None, str]:
    if not field.label and not field.name and not getattr(field, "group_label", None):
        return None, "unknown"
        
    normalized_label = (field.label or field.name or "").lower().strip()
    
    from applygenie.profile.schema import WorkAuthorization

    is_radio = (field.field_type == "radio")
    label_is_binary = is_affirmative_option(field.label or "") or is_negative_option(field.label or "")

    # For radio buttons with binary labels ("Yes"/"No"), question intent comes from group/container context
    if is_radio and label_is_binary:
        q_context = " ".join(p.lower() for p in [
            getattr(field, "group_label", None) or "",
            field.name or "",
            field.element_id or "",
        ] if p).strip()
    elif is_radio and getattr(field, "group_label", None):
        q_context = (field.group_label or "").lower().strip()
    else:
        context_parts = [
            getattr(field, "group_label", None) or "",
            field.label or "",
            field.name or "",
            field.element_id or "",
        ]
        q_context = " ".join(p.lower() for p in context_parts if p).strip()

    # 1. High-priority question intent recognition:
    # Sponsorship (must precede work authorization check)
    sponsorship_terms = (
        "require sponsorship",
        "visa sponsorship",
        "future sponsorship",
        "sponsorship now or in the future",
        "require visa",
        "sponsorship",
        "need sponsorship",
        "sponsorship required",
    )
    if any(re.search(rf"\b{re.escape(term)}\b", q_context) for term in sponsorship_terms):
        if profile.work_authorization in (WorkAuthorization.CITIZEN, WorkAuthorization.PERMANENT_RESIDENT):
            return "No", "profile"
        return "Yes", "profile"

    # Work Authorization / Eligibility (when not asking for sponsorship)
    auth_terms = (
        "authorized to work",
        "legally authorized",
        "work authorization",
        "eligible to work",
        "legal right to work",
        "employment authorization",
        "authorization to work",
        "work permit",
    )
    if any(re.search(rf"\b{re.escape(term)}\b", q_context) for term in auth_terms):
        if profile.work_authorization in (WorkAuthorization.CITIZEN, WorkAuthorization.PERMANENT_RESIDENT):
            return "Yes", "profile"
        return "No", "profile"

    # Remote work
    remote_terms = (
        "open to remote",
        "work remotely",
        "remote work",
        "remote role",
        "remote position",
        "willing to work remotely",
    )
    if any(re.search(rf"\b{re.escape(term)}\b", q_context) for term in remote_terms):
        return ("Yes" if profile.open_to_remote else "No"), "profile"

    # Relocation
    relocate_terms = (
        "willing to relocate",
        "open to relocate",
        "open to relocation",
        "relocation",
        "relocate",
    )
    if any(re.search(rf"\b{re.escape(term)}\b", q_context) for term in relocate_terms):
        return ("Yes" if profile.willing_to_relocate else "No"), "profile"

    # 2. Check common exact field mappings with word boundaries and collision guards
    sorted_field_map = sorted(COMMON_FIELD_MAP.items(), key=lambda kv: len(kv[0]), reverse=True)
    
    for key, path in sorted_field_map:
        # Match using word boundaries so "city" doesn't match "ethnicity", "state" doesn't match "statement"
        if not re.search(rf"\b{re.escape(key)}\b", normalized_label):
            continue

        # Guard common substring/phrase collisions:
        # Guard 1: "city" must not match "ethnicity"
        if key == "city" and "ethnicity" in normalized_label:
            continue

        # Guard 2: "state" must not match "statement of purpose" or "statement"
        if key == "state" and "statement" in normalized_label:
            continue

        # Guard 3: Candidate name fields ("name", "full name", "first name", "last name") must not match company/employer/school/user/emergency/reference name
        if key in ("name", "full name", "first name", "last name"):
            if any(term in normalized_label for term in (
                "company", "employer", "organization", "school", "university", "college",
                "previous", "user", "username", "emergency", "reference", "supervisor", "manager", "account"
            )):
                continue

        # Guard 4: "title" must not match prefixes/honorifics/salutations
        if key == "title":
            if any(term in normalized_label for term in ("mr", "ms", "mrs", "dr", "honorific", "prefix", "salutation")):
                continue
            if field.options and any(opt.strip().lower() in ("mr", "mr.", "ms", "ms.", "mrs", "mrs.", "dr", "dr.", "miss", "prof", "prof.") for opt in field.options):
                continue
            extra_identifiers = ((field.name or "") + " " + (field.element_id or "")).lower()
            if any(term in extra_identifiers for term in ("salutation", "prefix", "honorific")):
                continue

        val = resolve_profile_value(profile, path)
        if val is not None:
            return val, "profile"
                
    # 2. Check custom answers bank using question pattern matching
    custom_ans = profile.get_custom_answer(normalized_label)
    if custom_ans:
        return custom_ans, "custom_answer"
        
    # Check exact word-boundary regex matching or whole-phrase matching for custom_answers
    # (Avoids loose word splitting on length >= 3 words like "you" or "work")
    clean_label = " ".join(re.sub(r"[^\w\s]", " ", normalized_label).lower().split())
    for q_pattern, ans in profile.custom_answers.items():
        clean_q = " ".join(re.sub(r"[^\w\s]", " ", q_pattern).lower().split())
        if not clean_q:
            continue
        # Whole-phrase match with word boundaries
        if re.search(rf"\b{re.escape(clean_q)}\b", clean_label):
            return ans, "custom_answer"
        # If the pattern is an explicit regex pattern, test safely with word boundaries
        if any(c in q_pattern for c in ("|", "^", "$", "(?i)")):
            try:
                if re.search(rf"\b(?:{q_pattern})\b", normalized_label, re.IGNORECASE):
                    return ans, "custom_answer"
            except re.error:
                pass
            
    # Generic pitch fallback for motivation/candidate questions
    pitch_keywords = (
        "why should we hire you",
        "why do you want to work",
        "why are you the best candidate",
        "why hire",
        "tell me about yourself",
        "about yourself",
        "cover letter",
    )
    if any(re.search(rf"\b{re.escape(k)}\b", normalized_label) for k in pitch_keywords):
        ans = profile.get_custom_answer("why should we hire you") or profile.custom_answers.get("why should we hire you")
        if ans:
            return ans, "custom_answer"
            
    return None, "unknown"

def dispatch_form_events(target: Any, selector: str, value: Any = None) -> None:
    """Dispatch synthetic input, change, and blur events with prototype setter bypass.
    
    Ensures reactive SPAs (React, Angular, Vue, Svelte) properly synchronize their internal
    component state and clear previous validation errors.
    """
    if not hasattr(target, "evaluate") or not callable(target.evaluate):
        return
    ev_script = """
    ([sel, val]) => {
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
        const el = queryDeep(document, sel);
        if (!el) return;
        if (val !== undefined && val !== null) {
            const proto = Object.getPrototypeOf(el);
            const desc = Object.getOwnPropertyDescriptor(proto, 'value') ||
                         Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value') ||
                         Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value') ||
                         Object.getOwnPropertyDescriptor(window.HTMLSelectElement.prototype, 'value');
            if (desc && desc.set) {
                desc.set.call(el, val);
            } else {
                el.value = val;
            }
        }
        el.dispatchEvent(new Event('input', { bubbles: true, composed: true }));
        el.dispatchEvent(new Event('change', { bubbles: true, composed: true }));
        el.dispatchEvent(new Event('blur', { bubbles: true, composed: true }));
    }
    """
    try:
        target.evaluate(ev_script, [selector, value])
    except Exception as e:
        logger.debug(f"dispatch_form_events notice for {selector}: {e}")


def detect_field_validation_error(target: Any, selector: str) -> str | None:
    """Inspect field and adjacent DOM for active HTML5 or framework validation errors."""
    if not hasattr(target, "evaluate") or not callable(target.evaluate):
        return None
    val_script = """
    (sel) => {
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
        const el = queryDeep(document, sel);
        if (!el) return null;
        const rootNode = el.getRootNode ? el.getRootNode() : document;
        if (el.getAttribute('aria-invalid') === 'true') {
            const errId = el.getAttribute('aria-errormessage') || el.getAttribute('aria-describedby');
            if (errId) {
                const errEl = (rootNode.getElementById ? rootNode.getElementById(errId) : null) || document.getElementById(errId);
                if (errEl && errEl.innerText) return errEl.innerText.trim();
            }
            return 'Field marked invalid via aria-invalid';
        }
        if (el.validity && !el.validity.valid) {
            return el.validationMessage || 'HTML5 validation failed';
        }
        const container = el.closest('.form-group, .field, [class*="field"], [class*="form-item"]') || el.parentElement;
        if (container) {
            const errEl = container.querySelector('.error, .invalid-feedback, [role="alert"], [class*="error-message"], [class*="errorMessage"], [class*="errorText"]');
            if (errEl && errEl.innerText && errEl.innerText.trim()) {
                const style = window.getComputedStyle ? window.getComputedStyle(errEl) : null;
                if (!style || (style.display !== 'none' && style.visibility !== 'hidden')) {
                    return errEl.innerText.trim();
                }
            }
        }
        return null;
    }
    """
    try:
        res = target.evaluate(val_script, selector)
        if isinstance(res, str) and res.strip():
            return res.strip()
        return None
    except Exception:
        return None


def get_recovery_values(field: FormField, current_val: str) -> list[str]:
    """Generate alternative standard representations for a value to recover from validation errors."""
    candidates: list[str] = []
    norm_label = (field.label or field.name or "").lower()
    
    # Phone number recovery
    if any(k in norm_label for k in ("phone", "mobile", "tel")):
        digits = re.sub(r"\D", "", current_val)
        if len(digits) == 10:
            candidates.append(f"({digits[:3]}) {digits[3:6]}-{digits[6:]}")
            candidates.append(f"{digits[:3]}-{digits[3:6]}-{digits[6:]}")
            candidates.append(f"+1{digits}")
            candidates.append(f"+1 {digits[:3]}-{digits[3:6]}-{digits[6:]}")
            candidates.append(digits)
        elif len(digits) == 11 and digits.startswith("1"):
            d = digits[1:]
            candidates.append(f"({d[:3]}) {d[3:6]}-{d[6:]}")
            candidates.append(f"{d[:3]}-{d[3:6]}-{d[6:]}")
            candidates.append(d)

    # Date recovery
    elif any(k in norm_label for k in ("date", "graduation", "start", "end", "dob")):
        ymd = re.match(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$", current_val)
        if ymd:
            y, m, d = ymd.groups()
            candidates.append(f"{int(m):02d}/{int(d):02d}/{y}")
            candidates.append(f"{int(d):02d}/{int(m):02d}/{y}")
            candidates.append(f"{y}")
        mdy = re.match(r"^(\d{1,2})[-/](\d{1,2})[-/](\d{4})$", current_val)
        if mdy:
            m, d, y = mdy.groups()
            candidates.append(f"{y}-{int(m):02d}-{int(d):02d}")

    # Salary / Compensation / GPA (strip currency symbols, words, and commas)
    elif any(k in norm_label for k in ("salary", "ctc", "compensation", "expected", "gpa")):
        cleaned = re.sub(r"[^\d.]", "", current_val)
        if cleaned and cleaned != current_val:
            candidates.append(cleaned)
            
    # URL (ensure protocol)
    elif any(k in norm_label for k in ("linkedin", "github", "portfolio", "website", "url")):
        if not current_val.startswith("http://") and not current_val.startswith("https://"):
            candidates.append(f"https://{current_val}")

    return [c for c in candidates if c != current_val]


def fill_form_fields(page: Any, fields: list[FormField], profile: UserProfile, kinetic: bool = False) -> list[FillResult]:
    results = []
    
    for field in fields:
        if field.field_type == "file":
            results.append(FillResult(field, None, False, "skipped", "File uploads handled separately"))
            continue
            
        value, source = match_field_to_profile(field, profile)
        
        if source == "unknown" or value is None:
            results.append(FillResult(field, None, False, "user_input_needed", "Could not map to profile"))
            continue
            
        # Target frame resolution for iframes
        target = page
        if hasattr(page, "frames") and isinstance(page.frames, (list, tuple)) and getattr(field, "frame_index", 0) > 0:
            if field.frame_index < len(page.frames):
                target = page.frames[field.frame_index]

        try:
            val_err: str | None = None
            recovered = False
            retries = 0

            if field.field_type in ("text", "email", "tel", "url", "password", "number", "date"):
                if kinetic:
                    from applygenie.browser.anti_detection import human_type
                    human_type(target, field.selector, value)
                else:
                    target.fill(field.selector, value)
                
                # Synthetic event synchronization for reactive frameworks
                dispatch_form_events(target, field.selector, value)
                
                # Check for immediate inline validation errors & attempt auto-recovery
                val_err = detect_field_validation_error(target, field.selector)
                if val_err:
                    for alt_val in get_recovery_values(field, value):
                        retries += 1
                        try:
                            if kinetic:
                                from applygenie.browser.anti_detection import human_type
                                human_type(target, field.selector, alt_val, clear_first=True)
                            else:
                                target.fill(field.selector, alt_val)
                            dispatch_form_events(target, field.selector, alt_val)
                            if not detect_field_validation_error(target, field.selector):
                                value = alt_val
                                recovered = True
                                val_err = None
                                break
                        except Exception:
                            continue

            elif field.field_type == "textarea":
                if kinetic:
                    from applygenie.browser.anti_detection import human_type
                    human_type(target, field.selector, value)
                else:
                    target.fill(field.selector, value)
                dispatch_form_events(target, field.selector, value)

            elif (field.field_type in ("combobox", "custom_select") or getattr(field, "is_combobox", False)):
                # Dynamic combobox / React-Select / custom dropdown handling
                try:
                    if hasattr(target, "click"):
                        target.click(field.selector)
                    from applygenie.browser.anti_detection import human_delay
                    human_delay(0.15, 0.3)
                    
                    if hasattr(target, "type"):
                        target.type(field.selector, value, delay=40)
                    elif hasattr(target, "keyboard"):
                        target.keyboard.type(value)
                    human_delay(0.15, 0.3)
                    
                    clicked = False
                    if hasattr(target, "locator"):
                        opt_loc = target.locator("[role='option'], .select__option, li").filter(has_text=value)
                        cnt = opt_loc.count() if hasattr(opt_loc, "count") else 0
                        if (isinstance(cnt, (int, float)) and cnt > 0) or (not isinstance(cnt, (int, float)) and cnt):
                            if hasattr(opt_loc, "first") and hasattr(opt_loc.first, "click"):
                                opt_loc.first.click()
                                clicked = True
                    if not clicked and hasattr(target, "keyboard"):
                        target.keyboard.press("ArrowDown")
                        human_delay(0.1, 0.15)
                        target.keyboard.press("Enter")
                        clicked = True
                    results.append(FillResult(field, value, clicked, source, f"Selected combobox option for '{value}'" if clicked else f"No combobox option matched '{value}'"))
                    continue
                except Exception as cb_err:
                    logger.warning(f"Combobox fill error on {field.label}: {cb_err}")
                    results.append(FillResult(field, value, False, source, f"Combobox error: {cb_err}"))
                    continue

            elif field.field_type == "select" and field.options:
                # Exact match first, then whole-word boundary match to avoid e.g. 'In' -> 'Indiana'
                matched_opt = None
                val_low = value.lower().strip()
                for opt in field.options:
                    if opt.lower().strip() == val_low:
                        matched_opt = opt
                        break
                if not matched_opt:
                    for opt in field.options:
                        if re.search(rf"\b{re.escape(val_low)}\b", opt.lower()) or (len(opt.strip()) >= 3 and re.search(rf"\b{re.escape(opt.lower().strip())}\b", val_low)):
                            matched_opt = opt
                            break
                if matched_opt:
                    target.select_option(field.selector, label=matched_opt)
                else:
                    results.append(FillResult(field, value, False, "user_input_needed", "Select option not found"))
                    continue
                dispatch_form_events(target, field.selector, value)

            elif field.field_type == "checkbox":
                val_norm = str(value).strip().lower()
                is_true = val_norm in ("true", "yes", "1", "on")
                try:
                    if is_true:
                        target.check(field.selector)
                    else:
                        target.uncheck(field.selector)
                except Exception:
                    # If check/uncheck fails (e.g. custom styled checkbox), check current state before clicking
                    try:
                        currently_checked = target.is_checked(field.selector) if hasattr(target, "is_checked") else False
                        if (is_true and not currently_checked) or (not is_true and currently_checked):
                            target.click(field.selector)
                    except Exception:
                        target.click(field.selector)
                dispatch_form_events(target, field.selector)

            elif field.field_type == "radio":
                opt_label = (field.label or "").strip()
                opt_val = (field.current_value or "").strip()
                combined_opt = f"{opt_label} {opt_val}".strip()
                val_str = str(value).strip()
                val_lower = val_str.lower()

                target_affirmative = val_lower in ("yes", "true", "1")
                target_negative = val_lower in ("no", "false", "0")

                should_select = False

                # 1. Binary radio button option (Yes / No)
                if is_affirmative_option(combined_opt):
                    should_select = target_affirmative
                elif is_negative_option(combined_opt):
                    should_select = target_negative
                else:
                    # 2. Categorical option (e.g. "U.S. Citizen", "Require Visa Sponsorship")
                    from applygenie.profile.schema import WorkAuthorization
                    combined_lower = combined_opt.lower()

                    is_citizen_opt = bool(re.search(r"\b(?:citizen|citizenship)\b", combined_lower) and not re.search(r"\b(?:non|not)\b", combined_lower))
                    is_pr_opt = bool(re.search(r"\b(?:permanent resident|green card)\b", combined_lower))
                    is_visa_opt = bool(re.search(r"\b(?:sponsorship|visa|h-?1b|opt)\b", combined_lower) and not re.search(r"\b(?:not?|no|without|dont)\b", combined_lower))

                    if is_citizen_opt or is_pr_opt or is_visa_opt:
                        if profile.work_authorization == WorkAuthorization.CITIZEN:
                            should_select = is_citizen_opt
                        elif profile.work_authorization == WorkAuthorization.PERMANENT_RESIDENT:
                            should_select = is_pr_opt or is_citizen_opt
                        elif profile.work_authorization == WorkAuthorization.VISA_REQUIRED:
                            should_select = is_visa_opt
                    else:
                        # 3. Text/value exact or substring match
                        should_select = bool(val_lower and (val_lower in combined_lower or combined_lower in val_lower))

                if should_select:
                    if kinetic:
                        from applygenie.browser.anti_detection import human_click
                        human_click(target, field.selector)
                    else:
                        try:
                            target.check(field.selector)
                        except Exception:
                            target.click(field.selector)
                    results.append(FillResult(field, value, True, source, f"Selected radio option '{opt_label or opt_val}'"))
                    from applygenie.browser.anti_detection import human_delay
                    human_delay(0.1, 0.3)
                    continue
                else:
                    results.append(FillResult(field, value, True, source, f"Radio option '{opt_label or opt_val}' left unselected (alternate chosen)"))
                    continue
                
            from applygenie.browser.anti_detection import human_delay
            human_delay(0.15, 0.35)
            
            msg = "Filled successfully" if not recovered else f"Filled successfully (recovered from validation error after {retries} format adjustment(s))"
            results.append(FillResult(
                field=field,
                value_used=value,
                filled=True,
                source=source,
                message=msg,
                validation_error=val_err,
                recovered=recovered,
                retries=retries,
            ))
        except Exception as e:
            logger.error(f"Error filling {field.label}: {e}")
            results.append(FillResult(field, value, False, source, f"Error: {e}"))
            
    return results

def get_unfilled_fields(results: list[FillResult]) -> list[FormField]:
    return [r.field for r in results if not r.filled and r.source == "user_input_needed"]

def generate_fill_report(results: list[FillResult]) -> str:
    lines = ["Form Fill Report:"]
    filled = [r for r in results if r.filled]
    unfilled = [r for r in results if not r.filled and r.source != "skipped"]
    skipped = [r for r in results if r.source == "skipped"]
    
    lines.append(f"\nSuccessfully Filled ({len(filled)}):")
    for r in filled:
        lines.append(f"  ✓ {r.field.label or r.field.name} = '{r.value_used}' (from {r.source})")
        
    lines.append(f"\nNeeds User Input ({len(unfilled)}):")
    for r in unfilled:
        req = "[REQUIRED] " if r.field.required else ""
        lines.append(f"  ✗ {req}{r.field.label or r.field.name} ({r.field.field_type}) - {r.message}")
        
    if skipped:
        lines.append(f"\nSkipped ({len(skipped)}):")
        for r in skipped:
            lines.append(f"  - {r.field.label or r.field.name} - {r.message}")
            
    return "\n".join(lines)
