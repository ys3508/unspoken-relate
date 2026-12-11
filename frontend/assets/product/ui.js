// Shared product components. Pure HTML builders plus the evidence-receipt dialog.
import {esc, nice, shortId, errorText, freshnessPill, fmtTime, idParts} from "./format.js";
import {stateBadge} from "../platform/states.js";
import {statusStrip} from "../platform/status.js";
import {app, read, ticket, paint, StaleResponse} from "./app.js";

export {statusStrip, stateBadge};
export const loading = (what = "Asking the engine…") => `<p class="p-loading" role="status"><span class="p-spinner" aria-hidden="true"></span>${esc(what)}</p>`;

/** A refusal or failure, with its exact code. Never rendered as "none" or as an empty success. */
export function problem(e, context = "") {
  if (e instanceof StaleResponse) return "";
  const x = errorText(e);
  const refused = e?.kind === "refused" || x.status === 403;
  const state = refused ? "refused" : e?.kind === "session_expired" ? "unavailable" : "failed";
  const refusal = x.refusal ? `<small>Engine refusal: ${esc(typeof x.refusal === "string" ? x.refusal : JSON.stringify(x.refusal))}</small>` : "";
  return `<div class="p-problem" role="alert" data-error-code="${esc(x.code)}">${stateBadge(state)}<div><strong>${esc(context ? `${context}: ` : "")}${esc(x.message)}</strong><code>${esc(x.code)}${x.status ? ` · HTTP ${x.status}` : ""}</code>${refusal}</div></div>`;
}
export const empty = text => `<p class="p-empty">${esc(text)}</p>`;
export const chip = (text, tone = "") => `<span class="p-chip ${tone ? "p-chip--" + tone : ""}">${esc(text)}</span>`;
export const idChip = id => `<code class="p-id" title="${esc(id)}">${esc(shortId(id))}</code>`;
export const dl = rows => `<dl class="p-dl">${rows.filter(Boolean).map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${v}</dd></div>`).join("")}</dl>`;
export const sourceBadge = env => `<span class="source-badge engine" title="${esc(env?.contract || "")}">${env?.synthetic ? "Live engine · synthetic" : "Live engine"}</span>`;
export const graphLink = (id, label = "Open in evidence graph") => `<button type="button" class="text-button" data-open-graph="${esc(id)}">${esc(label)} <span>→</span></button>`;
export const receiptLink = (id, label = "Evidence receipt") => `<button type="button" class="text-button" data-open-receipt-id="${esc(id)}">${esc(label)} <span>→</span></button>`;
export function rawDetails(env, label = "Engine response") {
  return `<details class="p-raw"><summary>${esc(label)} <span>advanced · exact JSON</span></summary><pre>${esc(JSON.stringify(env?.data ?? env, null, 2))}</pre></details>`;
}

/** Busy state on a button while an engine call runs; restores afterwards. */
export async function busy(button, fn) {
  const label = button.innerHTML;
  button.disabled = true; button.setAttribute("aria-busy", "true"); button.innerHTML = `<span class="p-spinner" aria-hidden="true"></span> Working…`;
  try { return await fn(); } finally { button.disabled = false; button.removeAttribute("aria-busy"); button.innerHTML = label; }
}

/** Revision state of a command (six states) next to its journal outcome; nothing is upgraded. */
export function commandResult(cmd) {
  if (!cmd) return "";
  const err = cmd.error ? `<p class="p-cmd__error">${esc(cmd.error.kind)}: ${esc(cmd.error.message)}</p>` : "";
  const rev = cmd.revision ? `<span class="p-rev p-rev--${esc(cmd.revision)}" data-revision="${esc(cmd.revision)}">${esc(nice(cmd.revision))}</span>` : `<span class="p-rev p-rev--none" data-revision="none">no revision state</span>`;
  const d = cmd.revision_detail || {};
  return `<div class="p-cmd" data-command="${esc(cmd.id || cmd.command_id)}" data-outcome="${esc(cmd.outcome ?? "none")}">
    <div class="p-cmd__head"><span>Journal outcome <strong data-cmd-outcome>${esc(nice(cmd.outcome ?? (cmd.error ? "not recorded" : "unknown")))}</strong></span><span>Revision ${rev}</span>${cmd.repeated_request ? chip("repeated request · stored outcome", "info") : ""}</div>
    ${dl([["Command id", `<code>${esc(cmd.id || cmd.command_id)}</code>`], cmd.journal_seq ? ["Journal position", esc(cmd.journal_seq)] : null,
      cmd.node_id ? ["Recorded as", idChip(cmd.node_id)] : null, d.by_status ? ["Queued work", esc(Object.entries(d.by_status).map(([k, v]) => `${k} ${v}`).join(" · "))] : null,
      d.note ? ["Note", esc(nice(d.note))] : null, d.parked?.length ? ["Parked", esc(d.parked.join(", "))] : null,
      cmd.attempts > 1 ? ["Attempts (same id)", esc(cmd.attempts)] : null])}${err}
    ${cmd.revision && !["completed", "failed", "superseded"].includes(cmd.revision) ? `<button type="button" class="button outline small" data-refresh-command="${esc(cmd.id)}">Refresh revision state</button>` : ""}
    ${cmd.error && ["network", "timeout"].includes(cmd.error.kind) ? `<button type="button" class="button outline small" data-retry-command="${esc(cmd.id)}">Retry with the same command id</button>` : ""}
  </div>`;
}

// ---------------------------------------------------------------- evidence receipt dialog
const ROLE = {direct_support: ["Direct support", "support", "✓"], derived_input: ["Derived inputs", "support", "◇"], coverage: ["Coverage basis", "coverage", "◫"],
  context: ["Context", "context", "≈"], registry: ["Registry", "coverage", "▤"], excluded: ["Excluded", "missing", "–"]};
/** Missing and unavailable inputs. Inputs of another household and nonexistent inputs are shown as
 *  one "not available to this caller" figure: the browser never splits that count by household
 *  (Gate 3 finding G3-08; the engine still reports `withheld_outside_scope` separately). */
export function missingRows(m = {}) {
  const notAvailable = (m.unavailable_inputs?.length || 0) + (Number(m.withheld_outside_scope) || 0);
  const rows = [];
  if (notAvailable) rows.push(["Not available to this caller", `${notAvailable} input${notAvailable === 1 ? "" : "s"}; the reason is not shown`]);
  if (m.erased_inputs) rows.push(["Erased inputs", String(m.erased_inputs)]);
  if (m.reasons?.length) rows.push(["Reasons", m.reasons.map(nice).join(", ")]);
  for (const [k, v] of Object.entries(m)) if (!["unavailable_inputs", "withheld_outside_scope", "erased_inputs", "reasons"].includes(k) && (Array.isArray(v) ? v.length : v))
    rows.push([nice(k), Array.isArray(v) ? v.map(shortId).join(", ") : typeof v === "object" ? JSON.stringify(v) : String(v)]);
  return rows.map(([k, v]) => `<li><strong>${esc(k)}</strong><span>${esc(v)}</span></li>`).join("") || "<li><span>None reported by the engine</span></li>";
}
export async function openReceipt(versionId) {
  const dlg = document.getElementById("receipt-dialog"); if (!dlg) return;
  const t = ticket();
  const summary = dlg.querySelector(".receipt-summary"), groups = dlg.querySelector(".receipt-groups"), tech = dlg.querySelector(".technical-details dl");
  dlg.querySelector("#receipt-title").textContent = "Why this conclusion?";
  paint(summary, loading("Reading the exact TRACE receipt…"), t); paint(groups, "", t); paint(tech, "", t);
  if (!dlg.open) dlg.showModal();
  try {
    const env = await read("receipt", {version_id: versionId}, t), r = env.data;
    const c = r.conclusion || {};
    const sustained = (c.sustained || []).map(s => `${s.days?.length || 0} days ${nice(s.direction)} for ${nice(s.key)}`).join("; ");
    paint(summary, `${freshnessPill(r.current_standing?.fitness)}<p><strong>${esc(nice(c.status || r.subject?.label || "Receipt"))}</strong>${sustained ? ` — ${esc(sustained)}` : ""}</p><small>Cause: ${esc(nice(c.cause ?? "not stated"))}. Receipt for ${idChip(versionId)}. Evidence roles come from TRACE, not from the browser.</small>`, t);
    const contrib = r.evidence?.contributions || {};
    const missing = r.missing_disputed_unavailable || {};
    paint(groups, Object.entries(contrib).map(([role, items]) => { const [label, cls, icon] = ROLE[role] || [nice(role), "support", "·"];
      return `<section><h3><i class="receipt-icon ${cls}">${icon}</i> ${esc(label)} <small>${items.length}</small></h3><ul>${items.slice(0, 6).map(i => `<li><strong>${esc(i.label || idParts(i.id).type)}</strong><span>${idChip(i.id)} · ${esc(nice(i.state || i.status || ""))}</span></li>`).join("")}${items.length > 6 ? `<li><span>+ ${items.length - 6} more exact contributions</span></li>` : ""}</ul></section>`; }).join("")
      + `<section><h3><i class="receipt-icon missing">?</i> Missing, disputed or unavailable</h3><ul>${missingRows(missing)}</ul></section>`, t);
    paint(tech, [["Contract", r.contract], ["Fitness", r.current_standing?.fitness], ["Known by", r.knowledge_horizon?.known_by], ["Cutoff", r.knowledge_horizon?.cutoff],
      ["Knowledge position", r.knowledge_horizon?.knowledge_seq], ["Reproducibility", r.reproducibility], ["Configuration", r.configuration?.rule_version], ["Receipt id", r.receipt_id],
      ["Scientific context", r.scientific_context ? (r.scientific_context.status || "present") : "none recorded"], ["Engine", env.provenance?.engine]]
      .map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v ?? "—")}</dd></div>`).join(""), t);
  } catch (e) { paint(summary, problem(e, "Receipt"), t); }
}
