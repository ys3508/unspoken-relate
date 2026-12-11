// Researcher workspace: scientific knowledge and reasoning, self-audit, capability planning,
// historical and comparable episodes, label provenance and Home Replay.
import {app, ticket, paint, read, post, command} from "./app.js";
import {esc, nice, fmtDay, fmtTime, idParts, shortId, logicalOf, familyName, plural} from "./format.js";
import {loading, problem, chip, dl, idChip, statusStrip, rawDetails, busy, commandResult, empty, graphLink} from "./ui.js";
import {memory, hypotheses, care, selfAudit, clock, advanceClock, invalidate} from "./model.js";
import {scienceAdoption, nextTime} from "./records.js";
import {report} from "./whatif-view.js";

const $ = (s, r = document) => r.querySelector(s);
const TABS = [["science", "Scientific knowledge", "science_graph"], ["reasoning", "Scientific reasoning", "science_reasoning"], ["audit", "Self-audit", "self_audit"],
  ["planning", "Sensor planning", "capability_planning"], ["episodes", "History & episodes", "episodes"], ["labels", "Label provenance", "label_audit"], ["replay", "Home Replay", "replay"]];
let tab = "science";

export function mount(route) {
  const grid = route.querySelector(".research-grid");
  grid.insertAdjacentHTML("beforebegin", `<section class="p-live p-research" data-live-view="research" data-capability="research">
    <div class="p-tabs p-tabs--wide" role="tablist" aria-label="Research tools">${TABS.map(([k, l, cap]) => `<button type="button" role="tab" id="rt-${k}" aria-controls="rp-${k}" aria-selected="${k === tab}" data-rtab="${k}" data-capability="${cap}">${esc(l)}</button>`).join("")}</div>
    ${TABS.map(([k]) => `<div class="p-tabpanel" role="tabpanel" id="rp-${k}" aria-labelledby="rt-${k}" ${k === tab ? "" : "hidden"}></div>`).join("")}</section>`);
  grid.insertAdjacentHTML("beforebegin", `<p class="eyebrow p-grid-label">Original research and public record</p>`);
  route.querySelectorAll("[data-rtab]").forEach(b => b.addEventListener("click", () => { tab = b.dataset.rtab; route.querySelectorAll("[data-rtab]").forEach(x => x.setAttribute("aria-selected", String(x === b))); route.querySelectorAll(".p-tabpanel").forEach(p => p.hidden = p.id !== `rp-${tab}`); load(); }));
  route.querySelector('[role="tablist"]').addEventListener("keydown", ev => {
    if (!["ArrowRight", "ArrowLeft"].includes(ev.key)) return; const bs = [...route.querySelectorAll("[data-rtab]")], i = bs.indexOf(document.activeElement);
    if (i < 0) return; const n = bs[(i + (ev.key === "ArrowRight" ? 1 : bs.length - 1)) % bs.length]; n.focus(); n.click();
  });
}

/** Standing of a scientific boundary, taken only from the engine's own fields (`retracted`,
 *  `enforced`, `applicability`, `boundary_kind`). A retracted boundary is history, never a restriction. */
export function boundaryStanding(b) {
  if (b.retracted) return {key: "retracted", tone: "", label: "Retracted · historical reference only, not an active restriction"};
  if (b.enforced) return {key: "enforced", tone: "warn", label: "Enforced now for this household's sensing"};
  if (b.boundary_kind === "product_constraint") return {key: "not_applicable", tone: "", label: b.applicability === "undetermined" ? "Applicability undetermined" : "Not applicable to this household's sensing"};
  return {key: "context", tone: "info", label: "Context · cited, not enforced"};
}
let householdModality = null;
async function modality(t) {
  if (householdModality?.epoch === app.epoch) return householdModality.value;
  const e = await read("science_applicability", {scenario: "S9"}, t);
  householdModality = {epoch: app.epoch, value: e.data.modalities?.[0] || null};
  return householdModality.value;
}
const reviewTone = s => /APPROVED/.test(s) ? "ok" : /UNREVIEWED|IMPORTED/.test(s) ? "warn" : /RETRACT|SUPERSEDED/.test(s) ? "stop" : "";
function scienceItem(x) {
  const synthetic = /synthetic/i.test(`${x.source_grade_raw || ""} ${x.text || ""} ${x.id}`);
  return `<article class="p-card p-science" data-science="${esc(x.id)}"><p class="eyebrow">${esc(x.label)} · ${esc(x.scenario_key || "")}${x.layer ? " · " + esc(nice(x.layer)) : ""}</p><h3>${esc(x.text || x.id)}</h3>
    <p>${chip(nice(x.review_status), reviewTone(x.review_status))}${synthetic ? chip("synthetic fixture — not genuine scientific review", "stop") : ""}${x.kind === "boundary" ? (st => `<span class="p-chip p-chip--${st.tone || "plain"}" data-boundary-standing="${st.key}">${esc(st.label)}</span>`)(boundaryStanding(x)) : ""}</p>
    ${dl([x.evidence_direction && ["Evidence direction", esc(nice(x.evidence_direction))], x.reviewed_strength && ["Reviewed strength", esc(nice(x.reviewed_strength))], x.source_grade_raw && ["Source grade", esc(x.source_grade_raw)],
      x.measurement_boundary && ["Measurement boundary", esc(nice(x.measurement_boundary))], x.boundary_kind && ["Boundary kind", esc(nice(x.boundary_kind))], x.prohibited_promotions && ["Prohibits", esc(x.prohibited_promotions.map(nice).join(", "))],
      x.policy_eligible !== undefined && ["Policy eligible", x.policy_eligible ? "yes" : "no"], x.eligible_uses && ["Eligible uses", esc(x.eligible_uses.map(nice).join(", "))], x.category && ["Category", esc(nice(x.category))], ["Version", esc(x.version)]])}
    <button type="button" class="text-button" data-explain="${esc(x.id)}">Scientific context <span>→</span></button><div class="p-out"></div></article>`;
}

async function science(t) {
  const host = $("#rp-science");
  paint(host, `<form class="p-inline-form" id="sci-form"><label>Scenario <select name="scenario" id="sci-scenario"></select></label><label>Query <select name="query">${["claims", "boundaries", "candidate_explanations", "evidence_candidates"].map(q => `<option value="${q}">${esc(nice(q))}</option>`).join("")}</select></label><label class="p-check"><input type="checkbox" name="include_unreviewed"> include unreviewed</label><button class="button dark small" type="submit">Browse</button></form><div id="sci-release"></div><div id="sci-out" class="p-grid3"></div>`, t);
  try {
    const all = await read("science_registry", {query: "boundaries"}, t);
    const scen = [...new Set((all.data.result || []).map(b => b.scenario_key).filter(Boolean))].sort();
    paint($("#sci-scenario"), scen.map(s => `<option${s === "S9" ? " selected" : ""}>${esc(s)}</option>`).join(""), t);
    const rel = all.data.release || {};
    paint($("#sci-release"), `<p class="p-note">Release-pinned registry <strong>${esc(rel.release)}</strong> · hash <code>${esc((rel.registry_hash || "").slice(0, 16))}…</code>. Registry content is synthetic fixtures; thresholds are provisional development settings, not clinical standards.</p>`, t);
  } catch (e) { return paint($("#sci-out"), problem(e, "Science registry"), t); }
  const go = async () => {
    const fd = new FormData($("#sci-form")); paint($("#sci-out"), loading(), t);
    try {
      const q = fd.get("query"), mod = q === "boundaries" ? await modality(t).catch(() => null) : null;
      const env = await read("science_registry", {query: q, scenario: fd.get("scenario"), ...(mod ? {modality: mod} : {}), ...(fd.get("include_unreviewed") ? {include_unreviewed: "1"} : {})}, t);
      if (q === "boundaries") paint($("#sci-release"), `<p class="p-note">Boundaries are evaluated against this household's sensing (${esc(mod || "modality unknown")}), as the engine reports it. A retracted boundary stays visible as history and restricts nothing.</p>`, t);
      const items = Array.isArray(env.data.result) ? env.data.result : [env.data.result];
      paint($("#sci-out"), items.length ? items.map(scienceItem).join("") : empty("Nothing returned for this scenario."), t);
      $("#sci-out").querySelectorAll("[data-explain]").forEach(b => b.addEventListener("click", async () => {
        const out = b.nextElementSibling; paint(out, loading(), t);
        try { const e2 = await read("science_registry", {query: "explain", object_id: b.dataset.explain}, t); paint(out, `<pre class="p-pre">${esc(JSON.stringify(e2.data.result, null, 2))}</pre>`, t); } catch (e) { paint(out, problem(e, "Explain"), t); }
      }));
    } catch (e) { paint($("#sci-out"), problem(e, "Science registry"), t); }
  };
  $("#sci-form").addEventListener("submit", ev => { ev.preventDefault(); go(); }); go();
}

async function reasoning(t) {
  const host = $("#rp-reasoning");
  paint(host, loading(), t);
  let promotions = [], scen = [];
  try { const b = await read("science_registry", {query: "boundaries"}, t); promotions = [...new Set(b.data.result.flatMap(x => x.prohibited_promotions || []))]; scen = [...new Set(b.data.result.map(x => x.scenario_key))].sort(); } catch (e) { return paint(host, problem(e, "Science"), t); }
  const sr = app.scienceRelease || app.version?.data?.science_release || {};   // the session's own release
  paint(host, `<div class="p-grid3">
    <article class="p-card"><p class="eyebrow">Applicability</p><h3>Does a scenario apply to this household's actual sensing?</h3><form class="p-stack" id="app-form"><label>Scenario <select name="scenario">${scen.map(s => `<option>${esc(s)}</option>`).join("")}</select></label><label>Property <select name="property"><option>presence</option><option>activity</option><option>synthetic_help_signal</option></select></label><button class="button dark small">Check</button></form><div class="p-out" id="app-out"></div></article>
    <article class="p-card"><p class="eyebrow">Inference check</p><h3>May the system claim this from its sensing?</h3><form class="p-stack" id="inf-form"><label>Claim <input name="promotion" list="inf-list" value="${esc(promotions[0] || "diagnosis")}"><datalist id="inf-list">${promotions.map(p => `<option>${esc(p)}</option>`).join("")}</datalist></label><label>Property <select name="property"><option>presence</option><option>activity</option></select></label><button class="button dark small">Check</button></form><div class="p-out" id="inf-out"></div></article>
    <article class="p-card"><p class="eyebrow">Scientific adoption</p><h3>Adopt the pinned release for this household</h3><p>Release ${esc(sr.release || "—")} · <code>${esc((sr.registry_hash || "").slice(0, 12))}…</code>. Needs an <code>adopt_science_release</code> grant; adoption is a journalled, governed command.</p><button type="button" class="button outline small" id="adopt">Adopt as ${esc(app.actor?.actor_id || "")}</button><div class="p-out" id="adopt-out"></div></article></div>
    <p class="p-note">Science can narrow, exclude or restore candidate explanations; it never enables or promotes a claim (owner ruling, narrow-only). Scientific context is never counted as household evidence.</p>`, t);
  $("#app-form").addEventListener("submit", async ev => { ev.preventDefault(); const fd = new FormData(ev.target); paint($("#app-out"), loading(), t);
    try { const e = await read("science_applicability", {scenario: fd.get("scenario"), property: fd.get("property")}, t), d = e.data; paint($("#app-out"), dl([["Result", `<strong>${esc(nice(d.result?.[0]))}</strong>`], ["Reason", esc(nice(d.result?.[1]))], ["Household modalities", esc((d.modalities || []).join(", "))]]), t); } catch (e) { paint($("#app-out"), problem(e, "Applicability"), t); } });
  $("#inf-form").addEventListener("submit", async ev => { ev.preventDefault(); const fd = new FormData(ev.target); paint($("#inf-out"), loading(), t);
    try { const e = await read("inference_check", {promotion: fd.get("promotion"), property: fd.get("property")}, t), r = e.data.result; paint($("#inf-out"), `<p class="p-verdict ${r.allowed ? "ok" : "stop"}">${r.allowed ? "Allowed" : "Not allowed"}</p>${dl([["Reason", esc(nice(r.reason))], ["Boundaries", (r.boundaries || []).map(idChip).join(" ") || "—"]])}`, t); } catch (e) { paint($("#inf-out"), problem(e, "Inference check"), t); } });
  $("#adopt").addEventListener("click", ev => busy(ev.currentTarget, async () => {
    const at = nextTime(clock()); advanceClock(at);
    try { const cmd = await command("science_adoption", {record: scienceAdoption(app.scope, {release: sr.release, hash: sr.registry_hash, by: app.actor.actor_id, at})}, t); paint($("#adopt-out"), commandResult(cmd), t); } catch (e) { paint($("#adopt-out"), problem(e, "Adoption"), t); }
  }));
}

async function audit(t) {
  const host = $("#rp-audit"); paint(host, loading(), t);
  try {
    const env = await selfAudit(t), d = env.data;
    paint(host, `<p class="p-lede">${esc(d.statement)} · rule ${esc(d.rule)} · cut-off ${esc(fmtTime(d.cutoff))}</p>
      <div class="p-grid2"><article class="p-card"><p class="eyebrow">Gap counts</p><table class="u-table"><tbody>${Object.entries(d.gap_counts || {}).map(([k, v]) => `<tr class="${v ? "is-changed" : ""}"><td>${esc(nice(k))}</td><td>${v}</td></tr>`).join("")}</tbody></table></article>
      <article class="p-card"><p class="eyebrow">Gaps</p><ul class="p-list">${(d.gaps || []).map(g => `<li>${chip(g.kind, g.kind === "epistemic" ? "warn" : "info")} <strong>${esc(nice(g.class))}</strong> ${g.channel_id ? idChip(g.channel_id) : ""}${g.promotions ? `<small>cannot establish: ${esc(g.promotions.map(nice).join(", "))}</small>` : ""}</li>`).join("")}</ul></article></div>
      <div class="p-grid2"><article class="p-card"><p class="eyebrow">Sensing questions</p><ul class="p-list">${(d.sensing_questions || []).map(q => `<li><strong>${esc(nice(q.needs_property))} in ${esc(nice(q.needs_space))}</strong> ${chip(q.addressable ? "addressable" : "not addressable", q.addressable ? "ok" : "")}<small>from ${esc(nice(q.from_gap))}</small></li>`).join("")}</ul><a class="text-button" href="#research" data-goto-tab="planning">Plan a sensor for these →</a></article>
      <article class="p-card"><p class="eyebrow">Unsupported claims</p><ul class="p-list">${(d.unsupported_claims?.by_scientific_boundary || []).map(b => `<li><strong>${esc(b.prohibited_promotions.map(nice).join(", "))}</strong><small>${esc(nice(b.measurement_boundary))} · ${esc(b.modality)} · ${esc(b.property)}</small></li>`).join("")}${(d.unsupported_claims?.by_hypothesis_gap || []).map(g => `<li>${esc(JSON.stringify(g))}</li>`).join("")}</ul></article></div>
      <article class="p-card"><p class="eyebrow">Observable now</p>${dl(Object.entries(d.observable || {}).map(([p, sp]) => [nice(p), esc(sp.map(nice).join(", "))]))}</article>${rawDetails(env)}`, t);
    host.querySelector("[data-goto-tab]")?.addEventListener("click", ev => { ev.preventDefault(); document.querySelector('[data-rtab="planning"]').click(); });
  } catch (e) { paint(host, problem(e, "Self-audit"), t); }
}

async function planning(t) {
  const host = $("#rp-planning");
  let audit; try { audit = (await selfAudit(t)).data; } catch (e) { return paint(host, problem(e, "Self-audit"), t); }
  const row = (i, q) => `<fieldset class="p-sensor-row" data-row="${i}"><legend>Candidate ${i + 1}</legend><label>Name <input name="id" value="${esc(q ? `${q.needs_space}-${q.needs_property}`.replace(/_/g, "-") : `sensor-${i + 1}`)}"></label>
    <label>Modality <select name="modality">${["motion", "contact", "power", "synthetic_help_signal"].map(m => `<option${q && m === (q.needs_property === "presence" ? "motion" : q.needs_property) ? " selected" : ""}>${m}</option>`).join("")}</select></label>
    <label>Detects <select name="property">${["presence", "synthetic_help_signal"].map(p => `<option${q?.needs_property === p ? " selected" : ""}>${p}</option>`).join("")}</select></label><label>Spaces <input name="spaces" value="${esc(q?.needs_space || "")}"></label>
    ${["feasibility", "privacy_intrusion", "cost_band", "evidence_quality"].map(k => `<label>${esc(nice(k))} <select name="${k}">${["unknown", "low", "medium", "high"].map(v => `<option${v === (k === "feasibility" ? "high" : k === "evidence_quality" ? "unknown" : "low") ? " selected" : ""}>${v}</option>`).join("")}</select></label>`).join("")}</fieldset>`;
  const qs = audit.sensing_questions || [];
  paint(host, `<p class="p-lede">Candidates are hypothetical. Planning reports a Pareto frontier of trade-offs, never a weighted ranking, and unknown dimensions are not compared.</p>
    <form id="plan-form">${(qs.length ? qs : [null]).map((q, i) => row(i, q)).join("")}<div class="p-actions"><button type="button" class="button outline small" id="plan-add">Add candidate</button><button class="button dark small">Plan</button></div></form><div id="plan-out"></div>`, t);
  $("#plan-add").addEventListener("click", () => { const n = $("#plan-form").querySelectorAll(".p-sensor-row").length; $("#plan-form .p-actions").insertAdjacentHTML("beforebegin", row(n, null)); });
  $("#plan-form").addEventListener("submit", async ev => {
    ev.preventDefault();
    const candidates = [...$("#plan-form").querySelectorAll(".p-sensor-row")].map(r => { const v = n => r.querySelector(`[name="${n}"]`).value;
      return {id: v("id"), modality: v("modality"), property: v("property"), spaces: v("spaces").split(",").map(s => s.trim()).filter(Boolean), feasibility: v("feasibility"), privacy_intrusion: v("privacy_intrusion"), cost_band: v("cost_band"), evidence_quality: v("evidence_quality")}; });
    paint($("#plan-out"), loading(), t);
    try {
      const env = await post("capability_plan", {candidates, cutoff: clock()}, t), p = env.data.plan;
      paint($("#plan-out"), `<p class="p-note">${esc(p.statement)} · ${esc(env.data.statement)}</p><table class="u-table" data-plan><thead><tr><th scope="col">Candidate</th><th scope="col">On frontier</th><th scope="col">Dominated by</th><th scope="col">Unknown dimensions</th><th scope="col">Unresolved coverage</th>${p.dimensions.filter(d => d !== "unresolved_coverage").map(d => `<th scope="col">${esc(nice(d))}</th>`).join("")}</tr></thead>
        <tbody>${p.candidates.map(c => `<tr><td><strong>${esc(c.id)}</strong><small>${esc(c.modality)} · ${esc(c.spaces.join(", "))}</small></td><td>${p.frontier.includes(c.id) ? chip("frontier", "ok") : "—"}</td><td>${esc(c.dominated_by.join(", ") || "—")}</td><td>${esc(c.unknown_dimensions.map(nice).join(", ") || "—")}</td><td>${esc((c.unresolved_coverage || []).join(", ") || "—")}</td>${p.dimensions.filter(d => d !== "unresolved_coverage").map(d => `<td>${esc(c[d])}</td>`).join("")}</tr>`).join("")}</tbody></table>`, t);
    } catch (e) { paint($("#plan-out"), problem(e, "Capability plan"), t); }
  });
}

async function episodes(t) {
  const host = $("#rp-episodes"); paint(host, loading(), t);
  try {
    const m = await memory(t); if (!m.change) return paint(host, empty("No change record."), t);
    const env = await read("comparable_episodes", {change_id: m.change.id}, t), d = env.data;
    paint(host, `<div class="p-grid2"><article class="p-card" data-episodes><p class="eyebrow">Comparable episodes · same household only</p><h3>${esc(nice(d.status))}</h3><p>${esc(d.statement)}</p>
      ${dl([["Current pattern", esc((d.current_pattern || []).map(p => p.map(nice).join(" ")).join("; "))], ["Comparable episodes", esc(d.comparable_episodes?.length || 0)], ["Earlier without change", esc(d.earlier_without_pattern_change?.length || 0)], ["Subject", idChip(d.subject)], ["Knowledge position", esc(d.knowledge_horizon?.knowledge_seq)]])}
      ${(d.comparable_episodes || []).map(e => `<div class="p-seg">${idChip(e.change_id || e.id)} ${esc(JSON.stringify(e.pattern || e).slice(0, 120))}</div>`).join("")}</article>
      <article class="p-card"><p class="eyebrow">Historical retrieval</p><h3>What did the system know then?</h3><form class="p-stack" id="hist-form"><label>As of (record availability time) <input type="datetime-local" name="as_of" value="${esc((m.change.cutoff || "").slice(0, 16))}"></label><button class="button dark small">Retrieve</button></form><div id="hist-out"></div></article></div>`, t);
    $("#hist-form").addEventListener("submit", async ev => {
      ev.preventDefault(); const asOf = new Date(new FormData(ev.target).get("as_of") + "Z").toISOString(); paint($("#hist-out"), loading(), t);
      try {
        const [then, now, careThen] = await Promise.all([hypotheses(t, asOf), hypotheses(t), care(t, asOf).catch(e => ({error: e}))]);
        const byFam = Object.fromEntries((now.data.hypotheses || []).map(x => [x.family, x]));
        paint($("#hist-out"), `${statusStrip({source: "live", mode: "historical"})}<table class="u-table" data-historical><caption>Hypotheses as known at ${esc(fmtTime(asOf))} versus now</caption><thead><tr><th scope="col">Family</th><th scope="col">Then</th><th scope="col">Now</th></tr></thead><tbody>${(then.data.hypotheses || []).map(x => `<tr class="${byFam[x.family]?.version !== x.version ? "is-changed" : ""}"><td>${esc(x.family)} · ${esc(familyName(x.family, x.family_key))}</td><td>v${esc(x.version)} · ${esc(nice(x.presence_status))}</td><td>v${esc(byFam[x.family]?.version)} · ${esc(nice(byFam[x.family]?.presence_status))}</td></tr>`).join("") || `<tr><td colspan="3">Nothing known at that time.</td></tr>`}</tbody></table>
          <p>Care then: ${careThen.error ? problem(careThen.error) : esc(Object.values(careThen.data.cases || {}).map(c => `${nice(c.action_class)} ${nice(c.state)}`).join(", ") || "no case")}</p>`, t);
      } catch (e) { paint($("#hist-out"), problem(e, "Historical read"), t); }
    });
  } catch (e) { paint(host, problem(e, "Comparable episodes"), t); }
}

async function labels(t) {
  const host = $("#rp-labels"); paint(host, loading(), t);
  try {
    const env = await read("label_audit", {}, t), d = env.data;
    paint(host, `<p class="p-lede">Label provenance, readable only by the offline scorer.</p><pre class="p-pre">${esc(JSON.stringify(d, null, 2))}</pre>`, t);
  } catch (e) { paint(host, `${problem(e, "Label audit")}<p class="p-muted">The gateway's label partition admits only the offline scorer. Select “Offline scorer” to read label provenance.</p>`, t); }
}

async function replay(t) {
  const host = $("#rp-replay");
  let maxSeq = 1; try { const h = await hypotheses(t); maxSeq = Math.max(1, ...h.data.hypotheses.map(x => x.knowledge_seq || 0), h.data.recommendation?.knowledge_seq || 0); } catch { /* scrubber still usable */ }
  paint(host, `<div class="p-grid2"><article class="p-card"><p class="eyebrow">V2 Home Replay · reconstructed</p><h3>Replay the household's knowledge to a journal position</h3>
      <form class="p-stack" id="replay-form"><label>Journal position <output id="rp-seq">${Math.round(maxSeq / 2)}</output><input type="range" name="seq" min="1" max="${maxSeq}" value="${Math.round(maxSeq / 2)}" oninput="this.form.querySelector('#rp-seq').value=this.value"></label><button class="button dark small">Replay</button></form>
      <p class="p-muted">Runs the What-if <code>horizon_replay</code> operation in an isolated branch. The result is labelled reconstructed, never actual history.</p></article>
    <article class="p-card"><p class="eyebrow">Original recording replay</p><h3>The sensor record beside the observer record</h3><p>The V1 Home Replay shows a public recording, preserved separately from this synthetic household.</p><a class="button outline small" href="replay.html">Open V1 Home Replay →</a></article></div><div id="replay-out"></div>`, t);
  $("#replay-form").addEventListener("submit", ev => { ev.preventDefault(); const seq = Number(new FormData(ev.target).get("seq")); const b = ev.target.querySelector("button");
    busy(b, async () => { paint($("#replay-out"), loading("Reconstructing the branch (typically 20–30 s)…"), t);
      try { const op = {kind: "horizon_replay", params: {seq}}; const env = await post("what_if", {operation: op}, t); paint($("#replay-out"), report(env, op), t); } catch (e) { paint($("#replay-out"), problem(e, "Replay"), t); } }); });
}

export async function load() {
  const t = ticket();
  ({science, reasoning, audit, planning, episodes, labels, replay})[tab](t);
}
