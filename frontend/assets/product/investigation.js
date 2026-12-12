// Investigation: competing hypotheses, Next Best Evidence, evidence acquisition and execution,
// findings. Every status, ranking, eligibility and outcome is the engine's; the browser only lays
// them out and submits the journalled commands the user chooses.
import {app, ticket, paint, command, read, post} from "./app.js";
import {esc, nice, fmtDay, fmtTime, logicalOf, idParts, familyName, toneOf, plural, shortId} from "./format.js";
import {loading, problem, chip, dl, idChip, receiptLink, graphLink, commandResult, busy, statusStrip, rawDetails, empty} from "./ui.js";
import {memory, hypotheses, evidenceRequests, findings, selfAudit, clock, advanceClock, invalidate} from "./model.js";
import * as R from "./records.js";
import {renderRevisions} from "./revision.js";

const $ = (s, r = document) => r.querySelector(s);
let selected = "H5";
// Which record answers each requestable candidate kind. Mirrors the engine's fulfilment contract
// (hypothesis/requests.py FULFILMENT) for form construction only; the engine assesses whether the
// supplied evidence is relevant and qualifies (discrepancy D-05: the contract is not published).
export const EVIDENCE_FORMS = {
  verify_device_coverage: {command: "verification_command", record: "coverage_verification"},
  verify_device_placement: {command: "verification_command", record: "placement_verification"},
  clarify_routine_change: {command: "context_report", record: "context_fact", predicates: ["routine_change"]},
  clarify_household_composition: {command: "context_report", record: "context_fact", predicates: ["visitor_present", "household_composition_change"]},
  clarify_environment: {command: "context_report", record: "context_fact", predicates: ["environment_change"]},
  authorised_functional_observation: {command: "context_report", record: "context_fact", predicates: ["functional_observation"], role: "clinician"},
  clarify_report_provenance: {command: "context_report", record: "context_fact", predicates: ["explains_observed_change", "does_not_explain_observed_change"]},
};
export const INVESTIGATIONS = {
  multi_week_trend_review: "Multi-week trend review", seasonal_baseline_comparison: "Same-season year-over-year comparison",
  sensor_health_log_review: "Sensor-health review", cross_sensor_consistency_check: "Cross-sensor consistency review",
};

export function mount(route) {
  const story = route.querySelector('[data-investigation-view="story"]');
  for (const el of story.children) el.hidden = true;
  story.insertAdjacentHTML("beforeend", `<div class="p-live" data-live-view="investigation">
    <section class="investigation-columns">
      <article class="investigation-section changed" id="inv-change"></article>
      <article class="investigation-section hypotheses" data-capability="hypotheses"><p class="eyebrow">What could explain it?</p><h2>Keep explanations open until evidence can distinguish them.</h2><div class="hypothesis-list" id="inv-hyps"></div><p class="boundary-note">Statuses are the engine's, per part (presence of the factor, and its relationship to the change). No probabilities.</p></article>
      <article class="investigation-section next" data-capability="nbe"><p class="eyebrow">What should we learn next?</p><h2>Ask for evidence that can separate explanations.</h2><div id="inv-nbe-top"></div></article>
    </section>
    <section class="p-band" id="inv-hyp-detail" aria-live="polite"></section>
    <section class="p-band" data-capability="nbe" id="inv-nbe-band"><header class="p-band__head"><div><p class="eyebrow">Next Best Evidence</p><h2>Every candidate the engine considered</h2></div><p>Eligibility, priority class and exclusions are the engine's. The order within a class is an operational tie-break, not a scientific ranking.</p></header><div id="inv-nbe"></div></section>
    <section class="p-band" id="inv-investigations-band"><header class="p-band__head"><div><p class="eyebrow">Research-derived investigations</p><h2>Reanalysis of records the system already holds</h2></div><p>An investigation re-reads existing household records. Its finding is reanalysis, never new independent evidence.</p></header><div class="p-grid2" id="inv-investigations"></div></section>
    <section class="p-band" data-capability="acquisition"><header class="p-band__head"><div><p class="eyebrow">Evidence acquisition</p><h2>Requests, responses and qualification</h2></div><p>Receiving evidence, qualifying it and resolving a proposition are separate. A fulfilled request does not resolve anything by itself.</p></header><div id="inv-requests"></div><div id="inv-findings"></div></section>
  </div>`);
  route.addEventListener("click", ev => { const b = ev.target.closest("[data-scroll]"); if (b) { ev.preventDefault(); document.querySelector(b.dataset.scroll)?.scrollIntoView({behavior: "smooth", block: "start"}); } });
  const history = route.querySelector('[data-investigation-view="history"]');
  for (const el of history.children) el.hidden = true;
  history.insertAdjacentHTML("beforeend", `<section class="history-layout p-live" data-capability="revision"><div class="history-intro"><p class="eyebrow">Revision history</p><h2>What the system believed, and why that changed.</h2><p>Every version stays readable as history. Comparisons are computed by the engine from stored versions.</p></div><div id="inv-history"></div></section>`);
}

const statusChip = (label, s) => `<span class="p-status p-status--${toneOf(s)}" data-status="${esc(s)}"><small>${esc(label)}</small>${esc(nice(s))}</span>`;

function changeColumn(m, t) {
  const c = m.change; if (!c) return paint($("#inv-change"), "<p>No change record.</p>", t);
  const s = c.sustained?.[0], ref = m.reference?.intervals?.count;
  paint($("#inv-change"), `<p class="eyebrow">What has changed?</p><h2>${esc(s ? `Recorded ${nice(s.key)} was ${nice(s.direction)} than the preserved reference.` : nice(c.status))}</h2>
    <div class="mini-comparison"><div><span>Reference</span><strong>${ref ? `${ref.low}–${ref.high}` : "—"}</strong><small>per eligible day</small></div><div><span>Recent</span><strong>${esc(m.candidate?.intervals?.count?.median ?? "—")}</strong><small>median</small></div><div class="range-arrow" aria-hidden="true">→</div></div>
    <ul class="fact-list"><li><span class="fact-icon supported">✓</span><div><strong>Supported</strong><p>${esc(plural(s?.days?.length || 0, "eligible day"))} outside the reference range.</p></div></li>
      <li><span class="fact-icon limited">~</span><div><strong>Limited</strong><p>${esc(nice(m.request.attribution))}-level records, not a resident.</p></div></li>
      <li><span class="fact-icon unknown">?</span><div><strong>Unknown</strong><p>Cause: ${esc(nice(c.cause))}.</p></div></li></ul>
    <div class="p-actions">${receiptLink(c.id, "View evidence receipt")}${graphLink(c.id)}</div>`, t);
  const head = document.querySelector('[data-route="investigation"] .investigation-header');
  if (head) paint(head, `<div><p class="eyebrow" title="${esc(c.id)}">Investigation <span class="calm-id">· ${esc(shortId(c.id))}</span></p><h1 id="investigation-title">${esc(s ? `${nice(s.direction)[0].toUpperCase()}${nice(s.direction).slice(1)} household ${nice(s.key)}` : "A household pattern change")}</h1><p>${esc(nice(m.request.attribution))}-level records · ${esc(fmtDay(c.window?.[0]))}–${esc(fmtDay(c.window?.[1]))} · live engine, synthetic</p></div><div class="status-cluster"><span class="source-badge engine">Live engine</span>${statusStrip({source: "live", mode: "actual", freshness: c.freshness})}</div>`, t);
}

function hypothesisList(h, t) {
  paint($("#inv-hyps"), h.hypotheses.map(x => `<button class="hypothesis ${x.family === selected ? "selected" : ""} ${x.applicability === "not_applicable" ? "disabled" : ""}" type="button" data-family="${esc(x.family)}" aria-pressed="${x.family === selected}">
    <span class="hypothesis-icon">${esc(x.family)}</span><span><strong>${esc(familyName(x.family, x.family_key))}</strong><small>${statusChip("presence", x.presence_status)} ${statusChip("relationship", x.relationship_status)}${x.conflict ? chip("conflict", "stop") : ""}${x.freshness !== "current" ? chip(nice(x.freshness), "warn") : ""}</small></span><i>${esc(nice(x.applicability))}</i></button>`).join(""), t);
  document.querySelectorAll("#inv-hyps [data-family]").forEach(b => b.addEventListener("click", () => { selected = b.dataset.family; hypothesisList(h, t); detail(h, t); }));
}

function detail(h, t) {
  const x = h.hypotheses.find(y => y.family === selected) || h.hypotheses[0]; if (!x) return;
  const req = x.requirements || {}, ind = x.independence || {};
  const contrib = x.contributions || [];
  const pending = x.freshness === "pending_revision";
  paint($("#inv-hyp-detail"), `<header class="p-band__head"><div><p class="eyebrow">${esc(x.family)} · ${esc(nice(x.factor))} · v${esc(x.version)}</p><h2>${esc(familyName(x.family, x.family_key))}</h2></div>${statusStrip({source: "live", mode: "actual", freshness: x.freshness, knowledge: pending ? undefined : x.presence_status})}</header>
    ${pending ? `<p class="p-note p-note--warn">Pending revision: the engine withholds this hypothesis's values until the revision completes.</p>` : `<div class="p-grid3">
      <article class="p-card"><p class="eyebrow">Presence of the factor</p><h3>${statusChip("presence", x.presence_status)}</h3><p>${esc(nice(x.presence_reason))}</p><small>Would support: ${esc(req.presence || "—")}</small><small>Would contradict: ${esc(req.presence_against || "—")}</small></article>
      <article class="p-card"><p class="eyebrow">Relationship to the change</p><h3>${statusChip("relationship", x.relationship_status)}</h3><p>${esc(nice(x.relationship_reason))}</p><small>Would establish: ${esc(req.relationship || "—")}</small>${x.relationship_scope ? `<small>Confirmed days ${esc(x.relationship_scope.confirmed_days?.length || 0)} of ${esc(x.relationship_scope.departure_days?.length || 0)} departure days</small>` : ""}</article>
      <article class="p-card"><p class="eyebrow">Independence of evidence</p><h3>${ind.independence_claimed ? "Independence verified" : "Not established"}</h3><p>${esc(plural(ind.known_distinct_groups || 0, "known distinct source group"))} · ${esc(plural(ind.verified_pairs?.length || 0, "verified pair"))}${ind.circular?.length ? ` · ${ind.circular.length} circular` : ""}</p><small>Missing relationships are never read as independence.</small></article></div>
    <div class="p-grid2"><article class="p-card"><p class="eyebrow">Supporting and contradicting evidence</p>${contrib.length ? `<ul class="p-list">${contrib.map(c => `<li>${chip(nice(c.role || c.direction || "evidence"), c.role === "contradicting" || c.direction === "contradicts" ? "stop" : "ok")} ${idChip(c.id || c.evidence_id)} <small>${esc(nice(c.part || ""))} ${esc(nice(c.reason || ""))}</small></li>`).join("")}</ul>` : empty("No evidence contributes yet. Absence of evidence is not evidence of absence.")}</article>
      <article class="p-card"><p class="eyebrow">Open gaps</p>${(x.gaps || []).length ? `<ul class="p-list">${x.gaps.map(g => `<li><strong>${esc(nice(g.part))}</strong> ${chip(nice(g.kind), g.addressable ? "info" : "")}<small>${esc(g.requirement)}</small></li>`).join("")}</ul>` : empty("No open gap.")}</article></div>`}
    <article class="p-card" id="inv-science"><p class="eyebrow">Science that limits what can be claimed</p>${loading()}</article>
    <div class="p-actions">${receiptLink(x.id, "Hypothesis receipt")}${graphLink(x.id, "Trace this hypothesis")}<a class="text-button" href="#history">Version history <span>→</span></a></div>`, t);
  scienceFor(x, t);
}

/** Scientific limits next to a hypothesis: the self-audit's current boundaries and any recorded
 *  science context on the version, with retracted boundaries shown as history only. */
async function scienceFor(x, t) {
  const host = $("#inv-science"); if (!host) return;
  try {
    const [ctx, audit] = await Promise.all([post("graph_scientific_context", {version_id: x.id}, t).then(e => e.data), selfAudit(t).then(e => e.data)]);
    const current = audit.unsupported_claims?.by_scientific_boundary || [];
    const sc = ctx.science_context || {}, retracted = sc.retracted_boundaries || sc.nbe?.retracted_boundaries || [];
    paint(host, `<p class="eyebrow">Science that limits what can be claimed</p>
      ${current.length ? `<ul class="p-list" data-current-constraints>${current.map(b => `<li>${chip("enforced now", "warn")} cannot claim <strong>${esc(b.prohibited_promotions.map(nice).join(", "))}</strong> from ${esc(nice(b.modality))} · ${idChip(b.boundary_id)}</li>`).join("")}</ul>` : empty("No scientific constraint is currently enforced for this household.")}
      ${retracted.length ? `<p class="eyebrow">Retracted · historical references, not restrictions</p><ul class="p-list" data-retracted>${retracted.map(r => `<li>${chip("retracted", "")} ${idChip(r.ref)} <small>${esc(nice(r.review_status))} · scenario ${esc(r.scenario)}</small></li>`).join("")}</ul>` : ""}
      <small>Recorded science context on this version: ${esc(nice(ctx.status))}. Scientific context never counts as household evidence.</small>`, t);
  } catch (e) { paint(host, problem(e, "Scientific context"), t); }
}

function candidateCard(c, rec, opts = {}) {
  const inv = c.operation === "run_investigation";
  const tone = c.eligibility === "executable_now" ? "ok" : c.eligibility === "unsupported_or_prohibited" ? "stop" : "warn";
  const excluded = rec.selection?.excluded?.find(e => e.kind === c.kind && (e.actor ?? null) === (c.actor ?? null));
  const deferred = rec.selection?.deferred?.find(e => e.kind === c.kind && e.actor === c.actor);
  const recommended = rec.recommended?.some(r => r.kind === c.kind && r.actor === c.actor);
  return `<article class="next-evidence-card p-candidate ${recommended ? "is-recommended" : ""}" data-candidate="${esc(c.kind)}" data-actor="${esc(c.actor ?? "")}" data-eligibility="${esc(c.eligibility)}">
    <div class="p-candidate__head"><span class="unavailable-label">${esc(inv ? "Reanalysis" : c.new_source ? "New independent source" : "Existing source")}</span>${chip(nice(c.eligibility), tone)}${recommended ? chip("recommended", "ok") : ""}<span class="p-muted">class ${esc(c.priority_class)}</span></div>
    <h3>${esc(INVESTIGATIONS[c.kind] || nice(c.kind))}</h3>
    ${dl([["Who", esc(c.actor || "no eligible actor")], ["Could distinguish", esc((c.distinguishes || []).join(", ") || "—")], ["Establishes", esc(nice(c.establishes))],
      ["Cannot establish", esc(c.cannot_establish || "—")], ["Privacy · burden · cost", esc(`${c.privacy} · ${c.burden} · ${c.cost}`)], ["Reliability", esc(c.reliability)],
      excluded ? ["Why not now", esc(nice(excluded.reason))] : null, deferred ? ["Deferred", esc(nice(deferred.reason))] : null])}
    ${c.outcomes ? `<details class="p-outcomes"><summary>What each outcome would mean</summary>${dl(Object.entries(c.outcomes).map(([k, v]) => [nice(k), esc(v)]))}</details>` : ""}
    ${opts.action && c.eligibility === "executable_now" && !["urgent_verification", "additional_ambient_observation"].includes(c.kind) ? `<button type="button" class="button dark small" data-request-candidate="${esc(c.kind)}" data-candidate-actor="${esc(c.actor ?? "")}">Request this evidence</button>` : ""}
  </article>`;
}

/** The science release this recommendation was computed under, as the engine recorded it. A
 * retracted constraint is listed as history only: it restricts nothing (Gate 3 semantics). */
function recScience(rec) {
  const sc = rec.science_context; if (!sc) return "";
  const retracted = sc.retracted_boundaries || [];
  return `<div class="p-note" data-rec-science><p class="eyebrow">Scientific context of this recommendation</p>
    ${sc.registry_release || sc.release ? `<p>Release ${esc(sc.registry_release || sc.release)}${sc.registry_hash ? ` · <code>${esc(String(sc.registry_hash).slice(0, 12))}…</code>` : ""}</p>` : ""}
    ${retracted.length ? `<p class="eyebrow">Retracted · historical references, not restrictions</p><ul class="p-list" data-retracted>${retracted.map(r => `<li>${chip("retracted", "")} ${idChip(r.ref)} <small>${esc(nice(r.review_status))} · scenario ${esc(r.scenario)}</small></li>`).join("")}</ul>` : `<p class="p-muted" data-no-retraction>No retracted constraint bears on this recommendation.</p>`}
    <small>Science narrows or excludes candidates; it is never counted as household evidence.</small></div>`;
}

function nbe(h, t) {
  const rec = h.recommendation;
  if (!rec) { paint($("#inv-nbe-top"), empty("No recommendation returned."), t); paint($("#inv-nbe"), "", t); return; }
  const top = rec.recommended?.[0] && rec.candidates.find(c => c.kind === rec.recommended[0].kind && c.actor === rec.recommended[0].actor);
  paint($("#inv-nbe-top"), `${statusStrip({source: "live", mode: "actual", freshness: rec.freshness})}<p class="p-lede">Engine status: <strong>${esc(nice(rec.status))}</strong> · ${esc(plural(rec.recommended?.length || 0, "recommended request"))}</p>
    ${top ? candidateCard(top, rec, {action: true}) : empty(rec.status === "abstain" ? "The engine abstains: no useful authorised evidence." : "No recommended candidate.")}
    <ol class="p-flowline" aria-label="From request to revision"><li>Request it here</li><li><button type="button" class="text-button" data-scroll="#inv-requests">the response is recorded and qualified</button></li><li><button type="button" class="text-button" data-scroll="#inv-hyp-detail">the explanations it bears on are revised</button></li><li><a href="#history">see what changed</a></li></ol>
    <a class="text-button" href="#inv-nbe-band">All ${esc(rec.candidates.length)} candidates <span>↓</span></a>${recScience(rec)}`, t);
  const groups = [["Can be requested now", c => c.eligibility === "executable_now" && c.operation !== "run_investigation"],
    ["Needs something this household lacks", c => c.eligibility === "requires_external_availability" && c.operation !== "run_investigation"],
    ["Not supported by this sensing", c => c.eligibility === "unsupported_or_prohibited"],
    ["Other", c => !["executable_now", "requires_external_availability", "unsupported_or_prohibited"].includes(c.eligibility) && c.operation !== "run_investigation"]];
  const order = rec.selection?.operational_order;
  paint($("#inv-nbe"), groups.map(([title, f], i) => { const cs = rec.candidates.filter(f); if (!cs.length) return "";
      const body = `<div class="p-grid3">${cs.map(c => candidateCard(c, rec, {action: true})).join("")}</div>`;
      return i === 0 ? `<h3 class="p-subhead">${esc(title)} <small>${cs.length}</small></h3>${body}` : `<details class="p-group"><summary class="p-subhead">${esc(title)} <small>${cs.length}</small></summary>${body}</details>`; }).join("")
    + (order ? `<details class="p-raw"><summary>Operational order <span>${esc(nice(order.basis))}</span></summary><ol>${(order.order || []).map(o => `<li>${esc(nice(o.kind))} · ${esc(o.actor)}</li>`).join("")}</ol></details>` : "")
    + rawDetails({data: rec}, "Recommendation (exact)"), t);
  paint($("#inv-investigations"), Object.entries(INVESTIGATIONS).map(([kind, title]) => {
    const c = rec.candidates.find(x => x.kind === kind);
    return c ? candidateCard(c, rec, {action: true}) : `<article class="next-evidence-card p-candidate" data-candidate="${kind}" data-eligibility="not_returned"><h3>${esc(title)}</h3><p>Not returned by the engine for this change.</p></article>`;
  }).join(""), t);
  document.querySelectorAll("[data-request-candidate]").forEach(b => b.addEventListener("click", () => requestCandidate(b, rec, t)));
}

async function requestCandidate(b, rec, t) {
  const kind = b.dataset.requestCandidate, actor = b.dataset.candidateActor || undefined;
  const c = rec.candidates.find(x => x.kind === kind && (x.actor ?? "") === (actor ?? ""));
  const card = b.closest(".p-candidate"); let out = card.querySelector(".p-out"); if (!out) { card.insertAdjacentHTML("beforeend", `<div class="p-out" aria-live="polite"></div>`); out = card.querySelector(".p-out"); }
  const at = R.nextTime(clock()); advanceClock(at);
  const requestKey = R.uniqueKey("req");
  await busy(b, async () => {
    try {
      const cmd = await command("evidence_request_command", {record: R.evidenceRequestEvent(app.scope, {requestKey, event: "request", actor: app.actor.actor_id, at,
        recommendation_id: [rec.id], candidate_kind: kind, change_key: logicalOf(rec.change_id), ...(c?.distinguishes?.length === 1 ? {family: c.distinguishes[0]} : {}), ...(actor ? {candidate_actor: actor} : {})})}, t);
      const reqs = await read("evidence_requests", {change_key: logicalOf(rec.change_id)}, t).catch(() => null);
      const opened = reqs?.data?.find(r => r.request_key === requestKey);
      if (opened) { const [mm, au] = await Promise.all([memory(t), selfAudit(t).then(e => e.data)]);
        app.tasks.push({request_key: requestKey, candidate_kind: kind, candidate_actor: actor || null, state: opened.state, window: mm.change?.window,
          channels: (au.channels || []).filter(x => (mm.request.spaces || []).includes(x.space)).map(x => ({channel_id: x.channel_id, space: x.space, placement: x.placement})) }); }
      const inv = kind in INVESTIGATIONS;
      paint(out, commandResult(cmd) + (cmd.error ? "" : opened ? `<p class="p-note">Request opened: ${esc(nice(opened.state))}. ${inv ? `Next: an actor who may respond to evidence requests accepts it; then ${esc(actor || "the candidate actor")} executes it.` : actor ? `Next: ${esc(actor)} accepts or declines.` : ""}</p>`
        : `<p class="p-note p-note--warn" data-request-not-opened>No request version exists for this command${cmd.revision_detail?.request_effect?.refusal ? ` (engine refusal: <code>${esc(cmd.revision_detail.request_effect.refusal)}</code>)` : ""}.</p>`), t);
      loadRequests(t);
    } catch (e) { paint(out, problem(e, "Evidence request"), t); }
  });
}

const STEPS = ["REQUESTED", "ACCEPTED", "FULFILLED"];
function stepper(r) {
  const terminal = ["DECLINED", "CANCELLED", "UNOBTAINABLE"].includes(r.state) ? r.state : null;
  return `<ol class="p-stepper">${STEPS.map(s => `<li class="${s === r.state ? "is-current" : (r.history || []).some(h => h.state === s && h.applied) ? "is-done" : ""}">${esc(nice(s.toLowerCase()))}</li>`).join("")}${terminal ? `<li class="is-current is-terminal">${esc(nice(terminal.toLowerCase()))}</li>` : ""}</ol>`;
}

function requestActions(r, ch) {
  const me = app.actor?.actor_id, inv = r.candidate_kind in INVESTIGATIONS;
  const forActor = r.candidate_actor;
  const sw = id => id && id !== me ? `<button type="button" class="button outline small" data-switch-actor="${esc(id)}">Act as ${esc(id)}</button>` : "";
  // Accepting an investigation needs respond_evidence_request, not the candidate actor (who executes
  // it); the engine checks the acting actor and any refusal is shown as returned.
  if (r.state === "REQUESTED" && inv) return `<div class="p-step-actions"><p>Accepting needs permission to respond to evidence requests; then ${esc(forActor || "the candidate actor")} executes it.</p><button type="button" class="button dark small" data-er-event="accept">Accept</button><button type="button" class="button outline small" data-er-event="decline">Decline</button><button type="button" class="button outline small" data-er-event="cancel">Cancel</button></div>`;
  if (r.state === "REQUESTED") return `<div class="p-step-actions">${forActor && forActor !== me ? `<p>Waiting for ${esc(forActor)} to respond.</p>${sw(forActor)}` : `<button type="button" class="button dark small" data-er-event="accept">Accept</button><button type="button" class="button outline small" data-er-event="decline">Decline</button>`}<button type="button" class="button outline small" data-er-event="cancel">Cancel request</button></div>`;
  if (r.state === "ACCEPTED" && inv) return `<div class="p-step-actions">${forActor && forActor !== me ? `<p>Only ${esc(forActor)} may execute this investigation.</p>${sw(forActor)}` : `<button type="button" class="button dark small" data-er-event="execute">Execute investigation</button>`}</div>`;
  if (r.state === "ACCEPTED") return forActor && forActor !== me ? `<div class="p-step-actions"><p>Waiting for ${esc(forActor)} to provide the evidence.</p>${sw(forActor)}</div>` : evidenceForm(r, ch);
  return "";
}

function evidenceForm(r, ch) {
  const f = EVIDENCE_FORMS[r.candidate_kind]; if (!f) return `<p>No evidence form for ${esc(nice(r.candidate_kind))}.</p>`;
  const channels = ch.channels || [];
  const chOpts = channels.map(c => `<option value="${esc(c.channel_id)}">${esc(nice(idParts(c.channel_id).key))} · ${esc(nice(c.space))}</option>`).join("");
  const fields = f.record === "coverage_verification" ? `<label>Channel <select name="channel">${chOpts}</select></label><label>Finding <select name="finding"><option>coverage_confirmed</option><option>coverage_impaired</option><option>coverage_inconclusive</option></select></label><label>Method <select name="method"><option>on_site_walk_test</option><option>remote_functional_test</option><option>installer_commissioning_record</option></select></label>`
    : f.record === "placement_verification" ? `<label>Channel <select name="channel">${chOpts}</select></label><label>Method <select name="method"><option>on_site_inspection</option><option>installer_commissioning_record</option><option>photo_review</option></select></label>`
    : `<label>Report <select name="predicate">${f.predicates.map(p => `<option>${esc(p)}</option>`).join("")}</select></label><label>Answer <select name="value"><option value="present">Yes, it happened</option><option value="absent">No, it did not</option><option value="unknown">Not known</option></select></label>`;
  return `<form class="p-evidence-form" data-er-evidence><p class="eyebrow">Step 1 · provide the evidence</p>${fields}<label>Recorded at <input type="datetime-local" name="at" value="${esc(R.nextTime(clock()).slice(0, 16))}"></label><button type="submit" class="button dark small">Submit evidence</button><div class="p-out" data-evidence-out></div></form>
    <div class="p-step-actions"><button type="button" class="button outline small" data-er-event="unable_to_obtain">Unable to obtain</button><button type="button" class="button outline small" data-er-event="decline">Decline</button></div>`;
}

async function loadRequests(t) {
  const host = $("#inv-requests");
  try {
    const [env, audit, m] = await Promise.all([evidenceRequests(t), selfAudit(t).then(e => e.data), memory(t)]);
    const rows = env.data || [];
    paint(host, rows.length ? rows.map(r => `<article class="p-request" data-request-key="${esc(r.request_key)}" data-request-state="${esc(r.state)}" data-candidate-kind="${esc(r.candidate_kind)}">
      <header><div><p class="eyebrow">${esc(INVESTIGATIONS[r.candidate_kind] ? "Investigation" : "Evidence request")} · ${esc(r.request_key)}</p><h3>${esc(INVESTIGATIONS[r.candidate_kind] || nice(r.candidate_kind))}</h3></div>${stepper(r)}</header>
      ${dl([["Last event by", esc(r.actor_id || "—")], ["Candidate actor", esc(r.candidate_actor || "—")], ["Family", esc(r.family || "—")],
        ["Last event", `${esc(nice(r.event))}${r.applied === false ? ` ${chip("refused: " + nice(r.refusal || "by engine"), "stop")}` : ""}`], ["Requested at", esc(fmtTime(r.requested_at))], ["Freshness", esc(nice(r.freshness))]])}
      ${(r.evidence_assessment || []).length ? `<table class="u-table"><caption>Qualification of the supplied evidence (receipt and qualification are not resolution)</caption><thead><tr><th scope="col">Evidence</th><th scope="col">Received</th><th scope="col">Relevant</th><th scope="col">Qualified</th><th scope="col">Outcome</th></tr></thead><tbody>${r.evidence_assessment.map(a => `<tr><td>${idChip(a.id)}</td><td>${a.received ? "yes" : "no"}</td><td>${a.relevant ? "yes" : "no"}</td><td>${a.qualified ? "yes" : esc(nice(a.reason || "no"))}</td><td>${esc(nice(a.outcome || "—"))}</td></tr>`).join("")}</tbody></table>` : ""}
      ${r.fulfilled_by?.length ? `<p>Fulfilled by ${r.fulfilled_by.map(idChip).join(" ")} · ${graphLink(r.fulfilled_by[0], "Trace the evidence")}</p>` : ""}
      ${requestActions(r, audit)}<div class="p-out" aria-live="polite"></div></article>`).join("") : empty("No evidence requests yet. Choose an eligible candidate above to request evidence."), t);
    host.querySelectorAll(".p-request").forEach(card => wireRequest(card, rows.find(r => r.request_key === card.dataset.requestKey), audit, m, t));
  } catch (e) {
    paint(host, problem(e, "Evidence requests") + tasksPanel(), t);
    host.querySelectorAll(".p-request[data-task]").forEach(card => { const task = app.tasks.find(x => x.request_key === card.dataset.requestKey);
      wireRequest(card, task, {channels: task.channels}, {change: {window: task.window}}, t, task); });
    return;
  }
  try {
    const env = await findings(t);
    paint($("#inv-findings"), `<h3 class="p-subhead">Investigation findings <small>${env.data.length}</small></h3>${env.data.length ? env.data.map(f => `<article class="p-card" data-finding="${esc(f.id)}"><p class="eyebrow">${esc(INVESTIGATIONS[f.kind || f.candidate_kind] || nice(f.kind || f.candidate_kind))} · reanalysis</p><h3>${esc(nice(f.outcome || f.status))}</h3>${dl([["Cut-off (availability)", esc(fmtTime(f.cutoff))], ["Known by", esc(fmtTime(f.known_by))], ["Not new independent evidence", "yes"]])}${graphLink(f.id)}</article>`).join("") : empty("No investigation has been executed.")}`, t);
  } catch (e) { paint($("#inv-findings"), problem(e, "Findings"), t); }
}

/** Requests this session sent, offered to their addressee when household reads are refused. */
function tasksPanel() {
  // An investigation request is accepted by a responder, whoever its candidate actor is.
  const mine = app.tasks.filter(x => !x.candidate_actor || x.candidate_actor === app.actor?.actor_id || x.candidate_kind in INVESTIGATIONS);
  if (!mine.length) return empty("No evidence request in this session is addressed to this actor.");
  return `<h3 class="p-subhead">Requests addressed to ${esc(app.actor.actor_id)} <small>${mine.length}</small></h3><p class="p-note">This actor may not read household reasoning, so the engine's request state is not shown. These are the requests this session sent; the engine accepts or refuses each response.</p>`
    + mine.map(r => `<article class="p-request" data-task data-request-key="${esc(r.request_key)}" data-candidate-kind="${esc(r.candidate_kind)}"><header><div><p class="eyebrow">Evidence request · ${esc(r.request_key)}</p><h3>${esc(INVESTIGATIONS[r.candidate_kind] || nice(r.candidate_kind))}</h3></div></header>
      ${dl([["Interval", esc(r.window ? `${fmtDay(r.window[0])}–${fmtDay(r.window[1])}` : "—")], ["Channels", esc(r.channels.map(c => nice(idParts(c.channel_id).key)).join(", ") || "—")], ["Last state seen by this session", esc(nice(r.state))]])}
      <div class="p-step-actions"><button type="button" class="button dark small" data-er-event="accept">Accept</button><button type="button" class="button outline small" data-er-event="decline">Decline</button></div>
      ${r.candidate_kind in INVESTIGATIONS ? `<div class="p-step-actions"><button type="button" class="button dark small" data-er-event="execute">Execute investigation</button></div>` : evidenceForm({...r, state: "ACCEPTED"}, {channels: r.channels})}<div class="p-out" aria-live="polite"></div></article>`).join("");
}

function wireRequest(card, r, audit, m, t, task = null) {
  const out = card.querySelector(":scope > .p-out");
  const send = async (event, extra = {}, button) => busy(button, async () => {
    const at = R.nextTime(clock()); advanceClock(at);
    try {
      const cmd = await command("evidence_request_command", {record: R.evidenceRequestEvent(app.scope, {requestKey: r.request_key, event, actor: app.actor.actor_id, at, ...extra})}, t);
      if (task && !cmd.error) task.state = {accept: "ACCEPTED", decline: "DECLINED", fulfil: "FULFILLED", unable_to_obtain: "UNOBTAINABLE", execute: "EXECUTED"}[event] || task.state;
      paint(out, commandResult(cmd), t); if (!task) afterRevision(t);
    } catch (e) { paint(out, problem(e, `${nice(event)} event`), t); }
  });
  card.querySelectorAll("[data-er-event]").forEach(b => b.addEventListener("click", () => {
    const ev = b.dataset.erEvent, needsReason = ["decline", "cancel", "unable_to_obtain"].includes(ev);
    const reason = needsReason ? prompt(`Reason for ${nice(ev)}`, "not possible in this interval") : null;
    if (needsReason && !reason) return;
    send(ev, reason ? {reason} : {}, b);
  }));
  const form = card.querySelector("[data-er-evidence]");
  form?.addEventListener("submit", ev => {
    ev.preventDefault(); const f = EVIDENCE_FORMS[r.candidate_kind], fd = new FormData(form), at = new Date(fd.get("at") + "Z").toISOString(); advanceClock(at);
    const [from, to] = m.change.window, chan = (audit.channels || []).find(c => c.channel_id === fd.get("channel"));
    const record = f.record === "coverage_verification" ? R.coverageVerification(app.scope, {channel: idParts(chan.channel_id).key, space: chan.space, finding: fd.get("finding"), method: fd.get("method"), verifier: app.actor.actor_id, from, to, at})
      : f.record === "placement_verification" ? R.placementVerification(app.scope, {placement: idParts(chan.placement.id).key, channel: idParts(chan.channel_id).key, space: chan.space, method: fd.get("method"), verifier: app.actor.actor_id, from, at})
      : R.contextFact(app.scope, {predicate: fd.get("predicate"), value: fd.get("value"), by: app.actor.actor_id, role: f.role || (app.actor.role === "investigator" ? "clinician" : "caregiver"), validFrom: from, validTo: to, at, state: f.role ? "independently_verified" : "source_reported"});
    const evOut = form.querySelector("[data-evidence-out]");
    busy(form.querySelector("button[type=submit]"), async () => {
      try {
        const cmd = await command(f.command, {record}, t);
        paint(evOut, commandResult(cmd) + (cmd.node_id && !cmd.error ? `<p class="eyebrow">Step 2 · fulfil the request with this evidence</p><button type="button" class="button dark small" data-fulfil="${esc(cmd.node_id)}">Fulfil request with ${esc(shortId(cmd.node_id))}</button>` : ""), t);
        evOut.querySelector("[data-fulfil]")?.addEventListener("click", e2 => send("fulfil", {evidence_ids: [e2.currentTarget.dataset.fulfil]}, e2.currentTarget));
      } catch (e) { paint(evOut, problem(e, "Evidence"), t); }
    });
  });
}

/** After a command: re-read; the engine reports pending, then completed revisions. */
function afterRevision(t) { invalidate(); setTimeout(() => { if (t.live()) load(); }, 250); }

export async function load() {
  const t = ticket();
  ["#inv-change", "#inv-hyps", "#inv-nbe-top", "#inv-nbe", "#inv-requests"].forEach(s => paint($(s), loading(), t));
  try {
    const m = await memory(t); changeColumn(m, t);
    const env = await hypotheses(t), h = env.data;
    if (!h.hypotheses?.length) { paint($("#inv-hyps"), empty("The engine returned no hypotheses for this change."), t); }
    else { hypothesisList(h, t); detail(h, t); }
    nbe(h, t);
    loadRequests(t);
    renderRevisions($("#inv-history"), h, t);
  } catch (e) { ["#inv-change", "#inv-hyps", "#inv-nbe-top", "#inv-nbe"].forEach(s => paint($(s), problem(e, "Investigation"), t)); loadRequests(t); }
}
