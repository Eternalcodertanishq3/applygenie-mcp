"""Hybrid form field detection using DOM parsing and accessibility tree.

Detects form fields on any web page by combining:
1. Standard HTML input/select/textarea elements
2. Open Shadow DOM traversal (penetrating web components)
3. Multi-frame & recursive iframe inspection (Greenhouse, Lever, Workday)
4. Label-to-field association via 'for' attribute, aria-label, proximity, and group/legend context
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

def detect_form_fields(page: Any) -> list[FormField]:
    """Detect all form fields across main page and embedded iframes with open Shadow DOM support."""
    script = """
    (frameIndex = 0) => {
        const fields = [];
        
        // Recursive collector penetrating open Shadow DOM roots
        function collectElements(root) {
            const elements = [];
            function traverse(node) {
                if (!node) return;
                if (node.nodeType === 1) { // ELEMENT_NODE
                    const tag = node.tagName.toLowerCase();
                    if (tag === 'select' || tag === 'textarea' || (tag === 'input' && node.type !== 'hidden')) {
                        elements.push(node);
                    }
                    if (node.shadowRoot) {
                        traverse(node.shadowRoot);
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
            const rect = el.getBoundingClientRect();
            const style = window.getComputedStyle ? window.getComputedStyle(el) : null;
            if (style && (style.display === 'none' || style.visibility === 'hidden')) {
                return;
            }
            if (rect.width === 0 && rect.height === 0) {
                if (!el.offsetParent && style && style.position !== 'fixed' && style.opacity !== '0') {
                    return;
                }
            }
            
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
            
            const fieldType = el.tagName.toLowerCase() === 'input' ? (el.type || 'text') : el.tagName.toLowerCase();
            
            let options = null;
            if (fieldType === 'select') {
                options = Array.from(el.options).map(opt => (opt.text || opt.value || '').trim());
            }
            
            const uniqueIdx = `${frameIndex}_${index}`;
            el.setAttribute('data-applygenie-idx', uniqueIdx);
            const selector = `${el.tagName.toLowerCase()}[data-applygenie-idx="${uniqueIdx}"]`;
            
            fields.push({
                selector: selector,
                label: label.trim(),
                field_type: fieldType,
                required: el.required || el.getAttribute('aria-required') === 'true',
                options: options,
                current_value: el.value || null,
                placeholder: el.getAttribute('placeholder') || null,
                name: el.name || null,
                element_id: id || null,
                group_label: groupLabel || null,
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
    selectors = [
        "button[type='submit']",
        "input[type='submit']",
        "button:has-text('Submit')",
        "button:has-text('Apply')",
        "button:has-text('Send')",
        "button:has-text('Continue')"
    ]
    frames = getattr(page, "frames", [page]) if hasattr(page, "frames") and isinstance(page.frames, (list, tuple)) else [page]
    for frame in frames:
        for selector in selectors:
            try:
                if frame.locator(selector).count() > 0:
                    return selector
            except Exception:
                continue
    return None

def get_form_summary(fields: list[FormField]) -> str:
    lines = [f"Found {len(fields)} form fields:"]
    for i, field in enumerate(fields, 1):
        req = "[required] " if field.required else ""
        opts = f" - options: {field.options}" if field.options else ""
        val = f" - currently: '{field.current_value}'" if field.current_value else " - currently empty"
        if field.field_type == "file":
            val = " - no file selected" if not field.current_value else f" - selected: {field.current_value}"
        group = f" [group: {field.group_label}]" if field.group_label else ""
        frame = f" [iframe: {field.frame_name or field.frame_index}]" if (field.frame_index > 0 or field.frame_name) else ""
        lines.append(f"{i}. {req}{field.label or (field.name or 'Unknown')}{group} ({field.field_type}){opts}{val}{frame}")
    
    return "\n".join(lines)
