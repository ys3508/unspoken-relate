/* What sensors can and cannot tell: data/observability.json, an English transcription of the observability audit
   (docs/observability-audit.md section 4). Classes are read from the file and never reassigned here.
   - #obs-cols (Replay): the short summary, rows marked "replay", four columns.
   - #obs-table (Evidence Lab): every row, with its reason.
   Both stay hidden unless `observability_summary` is approved in data/research-status.json. */
import { loadJSON, makeStatus } from "./core.js";

const h = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
export const ORDER = ["A", "B", "C", "D"];

/** Rows for the Replay summary, grouped by class in audit order. Rows the audit marks as already used or negative are
    never in it, because the file does not mark them "replay". */
export function summary(data) {
  return ORDER.map((k) => ({ key: k, ...data.classes[k], items: data.rows.filter((r) => r.class === k && r.replay).map((r) => r.item) }));
}

function renderSummary(box, data) {
  box.textContent = "";
  for (const g of summary(data)) {
    const col = h("div", `obs__col obs__col--${g.key.toLowerCase()}`);
    col.append(h("h3", "obs__t", g.label), h("p", "obs__m", g.meaning));
    const ul = h("ul");
    for (const it of g.items) ul.append(h("li", null, it));
    col.append(ul);
    box.append(col);
  }
}

function renderTable(box, data) {
  box.textContent = "";
  const t = h("table", "obs-table");
  const cap = h("caption", null, `${data.source}. ${data.note}`);
  const head = h("thead"); const hr = h("tr");
  for (const c of ["What", "Class", "Why"]) hr.append(h("th", null, c));
  head.append(hr);
  const body = h("tbody");
  for (const r of data.rows) {
    const tr = h("tr");
    tr.append(h("td", null, r.item), h("td", `obs-table__c obs-table__c--${r.class.toLowerCase()}`, `${r.class} · ${data.classes[r.class].label}${r.qualifier ? ` (${r.qualifier})` : ""}`), h("td", null, r.why));
    body.append(tr);
  }
  t.append(cap, head, body);
  box.append(t);
}

async function main() {
  const cols = document.getElementById("obs-cols"), table = document.getElementById("obs-table");
  if (!cols && !table) return;
  let cfg, data;
  try { [cfg, data] = await Promise.all([loadJSON("data/research-status.json"), loadJSON("data/observability.json")]); } catch (e) { return; }
  if (!makeStatus(cfg).approved("observability_summary")) return;
  if (cols) { renderSummary(cols, data); document.getElementById("observability").hidden = false; }
  if (table) { renderTable(table, data); document.getElementById("observability").hidden = false; }
  if (location.hash === "#observability") document.getElementById("observability").scrollIntoView();   // the section was hidden when the browser tried the anchor
}

if (typeof document !== "undefined") main();
