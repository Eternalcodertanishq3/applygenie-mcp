import { App } from '@modelcontextprotocol/ext-apps';
import { applyThemeFromContext, esc, injectBaseStyles, parseToolPayload } from './shared';

interface FieldPreview {
  selector: string;
  label: string;
  field_type: string;
  required?: boolean;
  value_used?: string | null;
  current_value?: string | null;
  filled?: boolean;
  source?: string;
  message?: string;
  options?: string[] | null;
  validation_error?: string | null;
  frame_name?: string | null;
}

interface FormState {
  page_title?: string;
  page_url?: string;
  total_fields?: number;
  filled_count?: number;
  recovered_count?: number;
  submit_button_detected?: string | null;
  wizard_state?: {
    current_step?: number;
    total_steps?: number;
    step_title?: string | null;
    is_last_step?: boolean;
  } | null;
  fields_preview?: FieldPreview[];
  status_message?: string;
}

injectBaseStyles(`
  .field-meta { font-size: 11px; color: var(--color-text-secondary, #94a3b8); margin-top: 2px; }
  .actions-bar { display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; }
`);

const root = document.createElement('div');
root.className = 'shell';
document.body.appendChild(root);

let state: FormState = { status_message: 'Waiting for form data...' };
let confirmArmed = false;

const app = new App({ name: 'ApplyGenie Form Review', version: '1.0.0' }, {});

function render(): void {
  const fields = state.fields_preview || [];
  const caps = app.getHostCapabilities();
  const canMsg = Boolean(caps?.message);
  const wiz = state.wizard_state;
  const wizText = wiz
    ? `Step ${wiz.current_step ?? 1} of ${wiz.total_steps ?? 1}${wiz.step_title ? ` · ${wiz.step_title}` : ''}`
    : 'Single-page form';

  root.innerHTML = `
    <div class="header">
      <div>
        <h1 class="title">ApplyGenie · Pre-Submit Form Review</h1>
        <div class="subtitle">${esc(state.page_title || 'Active Browser Tab')} ${state.page_url ? `· ${esc(state.page_url)}` : ''}</div>
      </div>
      <div class="row">
        <span class="badge info">${esc(wizText)}</span>
        <button id="btn-refresh">Refresh Fields</button>
      </div>
    </div>

    ${state.status_message ? `<div class="banner">${esc(state.status_message)}</div>` : ''}

    <div class="grid">
      <div class="card"><div class="kpi-label">Detected Fields</div><div class="kpi-value">${state.total_fields ?? fields.length}</div></div>
      <div class="card"><div class="kpi-label">Filled</div><div class="kpi-value">${state.filled_count ?? fields.filter(f => f.filled).length}</div></div>
      <div class="card"><div class="kpi-label">Needs Input</div><div class="kpi-value">${fields.filter(f => f.source === 'user_input_needed').length}</div></div>
      <div class="card"><div class="kpi-label">Submit Button</div><div class="kpi-value" style="font-size:13px">${esc(state.submit_button_detected || 'Not detected')}</div></div>
    </div>

    <div class="card">
      ${fields.length === 0
        ? `<p class="muted">No form fields loaded yet. Open a job portal in ApplyGenie Browser and click <strong>Refresh Fields</strong>.</p>`
        : `<table>
            <thead>
              <tr>
                <th style="width:28%">Field</th>
                <th style="width:14%">Status</th>
                <th style="width:42%">Value to Submit</th>
                <th style="width:16%">Notes</th>
              </tr>
            </thead>
            <tbody>
              ${fields.map((f, idx) => {
                const val = f.value_used ?? f.current_value ?? '';
                const badgeCls = f.validation_error ? 'danger' : (f.filled ? 'ok' : (f.source === 'user_input_needed' ? 'warn' : 'info'));
                const badgeTxt = f.validation_error ? 'Error' : (f.filled ? 'Filled' : (f.source === 'user_input_needed' ? 'Input Needed' : (f.source || 'Ready')));
                return `
                  <tr>
                    <td>
                      <strong>${esc(f.label || f.selector)}</strong>${f.required ? ' <span class="badge warn">Req</span>' : ''}
                      <div class="field-meta">${esc(f.field_type)}${f.frame_name ? ` · iframe:${esc(f.frame_name)}` : ''}</div>
                    </td>
                    <td><span class="badge ${badgeCls}">${esc(badgeTxt)}</span></td>
                    <td>
                      ${f.options && f.options.length > 0 && f.field_type === 'select'
                        ? `<select data-idx="${idx}">
                            <option value="">-- Choose --</option>
                            ${f.options.map(o => `<option value="${esc(o)}" ${o === val ? 'selected' : ''}>${esc(o)}</option>`).join('')}
                          </select>`
                        : `<input data-idx="${idx}" type="text" value="${esc(val)}" placeholder="${f.field_type === 'file' ? 'Upload via Resume/Cover tool' : 'Enter value...'}" ${f.field_type === 'file' ? 'disabled' : ''} />`
                      }
                    </td>
                    <td class="field-meta">${esc(f.validation_error || f.message || '')}</td>
                  </tr>
                `;
              }).join('')}
            </tbody>
          </table>`
      }
    </div>

    <div class="card actions-bar">
      <div class="row">
        <button id="btn-apply" class="primary" ${fields.length === 0 ? 'disabled' : ''}>Apply Edits to Browser</button>
        ${canMsg ? `<button id="btn-ask-agent">Ask Agent to Verify</button>` : ''}
      </div>
      <div class="row">
        ${confirmArmed
          ? `<button id="btn-submit-confirm" class="danger">Confirm Final Submit</button><button id="btn-submit-cancel">Cancel</button>`
          : `<button id="btn-submit-arm" class="danger" ${!state.submit_button_detected ? 'disabled' : ''}>Approve & Submit Application</button>`
        }
      </div>
    </div>
  `;

  document.getElementById('btn-refresh')?.addEventListener('click', refreshState);
  document.getElementById('btn-apply')?.addEventListener('click', applyEdits);
  document.getElementById('btn-ask-agent')?.addEventListener('click', async () => {
    await app.sendMessage({
      role: 'user',
      content: [{ type: 'text', text: 'Please take a screenshot and double-check the filled application fields before submitting.' }],
    });
  });
  document.getElementById('btn-submit-arm')?.addEventListener('click', () => {
    confirmArmed = true;
    render();
  });
  document.getElementById('btn-submit-cancel')?.addEventListener('click', () => {
    confirmArmed = false;
    render();
  });
  document.getElementById('btn-submit-confirm')?.addEventListener('click', submitForm);
}

async function refreshState(): Promise<void> {
  state.status_message = 'Refreshing live browser form state...';
  render();
  try {
    const res = await app.callServerTool({ name: 'app_get_form_state', arguments: {} });
    const payload = parseToolPayload(res);
    if (payload) {
      state = { ...state, ...payload, status_message: payload.error || 'Form fields refreshed from active tab.' };
    }
  } catch (err: any) {
    state.status_message = `Refresh error: ${err?.message || err}`;
  }
  render();
}

async function applyEdits(): Promise<void> {
  const fields = state.fields_preview || [];
  const edits: Array<{ selector: string; value: string; field_type: string }> = [];
  root.querySelectorAll<HTMLInputElement | HTMLSelectElement>('[data-idx]').forEach((el) => {
    const idx = Number(el.dataset.idx);
    const f = fields[idx];
    if (!f || f.field_type === 'file') return;
    const val = el.value;
    if (val !== '' && val !== (f.value_used ?? f.current_value ?? '')) {
      edits.push({ selector: f.selector, value: val, field_type: f.field_type });
    }
  });
  if (edits.length === 0) {
    state.status_message = 'No modified field values to apply.';
    render();
    return;
  }
  state.status_message = `Applying ${edits.length} edit(s) to the browser...`;
  render();
  try {
    const res = await app.callServerTool({ name: 'app_apply_form_edits', arguments: { edits } });
    const payload = parseToolPayload(res);
    state = { ...state, ...(payload || {}), status_message: payload?.message || 'Edits applied to browser.' };
  } catch (err: any) {
    state.status_message = `Apply failed: ${err?.message || err}`;
  }
  render();
}

async function submitForm(): Promise<void> {
  confirmArmed = false;
  state.status_message = 'Submitting application...';
  render();
  try {
    const res = await app.callServerTool({ name: 'app_submit_browser_form', arguments: { confirm: true } });
    const payload = parseToolPayload(res);
    state.status_message = payload?.message || payload?.raw_text || 'Submission executed.';
  } catch (err: any) {
    state.status_message = `Submit failed: ${err?.message || err}`;
  }
  render();
}

app.ontoolinput = () => {
  state.status_message = 'Inspecting browser form...';
  render();
};

app.ontoolresult = (result) => {
  const payload = parseToolPayload(result);
  if (payload) {
    state = { ...state, ...payload, status_message: payload.error || undefined };
  }
  render();
};

app.onhostcontextchanged = applyThemeFromContext;

(async () => {
  await app.connect();
  applyThemeFromContext(app.getHostContext());
  if (!state.fields_preview) {
    await refreshState();
  } else {
    render();
  }
})();
