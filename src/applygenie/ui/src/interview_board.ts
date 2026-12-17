import { App } from '@modelcontextprotocol/ext-apps';
import { applyThemeFromContext, esc, injectBaseStyles, parseToolPayload } from './shared';

interface InterviewState {
  session_id?: string;
  session_type?: string;
  title?: string;
  question?: string;
  company?: string;
  difficulty?: string;
  prompt?: string;
  hint?: string;
  hint_level?: number;
  has_more?: boolean;
  star_analysis?: Record<string, any>;
  sys_design?: Record<string, any>;
  scorecard?: Record<string, any>;
  message?: string;
}

injectBaseStyles(`
  pre {
    white-space: pre-wrap;
    margin: 0;
    font-family: inherit;
  }
`);

const root = document.createElement('div');
root.className = 'shell';
document.body.appendChild(root);

let state: InterviewState = {};
const app = new App({ name: 'ApplyGenie Interview Board', version: '1.0.0' }, {});

function render(): void {
  const stype = state.session_type || 'coding';
  const sc = state.scorecard;

  root.innerHTML = `
    <div class="header">
      <div>
        <h1 class="title">ApplyGenie · Mock Interview & Rubric Board</h1>
        <div class="subtitle">${state.company ? `${esc(state.company)} · ${esc(stype)} (${esc(state.difficulty || 'medium')})` : 'Coding Socratic Ladders, STAR Behavioral Coach & System Design'}</div>
      </div>
      <div class="row">
        <select id="sel-type" style="width:130px">
          <option value="coding" ${stype === 'coding' ? 'selected' : ''}>Coding</option>
          <option value="behavioral" ${stype === 'behavioral' ? 'selected' : ''}>Behavioral</option>
          <option value="system_design" ${stype === 'system_design' ? 'selected' : ''}>System Design</option>
        </select>
        <input id="inp-company" style="width:120px" type="text" value="${esc(state.company || 'Amazon')}" placeholder="Company" />
        <select id="sel-diff" style="width:105px">
          <option value="easy" ${state.difficulty === 'easy' ? 'selected' : ''}>easy</option>
          <option value="medium" ${(state.difficulty || 'medium') === 'medium' ? 'selected' : ''}>medium</option>
          <option value="hard" ${state.difficulty === 'hard' ? 'selected' : ''}>hard</option>
        </select>
        <button id="btn-start" class="primary">Start Session</button>
      </div>
    </div>

    ${state.message ? `<div class="banner">${esc(state.message)}</div>` : ''}

    ${state.prompt ? `
      <div class="card">
        <div class="row" style="justify-content:space-between;margin-bottom:6px">
          <strong>${esc(state.title || state.question || 'Active Prompt')}</strong>
          ${state.session_id ? `<span class="badge info">${esc(state.session_id)}</span>` : ''}
        </div>
        <pre>${esc(state.prompt)}</pre>
      </div>
    ` : `<div class="card"><p class="muted">Select an interview type, company, and difficulty above and click <strong>Start Session</strong>.</p></div>`}

    ${stype === 'coding' && state.prompt ? `
      <div class="card">
        <div class="row" style="justify-content:space-between">
          <strong>Socratic Hint Ladder</strong>
          <button id="btn-hint" ${state.has_more === false ? 'disabled' : ''}>Request Next Hint Rung</button>
        </div>
        ${state.hint ? `<p style="margin-top:8px"><span class="badge ok">Rung ${esc(state.hint_level)}</span> ${esc(state.hint)}</p>` : `<p class="muted" style="margin-top:6px">Use hints progressively when stuck.</p>`}
      </div>
    ` : ''}

    ${stype === 'behavioral' && state.prompt ? `
      <div class="card">
        <strong>STAR Ownership Analyzer</strong>
        <textarea id="txt-star" rows="4" style="margin-top:8px" placeholder="Paste your STAR answer here..."></textarea>
        <div class="row" style="margin-top:8px"><button id="btn-star" class="primary">Analyze STAR & I/We Ratio</button></div>
        ${state.star_analysis ? `
          <div style="margin-top:10px">
            <div class="row">
              ${Object.entries(state.star_analysis.star_components_detected || {}).map(([k, v]) => `<span class="badge ${v ? 'ok' : 'warn'}">${esc(k.toUpperCase())}: ${v ? 'Yes' : 'Missing'}</span>`).join('')}
              <span class="badge info">I/We Ratio: ${esc(state.star_analysis.ownership_ratio?.ratio)}</span>
            </div>
            <p class="muted" style="margin-top:6px">${esc(state.star_analysis.ownership_ratio?.assessment)} · ${esc(state.star_analysis.pacing_feedback)}</p>
          </div>
        ` : ''}
      </div>
    ` : ''}

    ${stype === 'system_design' && state.prompt ? `
      <div class="card">
        <strong>Phase Advancement</strong>
        <textarea id="txt-sd" rows="3" style="margin-top:8px" placeholder="Enter your architecture proposal for this phase..."></textarea>
        <div class="row" style="margin-top:8px"><button id="btn-sd" class="primary">Submit & Advance Phase</button></div>
        ${state.sys_design ? `
          <div style="margin-top:10px">
            <span class="badge info">Next: ${esc(state.sys_design.next_phase)}</span>
            <pre style="margin-top:6px">${esc(state.sys_design.interviewer_prompt)}</pre>
          </div>
        ` : ''}
      </div>
    ` : ''}

    ${sc ? `
      <div class="card">
        <div class="row" style="justify-content:space-between;margin-bottom:8px">
          <strong>Evaluation Scorecard (${esc(sc.interview_type)})</strong>
          <span class="badge ok">${esc(sc.overall_score)} · ${esc(sc.verdict)}</span>
        </div>
        <div class="grid">
          ${Object.entries(sc.scores || {}).map(([k, v]) => `<div class="card"><div class="kpi-label">${esc(k.replace(/_/g, ' '))}</div><div class="kpi-value">${esc(v)}/5</div></div>`).join('')}
        </div>
        ${sc.coaching_feedback ? `<p style="margin-top:8px">${esc(sc.coaching_feedback)}</p>` : ''}
      </div>
    ` : ''}
  `;

  document.getElementById('btn-start')?.addEventListener('click', async () => {
    const itype = (document.getElementById('sel-type') as HTMLSelectElement).value;
    const comp = (document.getElementById('inp-company') as HTMLInputElement).value || 'General';
    const diff = (document.getElementById('sel-diff') as HTMLSelectElement).value;
    const res = await app.callServerTool({
      name: 'app_start_mock_interview',
      arguments: { interview_type: itype, company: comp, difficulty: diff },
    });
    const payload = parseToolPayload(res);
    if (payload) state = { ...payload, message: undefined };
    render();
  });

  document.getElementById('btn-hint')?.addEventListener('click', async () => {
    const res = await app.callServerTool({
      name: 'app_request_coding_hint',
      arguments: { session_id: state.session_id },
    });
    const payload = parseToolPayload(res);
    if (payload) state = { ...state, ...payload };
    render();
  });

  document.getElementById('btn-star')?.addEventListener('click', async () => {
    const text = (document.getElementById('txt-star') as HTMLTextAreaElement).value;
    const res = await app.callServerTool({
      name: 'app_analyze_star',
      arguments: { response_text: text, session_id: state.session_id },
    });
    const payload = parseToolPayload(res);
    if (payload) state.star_analysis = payload;
    render();
  });

  document.getElementById('btn-sd')?.addEventListener('click', async () => {
    const text = (document.getElementById('txt-sd') as HTMLTextAreaElement).value;
    const res = await app.callServerTool({
      name: 'app_advance_system_design',
      arguments: { candidate_response: text, session_id: state.session_id },
    });
    const payload = parseToolPayload(res);
    if (payload) state.sys_design = payload;
    render();
  });
}

app.ontoolinput = () => {
  state.message = 'Preparing interview board...';
  render();
};

app.ontoolresult = (result) => {
  const payload = parseToolPayload(result);
  if (payload) {
    if (payload.scores && payload.overall_score) {
      state.scorecard = payload;
    } else {
      state = { ...state, ...payload, message: undefined };
    }
  }
  render();
};

app.onhostcontextchanged = applyThemeFromContext;

(async () => {
  await app.connect();
  applyThemeFromContext(app.getHostContext());
  render();
})();
