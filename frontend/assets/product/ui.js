// Shared product components. Pure HTML builders plus the evidence-receipt dialog.
import {esc, nice, cap, shortId, errorText, freshnessPill, fmtTime, idParts} from "./format.js";
import {stateBadge} from "../platform/states.js";
import {statusStrip} from "../platform/status.js";
import {app, read, post, ticket, sessionTicket, paint, StaleResponse} from "./app.js";

export {statusStrip, stateBadge};
export const loading = (what = "Asking the engine…") => `<p class="p-loading" role="status"><span class="p-spinner" aria-hidden="true"></span>${esc(what)}</p>`;

/** A refusal or failure, with its exact code. Never rendered as "none" or as an empty success. */
export function problem(e, context = "") {
  // Painting only happens under a live ticket, so a withdrawal reaching here means a read was
  // withdrawn under a view that is still current: say so instead of leaving the panel blank.
  if (e instanceof StaleResponse) return `<p class="p-withheld" data-withheld data-error-code="withdrawn">${esc(context ? `${context}: ` : "")}this result was withdrawn before it arrived. Open the view again to re-read it from the engine.</p>`;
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
  const d = cmd.revision_detail || {}, eff = d.request_effect;
  // D-03: an evidence-request event the ingestor accepted may still be refused by the engine. The
  // service reports what the engine did (request_effect); a refusal is never shown as success.
  const effect = !eff ? "" : eff.applied
    ? `<p class="p-note" data-request-effect="applied">The engine applied this event: request ${esc(nice((eff.state || "").toLowerCase()))}.</p>`
    : `<div class="p-problem" role="alert" data-request-effect="refused" data-error-code="${esc(eff.refusal || "not_recorded")}">${stateBadge("refused")}<div><strong>${eff.request_version === null && d.note === "request_not_opened" ? "The engine did not open a request." : "The engine refused this event."}</strong> The command was journalled, but nothing was acquired.
        <code>${esc(eff.refusal || "reason not recorded")}</code><small>${esc(eff.refusal_source === "revision_log_this_process" ? "Reason from this service process's revision log." : eff.refusal_source === "store" ? "Reason recorded with the request." : "The reason is no longer available (the service restarted); it is not guessed.")}</small></div></div>`;
  // F4-02/F4-03: what the engine actually did (`result`, from `effect`), shown first. A journal
  // "accepted" only means the record was stored; success is shown only for `applied`.
  const res = cmd.result, why = cmd.effect?.reason, src = cmd.effect?.source;
  const RES = {applied: ["ok", "Applied by the engine"], refused: ["refused", "Refused by the engine: nothing changed"],
    pending: ["pending", "Not finished yet"], failed: ["failed", "Revision work parked"], rejected: ["refused", "Rejected: not recorded"],
    no_change: ["info", "No change: the same record was already recorded"], quarantined: ["failed", "Held by the ingestor: not applied"], unknown: ["unavailable", "Effect unknown: not recorded after a restart"]};
  const [tone, label] = RES[res] || [];
  const resultLine = !res ? "" : `<p class="p-cmd__result p-cmd__result--${esc(tone)}" data-cmd-result="${esc(res)}"><strong>${esc(label)}</strong>${why ? ` <code>${esc(why)}</code>` : ""}${res !== "applied" && src === "revision_log_this_process" ? ` <small>reason from this service process; not kept across a restart</small>` : ""}</p>`;
  return `<div class="p-cmd" data-command="${esc(cmd.id || cmd.command_id)}" data-outcome="${esc(cmd.outcome ?? "none")}" data-result="${esc(res ?? "none")}"${eff ? ` data-applied="${eff.applied ? "true" : "false"}"` : ""}>
    ${resultLine}
    <div class="p-cmd__head"><span>Journal outcome <strong data-cmd-outcome>${esc(nice(cmd.outcome ?? (cmd.error ? "not recorded" : "unknown")))}</strong></span><span>Revision ${rev}</span>${cmd.repeated_request ? chip("repeated request · stored outcome", "info") : ""}</div>
    ${dl([["Command id", `<code>${esc(cmd.id || cmd.command_id)}</code>`], cmd.journal_seq ? ["Journal position", esc(cmd.journal_seq)] : null,
      cmd.node_id ? ["Recorded as", idChip(cmd.node_id)] : null, d.by_status ? ["Queued work", esc(Object.entries(d.by_status).map(([k, v]) => `${k} ${v}`).join(" · "))] : null,
      d.note ? ["Note", esc(nice(d.note))] : null, d.parked?.length ? ["Parked", esc(d.parked.join(", "))] : null,
      cmd.attempts > 1 ? ["Attempts (same id)", esc(cmd.attempts)] : null])}${effect}${err}
    ${cmd.revision && !["completed", "failed", "superseded"].includes(cmd.revision) ? `<button type="button" class="button outline small" data-refresh-command="${esc(cmd.id)}">Refresh revision state</button>` : ""}
    ${cmd.error && ["network", "timeout"].includes(cmd.error.kind) ? `<button type="button" class="button outline small" data-retry-command="${esc(cmd.id)}">Retry with the same command id</button>` : ""}
  </div>`;
}

/** Missing and unavailable inputs. The engine reports one count for inputs this caller cannot
 *  read (they no longer exist, or they are not this household's; never distinguished, Gate 3
 *  G3-08). The browser shows that count only, says the record is incomplete, and never says why. */
export function missingRows(m = {}) {
  const notAvailable = Number(m.inputs_not_available_to_caller) || 0;
  const rows = [];
  if (notAvailable) rows.push(["Not available to you", `${notAvailable} input${notAvailable === 1 ? " is" : "s are"} not available to you, so this record is incomplete`]);
  if (m.erased_inputs) rows.push(["Erased inputs", `${m.erased_inputs} input${m.erased_inputs === 1 ? " was" : "s were"} erased; what they contained cannot be shown`]);
  if (m.reasons?.length) rows.push(["Limitations", m.reasons.map(nice).join(", ")]);
  for (const [k, v] of Object.entries(m)) if (!["inputs_not_available_to_caller", "erased_inputs", "reasons"].includes(k) && (Array.isArray(v) ? v.length : v))
    rows.push([nice(k), Array.isArray(v) ? v.map(shortId).join(", ") : typeof v === "object" ? JSON.stringify(v) : String(v)]);
  return rows.map(([k, v]) => `<li><strong>${esc(k)}</strong><span>${esc(v)}</span></li>`).join("") || "<li><span>Nothing missing or unavailable was reported</span></li>";
}
const REPRO = {reproducible_from_journal_prefix: ["ok", "Reproducible from the household journal"], "not_reproducible:inputs_not_available": ["warn", "Cannot be reproduced by you: some inputs are not available to you"],
  "not_reproducible:evidence_erased": ["stop", "Cannot be reproduced: evidence was erased"], "not_verified:journal_entries_redacted": ["warn", "Not verified: journal entries were redacted"], "unchecked:no_journal": ["warn", "Not checked: no journal"]};
/** Plain-language standing of a receipt: lineage access and reproducibility, exactly as reported. */
export function receiptStanding(r) {
  const [tone, text] = REPRO[r.reproducibility] || ["warn", nice(r.reproducibility || "reproducibility not reported")];
  return `<p class="p-receipt-standing" data-lineage-access="${esc(r.lineage_access || "unknown")}" data-reproducibility="${esc(r.reproducibility || "")}">${chip(r.lineage_access === "complete" ? "evidence trail complete" : r.lineage_access === "incomplete" ? "evidence trail incomplete for you" : "evidence trail not reported", r.lineage_access === "complete" ? "ok" : "warn")}${chip(text, tone)}</p>`;
}

// ---------------------------------------------------------------- judgement explainer (human-readable TRACE)
// One dialog for any engine judgement: what it says and, from TRACE, what it rests on. Sections are
// grouped from the receipt's own evidence roles; dependants, revisions and scientific context come
// from the typed graph operations. Nothing is inferred: an empty section says the engine reported none.
const ROLE = {direct_support: ["Observations behind it", "support", "✓", "Sensor records that directly support this judgement."],
  direct_contradiction: ["Contradicting evidence", "missing", "✕", "Records that count against this judgement."],
  derived_input: ["Supporting reasoning and history", "support", "◇", "Earlier engine results it builds on, including the preserved reference baseline."],
  coverage: ["Coverage it relied on", "coverage", "◫", "What the sensors could observe while the evidence was recorded."],
  context: ["Context reports", "context", "≈", "Reports from people about the household."], registry: ["Sensors and registry", "coverage", "▤", "Which sensors exist, as registered."],
  excluded: ["Left out", "missing", "–", "Records the engine excluded, with its reason."]};
const PLAIN = {ObservationAssessment: "daily sensing assessment", Feature: "daily household summary", RoutineVersion: "baseline (historical reference)", ChangeRecord: "detected change",
  Observation: "sensor detection", CoverageWindow: "coverage record", DeviceStatus: "device status", Placement: "sensor placement", Channel: "sensor", Hypothesis: "possible explanation",
  EvidenceRecommendation: "evidence recommendation", DecisionVersion: "care decision", CareCase: "care case", CoverageVerification: "coverage verification", ContextFact: "context report"};
const plainLabel = l => PLAIN[l] || nice(l);
const groupLabels = items => Object.entries(items.reduce((a, i) => (a[i.label] = (a[i.label] || 0) + 1, a), {})).map(([l, n]) => `${n} ${n === 1 ? plainLabel(l) : plainLabel(l).replace(/([^aeiou])y$/, "$1ie") + "s"}`).join(", ");

export async function openReceipt(versionId) {
  const dlg = document.getElementById("receipt-dialog"); if (!dlg) return;
  const t = sessionTicket();
  const summary = dlg.querySelector(".receipt-summary"), groups = dlg.querySelector(".receipt-groups"), tech = dlg.querySelector(".technical-details dl");
  dlg.querySelector("#receipt-title").textContent = "Why does the system say this?";
  dlg.dataset.subject = versionId;
  paint(summary, loading("Reading the exact evidence trail…"), t); paint(groups, "", t); paint(tech, "", t);
  if (!dlg.open) dlg.showModal();
  try {
    const env = await read("receipt", {version_id: versionId}, t), r = env.data;
    const c = r.conclusion || r.historical_conclusion || {};
    const sustained = (c.sustained || []).map(s => `${s.days?.length || 0} days ${nice(s.direction)} for ${nice(s.key)}`).join("; ");
    const label = r.subject?.label;
    paint(summary, `<p class="eyebrow">${esc(plainLabel(label))} · version ${esc(r.subject?.version ?? "")}${r.conclusion ? "" : " · historical"}</p>${freshnessPill(r.current_standing?.fitness)}
      <p><strong>${esc(cap(c.status || c.presence_status || label || "Judgement"))}</strong>${sustained ? ` — ${esc(sustained)}` : ""}${c.cause ? `. Cause: ${esc(nice(c.cause))}` : ""}</p>
      ${receiptStanding(r)}<small>Every item below comes from the engine's evidence trail for ${idChip(versionId)}. The browser adds no evidence and draws no conclusion.</small>`, t);
    const contrib = r.evidence?.contributions || {}, m = r.missing_disputed_unavailable || {};
    const order = ["direct_support", "direct_contradiction", "derived_input", "coverage", "context", "registry"];
    const sections = order.map(role => { const items = contrib[role] || []; const [title, cls, icon, help] = ROLE[role];
      if (!items.length && !["direct_contradiction"].includes(role)) return "";
      return `<section data-role="${role}"><h3><i class="receipt-icon ${cls}">${icon}</i> ${esc(title)} <small>${items.length}</small></h3><p class="p-muted">${esc(help)}</p><ul>${items.length ? `<li><strong>${esc(groupLabels(items))}</strong></li>` + items.slice(0, 4).map(i => `<li><span>${esc(plainLabel(i.label))} ${idChip(i.id)}${i.event_start ? ` · ${esc(fmtTime(i.event_start))}` : ""}${i.status ? ` · ${esc(nice(i.status))}` : ""}</span></li>`).join("") + (items.length > 4 ? `<li><span>+ ${items.length - 4} more</span></li>` : "") : "<li><span>None reported by the engine.</span></li>"}</ul></section>`; }).join("");
    const excl = r.evidence?.excluded || [];
    paint(groups, sections + (excl.length ? `<section data-role="excluded"><h3><i class="receipt-icon missing">–</i> Left out <small>${excl.length}</small></h3><ul>${excl.slice(0, 5).map(x => `<li><span>${idChip(x.id || x)} ${esc(nice(x.reason || ""))}</span></li>`).join("")}</ul></section>` : "")
      + `<section data-role="uncertainty"><h3><i class="receipt-icon missing">?</i> Uncertainty and limits</h3><ul>${missingRows(m)}${c.cause === "not_assessed" ? "<li><strong>Cause</strong><span>Not assessed: the records do not say why the pattern changed.</span></li>" : ""}</ul></section>
        <section data-role="dependants"><h3><i class="receipt-icon context">↗</i> What depends on it</h3><ul><li><span>${loading()}</span></li></ul></section>
        <section data-role="revisions"><h3><i class="receipt-icon context">↺</i> Revision history</h3><ul><li><span>${loading()}</span></li></ul></section>
        <section data-role="science"><h3><i class="receipt-icon coverage">§</i> Scientific references</h3><ul><li><span>${loading()}</span></li></ul></section>
        <p class="p-actions"><button type="button" class="button dark small" data-open-graph="${esc(versionId)}">Explore this evidence in the graph</button></p>`, t);
    paint(tech, [["Contract", r.contract], ["Fitness now", r.current_standing?.fitness], ["Known by", r.knowledge_horizon?.known_by], ["Cut-off", r.knowledge_horizon?.cutoff],
      ["Knowledge position", r.knowledge_horizon?.knowledge_seq], ["Reproducibility", r.reproducibility], ["Lineage access", r.lineage_access], ["Configuration", r.configuration?.rule_version], ["Receipt id", r.receipt_id],
      ["Engine", env.provenance?.engine]].map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v ?? "—")}</dd></div>`).join("") + `<div><dt>Exact receipt</dt><dd>${rawDetails(env, "receipt JSON")}</dd></div>`, t);
    const sec = role => groups.querySelector(`[data-role="${role}"] ul`);
    post("graph_dependants", {version_id: versionId, depth: 2, fanout: 200}, t).then(e => { const d = e.data, ns = (d.nodes || []).filter(n => n.id !== versionId);
      paint(sec("dependants"), ns.length ? `<li><strong>${esc(groupLabels(ns))}</strong></li>${ns.slice(0, 4).map(n => `<li><span>${esc(plainLabel(n.label))} ${idChip(n.id)}</span></li>`).join("")}<li><span>${d.complete ? "Complete within two steps." : "Not complete: the engine reports more, or some records are not available to you."}</span></li>` : "<li><span>Nothing depends on it yet.</span></li>", t); })
      .catch(e => paint(sec("dependants"), `<li>${problem(e)}</li>`, t));
    post("graph_version_history", {version_id: versionId}, t).then(e => { const vs = e.data.versions || [];
      paint(sec("revisions"), vs.map(v => `<li><strong>v${esc(v.version)}${v.id === versionId ? " (this one)" : ""}</strong><span>${esc(nice(v.status || v.state))} · known ${esc(fmtTime(v.known_by))}</span></li>`).join("") + (vs.length > 1 ? "<li><span>Earlier versions stay readable as history.</span></li>" : "<li><span>No revision so far.</span></li>"), t); })
      .catch(e => paint(sec("revisions"), `<li>${problem(e)}</li>`, t));
    post("graph_scientific_context", {version_id: versionId}, t).then(e => { const d = e.data, sc = d.science_context;
      paint(sec("science"), sc ? `<li><span>Recorded scientific context (context only, never evidence).</span></li><li><pre class="p-pre">${esc(JSON.stringify(sc, null, 2).slice(0, 1200))}</pre></li>` : `<li><span>No scientific context is recorded on this version. Current constraints for the household are in Research → Self-audit.</span></li>`, t); })
      .catch(e => paint(sec("science"), `<li>${problem(e)}</li>`, t));
  } catch (e) { paint(summary, problem(e, "Evidence trail"), t); }
}
