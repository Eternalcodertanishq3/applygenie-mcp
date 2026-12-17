import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from '@modelcontextprotocol/ext-apps';

export const BASE_CSS = `
:root {
  color-scheme: light dark;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  padding: 16px;
  background: var(--color-background-primary, #0f172a);
  color: var(--color-text-primary, #f8fafc);
  font-family: var(--font-sans, system-ui, -apple-system, sans-serif);
  font-size: 13px;
  line-height: 1.45;
}
.shell {
  max-width: 980px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  padding: 12px 14px;
  border-radius: 10px;
  background: var(--color-background-secondary, #1e293b);
  border: 1px solid var(--color-border-primary, rgba(148,163,184,0.22));
}
.title { font-size: 15px; font-weight: 700; margin: 0; }
.subtitle { font-size: 12px; color: var(--color-text-secondary, #94a3b8); margin-top: 2px; }
.row { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 10px;
}
.card {
  padding: 12px;
  border-radius: 10px;
  background: var(--color-background-secondary, #1e293b);
  border: 1px solid var(--color-border-primary, rgba(148,163,184,0.22));
}
.kpi-label { font-size: 11px; color: var(--color-text-secondary, #94a3b8); text-transform: uppercase; letter-spacing: 0.04em; }
.kpi-value { font-size: 20px; font-weight: 700; margin-top: 4px; }
.badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
  background: var(--color-background-tertiary, #334155);
  color: var(--color-text-primary, #f8fafc);
}
.badge.ok { background: var(--color-background-success, rgba(34,197,94,0.18)); color: var(--color-text-success, #4ade80); }
.badge.warn { background: var(--color-background-warning, rgba(245,158,11,0.18)); color: var(--color-text-warning, #fbbf24); }
.badge.danger { background: var(--color-background-danger, rgba(239,68,68,0.18)); color: var(--color-text-danger, #f87171); }
.badge.info { background: var(--color-background-info, rgba(59,130,246,0.18)); color: var(--color-text-info, #60a5fa); }
button {
  cursor: pointer;
  border: 1px solid var(--color-border-primary, rgba(148,163,184,0.3));
  background: var(--color-background-tertiary, #334155);
  color: var(--color-text-primary, #f8fafc);
  border-radius: 7px;
  padding: 6px 11px;
  font-size: 12px;
  font-weight: 600;
}
button.primary {
  background: var(--color-background-info, #2563eb);
  color: var(--color-text-inverse, #fff);
  border-color: transparent;
}
button.danger {
  background: var(--color-background-danger, #dc2626);
  color: var(--color-text-inverse, #fff);
  border-color: transparent;
}
button:disabled { opacity: 0.5; cursor: not-allowed; }
input, select, textarea {
  width: 100%;
  padding: 6px 8px;
  border-radius: 6px;
  border: 1px solid var(--color-border-primary, rgba(148,163,184,0.3));
  background: var(--color-background-primary, #0f172a);
  color: var(--color-text-primary, #f8fafc);
  font-family: inherit;
  font-size: 12px;
}
table { width: 100%; border-collapse: collapse; font-size: 12px; }
th, td {
  text-align: left;
  padding: 8px 6px;
  border-bottom: 1px solid var(--color-border-secondary, rgba(148,163,184,0.15));
  vertical-align: top;
}
th { font-size: 11px; text-transform: uppercase; color: var(--color-text-secondary, #94a3b8); }
.banner {
  padding: 8px 12px;
  border-radius: 8px;
  font-size: 12px;
  background: var(--color-background-info, rgba(59,130,246,0.14));
  border: 1px solid var(--color-border-info, rgba(59,130,246,0.35));
}
.muted { color: var(--color-text-secondary, #94a3b8); }
`;

export function injectBaseStyles(extra = ''): void {
  const style = document.createElement('style');
  style.textContent = BASE_CSS + extra;
  document.head.appendChild(style);
}

export function esc(val: unknown): string {
  return String(val ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export function applyThemeFromContext(ctx: ReturnType<App['getHostContext']>): void {
  if (!ctx) return;
  if (ctx.theme) applyDocumentTheme(ctx.theme);
  if (ctx.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
}

export function parseToolPayload(result: any): Record<string, any> | null {
  if (!result) return null;
  if (result.structuredContent && typeof result.structuredContent === 'object') {
    return result.structuredContent;
  }
  const textBlock = Array.isArray(result.content)
    ? result.content.find((b: any) => b?.type === 'text' && typeof b.text === 'string')
    : null;
  if (textBlock) {
    try {
      const parsed = JSON.parse(textBlock.text);
      if (parsed && typeof parsed === 'object') return parsed;
    } catch {
      return { raw_text: textBlock.text };
    }
  }
  return null;
}
