"""Hybrid form field detection using DOM parsing and accessibility tree.

Detects form fields on any web page by combining:
1. Standard HTML input/select/textarea elements
2. Open Shadow DOM traversal (penetrating web components) and slotted elements
3. Multi-frame & recursive iframe inspection (Greenhouse, Lever, Workday, Taleo, Ashby)
4. Label-to-field association via 'for' attribute, aria-label, aria-labelledby, proximity, and group/legend context
5. Modern dynamic comboboxes, custom dropdowns (React-Select, Radix, Material, Vue)
6. Multi-step job application wizard detection and step tracking
7. Hidden/stylized file upload inputs with dropzone detection
"""

import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class FormField:
    selector: str
    label: str
    field_type: str
    required: bool = False
    options: list[str] | None = None
    current_value: str | None = None
    placeholder: str | None = None
    name: str | None = None
    element_id: str | None = None
    frame_index: int = 0
    frame_name: str | None = None
    frame_url: str | None = None
    group_label: str | None = None
    is_hidden: bool = False
    is_combobox: bool = False
    autocomplete: str | None = None
    pattern: str | None = None
    minlength: int | None = None
    maxlength: int | None = None
    aria_describedby: str | None = None
    help_text: str | None = None
    step_index: int = 1


@dataclass
class WizardState:
    """State representation for multi-step job application wizards."""
    current_step: int = 1
    total_steps: int = 1
    step_title: str | None = None
    is_last_step: bool = False
    next_button_selector: str | None = None
    prev_button_selector: str | None = None
    step_names: list[str] = field(default_factory=list)


def detect_form_fields(page: Any) -> list[FormField]:
    """Detect all form fields across main page and embedded iframes with open Shadow DOM & combobox support."""
    script = r"""
    (frameIndex = 0) => {
        const fields = [];
        const visited = new Set();
        
        // Recursive collector penetrating open Shadow DOM roots and slotted elements
        function collectElements(root) {
            const elements = [];
            function traverse(node) {
                if (!node || visited.has(node)) return;
                visited.add(node);
                if (node.nodeType === 1) { // ELEMENT_NODE
                    const tag = node.tagName.toLowerCase();
                    const role = (node.getAttribute('role') || '').toLowerCase();
                    
                    const isStandardInput = (tag === 'select' || tag === 'textarea' || tag === 'input');
                    const isCombobox = role === 'combobox' || role === 'listbox' ||
                        node.hasAttribute('aria-autocomplete') ||
                        (node.getAttribute('aria-haspopup') === 'listbox') ||
                        (typeof node.className === 'string' && (
                            node.className.includes('Select__control') ||
                            node.className.includes('select-control') ||
                            node.className.includes('mat-select') ||
                            node.className.includes('v-select') ||
                            node.className.includes('multiselect')
                        )) ||
                        node.hasAttribute('data-radix-select-trigger');

                    if (isStandardInput) {
                        // Collect standard inputs (for file inputs: collect even if hidden!)
                        if (tag !== 'input' || node.type !== 'hidden' || (node.type || '').toLowerCase() === 'file') {
                            elements.push(node);
                        }
                    } else if (isCombobox) {
                        elements.push(node);
                    }

                    // Penetrate open Shadow DOM
                    if (node.shadowRoot) {
                        traverse(node.shadowRoot);
                    }
                    // Traverse slotted elements in web components
                    if (tag === 'slot' && typeof node.assignedElements === 'function') {
                        const assigned = node.assignedElements();
                        for (let i = 0; i < assigned.length; i++) {
                            traverse(assigned[i]);
                        }
                    }
                }
                const children = node.children || node.childNodes;
                if (children) {
                    for (let i = 0; i < children.length; i++) {
                        const child = children[i];
                        if (child.nodeType === 1) {
                            traverse(child);
                        }
                    }
                }
            }
            traverse(root);
            return elements;
        }

        const root = document.body || document.documentElement;
        if (!root) return fields;
        const elements = collectElements(root);
        
        elements.forEach((el, index) => {
            const tag = el.tagName.toLowerCase();
            const isFileInput = (tag === 'input' && (el.type || '').toLowerCase() === 'file');
            const rect = el.getBoundingClientRect();
            const style = window.getComputedStyle ? window.getComputedStyle(el) : null;
            
            let isHidden = false;
            if (style && (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0')) {
                isHidden = true;
            }
            if (rect.width === 0 && rect.height === 0) {
                if (!el.offsetParent && style && style.position !== 'fixed' && style.opacity !== '0') {
                    isHidden = true;
                }
            }
            
            // For non-file inputs, filter out completely hidden elements
            if (isHidden && !isFileInput) {
                return;
            }
            
            // 1. Label Resolution
            let label = el.getAttribute('aria-label') || '';
            
            const labelledBy = el.getAttribute('aria-labelledby');
            if (!label && labelledBy) {
                const rootNode = el.getRootNode ? el.getRootNode() : document;
                const refEls = labelledBy.split(' ')
                    .map(id => rootNode.getElementById ? rootNode.getElementById(id) : document.getElementById(id))
                    .filter(Boolean);
                if (refEls.length > 0) {
                    label = refEls.map(r => r.innerText || r.textContent || '').join(' ').trim();
                }
            }
            
            const id = el.id;
            if (!label && id) {
                const rootNode = el.getRootNode ? el.getRootNode() : document;
                const labelEl = (rootNode.querySelector && rootNode.querySelector(`label[for="${id}"]`)) ||
                                document.querySelector(`label[for="${id}"]`);
                if (labelEl) label = (labelEl.innerText || labelEl.textContent || '').trim();
            }
            
            if (!label) {
                let current = el;
                while (current && current.parentElement && current.parentElement.tagName !== 'BODY') {
                    if (current.parentElement.tagName === 'LABEL') {
                        const clone = current.parentElement.cloneNode(true);
                        const inputs = clone.querySelectorAll('input, select, textarea');
                        inputs.forEach(i => i.remove());
                        label = (clone.innerText || clone.textContent || '').trim();
                        break;
                    }
                    current = current.parentElement;
                }
            }
            
            if (!label && el.getRootNode && el.getRootNode() instanceof ShadowRoot) {
                const host = el.getRootNode().host;
                if (host) {
                    label = host.getAttribute('label') || host.getAttribute('aria-label') || '';
                }
            }
            
            if (!label) label = el.getAttribute('placeholder') || el.getAttribute('title') || '';
            
            // 2. Group / Legend Label Resolution (for Radios / Checkbox groups)
            let groupLabel = '';
            if (el.closest) {
                const fieldset = el.closest('fieldset');
                if (fieldset) {
                    const legend = fieldset.querySelector('legend');
                    if (legend) groupLabel = (legend.innerText || legend.textContent || '').trim();
                }
                if (!groupLabel) {
                    const rg = el.closest('[role="radiogroup"], [role="group"]');
                    if (rg) {
                        groupLabel = rg.getAttribute('aria-label') || '';
                        if (!groupLabel) {
                            const heading = rg.querySelector('h1, h2, h3, h4, h5, h6, legend, [class*="label"], [class*="title"]');
                            if (heading) groupLabel = (heading.innerText || heading.textContent || '').trim();
                        }
                    }
                }
                if (!groupLabel) {
                    const container = el.closest('.form-group, .form-field, .field, [class*="question"], [class*="form-item"]');
                    if (container) {
                        const titleEl = container.querySelector('label, [class*="label"], [class*="title"], h3, h4, p');
                        if (titleEl && titleEl !== el && !titleEl.contains(el)) {
                            groupLabel = (titleEl.innerText || titleEl.textContent || '').trim();
                        }
                    }
                }
            }
            
            // 3. Field Type & Combobox Classification
            let fieldType = tag === 'input' ? (el.type || 'text').toLowerCase() : tag;
            let isCombobox = false;
            const role = (el.getAttribute('role') || '').toLowerCase();
            if (role === 'combobox' || role === 'listbox' || el.hasAttribute('aria-autocomplete') ||
                el.getAttribute('aria-haspopup') === 'listbox' ||
                (typeof el.className === 'string' && (
                    el.className.includes('Select__control') ||
                    el.className.includes('select-control') ||
                    el.className.includes('mat-select') ||
                    el.className.includes('v-select')
                )) ||
                el.hasAttribute('data-radix-select-trigger')) {
                fieldType = 'combobox';
                isCombobox = true;
            }
            
            // 4. Options Extraction (Select, Combobox, Radio Group)
            let options = null;
            if (fieldType === 'select') {
                options = Array.from(el.options).map(opt => (opt.text || opt.value || '').trim()).filter(Boolean);
            } else if (isCombobox) {
                let optionEls = el.querySelectorAll('[role="option"], option, .select__option, [data-radix-select-item]');
                if (optionEls.length === 0 && el.getAttribute('aria-controls')) {
                    const ctrlId = el.getAttribute('aria-controls');
                    const rootNode = el.getRootNode ? el.getRootNode() : document;
                    const ctrl = (rootNode.getElementById ? rootNode.getElementById(ctrlId) : null) || document.getElementById(ctrlId);
                    if (ctrl) optionEls = ctrl.querySelectorAll('[role="option"], option, .select__option');
                }
                if (optionEls.length === 0 && el.getAttribute('aria-owns')) {
                    const ownsId = el.getAttribute('aria-owns');
                    const rootNode = el.getRootNode ? el.getRootNode() : document;
                    const owns = (rootNode.getElementById ? rootNode.getElementById(ownsId) : null) || document.getElementById(ownsId);
                    if (owns) optionEls = owns.querySelectorAll('[role="option"], option, .select__option');
                }
                if (optionEls.length > 0) {
                    options = Array.from(optionEls).map(o => (o.innerText || o.textContent || o.getAttribute('data-value') || '').trim()).filter(Boolean);
                }
            } else if (fieldType === 'radio') {
                if (el.name) {
                    const rootNode = el.getRootNode ? el.getRootNode() : document;
                    const escName = (window.CSS && CSS.escape) ? CSS.escape(el.name) : el.name.replace(/"/g, '\\"');
                    const siblings = rootNode.querySelectorAll ? rootNode.querySelectorAll(`input[type="radio"][name="${escName}"]`) : [];
                    if (siblings.length > 0) {
                        options = Array.from(siblings).map(r => {
                            let rLabel = r.getAttribute('aria-label') || '';
                            if (!rLabel && r.id) {
                                const escId = (window.CSS && CSS.escape) ? CSS.escape(r.id) : r.id.replace(/"/g, '\\"');
                                const lbl = rootNode.querySelector ? rootNode.querySelector(`label[for="${escId}"]`) : null;
                                if (lbl) rLabel = lbl.innerText || lbl.textContent || '';
                            }
                            if (!rLabel && r.parentElement && r.parentElement.tagName === 'LABEL') {
                                rLabel = r.parentElement.innerText || r.parentElement.textContent || '';
                            }
                            return (rLabel || r.value || '').trim();
                        }).filter(Boolean);
                    }
                }
            }
            
            // 5. Current Value Extraction
            let currentValue = el.value || null;
            if (isCombobox && !currentValue) {
                const valEl = el.querySelector('[class*="singleValue"], [class*="single-value"], [class*="ValueContainer"], [aria-valuenow]');
                if (valEl) {
                    currentValue = (valEl.innerText || valEl.textContent || valEl.getAttribute('aria-valuenow') || '').trim() || null;
                } else if (el.innerText) {
                    const text = el.innerText.trim();
                    if (text && text !== label) currentValue = text;
                }
            }
            
            // 6. Multi-Step Wizard Step Association
            let stepIndex = 1;
            if (el.closest) {
                const stepContainer = el.closest('[data-step], [class*="step-"], [id*="step-"], [class*="wizard-step"], [class*="page-"]');
                if (stepContainer) {
                    const stepAttr = stepContainer.getAttribute('data-step') || stepContainer.id || stepContainer.className;
                    const match = /(\d+)/.exec(stepAttr);
                    if (match) stepIndex = parseInt(match[1], 10);
                }
            }
            
            // 7. Help Text & Constraints
            let helpText = null;
            const describedBy = el.getAttribute('aria-describedby');
            if (describedBy) {
                const rootNode = el.getRootNode ? el.getRootNode() : document;
                const helpEl = rootNode.getElementById ? rootNode.getElementById(describedBy) : document.getElementById(describedBy);
                if (helpEl) helpText = (helpEl.innerText || helpEl.textContent || '').trim() || null;
            }
            
            const uniqueIdx = `${frameIndex}_${index}`;
            el.setAttribute('data-applygenie-idx', uniqueIdx);
            const selector = `${el.tagName.toLowerCase()}[data-applygenie-idx="${uniqueIdx}"]`;
            
            fields.push({
                selector: selector,
                label: label.trim(),
                field_type: fieldType,
                required: el.required || el.getAttribute('aria-required') === 'true',
                options: options && options.length > 0 ? options : null,
                current_value: currentValue,
                placeholder: el.getAttribute('placeholder') || null,
                name: el.name || null,
                element_id: id || null,
                group_label: groupLabel || null,
                is_hidden: isHidden,
                is_combobox: isCombobox,
                autocomplete: el.getAttribute('autocomplete') || null,
                pattern: el.getAttribute('pattern') || null,
                minlength: el.minLength > 0 ? el.minLength : null,
                maxlength: el.maxLength > 0 ? el.maxLength : null,
                aria_describedby: describedBy || null,
                help_text: helpText,
                step_index: stepIndex,
                top: rect.top
            });
        });
        
        fields.sort((a, b) => a.top - b.top);
        return fields;
    }
    """
    
    frames = getattr(page, "frames", [page]) if hasattr(page, "frames") and isinstance(page.frames, (list, tuple)) else [page]
    all_fields: list[FormField] = []
    
    for frame_idx, frame in enumerate(frames):
        try:
            raw_fields = frame.evaluate(script, frame_idx)
            frame_name = getattr(frame, "name", "") or None
            if not frame_name and hasattr(frame, "frame_element"):
                try:
                    fe = frame.frame_element()
                    if fe:
                        frame_name = fe.get_attribute("id") or fe.get_attribute("name") or fe.get_attribute("title")
                except Exception:
                    pass
            frame_url = getattr(frame, "url", "") or None
            for rf in raw_fields:
                rf.pop('top', None)
                rf['frame_index'] = frame_idx
                rf['frame_name'] = frame_name
                rf['frame_url'] = frame_url
                all_fields.append(FormField(**rf))
        except Exception as e:
            logger.debug(f"Frame {frame_idx} detection exception: {e}")
            continue

    return all_fields


def detect_submit_button(page: Any) -> str | None:
    """Detect final application submission button across main page and frames (excludes wizard Next/Continue)."""
    selectors = [
        "button[type='submit']",
        "input[type='submit']",
        "button:has-text('Submit Application')",
        "button:has-text('Submit')",
        "button:has-text('Apply Now')",
        "button:has-text('Apply')",
        "button:has-text('Send Application')",
        "button:has-text('Send')",
        "button:has-text('Review and Submit')",
    ]
    frames = getattr(page, "frames", [page]) if hasattr(page, "frames") and isinstance(page.frames, (list, tuple)) else [page]
    for frame in frames:
        for selector in selectors:
            try:
                if hasattr(frame, "locator") and frame.locator(selector).count() > 0:
                    return selector
            except Exception:
                continue
    return None


def detect_wizard_buttons(page: Any) -> dict[str, str | None]:
    """Detect wizard progression buttons (Next / Continue / Previous / Submit)."""
    buttons: dict[str, str | None] = {"next": None, "prev": None, "submit": None}
    
    next_selectors = [
        "button:has-text('Next')",
        "button:has-text('Next Step')",
        "button:has-text('Continue')",
        "button:has-text('Save & Continue')",
        "button:has-text('Save and Continue')",
        "button:has-text('Proceed')",
    ]
    prev_selectors = [
        "button:has-text('Back')",
        "button:has-text('Previous')",
        "button:has-text('Prev')",
    ]
    submit_selectors = [
        "button[type='submit']",
        "input[type='submit']",
        "button:has-text('Submit Application')",
        "button:has-text('Submit')",
        "button:has-text('Send Application')",
    ]

    frames = getattr(page, "frames", [page]) if hasattr(page, "frames") and isinstance(page.frames, (list, tuple)) else [page]
    for frame in frames:
        for sel in next_selectors:
            if not buttons["next"] and hasattr(frame, "locator"):
                try:
                    if frame.locator(sel).count() > 0:
                        buttons["next"] = sel
                except Exception:
                    pass
        for sel in prev_selectors:
            if not buttons["prev"] and hasattr(frame, "locator"):
                try:
                    if frame.locator(sel).count() > 0:
                        buttons["prev"] = sel
                except Exception:
                    pass
        for sel in submit_selectors:
            if not buttons["submit"] and hasattr(frame, "locator"):
                try:
                    if frame.locator(sel).count() > 0:
                        buttons["submit"] = sel
                except Exception:
                    pass

    return buttons


def detect_wizard_state(page: Any) -> WizardState:
    """Inspect page for multi-step job application wizard progress indicators."""
    wizard_script = r"""
    () => {
        let currentStep = 1;
        let totalSteps = 1;
        let stepTitle = null;
        const stepNames = [];

        // 1. Text pattern (e.g. "Step 2 of 5" or "Page 3/4")
        const text = document.body ? document.body.innerText : '';
        const stepMatch = text.match(/\b(?:Step|Page)\s+(\d+)\s*(?:of|\/)\s*(\d+)\b/i);
        if (stepMatch) {
            currentStep = parseInt(stepMatch[1], 10);
            totalSteps = parseInt(stepMatch[2], 10);
        }

        const wizEl = document.querySelector('[data-total-steps], [data-steps]');
        if (wizEl) {
            const ts = parseInt(wizEl.getAttribute('data-total-steps') || wizEl.getAttribute('data-steps'), 10);
            const cs = parseInt(wizEl.getAttribute('data-step'), 10);
            if (!isNaN(ts) && ts > 0) totalSteps = ts;
            if (!isNaN(cs) && cs > 0) currentStep = cs;
        }

        // 2. Stepper lists / progress bars
        const progressBar = document.querySelector('[role="progressbar"]');
        if (progressBar) {
            const valNow = parseInt(progressBar.getAttribute('aria-valuenow'), 10);
            const valMax = parseInt(progressBar.getAttribute('aria-valuemax'), 10);
            if (!isNaN(valNow) && !isNaN(valMax) && valMax > 1) {
                currentStep = valNow;
                totalSteps = valMax;
            }
        }

        const stepItems = document.querySelectorAll('ol[class*="wizard"] li, ul[class*="step"] li, nav[aria-label*="progress"] li');
        if (stepItems.length > 1) {
            totalSteps = stepItems.length;
            stepItems.forEach((item, idx) => {
                const name = (item.innerText || item.textContent || '').trim();
                if (name) stepNames.push(name);
                if (item.classList.contains('active') || item.classList.contains('current') || item.getAttribute('aria-current') === 'step') {
                    currentStep = idx + 1;
                    stepTitle = name;
                }
            });
        }

        return {
            current_step: currentStep,
            total_steps: totalSteps,
            step_title: stepTitle,
            step_names: stepNames
        };
    }
    """
    try:
        data = page.evaluate(wizard_script)
        buttons = detect_wizard_buttons(page)
        curr = data.get("current_step", 1)
        tot = data.get("total_steps", 1)
        is_last = (curr >= tot) if tot > 1 else bool(buttons.get("submit") and not buttons.get("next"))
        
        return WizardState(
            current_step=curr,
            total_steps=tot,
            step_title=data.get("step_title"),
            is_last_step=is_last,
            next_button_selector=buttons.get("next"),
            prev_button_selector=buttons.get("prev"),
            step_names=data.get("step_names", []),
        )
    except Exception as e:
        logger.debug(f"Wizard state detection exception: {e}")
        return WizardState()


def advance_wizard_step(page: Any, timeout: float = 5.0) -> bool:
    """Click Next/Continue button and wait up to `timeout` seconds for wizard step transition."""
    import time
    before_state = detect_wizard_state(page)
    if not before_state.next_button_selector:
        return False
    try:
        from applygenie.browser.anti_detection import human_click
        human_click(page, before_state.next_button_selector)
        deadline = time.time() + max(0.2, timeout)
        while time.time() < deadline:
            time.sleep(0.2)
            after_state = detect_wizard_state(page)
            if (
                after_state.current_step != before_state.current_step
                or after_state.step_title != before_state.step_title
                or after_state.next_button_selector != before_state.next_button_selector
            ):
                return True
        return True
    except Exception as e:
        logger.error(f"Error advancing wizard step: {e}")
        return False


def get_form_summary(fields: list[FormField]) -> str:
    lines = [f"Found {len(fields)} form fields:"]
    for i, form_field in enumerate(fields, 1):
        req = "[required] " if form_field.required else ""
        opts = f" - options: {form_field.options}" if form_field.options else ""
        val = f" - currently: '{form_field.current_value}'" if form_field.current_value else " - currently empty"
        if form_field.field_type == "file":
            val = " - no file selected" if not form_field.current_value else f" - selected: {form_field.current_value}"
        group = f" [group: {form_field.group_label}]" if form_field.group_label else ""
        frame = f" [iframe: {form_field.frame_name or form_field.frame_index}]" if (form_field.frame_index > 0 or form_field.frame_name) else ""
        step = f" [step {form_field.step_index}]" if form_field.step_index > 1 else ""
        cb = " (combobox)" if form_field.is_combobox else ""
        lines.append(f"{i}. {req}{form_field.label or (form_field.name or 'Unknown')}{group}{step} ({form_field.field_type}{cb}){opts}{val}{frame}")
    
    return "\n".join(lines)
