// What-if Lab: eleven purpose-built operation interfaces. Controls offer this household's actual
// channels, modalities, records, journal positions, evidence candidates and spaces; the operation
// is validated by the published schema in the browser and authoritatively by the service. Results
// show actual versus hypothetical exactly as the engine compared them.
import {app, ticket, paint, post} from "./app.js";
import {esc, nice, idParts, shortId, entityOf, fmtDay, plural, logicalOf} from "./format.js";
import {loading, problem, chip, dl, idChip, statusStrip, rawDetails, busy, empty} from "./ui.js";
import {WHATIF_OPERATIONS} from "../platform/whatif.js";
import {INTERACTIONS, validate} from "../platform/whatif-forms.js";
import {memory, hypotheses, selfAudit, clock, cachedPost} from "./model.js";
import * as R from "./records.js";
import {EVIDENCE_FORMS} from "./investigation.js";
import {hypotheticalDiff, open as openGraph} from "./graph-view.js";

const $ = (s, r = document) => r.querySelector(s);
// Questions a person would ask come first; replay and the parity control (an acceptance check that
// the branch reproduces the record exactly) stay one click away. All eleven operations are offered.
const QUESTIONS = ["source_ablation", "coverage_variation", "context_variation", "request_outcome", "additive", "scoped_removal", "substitution", "modality_ablation", "capability"];
const CONTROLS = ["horizon_replay", "baseline"];
const ordered = kinds => kinds.map(k => WHATIF_OPERATIONS.find(o => o.kind === k)).filter(Boolean);
let ctx = null, current = "source_ablation";

export function mount(route) {
  const shell = route.querySelector(".whatif-shell");
  const opBtn = o => `<button type="button" role="radio" aria-checked="${o.kind === current}" data-op="${o.kind}" class="p-op ${o.kind === current ? "active" : ""}"><strong>${esc(o.title)}</strong><small>${esc(o.role === "control" ? "parity control" : o.summary)}</small></button>`;
  const rest = WHATIF_OPERATIONS.filter(o => ![...QUESTIONS, ...CONTROLS].includes(o.kind));     // none today; never dropped
  shell.innerHTML = `<aside class="whatif-controls" data-capability="whatif"><p class="eyebrow">Eleven isolated operations</p>
      <div class="p-ops" role="radiogroup" aria-label="What-if operation"><p class="p-ops-group">What if…</p>${ordered(QUESTIONS).map(opBtn).join("")}${rest.map(opBtn).join("")}<p class="p-ops-group">Replay and controls</p>${ordered(CONTROLS).map(opBtn).join("")}</div>
      <p class="p-muted">No client-authored graph writes. Every branch is discarded after its report; the household record is never touched.</p></aside>
    <div class="whatif-canvas"><form id="wi-form" class="p-wi-form" novalidate></form><div id="wi-out" aria-live="polite"></div></div>`;
  shell.dataset.product = "mounted";
  shell.querySelectorAll("[data-op]").forEach(b => b.addEventListener("click", () => select(b.dataset.op)));
}

function select(kind) {
  current = kind;
  document.querySelectorAll(".p-ops [data-op]").forEach(b => { b.classList.toggle("active", b.dataset.op === kind); b.setAttribute("aria-checked", String(b.dataset.op === kind)); });
  form(ticket());
}

async function context(t) {
  if (ctx && ctx.epoch === app.epoch) return ctx;
  const [m, audit, h] = await Promise.all([memory(t), selfAudit(t).then(e => e.data), hypotheses(t).then(e => e.data).catch(() => null)]);
  let lineage = null; try { lineage = m.change ? (await cachedPost("graph_lineage", {version_id: m.change.id}, t)).data : null; } catch { lineage = null; }
  const records = (lineage?.nodes || []).filter(n => n.version && ["observation", "coverage", "device_status", "placement", "context"].includes(idParts(n.id).type));
  const maxSeq = Math.max(1, ...(h?.hypotheses || []).map(x => x.knowledge_seq || 0), h?.recommendation?.knowledge_seq || 0, m.change?.knowledge_seq || 0);
  ctx = {epoch: app.epoch, m, audit, h, records, maxSeq, channels: audit.channels || [], spaces: [...new Set((audit.channels || []).map(c => c.space))],
    contextFacts: [...new Set((h?.hypotheses || []).flatMap(x => x.input_ids || []).filter(id => idParts(id).type === "context"))]};
  return ctx;
}

const opt = (v, l = v, sel = false) => `<option value="${esc(v)}"${sel ? " selected" : ""}>${esc(l)}</option>`;
// The channel behind the current change is offered first.
const chanOpts = c => [...c.channels].sort((a, b) => Number((c.m.request.spaces || []).includes(b.space)) - Number((c.m.request.spaces || []).includes(a.space))).map(ch => opt(idParts(ch.channel_id).key, `${nice(idParts(ch.channel_id).key)} · ${nice(ch.modality)} · ${nice(ch.space)}`)).join("");
const recordOpts = (c, filter = () => true) => {
  const groups = {}; for (const n of c.records.filter(filter)) (groups[n.label] ??= []).push(n);
  return Object.entries(groups).map(([label, ns]) => `<optgroup label="${esc(label)} (${ns.length})">${ns.map(n => opt(`${entityOf(n.id)}|${idParts(n.id).key}`, `${idParts(n.id).key}${n.available_at ? " · " + fmtDay(n.available_at) : ""}`)).join("")}</optgroup>`).join("");
};
const SUBST = {observation: {result: ["detected", "not_detected", "no_record", "invalid"], quality: ["ok", "suspect", "imputed", "imputation_unknown"]},
  coverage: {status: ["verified_available", "partial", "unavailable", "unknown", "not_applicable"]}, device_status: {state: ["ok", "failed", "unknown"]},
  placement: {verification_state: ["unverified", "source_reported", "independently_verified"], extent: ["full", "partial", "unknown"]}, context_fact: {value_text: ["present", "absent"]}};

function controls(kind, c) {
  const win = c.m.change?.window || c.m.request.monitor_window, at = R.nextTime(clock());
  const atField = `<label>Placed after journal position <input type="number" name="after_seq" min="1" max="${c.maxSeq}" placeholder="end of journal"></label>`;
  switch (kind) {
    case "baseline": return `<p>Runs the branch with no change. Parity requires the hypothetical result to equal the actual record exactly.</p>`;
    case "additive": return `<fieldset><legend>Evidence to add</legend><label>Type <select name="evidence_type">${opt("detections", "Extra sensor detections")}${opt("context", "Context report")}${opt("coverage_verification", "Coverage verification")}</select></label>
      <div data-when="detections"><label>Channel <select name="channel">${chanOpts(c)}</select></label><label>Day <input type="date" name="day" value="${esc(new Date(Date.parse(win?.[1] || at) - 864e5).toISOString().slice(0, 10))}"></label><label>Detections that day <input type="number" name="count" min="1" max="48" value="6"></label></div>
      <div data-when="context" hidden><label>Report <select name="predicate">${["routine_change", "visitor_present", "household_composition_change", "environment_change", "device_issue"].map(p => opt(p, nice(p))).join("")}</select></label><label>Answer <select name="value">${opt("present", "Yes")}${opt("absent", "No")}</select></label><label>Reported by <select name="by">${(app.session?.actors || []).filter(a => a.scopes.includes(app.scope)).map(a => opt(a.actor_id, a.label)).join("")}</select></label></div>
      <div data-when="coverage_verification" hidden><label>Channel <select name="cv_channel">${chanOpts(c)}</select></label><label>Finding <select name="finding">${opt("coverage_impaired")}${opt("coverage_confirmed")}${opt("coverage_inconclusive")}</select></label></div></fieldset>${atField}`;
    case "scoped_removal": return `<label>Records to remove <select name="keys" multiple size="8" required>${recordOpts(c)}</select></label><p class="p-muted">Records behind the current change, from its engine lineage. Hold ⌘/Ctrl to choose several.</p>`;
    case "substitution": return `<label>Record to replace <select name="key" required>${recordOpts(c, n => SUBST[entityOf(n.id)])}</select></label><label>Field <select name="field"></select></label><label>New value <input name="value" list="wi-values" required><datalist id="wi-values"></datalist></label><p class="p-muted">If the engine rejects the replacement, the whole operation is refused; nothing is simulated.</p>`;
    case "source_ablation": return `<label>Remove the source <select name="source">${c.channels.map(ch => opt(`channel|${idParts(ch.channel_id).key}`, `Sensor ${nice(idParts(ch.channel_id).key)}`)).join("")}${(app.session?.actors || []).filter(a => a.scopes.includes(app.scope)).map(a => opt(`reporter|${a.actor_id}`, `Reporter ${a.label}`)).join("")}</select></label>`;
    case "modality_ablation": return `<fieldset class="p-toggle-group"><legend>Remove a whole sensing modality</legend>${[...new Set(c.channels.map(ch => ch.modality))].map((m, i) => `<label class="p-toggle"><input type="radio" name="modality" value="${esc(m)}"${i === 0 ? " checked" : ""}> ${esc(nice(m))}</label>`).join("")}</fieldset>`;
    case "horizon_replay": return `<label>Journal position <output id="wi-seq-out">${Math.max(1, Math.round(c.maxSeq * 0.6))}</output><input type="range" name="seq" min="1" max="${c.maxSeq}" value="${Math.max(1, Math.round(c.maxSeq * 0.6))}" oninput="this.form.querySelector('#wi-seq-out').value=this.value"></label><p class="p-muted">1 to ${c.maxSeq}: the latest knowledge position the engine has reported to this session. The result is a reconstruction, never actual history.</p>`;
    case "coverage_variation": return `<label>Channel <select name="channel">${chanOpts(c)}</select></label><label>Change <select name="variation">${opt("impaired", "Coverage verified as impaired")}${opt("confirmed", "Coverage verified as complete")}${opt("device_failed", "Device completeness failed")}</select></label>
      <label>From <input type="date" name="from" value="${esc((win?.[0] || at).slice(0, 10))}"></label><label>To <input type="date" name="to" value="${esc((win?.[1] || at).slice(0, 10))}"></label>${atField}`;
    case "context_variation": return `<label>Change <select name="mode">${opt("add", "Add a context fact")}${c.contextFacts.length ? opt("remove", "Remove an actual context fact") : ""}</select></label>
      <div data-when="add"><label>Fact <select name="predicate">${["routine_change", "visitor_present", "household_composition_change", "environment_change", "household_unoccupied"].map(p => opt(p, nice(p))).join("")}</select></label><label>Value <select name="value">${opt("present")}${opt("absent")}${opt("true")}</select></label></div>
      <div data-when="remove" hidden><label>Actual fact <select name="fact">${c.contextFacts.map(id => opt(idParts(id).key, shortId(id))).join("")}</select></label></div>${atField}`;
    case "request_outcome": { const cs = (c.h?.recommendation?.candidates || []).filter(x => x.eligibility === "executable_now" && EVIDENCE_FORMS[x.kind]);
      return cs.length ? `<label>Evidence request <select name="candidate">${cs.map((x, i) => opt(`${x.kind}|${x.actor}`, `${nice(x.kind)} · ${x.actor}`, i === 0)).join("")}</select></label><label>Outcome <select name="outcome">${opt("support", "Supports (as described by the engine)")}${opt("contradict", "Contradicts")}${opt("unresolved", "Unresolved")}</select></label><p class="p-muted" id="wi-outcome-text"></p>${atField}` : `<p>No executable evidence request is available to suppose an outcome for.</p>`; }
    case "capability": return `<fieldset><legend>Design a hypothetical sensor</legend><label>Space <input name="space" list="wi-spaces" value="${esc(c.spaces[0] || "kitchen")}"><datalist id="wi-spaces">${[...c.spaces, "hall", "bedroom", "bathroom", "lounge"].map(s => opt(s)).join("")}</datalist></label>
      <label>Modality <select name="modality">${opt("motion")}${opt("contact")}${opt("power")}${opt("synthetic_help_signal")}</select></label><label>Detects <select name="property">${opt("presence")}${opt("synthetic_help_signal")}</select></label></fieldset><p class="p-muted">Potential sensing is never counted as acquired evidence.</p>${atField}`;
  }
  return "";
}

async function form(t) {
  const host = $("#wi-form"), op = WHATIF_OPERATIONS.find(o => o.kind === current), schema = app.schemas[current];
  paint(host, loading("Preparing household-specific controls…"), t);
  try {
    const c = await context(t);
    paint(host, `<header><p class="eyebrow">${esc(op.role === "control" ? "Parity control" : "Transformation")} · ${esc(current)}</p><h2>${esc(op.title)}</h2><p>${esc(INTERACTIONS[current]?.intro || op.summary)}</p></header>
      ${statusStrip({source: "live", mode: "hypothetical"})}${schema ? "" : `<p class="p-note p-note--warn">The service published no schema for this operation.</p>`}
      <div class="p-wi-controls">${controls(current, c)}</div><div class="u-errors" role="alert" aria-live="polite"></div>
      <div class="p-actions"><button type="submit" class="button dark" ${schema ? "" : "disabled"}>Run isolated simulation</button><button type="button" class="button outline" id="wi-graph" hidden>Show the affected dependencies in the evidence graph</button></div>
      <details class="p-raw"><summary>Operation <span>advanced · exact request</span></summary><pre id="wi-preview"></pre></details>`, t);
    const sync = () => { host.querySelectorAll("[data-when]").forEach(d => { const sel = host.querySelector('[name="evidence_type"],[name="mode"]'); d.hidden = sel && d.dataset.when !== sel.value; }); preview(c); };
    host.querySelectorAll("select,input").forEach(i => i.addEventListener("change", sync));
    if (current === "substitution") { const k = host.querySelector('[name="key"]'), f = host.querySelector('[name="field"]'), dl2 = host.querySelector("#wi-values");
      const fill = () => { const et = (k.value || "").split("|")[0]; f.innerHTML = Object.keys(SUBST[et] || {}).map(x => opt(x)).join(""); fillValues(); };
      const fillValues = () => { const et = (k.value || "").split("|")[0]; dl2.innerHTML = (SUBST[et]?.[f.value] || []).map(v => opt(v)).join(""); host.querySelector('[name="value"]').value = (SUBST[et]?.[f.value] || [])[1] || ""; preview(c); };
      k.addEventListener("change", fill); f.addEventListener("change", fillValues); fill(); }
    if (current === "request_outcome") { const s = host.querySelector('[name="candidate"]'), o = host.querySelector('[name="outcome"]');
      const say = () => { const [kind, actor] = (s?.value || "").split("|"); const x = c.h.recommendation.candidates.find(y => y.kind === kind && y.actor === actor); $("#wi-outcome-text") && ($("#wi-outcome-text").textContent = x?.outcomes?.[o.value] ? `Engine: “${x.outcomes[o.value]}”` : ""); };
      s?.addEventListener("change", say); o?.addEventListener("change", say); say(); }
    sync();
    host.onsubmit = ev => { ev.preventDefault(); runOp(c, t); };
  } catch (e) { paint(host, problem(e, "What-if context"), t); }
}

// A coverage verification is attributed to the actor the engine names for that check, if any.
const coverageVerifier = c => c.h?.recommendation?.candidates?.find(x => x.kind === "verify_device_coverage")?.actor || app.actor?.actor_id;
function day(d, h = 0, m = 0) { const x = new Date(d + "T00:00:00Z"); x.setUTCHours(h, m); return x.toISOString(); }
export function buildParams(kind, fd, c) {
  const s = app.scope, at = R.nextTime(clock()), after = fd.get("after_seq") ? {after_seq: Number(fd.get("after_seq"))} : {};
  const win = c.m.change?.window || c.m.request.monitor_window;
  switch (kind) {
    case "baseline": return {};
    case "additive": {
      const type = fd.get("evidence_type");
      if (type === "detections") { const ch = fd.get("channel"), d = fd.get("day"), n = Number(fd.get("count")) || 1;
        return {records: Array.from({length: n}, (_, i) => ({...R.common(s, "observation", R.uniqueKey(`whatif-${ch}`)), channel_key: ch, subject_scope: {kind: "household", key: idParts(s).key},
          event_start: day(d, 6 + Math.floor(i * 16 / n), (i * 7) % 60), event_end: day(d, 6 + Math.floor(i * 16 / n), (i * 7) % 60), precision: "second", available_at: day(d, 23, 59),
          availability_basis: "fixture", result: "detected", quality: "ok", source_pointer: {kind: "fixture"}})), ...after}; }
      if (type === "context") return {records: [R.contextFact(s, {predicate: fd.get("predicate"), value: fd.get("value"), by: fd.get("by"), validFrom: win[0], validTo: win[1], at})], ...after};
      const ch = c.channels.find(x => idParts(x.channel_id).key === fd.get("cv_channel"));
      return {records: [R.coverageVerification(s, {channel: fd.get("cv_channel"), space: ch?.space, finding: fd.get("finding"), verifier: coverageVerifier(c), from: win[0], to: win[1], at})], ...after};
    }
    case "scoped_removal": return {keys: fd.getAll("keys").map(v => v.split("|"))};
    case "substitution": { const [et, key] = (fd.get("key") || "|").split("|"); return {key: [et, key], fields: {[fd.get("field")]: fd.get("value")}}; }
    case "source_ablation": { const [k, v] = (fd.get("source") || "|").split("|"); return k === "channel" ? {channel_key: v} : {reporter: v}; }
    case "modality_ablation": return {modality: fd.get("modality")};
    case "horizon_replay": return {seq: Number(fd.get("seq"))};
    case "coverage_variation": { const ch = c.channels.find(x => idParts(x.channel_id).key === fd.get("channel")), v = fd.get("variation"), from = day(fd.get("from")), to = day(fd.get("to"));
      return {records: [v === "device_failed" ? R.deviceStatus(s, {channel: fd.get("channel"), state: "failed", from, to, at})
        : R.coverageVerification(s, {channel: fd.get("channel"), space: ch?.space, finding: v === "impaired" ? "coverage_impaired" : "coverage_confirmed", verifier: coverageVerifier(c), from, to, at})], ...after}; }
    case "context_variation": return fd.get("mode") === "remove" ? {remove: [["context_fact", fd.get("fact")]]}
      : {records: [R.contextFact(s, {predicate: fd.get("predicate"), value: fd.get("value"), by: app.actor?.actor_id, validFrom: win[0], validTo: win[1], at})], ...after};
    case "request_outcome": { const [kind, actor] = (fd.get("candidate") || "|").split("|"), f = EVIDENCE_FORMS[kind], o = fd.get("outcome"), ch = c.channels.find(x => x.property === "presence") || c.channels[0];
      const rec = f.record === "coverage_verification" ? R.coverageVerification(s, {channel: idParts(ch.channel_id).key, space: ch.space, finding: {support: "coverage_impaired", contradict: "coverage_confirmed", unresolved: "coverage_inconclusive"}[o], verifier: actor, from: win[0], to: win[1], at})
        : f.record === "placement_verification" ? R.placementVerification(s, {placement: idParts(ch.placement.id).key, channel: idParts(ch.channel_id).key, space: ch.space, verifier: actor, from: win[0], at})
        : R.contextFact(s, {predicate: f.predicates[0], value: {support: "present", contradict: "absent", unresolved: "unknown"}[o], by: actor, role: f.role || "caregiver", validFrom: win[0], validTo: win[1], at});
      return {records: [rec], ...after}; }
    case "capability": return {records: R.hypotheticalSensor(s, {modality: fd.get("modality"), property: fd.get("property"), space: fd.get("space"), from: win[0], to: win[1], at}), ...after};
  }
  return {};
}

function preview(c) { try { const fd = new FormData($("#wi-form")); $("#wi-preview").textContent = JSON.stringify({kind: current, params: buildParams(current, fd, c)}, null, 2); } catch (e) { $("#wi-preview").textContent = String(e.message); } }

async function runOp(c, t) {
  const fd = new FormData($("#wi-form")), errs = $("#wi-form .u-errors");
  let operation;
  try { operation = {kind: current, params: buildParams(current, fd, c)}; } catch (e) { return paint(errs, esc(e.message), t); }
  const schema = app.schemas[current]?.properties?.params;
  const problems = schema ? validate({...schema, properties: Object.fromEntries(Object.entries(schema.properties || {}).map(([k, v]) => [k, v.items?.$ref || v.items?.allOf ? {type: "array"} : v]))}, operation.params) : [];
  if (problems.length) return paint(errs, `<ul>${problems.map(p => `<li>${esc(p)}</li>`).join("")}</ul>`, t);
  paint(errs, "", t);
  const out = $("#wi-out");
  await busy($("#wi-form button[type=submit]"), async () => {
    paint(out, loading("Running an isolated branch. The engine rebuilds the household in a branch store (typically 20–30 s)…"), t);
    try {
      const env = await post("what_if", {operation}, t);
      paint(out, report(env, operation), t);
      const g = $("#wi-graph"); g.hidden = env.status !== "hypothetical_result" || !c.m.change;
      g.onclick = () => { openGraph(c.m.change.id).then(() => hypotheticalDiff(operation)); };
    } catch (e) {
      const to = e.error?.code === "operation_timeout";
      paint(out, to ? `<div class="p-problem" role="alert" data-error-code="operation_timeout"><strong>This What-if took longer than the shared demo allows (${esc(e.error.timeout_seconds || 120)} s).</strong> It ran in an isolated branch, so nothing in the household changed. Please run it again in about ${esc(e.error.retry_after_seconds || 30)} seconds.</div>` : problem(e, "What-if"), t);
    }
  });
}

const short = v => Array.isArray(v) ? (v.length > 3 ? `${v.length} items` : v.filter(x => x !== null && x !== undefined).map(x => typeof x === "object" ? (Array.isArray(x) ? x.filter(Boolean).join(" ") : x.class || x.key || JSON.stringify(x)) : nice(x)).join(", ") || "none") : v && typeof v === "object" ? JSON.stringify(v).slice(0, 80) : nice(v ?? "none");
const JUDGEMENT = ["ChangeRecord", "Hypothesis", "EvidenceRecommendation", "DecisionVersion", "CareCase"];

/** One line of answers, from the engine's comparison only: what the record is, what the branch
 *  changed, which judgements differ, which judgement types are unchanged, and whether the
 *  authoritative household state stayed untouched. */
function summaryRow(d, judge, cmp, iso) {
  const by = cmp.by_label || {};
  // The engine's comparison lists every derived object that differs (compare.diff); a type it does
  // not list is identical in the branch. No count of unchanged objects is reported, so none is shown.
  const identical = !!cmp.identical;
  const NAMES = {ChangeRecord: "change record", Hypothesis: "explanations", EvidenceRecommendation: "next evidence", DecisionVersion: "care decision", CareCase: "care cases"};
  const intact = Object.keys(iso).length && Object.values(iso).every(Boolean);
  return `<ul class="p-wi-summary" data-wi-summary>
    <li><small>Actual</small><strong>${esc(plural(d.actual_records || 0, "record"))}</strong><span>the household journal</span></li>
    <li><small>Hypothetical change</small><strong>+${esc(d.changes?.added?.length || 0)} · −${esc(d.changes?.removed?.length || 0)}</strong><span>records in the branch only</span></li>
    <li><small>Judgements that differ</small><strong>${esc(judge.length)}</strong><span>${judge.length ? esc([...new Set(judge.map(([k]) => NAMES[k.split("|")[0]] || k.split("|")[0]))].join(", ")) : "none"}</span></li>
    <li><small>Unchanged</small><strong>${identical ? "Everything" : "All else"}</strong><span>${identical ? "the branch equals the record" : `the engine lists every difference; ${esc(JUDGEMENT.filter(l => !by[l]).map(l => NAMES[l]).join(", ") || "no judgement type")}: no difference`}</span></li>
    <li><small>Isolation</small><strong>${intact ? "Record untouched" : Object.keys(iso).length ? "CHECK" : "Not reported"}</strong><span>store, journal, queue, notifications</span></li>
  </ul>`;
}

export function report(env, operation) {
  const d = env.data || {}, refused = env.status === "refusal" || d.status === "refused";
  const iso = d.isolation || {};
  const isoHTML = `<div class="p-isolation" data-isolation="${Object.values(iso).every(Boolean) ? "intact" : "breached"}"><strong>Authoritative state</strong>${["store", "journal", "queue", "notifications"].map(k => `<span class="${iso[k] ? "ok" : "bad"}" data-iso="${k}">${esc(k)} ${iso[k] === undefined ? "not reported" : iso[k] ? "unchanged" : "CHANGED"}</span>`).join("")}</div>`;
  if (refused) return `<section class="p-wi-report" data-whatif-status="refused" data-op="${esc(operation.kind)}">${statusStrip({source: "live", mode: "hypothetical", outcome: "refused"})}<h3>Refused: ${esc(nice(d.reason))}</h3><p>Nothing was simulated. ${d.detail ? esc(typeof d.detail === "string" ? d.detail : JSON.stringify(d.detail)) : ""}</p>${(d.branch_rejected || []).length ? `<h4 class="p-subhead">Rejected inputs</h4><ul class="p-list" data-rejected>${d.branch_rejected.map(r => `<li>${chip("rejected", "stop")} ${esc((r.key || []).filter(Boolean).join(" "))} — ${esc(nice(r.reason))}</li>`).join("")}</ul>` : ""}${Object.keys(iso).length ? isoHTML : ""}${rawDetails(env, "What-if report (exact)")}</section>`;
  const cmp = d.comparison || {}, changed = Object.entries(cmp.changed || {});
  const judge = changed.filter(([k]) => JUDGEMENT.includes(k.split("|")[0]));
  const rows = Object.entries(cmp.by_label || {});
  const diffRows = (fields) => Object.entries(fields).map(([f, v]) => `<tr><td>${esc(nice(f))}</td><td>${esc(short(v?.actual))}</td><td>${esc(short(v?.hypothetical))}</td></tr>`).join("");
  const changedBlock = list => list.map(([k, fields]) => { const [label, id] = k.split("|"); return `<details class="p-diff"><summary>${esc(label)} ${idChip(id)} <small>${Object.keys(fields).length} field${Object.keys(fields).length === 1 ? "" : "s"}</small></summary><table class="u-table"><thead><tr><th scope="col">Field</th><th scope="col">Actual</th><th scope="col">Hypothetical</th></tr></thead><tbody>${diffRows(fields)}</tbody></table></details>`; }).join("");
  const rej = d.branch_rejected || [], recs = d.hypothetical_records || [], dup = d.hypothetical_duplicates || [];
  return `<section class="p-wi-report" data-whatif-status="reported" data-op="${esc(operation.kind)}" data-result-kind="${esc(d.result_kind)}">
    ${statusStrip({source: d.result_kind === "reconstructed_replay" ? "replay" : "live", mode: "hypothetical", outcome: "ok"})}
    <h3>${esc(d.result_kind === "reconstructed_replay" ? "Reconstructed replay — not actual history" : d.result_kind === "baseline" ? "Parity control" : "Hypothetical branch")}</h3><p class="p-muted">${esc(d.label || "")}</p>
    ${isoHTML}
    ${operation.kind === "baseline" ? `<p class="p-parity" data-parity="${cmp.identical ? "identical" : "different"}"><strong>Parity:</strong> ${cmp.identical ? "the branch equals the actual record" : "the branch differs from the actual record"} (semantically ${cmp.semantically_identical ? "identical" : "different"}).</p>` : ""}
    ${summaryRow(d, judge, cmp, iso)}
    <div class="u-compare"><div class="u-panel"><h4>Actual record</h4><p>${esc(plural(d.actual_records || 0, "record"))} in the household journal.</p></div><div class="u-panel"><h4>Hypothetical branch</h4><p>${esc(plural(d.changes?.added?.length || 0, "record"))} added · ${esc(plural(d.changes?.removed?.length || 0, "record"))} removed · ${esc(plural(rej.length, "input"))} rejected</p></div></div>
    <h4 class="p-subhead">Judgement changes <small>${judge.length}</small></h4>${judge.length ? changedBlock(judge) : empty("No change record, hypothesis, recommendation, decision or case changed.")}
    ${rows.length ? `<table class="u-table p-bylabel"><caption>Engine comparison by object type</caption><thead><tr><th scope="col">Type</th><th scope="col">Changed</th><th scope="col">Only actual</th><th scope="col">Only hypothetical</th><th scope="col">Knowledge time only</th></tr></thead><tbody>${rows.map(([l, v]) => `<tr><td>${esc(l)}</td><td>${v.changed}</td><td>${v.only_actual}</td><td>${v.only_hypothetical}</td><td>${v.changed_knowledge_time_only}</td></tr>`).join("")}</tbody></table>` : ""}
    ${changed.length > judge.length ? `<details class="p-raw"><summary>Evidence changes <span>${changed.length - judge.length} objects</span></summary>${changedBlock(changed.filter(x => !judge.includes(x)))}</details>` : ""}
    ${rej.length ? `<h4 class="p-subhead">Rejected inputs <small>${rej.length}</small></h4><ul class="p-list" data-rejected>${rej.map(r => `<li>${chip("rejected", "stop")} ${esc(short(r))}</li>`).join("")}</ul>` : ""}
    ${recs.length ? `<h4 class="p-subhead">Hypothetical records</h4><ul class="p-list">${recs.map(r => `<li>${chip(nice(r.outcome || "unknown"))} ${esc(r.id || r.key || short(r))}</li>`).join("")}</ul>` : ""}${dup.length ? `<p>${esc(plural(dup.length, "duplicate"))} ignored.</p>` : ""}
    ${(d.changes?.removed?.length || d.changes?.added?.length) ? `<details class="p-raw"><summary>Branch records <span>${(d.changes.added || []).length} added · ${(d.changes.removed || []).length} removed</span></summary><ul class="p-list">${[...(d.changes.added || []).map(x => `+ ${short(x)}`), ...(d.changes.removed || []).map(x => `− ${Array.isArray(x) ? x.filter(Boolean).join(" ") : short(x)}`)].slice(0, 80).map(x => `<li>${esc(x)}</li>`).join("")}</ul></details>` : ""}
    ${rawDetails(env, "What-if report (exact)")}</section>`;
}

export async function load() { ctx = null; await form(ticket()); }
