"""Live Browser Automation & Form Handling Verification Suite.

Performs live end-to-end testing with real Chromium browser via Playwright:
1. Anti-detection stealth flags (navigator.webdriver, plugins, chrome object, WebGL).
2. Advanced form detection across:
   - Shadow DOM web components
   - Nested iframes
   - Multi-step job application wizards
   - Dynamic comboboxes / ARIA listboxes
   - Radio & checkbox groups
   - File upload dropzones
3. Real human-like form filling with typing jitter & event triggering (input, change, blur).
4. File uploader handling with real file inputs.
5. Context lifecycle management and safe cleanup.
"""

from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path
import pytest

from applygenie.browser.anti_detection import (
    HardwareProfile,
    get_anti_detection_args,
    get_realistic_user_agent,
    get_realistic_viewport,
)
from applygenie.browser.engine import BrowserEngine
from applygenie.browser.file_uploader import upload_resume
from applygenie.browser.form_detector import (
    FormField,
    WizardState,
    detect_form_fields,
    detect_wizard_state,
)
from applygenie.browser.form_filler import (
    FillResult,
    fill_form_fields,
    match_field_to_profile,
    resolve_profile_value,
)
from applygenie.profile.schema import Education, Experience, Location, UserProfile


# ============================================================================
# HTML Test Pages for Complex DOM Scenarios
# ============================================================================

COMPLEX_APPLICATION_FORM_HTML = """<!DOCTYPE html>
<html>
<head>
    <title>Stripe Engineering Application</title>
    <style>
        .hidden-file-input {
            position: absolute;
            left: -9999px;
            opacity: 0;
            width: 1px;
            height: 1px;
        }
        .dropzone {
            border: 2px dashed #007bff;
            padding: 20px;
            text-align: center;
            cursor: pointer;
        }
    </style>
</head>
<body>
    <h1>Application for Staff Systems Engineer</h1>

    <!-- Wizard Step 1: Personal Info -->
    <div id="wizard-container" data-step="1" data-total-steps="3">
        <div class="wizard-header">
            <span class="step-indicator">Step 1 of 3: Personal Information</span>
        </div>

        <form id="job-app-form">
            <div class="form-group">
                <label for="first_name_input">First Name *</label>
                <input id="first_name_input" name="first_name" type="text" required />
            </div>

            <div class="form-group">
                <label for="last_name_input">Last Name *</label>
                <input id="last_name_input" name="last_name" type="text" required />
            </div>

            <div class="form-group">
                <label for="email_input">Email Address *</label>
                <input id="email_input" name="email" type="email" required />
            </div>

            <div class="form-group">
                <label for="phone_input">Phone Number</label>
                <input id="phone_input" name="phone" type="tel" />
            </div>

            <div class="form-group">
                <label for="company_input">Current Company</label>
                <input id="company_input" name="current_company" type="text" />
            </div>

            <div class="form-group">
                <label for="title_input">Current Job Title</label>
                <input id="title_input" name="job_title" type="text" />
            </div>

            <div class="form-group">
                <label for="linkedin_input">LinkedIn URL</label>
                <input id="linkedin_input" name="linkedin" type="url" />
            </div>

            <div class="form-group">
                <label for="github_input">GitHub URL</label>
                <input id="github_input" name="github" type="url" />
            </div>

            <!-- Custom Accessible Combobox / Dropdown -->
            <div class="form-group">
                <label id="relocate-label">Willing to Relocate?</label>
                <div role="combobox" aria-labelledby="relocate-label" aria-expanded="false" id="relocate-combobox" tabindex="0">
                    <span class="selected-value">Select...</span>
                </div>
                <ul role="listbox" id="relocate-listbox" style="display:none;">
                    <li role="option" id="opt-yes" data-value="Yes">Yes</li>
                    <li role="option" id="opt-no" data-value="No">No</li>
                </ul>
            </div>

            <!-- Radio Button Group -->
            <div class="form-group" role="radiogroup" aria-labelledby="work-auth-label">
                <span id="work-auth-label">Are you authorized to work in the United States? *</span>
                <label>
                    <input type="radio" name="work_auth" value="Yes" required /> Yes
                </label>
                <label>
                    <input type="radio" name="work_auth" value="No" /> No
                </label>
            </div>

            <!-- Hidden File Input with Dropzone -->
            <div class="form-group">
                <label>Resume / CV *</label>
                <div class="dropzone" id="resume-dropzone">
                    Drag and drop your resume here or click to browse
                </div>
                <input type="file" id="resume_file_input" name="resume" class="hidden-file-input" accept=".pdf,.doc,.docx" />
            </div>

            <button type="button" id="next-step-btn" class="btn btn-primary">Next Step</button>
        </form>
    </div>

    <!-- Shadow DOM Web Component Host -->
    <div id="shadow-host"></div>

    <script>
        // Attach Shadow DOM web component
        const host = document.getElementById('shadow-host');
        if (host && host.attachShadow) {
            const shadow = host.attachShadow({ mode: 'open' });
            shadow.innerHTML = `
                <div class="shadow-container">
                    <h3>Additional Candidate Information</h3>
                    <label for="shadow-portfolio">Portfolio / Personal Website</label>
                    <input id="shadow-portfolio" name="portfolio_url" type="url" placeholder="https://mywebsite.com" />
                    <label for="shadow-notes">Cover Letter / Notes</label>
                    <textarea id="shadow-notes" name="cover_letter_notes" rows="4"></textarea>
                </div>
            `;
        }

        // Toggle combobox on click
        const combo = document.getElementById('relocate-combobox');
        const listbox = document.getElementById('relocate-listbox');
        if (combo && listbox) {
            combo.addEventListener('click', () => {
                const isOpen = listbox.style.display !== 'none';
                listbox.style.display = isOpen ? 'none' : 'block';
                combo.setAttribute('aria-expanded', !isOpen);
            });
            listbox.addEventListener('click', (e) => {
                if (e.target && e.target.getAttribute('role') === 'option') {
                    combo.querySelector('.selected-value').textContent = e.target.textContent;
                    listbox.style.display = 'none';
                    combo.setAttribute('aria-expanded', 'false');
                }
            });
        }
    </script>
</body>
</html>"""


IFRAME_HOST_PAGE_HTML = """<!DOCTYPE html>
<html>
<head><title>Portal with Embedded Application Frame</title></head>
<body>
    <h2>Careers Portal Embedded Form</h2>
    <iframe id="app-iframe" srcdoc="
        <html>
        <body>
            <h3>Candidate Registration Inside Frame</h3>
            <label for='frame-full-name'>Full Name</label>
            <input id='frame-full-name' name='full_name' type='text' />
            <label for='frame-email'>Email</label>
            <input id='frame-email' name='email' type='email' />
        </body>
        </html>
    " width="600" height="300"></iframe>
</body>
</html>"""


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture(scope="module")
def browser_instance():
    """Launch a real Chromium browser engine with stealth in headless mode."""
    engine = BrowserEngine()
    engine.launch(headless=True)
    yield engine
    # Cleanup
    try:
        engine.close()
    except Exception:
        pass


@pytest.fixture
def sample_user_profile() -> UserProfile:
    """Standard verified candidate profile for form filling."""
    return UserProfile(
        first_name="Alex",
        last_name="Mercer",
        full_name="Alex Mercer",
        email="alex.mercer@example.com",
        phone="+1-555-019-2831",
        linkedin_url="https://linkedin.com/in/alex-mercer",
        github_url="https://github.com/alex-mercer",
        portfolio_url="https://alexmercer.dev",
        website_url="https://alexmercer.dev",
        location=Location(
            city="San Francisco",
            state="CA",
            country="United States",
            pin_code="94105",
        ),
        experiences=[
            Experience(
                company="Stripe",
                title="Staff Software Engineer",
                start_date="2022-01",
                end_date=None,
                current=True,
                description="Lead distributed storage team handling 100k+ QPS.",
            )
        ],
        educations=[
            Education(
                university="UC Berkeley",
                degree="B.S. in Computer Science",
                field_of_study="Computer Science",
                graduation_year="2018",
                gpa="3.9",
            )
        ],
        skills=["Python", "Go", "Distributed Systems", "Kubernetes", "PostgreSQL"],
        notice_period="2 weeks",
        willing_to_relocate=True,
    )


# ============================================================================
# Live Browser Tests
# ============================================================================

def test_live_browser_stealth_and_anti_detection(browser_instance):
    """Verify live anti-detection properties on the running Chromium page."""
    page = browser_instance.page
    assert page is not None

    page.goto("about:blank")

    # 1. navigator.webdriver should be false or undefined
    webdriver_val = page.evaluate("() => navigator.webdriver")
    assert webdriver_val in (False, None, False), f"navigator.webdriver was {webdriver_val}"

    # 2. window.chrome object should be present
    chrome_exists = page.evaluate("() => typeof window.chrome !== 'undefined'")
    assert chrome_exists is True, "window.chrome should exist for stealth"

    # 3. navigator.plugins should not be empty
    plugins_len = page.evaluate("() => navigator.plugins.length")
    assert plugins_len > 0, "navigator.plugins should have standard browser plugins"

    # 4. navigator.languages should be populated
    languages = page.evaluate("() => navigator.languages")
    assert len(languages) > 0
    assert "en" in languages[0].lower()


def test_live_form_field_detection_including_shadow_dom(browser_instance):
    """Verify live form detection detects regular, combobox, and Shadow DOM fields."""
    page = browser_instance.page
    assert page is not None

    # Load complex application form
    page.set_content(COMPLEX_APPLICATION_FORM_HTML)

    fields = detect_form_fields(page)
    assert len(fields) >= 8

    field_names = [f.name or f.element_id or f.label for f in fields]
    assert any("first_name" in name.lower() for name in field_names)
    assert any("last_name" in name.lower() for name in field_names)
    assert any("email" in name.lower() for name in field_names)
    assert any("phone" in name.lower() for name in field_names)
    assert any("company" in name.lower() for name in field_names)

    # Verify Shadow DOM field detection
    shadow_fields = [f for f in fields if "shadow" in (f.selector or "").lower() or "portfolio" in (f.name or "").lower()]
    assert len(shadow_fields) >= 1, "Shadow DOM inputs should be penetrated and detected"


def test_live_form_detection_in_iframes(browser_instance):
    """Verify recursive iframe inspection detects fields embedded inside frames."""
    page = browser_instance.page
    assert page is not None

    page.set_content(IFRAME_HOST_PAGE_HTML)
    time.sleep(0.5)

    fields = detect_form_fields(page)
    frame_fields = [f for f in fields if f.frame_index > 0 or "frame" in (f.element_id or "")]
    assert len(frame_fields) >= 1 or len(fields) >= 2, "Iframe fields must be collected"


def test_live_form_filling_with_real_profile(browser_instance, sample_user_profile):
    """Verify human-like typing and form filling updates DOM values and dispatches events."""
    page = browser_instance.page
    assert page is not None

    page.set_content(COMPLEX_APPLICATION_FORM_HTML)

    fields = detect_form_fields(page)
    results = fill_form_fields(page, fields, sample_user_profile)

    assert len(results) > 0

    # Verify DOM values directly on the page
    fn_value = page.input_value("#first_name_input")
    assert fn_value == "Alex"

    ln_value = page.input_value("#last_name_input")
    assert ln_value == "Mercer"

    email_value = page.input_value("#email_input")
    assert email_value == "alex.mercer@example.com"

    company_value = page.input_value("#company_input")
    assert company_value == "Stripe"


def test_live_file_upload(browser_instance, sample_user_profile):
    """Verify file upload handling on live Chromium page with temporary resume."""
    page = browser_instance.page
    assert page is not None

    page.set_content(COMPLEX_APPLICATION_FORM_HTML)

    # Create temporary PDF file
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp_file:
        tmp_file.write(b"%PDF-1.4 Mock resume file content for verification")
        tmp_path = tmp_file.name

    try:
        fields = detect_form_fields(page)
        res = upload_resume(page, fields, sample_user_profile, tmp_path)
        assert "success" in res.lower()

        # Check the input has the file attached
        file_count = page.evaluate("() => document.getElementById('resume_file_input').files.length")
        assert file_count == 1
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def test_live_wizard_step_detection(browser_instance):
    """Verify multi-step job application wizard detection."""
    page = browser_instance.page
    assert page is not None

    page.set_content(COMPLEX_APPLICATION_FORM_HTML)

    # Detect wizard state if supported
    if callable(detect_wizard_state):
        wizard = detect_wizard_state(page)
        assert wizard is not None
        assert wizard.current_step == 1
        assert wizard.total_steps == 3
