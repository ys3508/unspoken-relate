// Rendering components. Pure: (data, state) -> HTML string. They render only fields they are
// given and show the execution state of every block; they compute no conclusions.
import {esc, stateBadge, presentable, STATES} from "./states.js";
import {CAPABILITIES, WORKFLOWS, availability} from "./capabilities.js";
import {WHATIF_OPERATIONS, recordOutcome} from "./whatif.js";
import {roleClass} from "./graph.js";

const val = (v, state) => presentable(state).showValue ? esc(v ?? "—") : `<span class="u-withheld">withheld</span>`;

export function panel({title, state, body = "", detail = ""}) {
  return `<section class="u-panel" data-state="${esc(state)}" aria-label="${esc(title)}"><header class="u-panel__head"><h3>${esc(title)}</h3>${stateBadge(state, detail)}</header><div class="u-panel__body">${body}</div></section>`;
}

export function capabilityIndex(workflow, client) {
  const items = CAPABILITIES.filter(c => c.workflows.includes(workflow)).map(c => {
    const st = availability(c, client);
    return `<li class="u-cap" data-capability="${c.id}">${esc(c.title)} ${stateBadge(st, st === "unavailable" ? "Awaiting the agreed backend contract." : "")}</li>`;
  }).join("");
  return `<nav class="u-caps" aria-label="${esc(WORKFLOWS[workflow])} capabilities"><h2>${esc(WORKFLOWS[workflow])}</h2><ul>${items}</ul></nav>`;
}

/** Care: cases and notifications are separate lists; a notification never moves a case. */
export function careView({cases = [], notifications = []}, state) {
  const c = cases.map(x => `<li><strong>${esc(x.case_key)}</strong> · ${val(x.state, state)}${x.refusal ? ` · <em>refused: ${esc(x.refusal)}</em>` : ""}</li>`).join("");
  const n = notifications.map(x => `<li>${esc(x.notification_key)} · ${val(x.state, state)}</li>`).join("");
  return panel({title: "Care cases", state, body: `<ul class="u-list">${c || "<li>None returned</li>"}</ul><h4>Notifications (separate lifecycle)</h4><ul class="u-list">${n || "<li>None returned</li>"}</ul>`});
}

export function evidenceRequests(requests = [], state) {
  const rows = requests.map(r => `<tr><td>${esc(r.id)}</td><td>${val(r.state, state)}</td><td>${esc(r.candidate_actor ?? "—")}</td><td>${val(r.qualification ?? r.evidence_assessment, state)}</td></tr>`).join("");
  return panel({title: "Evidence requests", state, body: `<table class="u-table"><caption>Receipt and qualification are shown separately from proposition resolution.</caption><thead><tr><th scope="col">Request</th><th scope="col">State</th><th scope="col">Candidate actor</th><th scope="col">Qualification</th></tr></thead><tbody>${rows || `<tr><td colspan="4">None returned</td></tr>`}</tbody></table>`});
}

/** Science: origin and review basis are always visible; synthetic fixtures are labelled as such. */
export function scienceClaim(claim, state) {
  const synthetic = /synthetic/i.test(String(claim.source_origin || ""));
  return panel({title: claim.title || claim.id || "Scientific claim", state, detail: synthetic ? "Synthetic fixture: not genuine scientific review." : "",
    body: `<dl class="u-dl"><dt>Origin</dt><dd>${esc(claim.source_origin ?? "unknown")}${synthetic ? ' <span class="u-flag">synthetic fixture</span>' : ""}</dd><dt>Review basis</dt><dd>${esc(claim.review_basis ?? "unknown")}</dd><dt>Status</dt><dd>${val(claim.status, state)}</dd><dt>Release</dt><dd>${esc(claim.release ?? "unknown")}</dd></dl>`});
}

export function whatifPicker(selected) {
  return `<fieldset class="u-ops"><legend>What-if operation</legend>${WHATIF_OPERATIONS.map(o => `<label class="u-op"><input type="radio" name="whatif-op" value="${o.kind}"${o.kind === selected ? " checked" : ""}> <span>${esc(o.title)}</span> <small>${esc(o.role === "control" ? "parity control" : o.summary)}</small></label>`).join("")}</fieldset>`;
}

/** Actual and hypothetical side by side; branch records list their outcome explicitly. */
export function whatifReport(report) {
  const recs = (report.hypothetical_records || []).map(r => `<li>${esc(r.id ?? r.key ?? "record")} · ${esc(recordOutcome(r.outcome))}</li>`).join("");
  return `<div class="u-compare">${panel({title: "Actual record", state: "live", body: esc(report.actual_summary ?? "")})}${panel({title: "Hypothetical branch", state: report.refused ? "refused" : "hypothetical", body: `${esc(report.branch_summary ?? "")}<ul class="u-list">${recs}</ul>`, detail: report.refusal_reason || ""})}</div>`;
}

export function revisionCompare(before, after) {
  return `<div class="u-compare">${panel({title: "Before", state: "superseded", body: esc(before?.summary ?? "")})}${panel({title: "After", state: after?.state || "unknown", body: esc(after?.summary ?? "")})}</div>`;
}

/** SVG for a laid-out model; every edge carries its relation as an accessible title. */
export function graphSvg(model, pos, {selected} = {}) {
  const w = Math.max(...[...pos.values()].map(p => p.x), 0) + 240, h = Math.max(...[...pos.values()].map(p => p.y), 0) + 60;
  const e = model.edges.map(x => { const a = pos.get(x.from), b = pos.get(x.to); return `<line class="u-edge u-edge--${roleClass(x.rel)}" x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}"><title>${esc(x.rel)}</title></line>`; }).join("");
  const n = model.nodes.map(x => { const p = pos.get(x.id); return `<g class="u-node${x.id === selected ? " is-selected" : ""}${p.reachable ? "" : " is-unreachable"}" data-node="${esc(x.id)}" tabindex="0" role="button" aria-label="${esc(x.label || "node")} ${esc(x.id)}"><circle cx="${p.x}" cy="${p.y}" r="9"/><text x="${p.x + 14}" y="${p.y + 4}">${esc(x.label || "")}</text></g>`; }).join("");
  return `<svg class="u-graph" viewBox="0 0 ${w} ${h}" role="img" aria-label="Evidence graph from the engine">${e}${n}</svg>`;
}
export {STATES};
