// Care decisions and lifecycle, plus belief revision across the session's commands.
import {app, ticket, paint, read, command, entryFor} from "./app.js";
import {esc, nice, fmtTime, fmtDay, logicalOf, shortId, familyName} from "./format.js";
import {loading, problem, chip, dl, idChip, receiptLink, graphLink, commandResult, busy, statusStrip, rawDetails, empty} from "./ui.js";
import {care, memory, hypotheses, clock, advanceClock, invalidate} from "./model.js";
import {careEvent, nextTime} from "./records.js";
import {versionTimeline} from "./revision.js";

const $ = (s, r = document) => r.querySelector(s);
const EVENTS = {
  acknowledge: {label: "Acknowledge", fields: []},
  start_verification: {label: "Start verification", fields: ["verification_scope"]},
  verified_outcome: {label: "Record verified outcome", fields: ["verification_scope", "source_kind", "outcome"]},
  follow_up_verification: {label: "Follow-up verification", fields: ["verification_scope"]},
  escalate: {label: "Escalate", fields: []},
  administrative_cancel: {label: "Administrative cancellation", fields: ["reason", "evidence_ids"]},
  policy_cancel: {label: "Cancel by policy", fields: []},
  verification_lapsed: {label: "Verification lapsed", fields: []},
};

export function mount(route) {
  for (const el of route.children) if (!el.classList.contains("page-intro")) el.hidden = true;
  route.insertAdjacentHTML("beforeend", `<div class="p-live" data-live-view="decision">
    <section class="decision-workspace" data-capability="care">
      <article class="decision-current" id="dc-decision"></article>
      <article class="decision-evidence" id="dc-cases"></article>
      <article class="decision-revision" id="dc-policy"></article>
    </section>
    <section class="p-band" id="dc-notifications-band"><header class="p-band__head"><div><p class="eyebrow">Notifications</p><h2>A separate lifecycle</h2></div><p>A notification never moves a case. Delivery and acknowledgement are their own states.</p></header><div id="dc-notifications"></div></section>
    <section class="p-band" data-capability="revision"><header class="p-band__head"><div><p class="eyebrow">Belief revision</p><h2>Before and after, without rewriting history</h2></div><p>Every command's revision state comes from the engine's journal, store and queue: accepted, pending, completed, failed, retryable or superseded.</p></header>
      <div class="p-grid2"><div><h3 class="p-subhead">Commands in this session</h3><div id="dc-log"></div></div><div><h3 class="p-subhead">Compare versions</h3><label class="p-field">Object <select id="dc-object"></select></label><div id="dc-versions"></div></div></div></section>
  </div>`);
  app.bus.addEventListener("command", () => logPanel(ticket()));
}

function decisionPanel(d, t) {
  const dec = d.decision;
  if (!dec) return paint($("#dc-decision"), `<div class="decision-head"><div><p class="eyebrow">Current care decision</p><h2>No decision returned</h2></div></div><p>The engine returned no decision for this request.</p>`, t);
  const actions = Object.entries(dec.actions || {});
  paint($("#dc-decision"), `<div class="decision-head"><div><p class="eyebrow" title="${esc(dec.episode_key || "")}">Current care decision <span class="calm-id">· ${esc(dec.episode_key || "")}</span></p><h2>${esc(actions.map(([k]) => nice(k)).join(" · ") || "No action")}</h2></div>${statusStrip({source: "live", mode: "actual", freshness: dec.freshness})}</div>
    <p>The decision is the engine's, under a synthetic development policy. The browser computes no action, urgency or expiry.</p>
    ${actions.map(([k, a]) => `<div class="p-card"><p class="eyebrow">${esc(nice(k))}</p>${dl([["Rules", esc((a.rules || []).map(nice).join(", "))], ["Spaces", esc((a.spaces || []).map(nice).join(", "))], ["Basis", (a.basis_ids || []).map(idChip).join(" ")]])}</div>`).join("")}
    ${dl([["Abstains because", esc((dec.abstain_reasons || []).map(r => nice(r.split(":")[0])).join(", ") || "—")], ["Limitations", esc((dec.limitations || []).map(nice).join(", ") || "none")], ["Placement basis", esc(nice(dec.placement_basis))], ["Cut-off", esc(fmtTime(dec.cutoff))], ["Inputs", (dec.input_ids || []).map(idChip).join(" ")]])}
    <div class="p-actions">${receiptLink(dec.id, "Decision receipt")}${graphLink(dec.id, "Decision evidence")}</div>`, t);
}

function casesPanel(d, t) {
  const cases = Object.values(d.cases || {});
  paint($("#dc-cases"), `<p class="eyebrow">Care cases</p><h2>${cases.length ? `${cases.length} case${cases.length === 1 ? "" : "s"}` : "No case"}</h2>${cases.map(c => `
    <article class="p-case" data-case="${esc(c.case_key)}" data-case-state="${esc(c.state)}"><header><strong>${esc(nice(c.action_class))}</strong>${chip(nice(c.state), ["OPEN", "REOPENED", "VERIFYING"].includes(c.state) ? "warn" : "ok")}<span class="p-muted">v${esc(c.version)}</span></header>
      ${dl([["Obligations", esc((c.obligations || []).map(nice).join(", ") || "none")], ["Scope", esc((c.case_scope || []).map(nice).join(", "))], ["Last event", esc(nice(c.event))], ["Policy", `${esc(c.policy)} · ${esc(nice(c.policy_status))}`], ["Basis", (c.basis_ids || []).map(idChip).join(" ")]])}
      <form class="p-care-form"><label>Event <select name="event">${Object.entries(EVENTS).map(([k, v]) => `<option value="${k}">${esc(v.label)}</option>`).join("")}</select></label><div class="p-care-fields"></div>
        <label>At <input type="datetime-local" name="at" value="${esc(nextTime(clock()).slice(0, 16))}"></label><button type="submit" class="button dark small">Record as ${esc(app.actor?.actor_id || "")}</button></form>
      <div class="p-out" aria-live="polite"></div><details class="p-history"><summary>Case history</summary><div class="p-case-history">${loading()}</div></details></article>`).join("") || empty("No case is open for this household.")}`, t);
  $("#dc-cases").querySelectorAll(".p-case").forEach(card => wireCase(card, cases.find(c => c.case_key === card.dataset.case), t));
}

function fieldsFor(ev, c) {
  return EVENTS[ev].fields.map(f => f === "verification_scope" ? `<fieldset><legend>Verification scope</legend>${(c.case_scope || []).map(s => `<label><input type="checkbox" name="verification_scope" value="${esc(s)}" checked> ${esc(nice(s))}</label>`).join("")}</fieldset>`
    : f === "source_kind" ? `<label>Source <select name="source_kind"><option>direct_observation</option><option>resident_report</option><option>clinical_confirmation</option></select></label>`
    : f === "outcome" ? `<label>Outcome <select name="outcome"><option>no_finding</option><option>safe_verified</option><option>concern_confirmed</option><option>inconclusive</option></select></label>`
    : f === "reason" ? `<label>Reason <input name="reason" required value="reviewed: superseded by later evidence"></label>`
    : `<label>Supporting evidence <select name="evidence_ids">${(c.basis_ids || []).map(id => `<option value="${esc(id)}">${esc(shortId(id))}</option>`).join("")}</select></label>`).join("");
}

function wireCase(card, c, t) {
  const form = card.querySelector(".p-care-form"), fields = form.querySelector(".p-care-fields"), out = card.querySelector(".p-out");
  const sync = () => paint(fields, fieldsFor(form.event.value, c), t);
  form.event.addEventListener("change", sync); sync();
  form.addEventListener("submit", ev => {
    ev.preventDefault(); const fd = new FormData(form), event = fd.get("event"), at = new Date(fd.get("at") + "Z").toISOString(); advanceClock(at);
    const extra = {};
    if (EVENTS[event].fields.includes("verification_scope")) extra.verification_scope = fd.getAll("verification_scope");
    for (const k of ["source_kind", "outcome", "reason"]) if (EVENTS[event].fields.includes(k)) extra[k] = fd.get(k);
    if (EVENTS[event].fields.includes("evidence_ids")) extra.evidence_ids = fd.getAll("evidence_ids");
    busy(form.querySelector("button[type=submit]"), async () => {
      try { const cmd = await command("care_event_command", {record: careEvent(app.scope, {caseKey: c.case_key, event, actor: app.actor.actor_id, at, ...extra})}, t); paint(out, commandResult(cmd), t); invalidate(); setTimeout(() => t.live() && load(), 300); }
      catch (e) { paint(out, problem(e, "Care event"), t); }
    });
  });
  card.querySelector("details").addEventListener("toggle", async ev => {
    if (!ev.target.open) return; const host = card.querySelector(".p-case-history");
    try { const env = await read("care_case_history", {case_key: c.case_key}, t);
      paint(host, `<ol class="p-timeline">${env.data.map(v => `<li><strong>v${esc(v.version)} · ${esc(nice(v.state))}</strong> after ${esc(nice(v.event))}${v.applied === false ? ` ${chip("refused: " + nice(v.refusal), "stop")}` : ""}<small>${esc(fmtTime(v.cutoff))} · ${esc(v.actor_id || "engine")}</small></li>`).join("")}</ol>`, t); }
    catch (e) { paint(host, problem(e, "Case history"), t); }
  });
}

async function policyPanel(t) {
  const req = entryFor()?.care?.[0]; if (!req) return paint($("#dc-policy"), "", t);
  try {
    const env = await read("care_policy", {policy_id: req.policy_id, version: req.policy_version}, t), p = env.data;
    paint($("#dc-policy"), `<p class="eyebrow">Care policy · ${esc(p.policy_id)}@${esc(req.policy_version)}</p><h2>${esc(nice(p.status || p.policy_status || "synthetic development"))}</h2><p>Policy thresholds are synthetic development settings, not clinical standards.</p>
      ${dl([["Case classes", esc((p.case_classes || []).map(nice).join(", "))], ["Recipients", esc(Object.entries(p.recipients || {}).map(([k, v]) => `${nice(k)} → ${v.join(", ")}`).join("; "))], ["Cancellation rules", esc(Object.entries(p.cancel_rules || {}).map(([k, v]) => `${k}: ${v.join(", ")}`).join("; "))], ["Policy hash", `<code>${esc((p.policy_hash || "").slice(0, 16))}…</code>`]])}${rawDetails(env, "Policy (exact)")}`, t);
  } catch (e) { paint($("#dc-policy"), problem(e, "Care policy"), t); }
}

function logPanel(t) {
  paint($("#dc-log"), app.commandLog.length ? app.commandLog.map(c => `<div class="p-log-row"><span>${esc(fmtTime(c.at))} · ${esc(c.actor)} · ${esc(nice(c.kind))}</span>${commandResult(c)}</div>`).join("") : empty("No command has been sent in this session."), t);
}

async function versionsPicker(t) {
  const sel = $("#dc-object");
  try {
    const [m, h, c] = await Promise.all([memory(t), hypotheses(t).catch(() => null), care(t).catch(() => null)]);
    const objs = [m.change && ["change", logicalOf(m.change.id), "Change record", null],
      ...(h?.data?.hypotheses || []).map(x => ["hyp", logicalOf(x.id), `${x.family} · ${familyName(x.family, x.family_key)} (v${x.version})`, "hypothesis_history"]),
      h?.data?.recommendation && ["rec", logicalOf(h.data.recommendation.id), `Evidence recommendation (v${h.data.recommendation.version})`, null],
      c?.data?.decision && ["dec", logicalOf(c.data.decision.id), "Care decision", null],
      ...Object.values(c?.data?.cases || {}).map(x => ["case", logicalOf(x.id), `Care case ${nice(x.action_class)} (v${x.version})`, null])].filter(Boolean);
    paint(sel, objs.map(([k, id, label, hist]) => `<option value="${esc(id)}" data-hist="${esc(hist || "")}">${esc(label)}</option>`).join(""), t);
    const show = () => { const o = sel.selectedOptions[0]; if (o) versionTimeline($("#dc-versions"), o.value, o.textContent, t, o.dataset.hist || null); };
    sel.onchange = show; show();
  } catch (e) { paint($("#dc-versions"), problem(e, "Versions"), t); }
}

export async function load() {
  const t = ticket();
  ["#dc-decision", "#dc-cases", "#dc-policy", "#dc-notifications"].forEach(s => paint($(s), loading(), t));
  logPanel(t);
  try {
    const env = await care(t), d = env.data;
    decisionPanel(d, t); casesPanel(d, t);
    const ns = Object.values(d.notifications || {});
    paint($("#dc-notifications"), ns.length ? `<ul class="p-list">${ns.map(n => `<li><strong>${esc(n.notification_key || shortId(n.id))}</strong> ${chip(nice(n.state))}<small>${esc((n.recipients || [n.recipient]).filter(Boolean).join(", "))} · case ${esc(n.case_key || "—")}</small></li>`).join("")}</ul>` : empty("No notification returned."), t);
  } catch (e) { ["#dc-decision", "#dc-cases", "#dc-notifications"].forEach(s => paint($(s), problem(e, "Care"), t)); }
  policyPanel(t); versionsPicker(t);
}
