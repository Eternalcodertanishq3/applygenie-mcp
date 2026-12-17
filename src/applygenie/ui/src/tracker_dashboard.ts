import { App } from '@modelcontextprotocol/ext-apps';
import { applyThemeFromContext, esc, injectBaseStyles, parseToolPayload } from './shared';

interface AppRow {
  id: number;
  company: string;
  role: string;
  status: string;
  portal?: string;
  applied_at?: string;
  salary_range?: string;
}

interface DashboardState {
  analytics?: Record<string, any>;
  velocity?: Array<Record<string, any>>;
  response_metrics?: Record<string, any>;
  applications?: AppRow[];
  status_filter?: string;
  query?: string;
  message?: string;
}

const VALID_STATUSES = ['applied', 'screening', 'interview', 'technical', 'offer', 'accepted', 'rejected', 'withdrawn'];

injectBaseStyles(`
  .bar-track { height: 8px; border-radius: 999px; background: var(--color-background-tertiary, #334155); overflow: hidden; margin-top: 4px; }
  .bar-fill { height: 100%; background: var(--color-background-info, #3b82f6); }
  .funnel-item { margin-bottom: 8px; }
`);

const root = document.createElement('div');
root.className = 'shell';
document.body.appendChild(root);

let state: DashboardState = { status_filter: 'all', query: '' };
const app = new App({ name: 'ApplyGenie Tracker Dashboard', version: '1.0.0' }, {});

function render(): void {
  const stats = state.analytics || {};
  const funnel = stats.funnel_conversion || {};
  const apps = state.applications || [];
  const stagnant = state.response_metrics?.stagnant_applications || [];
  const filterStatus = (state.status_filter || 'all').toLowerCase();
  const q = (state.query || '').toLowerCase();

  const filteredApps = apps.filter((a) => {
    const matchStatus = filterStatus === 'all' || (a.status || '').toLowerCase() === filterStatus;
    const matchQuery = !q || `${a.company} ${a.role} ${a.portal || ''}`.toLowerCase().includes(q);
    return matchStatus && matchQuery;
  });

  const total = Math.max(1, Number(funnel.applied_count ?? stats.total_applications ?? 0));
  const funnelRows = [
    ['Applied', Number(funnel.applied_count ?? stats.total_applications ?? 0)],
    ['Screening', Number(funnel.screening_count ?? 0)],
    ['Interview', Number(funnel.interview_count ?? 0)],
    ['Offer', Number(funnel.offer_count ?? 0)],
    ['Accepted', Number(funnel.accepted_count ?? 0)],
  ];

  root.innerHTML = `
    <div class="header">
      <div>
        <h1 class="title">ApplyGenie · Job Tracker & Funnel Analytics</h1>
        <div class="subtitle">Local SQLite + FTS5 pipeline metrics</div>
      </div>
      <button id="btn-refresh" class="primary">Refresh</button>
    </div>

    ${state.message ? `<div class="banner">${esc(state.message)}</div>` : ''}

    <div class="grid">
      <div class="card"><div class="kpi-label">Total Applied</div><div class="kpi-value">${stats.total_applications ?? apps.length}</div></div>
      <div class="card"><div class="kpi-label">Active Pipeline</div><div class="kpi-value">${stats.active_applications ?? 0}</div></div>
      <div class="card"><div class="kpi-label">Interview Rate</div><div class="kpi-value">${esc(stats.interview_rate ?? '0.0%')}</div></div>
      <div class="card"><div class="kpi-label">Offer Rate</div><div class="kpi-value">${esc(stats.offer_rate ?? '0.0%')}</div></div>
    </div>

    <div class="grid">
      <div class="card">
        <div class="kpi-label" style="margin-bottom:8px">Conversion Funnel</div>
        ${funnelRows.map(([label, val]) => {
          const pct = Math.min(100, Math.round((Number(val) / total) * 100));
          return `
            <div class="funnel-item">
              <div class="row" style="justify-content:space-between"><span>${esc(label)}</span><strong>${val} (${pct}%)</strong></div>
              <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>
            </div>
          `;
        }).join('')}
      </div>

      <div class="card">
        <div class="kpi-label" style="margin-bottom:8px">Response & Stagnant Alerts</div>
        <p>Avg First Response: <strong>${esc(state.response_metrics?.average_response_days ?? 0)}d</strong> · Median: <strong>${esc(state.response_metrics?.median_response_days ?? 0)}d</strong></p>
        ${stagnant.length === 0
          ? `<p class="muted">No stagnant applications (&gt;=14 days waiting).</p>`
          : stagnant.slice(0, 5).map((s: any) => `<div style="margin-bottom:4px"><span class="badge warn">${esc(s.days_waiting)}d</span> <strong>${esc(s.company)}</strong> — ${esc(s.role)}</div>`).join('')
        }
      </div>
    </div>

    <div class="card">
      <div class="row" style="margin-bottom:10px">
        <div style="flex:1;min-width:180px"><input id="inp-search" type="text" placeholder="Filter by company, role, portal..." value="${esc(state.query || '')}" /></div>
        <div style="width:160px">
          <select id="sel-status">
            <option value="all" ${filterStatus === 'all' ? 'selected' : ''}>All Statuses</option>
            ${VALID_STATUSES.map(st => `<option value="${st}" ${filterStatus === st ? 'selected' : ''}>${st}</option>`).join('')}
          </select>
        </div>
      </div>

      ${filteredApps.length === 0
        ? `<p class="muted">No matching tracked applications.</p>`
        : `<table>
            <thead>
              <tr><th>Company & Role</th><th>Portal</th><th>Stage</th><th>Applied</th></tr>
            </thead>
            <tbody>
              ${filteredApps.slice(0, 50).map(a => `
                <tr>
                  <td><strong>${esc(a.company)}</strong><div class="muted">${esc(a.role)}</div></td>
                  <td>${esc(a.portal || '—')}</td>
                  <td>
                    <select class="stage-select" data-app-id="${a.id}">
                      ${VALID_STATUSES.map(st => `<option value="${st}" ${a.status === st ? 'selected' : ''}>${st}</option>`).join('')}
                    </select>
                  </td>
                  <td class="muted">${esc((a.applied_at || '').slice(0, 10))}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>`
      }
    </div>
  `;

  document.getElementById('btn-refresh')?.addEventListener('click', refreshSnapshot);
  document.getElementById('inp-search')?.addEventListener('input', (e) => {
    state.query = (e.target as HTMLInputElement).value;
    render();
  });
  document.getElementById('sel-status')?.addEventListener('change', (e) => {
    state.status_filter = (e.target as HTMLSelectElement).value;
    render();
  });
  root.querySelectorAll<HTMLSelectElement>('.stage-select').forEach((sel) => {
    sel.addEventListener('change', async () => {
      const appId = Number(sel.dataset.appId);
      const newStatus = sel.value;
      state.message = `Updating application #${appId} to '${newStatus}'...`;
      render();
      try {
        await app.callServerTool({
          name: 'app_update_application_status',
          arguments: { application_id: appId, status: newStatus },
        });
        await refreshSnapshot();
      } catch (err: any) {
        state.message = `Update failed: ${err?.message || err}`;
        render();
      }
    });
  });
}

async function refreshSnapshot(): Promise<void> {
  try {
    const res = await app.callServerTool({ name: 'app_get_tracker_snapshot', arguments: {} });
    const payload = parseToolPayload(res);
    if (payload) {
      state = { ...state, ...payload, message: undefined };
    }
  } catch (err: any) {
    state.message = `Refresh error: ${err?.message || err}`;
  }
  render();
}

app.ontoolinput = () => {
  state.message = 'Loading application analytics...';
  render();
};

app.ontoolresult = (result) => {
  const payload = parseToolPayload(result);
  if (payload) {
    if (payload.analytics) {
      state = { ...state, ...payload, message: undefined };
    } else if (payload.total_applications !== undefined) {
      state.analytics = payload;
    }
  }
  render();
  if (!state.applications) {
    refreshSnapshot();
  }
};

app.onhostcontextchanged = applyThemeFromContext;

(async () => {
  await app.connect();
  applyThemeFromContext(app.getHostContext());
  await refreshSnapshot();
})();
