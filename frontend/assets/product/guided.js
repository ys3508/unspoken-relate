// Guided investigation: one judgement from change to revision, using only live engine operations.
// The guide switches actors where the engine requires a different authorised person, and says so.
// Its progress survives its own actor switches; a session reset or end clears it.
import {app, ticket, paint, read, post, command} from "./app.js";
import {esc, nice, cap, fmtDay, logicalOf, idParts, familyName, toneOf, plural, shortId} from "./format.js";
import {loading, problem, chip, dl, idChip, commandResult, busy, empty, statusStrip, openReceipt} from "./ui.js";
import {memory, hypotheses, selfAudit, clock, advanceClock, invalidate} from "./model.js";
import * as R from "./records.js";
import {compareHTML} from "./revision.js";
import {report} from "./whatif-view.js";
import {open as openGraph} from "./graph-view.js";

const $ = (s, r = document) => r.querySelector(s);
const G = {step: 1, candidate: null, finding: "coverage_impaired", requestKey: null, evidenceId: null, before: null, done: {}};
export function resetGuide() { Object.assign(G, {step: 1, candidate: null, finding: "coverage_impaired", requestKey: null, evidenceId: null, before: null, after: null, accepted: false, fulfilled: false, done: {}}); }
const STEPS = ["Observe the change", "Compare explanations", "Choose missing evidence", "Acquire it", "See the revision", "Trace why", "Explore a What-if"];
const actorWhere = f => app.session?.actors?.find(a => a.scopes.includes(app.scope) && f(a));
const investigator = () => actorWhere(a => /investigation/i.test(a.label)) || actorWhere(a => a.role === "investigator");
const requester = () => actorWhere(a => /request evidence/i.test(a.label));
const statusChip = (label, s) => `<span class="p-status p-status--${toneOf(s)}" data-status="${esc(s)}"><small>${esc(label)}</small>${esc(nice(s))}</span>`;

export function mount(route) {
  route.insertAdjacentHTML("beforeend", `<section class="p-live p-guided" data-live-view="guided">
    <ol class="p-guide-rail" aria-label="Guided investigation steps">${STEPS.map((s, i) => `<li data-gstep="${i + 1}"><button type="button" data-goto="${i + 1}"><span>${i + 1}</span>${esc(s)}</button></li>`).join("")}</ol>
    <div id="gd-body" class="p-guide-body" aria-live="polite"></div></section>`);
  route.querySelectorAll("[data-goto]").forEach(b => b.addEventListener("click", () => { const n = Number(b.dataset.goto); if (n <= maxStep()) { G.step = n; load(); } }));
}
const maxStep = () => G.done[6] ? 7 : G.done[5] ? 6 : G.done[4] ? 5 : G.candidate ? 4 : G.done[2] ? 3 : G.done[1] ? 2 : 1;
function rail() { document.querySelectorAll(".p-guide-rail [data-gstep]").forEach(li => { const n = Number(li.dataset.gstep); li.className = n === G.step ? "is-current" : n < maxStep() || G.done[n] ? "is-done" : n <= maxStep() ? "" : "is-locked"; li.querySelector("button").disabled = n > maxStep(); li.querySelector("button").setAttribute("aria-current", n === G.step ? "step" : "false"); }); }
const nav = (label, next, extra = "") => `<div class="p-actions p-guide-nav">${G.step > 1 ? `<button type="button" class="button outline small" data-gprev>Back</button>` : ""}${extra}${next ? `<button type="button" class="button dark small" data-gnext>${esc(label)} →</button>` : ""}</div>`;
function wireNav(t) {
  $("#gd-body [data-gnext]")?.addEventListener("click", () => { G.done[G.step] = true; G.step += 1; load(); });
  $("#gd-body [data-gprev]")?.addEventListener("click", () => { G.step -= 1; load(); });
}
async function ensureReader() { const inv = investigator(); if (inv && app.actor?.actor_id !== inv.actor_id && !["investigator", "researcher", "caregiver"].includes(app.actor?.role)) await app.switchActor(inv.actor_id); }

async function step1(t) {
  const [m, audit] = await Promise.all([memory(t), selfAudit(t).then(e => e.data)]);
  const c = m.change, s = c?.sustained?.[0], ref = m.reference?.intervals?.count;
  const vals = m.summaries.map(x => x.values?.count).filter(v => typeof v === "number"), max = Math.max(10, ...vals);
  const dep = new Set((s?.days || []).map(logicalOf));
  paint($("#gd-body"), `<article class="p-guide-step"><p class="eyebrow">Step 1 · Observe a meaningful change</p><h2>${esc(s ? `Household ${nice(s.key)} was ${nice(s.direction)} than its own reference on ${plural(s.days.length, "eligible day")}.` : cap(c?.status || "No change"))}</h2>
    <div class="p-spark" role="img" aria-label="Daily ${esc(nice(m.request.construct))}: ${esc(m.summaries.map(x => x.values?.count ?? "missing").join(", "))}">${ref ? `<i class="p-spark__band" style="bottom:${ref.low / max * 100}%;height:${(ref.high - ref.low) / max * 100}%"></i>` : ""}${m.summaries.map(x => `<b class="${dep.has(logicalOf(x.id)) ? "dep" : x.eligible ? "" : "inel"}" style="height:${typeof x.values?.count === "number" ? x.values.count / max * 100 : 100}%" title="${esc(fmtDay(x.window?.[0]))}: ${esc(x.values?.count ?? "missing")}"></b>`).join("")}</div>
    <div class="p-grid3"><div class="p-card"><p class="eyebrow">Historical context</p><h3>${ref ? `${ref.low}–${ref.high} per day` : "No reference"}</h3><small>The preserved reference baseline (${esc(plural(m.reference?.support_days || 0, "day"))}). The new pattern is never silently adopted as normal.</small></div>
      <div class="p-card"><p class="eyebrow">Coverage</p><h3>${esc(plural((audit.channels || []).length, "sensor"))}</h3><small>${esc((audit.channels || []).map(ch => `${nice(idParts(ch.channel_id).key)}: ${(ch.gap_classes || []).map(nice).join(", ") || "no gap"}`).join(" · "))}</small></div>
      <div class="p-card"><p class="eyebrow">Unknown</p><h3>Why it changed</h3><small>Cause: ${esc(nice(c?.cause))}. Sensor records alone cannot say who moved, or why.</small></div></div>
    <p class="p-note">Authoritative record · live engine · synthetic household.</p>${nav("Compare explanations", true, `<button type="button" class="button outline small" data-open-receipt-id="${esc(c?.id || "")}">Why this change?</button>`)}</article>`, t);
}

async function step2(t) {
  const h = (await hypotheses(t)).data;
  paint($("#gd-body"), `<article class="p-guide-step"><p class="eyebrow">Step 2 · Competing explanations and what is missing</p><h2>Six explanations stay open. None is established.</h2>
    <div class="p-grid3">${h.hypotheses.map(x => `<div class="p-card" data-gfamily="${esc(x.family)}"><p class="eyebrow">${esc(x.family)} · ${esc(nice(x.applicability))}</p><h3>${esc(familyName(x.family, x.family_key))}</h3><p>${statusChip("presence", x.presence_status)}${statusChip("relationship", x.relationship_status)}</p><small>Missing: ${esc(x.gaps?.[0]?.requirement || "nothing addressable")}</small></div>`).join("")}</div>
    <p class="p-note">Statuses are the engine's. Absence of evidence is never read as evidence of absence.</p>${nav("Choose evidence", true)}</article>`, t);
}

async function step3(t) {
  const h = (await hypotheses(t)).data, rec = h.recommendation;
  const inSession = id => app.session.actors.some(a => a.actor_id === id && a.scopes.includes(app.scope));
  const offer = (rec?.candidates || []).filter(c => c.eligibility === "executable_now" && ["verify_device_coverage", "verify_device_placement"].includes(c.kind) && inSession(c.actor));
  const others = (rec?.candidates || []).filter(c => !offer.includes(c));
  paint($("#gd-body"), `<article class="p-guide-step"><p class="eyebrow">Step 3 · Select the evidence that can separate explanations</p><h2>The engine recommends ${esc(plural(rec?.recommended?.length || 0, "request"))}.</h2>
    ${offer.length ? `<form class="p-guide-choice" id="gd-choice">${offer.map((c, i) => `<label class="p-choice"><input type="radio" name="cand" value="${esc(c.kind)}|${esc(c.actor)}"${i === 0 || (G.candidate?.kind === c.kind && G.candidate?.actor === c.actor) ? " checked" : ""}><span><strong>${esc(cap(c.kind))} by ${esc(c.actor)}</strong><small>Distinguishes ${esc(c.distinguishes.join(", "))} · ${esc(c.establishes === "tests_relationship" ? "tests whether it explains the change" : nice(c.establishes))} · cannot establish ${esc(c.cannot_establish)}</small></span></label>`).join("")}
      <fieldset><legend>What will the installer find?</legend>${[["coverage_impaired", "Coverage was impaired on those days"], ["coverage_confirmed", "Coverage was complete"], ["coverage_inconclusive", "Could not tell"]].map(([v, l]) => `<label class="p-toggle"><input type="radio" name="finding" value="${v}"${v === G.finding ? " checked" : ""}> ${esc(l)}</label>`).join("")}<small>You choose the synthetic finding; the engine decides what it means.</small></fieldset></form>`
      : empty("No recommended request can be completed by the actors in this synthetic session.")}
    <details class="p-raw"><summary>Why the other ${others.length} candidates are not offered here</summary><ul class="p-list">${others.map(c => `<li>${esc(cap(c.kind))}${c.actor ? ` · ${esc(c.actor)}` : ""} — ${esc(c.eligibility !== "executable_now" ? nice(c.eligibility) + (rec.selection?.excluded?.find(e => e.kind === c.kind)?.reason ? ": " + nice(rec.selection.excluded.find(e => e.kind === c.kind).reason) : "") : !inSession(c.actor) ? "its actor is not part of this synthetic session" : "answered by a person's report; available in the Investigation workspace")}</li>`).join("")}</ul></details>
    ${nav("Acquire this evidence", offer.length)}</article>`, t);
  $("#gd-body [data-gnext]")?.addEventListener("click", ev => { const fd = new FormData($("#gd-choice")); const [kind, actor] = String(fd.get("cand")).split("|"); G.candidate = {kind, actor, family: offer.find(c => c.kind === kind)?.distinguishes?.[0]}; G.finding = fd.get("finding"); G.requestKey = null; G.evidenceId = null; G.accepted = false; G.fulfilled = false; G.before = null; G.done[4] = false; }, {capture: true});
}

async function step4(t) {
  const c = G.candidate, req = requester();
  const h = (await hypotheses(t).catch(() => null))?.data;
  if (h && !G.before) G.before = h.hypotheses.find(x => x.family === c.family)?.id;
  const stage = !G.requestKey ? 0 : !G.accepted ? 1 : !G.evidenceId ? 2 : !G.fulfilled ? 3 : 4;
  const row = (n, who, what) => `<li class="${stage > n ? "is-done" : stage === n ? "is-current" : ""}"><strong>${esc(who)}</strong> ${esc(what)}${stage === n ? ` <button type="button" class="button dark small" data-gact="${n}">Do it as ${esc(who)}</button>` : stage > n ? " ✓" : ""}<div class="p-out" data-gout="${n}"></div></li>`;
  paint($("#gd-body"), `<article class="p-guide-step"><p class="eyebrow">Step 4 · Acquire the evidence through the real request lifecycle</p><h2>${esc(cap(c.kind))}</h2>
    <p>Each step is a journalled command, sent as the synthetic person the engine authorises for it. You are now acting as <strong>${esc(app.actor.label)}</strong>.</p>
    <ol class="p-guide-tasks">${row(0, req?.actor_id || "requester", "asks for the evidence")}${row(1, c.actor, "accepts the request")}${row(2, c.actor, `records the verification (${nice(G.finding)})`)}${row(3, c.actor, "fulfils the request with that record")}</ol>
    ${stage === 4 ? `<p class="p-note">Done. The engine now revises everything that depended on the old evidence.</p>` : ""}${nav("See the revision", stage === 4)}</article>`, t);
  $("#gd-body [data-gact]")?.addEventListener("click", ev => busy(ev.currentTarget, async () => {
    const n = Number(ev.currentTarget.dataset.gact), who = n === 0 ? req.actor_id : c.actor;
    if (app.actor.actor_id !== who) await app.switchActor(who);
    const t2 = ticket(), at = R.nextTime(clock()); advanceClock(at);
    try {
      let cmd;
      if (n === 0) {
        const hh = (await hypotheses(t2)).data, key = R.uniqueKey("guide");
        cmd = await command("evidence_request_command", {record: R.evidenceRequestEvent(app.scope, {requestKey: key, event: "request", actor: who, at, recommendation_id: [hh.recommendation.id], candidate_kind: c.kind, change_key: logicalOf(hh.recommendation.change_id), family: c.family, candidate_actor: c.actor})}, t2);
        if (!cmd.error) { G.requestKey = key; const [m, au] = await Promise.all([memory(t2), selfAudit(t2).then(e => e.data)]); G.window = m.change.window; G.channel = (au.channels || []).find(x => (m.request.spaces || []).includes(x.space)); }
      } else if (n === 1) { cmd = await command("evidence_request_command", {record: R.evidenceRequestEvent(app.scope, {requestKey: G.requestKey, event: "accept", actor: who, at})}, t2); if (!cmd.error) G.accepted = true; }
      else if (n === 2) {
        const ch = G.channel, [from, to] = G.window;
        const rec = c.kind === "verify_device_coverage" ? R.coverageVerification(app.scope, {channel: idParts(ch.channel_id).key, space: ch.space, finding: G.finding, verifier: who, from, to, at})
          : R.placementVerification(app.scope, {placement: idParts(ch.placement.id).key, channel: idParts(ch.channel_id).key, space: ch.space, verifier: who, from, at});
        cmd = await command("verification_command", {record: rec}, t2); if (!cmd.error) G.evidenceId = cmd.node_id;
      } else { cmd = await command("evidence_request_command", {record: R.evidenceRequestEvent(app.scope, {requestKey: G.requestKey, event: "fulfil", actor: who, at, evidence_ids: [G.evidenceId]})}, t2); if (!cmd.error) G.fulfilled = true; }
      invalidate(); await load();
      paint($(`#gd-body [data-gout="${n}"]`), commandResult(cmd), ticket());
    } catch (e) { paint($(`#gd-body [data-gout="${n}"]`), problem(e, "Command"), ticket()); }
  }));
}

async function step5(t) {
  const inv = investigator(); if (inv && app.actor.actor_id !== inv.actor_id) { await app.switchActor(inv.actor_id); t = ticket(); }
  const h = (await hypotheses(t)).data, after = h.hypotheses.find(x => x.family === G.candidate.family);
  G.after = after?.id;
  let cmp = "";
  if (G.before && after && G.before !== after.id) { try { cmp = compareHTML((await post("graph_revision_compare", {version_a: G.before, version_b: after.id}, t)).data); } catch (e) { cmp = problem(e, "Revision compare"); } }
  paint($("#gd-body"), `<article class="p-guide-step"><p class="eyebrow">Step 5 · An actual revision of the affected conclusion</p><h2>${esc(familyName(after?.family, after?.family_key))}: ${G.before !== after?.id ? `revised to version ${esc(after?.version)}` : "not revised"}</h2>
    ${statusStrip({source: "live", mode: "actual", freshness: after?.freshness})}${after?.freshness === "pending_revision" ? `<p class="p-note p-note--warn">The revision is still pending; values are withheld until it completes.</p>` : ""}
    ${cmp || `<p class="p-note">The engine did not create a new version of this explanation. That is its result, not an error.</p>`}
    <p class="p-muted">The previous version remains readable as history. The recommendation is now version ${esc(h.recommendation?.version ?? "—")}.</p>${nav("Trace why", true)}</article>`, t);
}

async function step6(t) {
  const id = G.after || G.before;
  paint($("#gd-body"), `<article class="p-guide-step"><p class="eyebrow">Step 6 · Trace why the system now says this</p><h2>Open the evidence trail of the revised judgement.</h2>
    <p>The explanation lists the observations, the supporting and contradicting evidence, the historical baseline, coverage limits, scientific references, what depends on it, its revisions and what remains uncertain, all from TRACE.</p>
    <div class="p-actions"><button type="button" class="button dark small" data-open-receipt-id="${esc(id)}">Explain this judgement</button><button type="button" class="button outline small" id="gd-graph">Explore the evidence graph</button>${G.evidenceId ? `<button type="button" class="button outline small" id="gd-graph-ev">Graph from the new verification</button>` : ""}</div>${nav("Explore a What-if", true)}</article>`, t);
  $("#gd-graph").addEventListener("click", () => openGraph(id));
  $("#gd-graph-ev")?.addEventListener("click", () => openGraph(G.evidenceId, "dependants"));
}

async function step7(t) {
  const key = G.evidenceId ? idParts(G.evidenceId).key : null;
  const options = [key && ["without", `What if the new ${nice(idParts(G.evidenceId).type)} had never been recorded?`, {kind: "scoped_removal", params: {keys: [[idParts(G.evidenceId).type, key]]}}],
    G.channel && ["sensor", `What if the ${nice(idParts(G.channel.channel_id).key)} sensor were removed entirely?`, {kind: "source_ablation", params: {channel_key: idParts(G.channel.channel_id).key}}],
    ["memory", "What did the system know halfway through the journal? (historical memory)", {kind: "horizon_replay", params: {seq: Math.max(1, Math.round(((await hypotheses(t)).data.recommendation?.knowledge_seq || 100) / 2))}}]].filter(Boolean);
  paint($("#gd-body"), `<article class="p-guide-step"><p class="eyebrow">Step 7 · A What-if that cannot alter history</p><h2>How does connected context change the result?</h2>
    <p>Each comparison runs the same engines on an isolated branch and compares it with the authoritative record. The household record, journal, queue and notifications are checked unchanged.</p>
    <div class="p-guide-options">${options.map(([k, l]) => `<button type="button" class="button outline small" data-gwhatif="${k}">${esc(l)}</button>`).join("")}</div><div id="gd-whatif"></div>${nav("", false)}</article>`, t);
  document.querySelectorAll("[data-gwhatif]").forEach(b => b.addEventListener("click", () => busy(b, async () => {
    const op = options.find(o => o[0] === b.dataset.gwhatif)[2], t2 = ticket();
    paint($("#gd-whatif"), loading("Running an isolated branch (typically 20–40 s)…"), t2);
    try {
      const env = await post("what_if", {operation: op}, t2), d = env.data;
      const fam = Object.entries(d.comparison?.changed || {}).find(([k]) => k.startsWith("Hypothesis|") && G.after && logicalOf(G.after) === k.split("|")[1]);
      const headline = fam ? `In this branch, ${familyName(G.candidate.family)} would be ${nice(fam[1].presence_status?.hypothetical ?? "different")} instead of ${nice(fam[1].presence_status?.actual ?? "its current status")}.` : d.result_kind === "reconstructed_replay" ? "A reconstruction of what was known at that journal position." : "The engine reports no change to this explanation in the branch.";
      paint($("#gd-whatif"), `<p class="p-lede" data-gheadline>${esc(headline)}</p>${report(env, op)}`, t2);
    } catch (e) { paint($("#gd-whatif"), problem(e, "What-if"), t2); }
  })));
}

export async function load() {
  rail();
  const t = ticket();
  paint($("#gd-body"), loading(), t);
  try { if (G.step <= 3) await ensureReader(); await [step1, step2, step3, step4, step5, step6, step7][G.step - 1](ticket()); rail(); wireNav(ticket());
    const h = $("#gd-body h2"); if (h && !document.activeElement?.closest?.("#gd-body .p-guide-tasks")) { h.tabIndex = -1; h.focus({preventScroll: true}); } }
  catch (e) { paint($("#gd-body"), problem(e, "Guided investigation"), ticket()); }
}
