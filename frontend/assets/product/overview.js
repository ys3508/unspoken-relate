// Household overview and observability: what the home can sense, what changed, what stays unknown.
import {app, ticket, paint, read, command, entryFor} from "./app.js";
import {esc, nice, cap, fmtDay, fmtTime, idParts, plural} from "./format.js";
import {loading, problem, chip, dl, idChip, receiptLink, graphLink, commandResult, busy, statusStrip} from "./ui.js";
import {memory, selfAudit, care, clock} from "./model.js";

const $ = (s, r = document) => r.querySelector(s);

export function mount(route) {
  for (const el of route.children) if (!el.classList.contains("page-intro")) el.hidden = true;
  route.insertAdjacentHTML("beforeend", `
    <section class="home-composition p-live" data-live-view="overview">
      <div class="floorplan-panel">
        <div class="section-heading inline-heading"><div><p class="eyebrow">The home</p><h2>What can be sensed here</h2></div><span class="source-badge engine">Live engine</span></div>
        <div id="ov-floorplan" class="p-floorplan" aria-live="polite"></div>
        <div class="coverage-legend" aria-label="Coverage legend"><span><i class="legend-dot verified"></i>Coverage verified</span><span><i class="legend-dot partial"></i>Impaired</span><span><i class="legend-dot unavailable"></i>Unusable</span><span><i class="legend-dot unknown"></i>Not verified</span><span class="legend-note">Rooms and sensors come from the household's channel records. Coverage is not resident location.</span></div>
      </div>
      <aside class="change-panel" id="ov-change" aria-live="polite"></aside>
    </section>
    <section class="known-unknown p-live" id="ov-known" aria-live="polite"></section>
    <section class="p-live p-band" data-capability="observability">
      <header class="p-band__head"><div><p class="eyebrow">Observability</p><h2>Assessments, coverage and monitoring</h2></div><p>Time-window reads from the engine's observability layer. Technical coverage only: it says nothing about a resident's safety.</p></header>
      <div class="p-grid3" id="ov-obs"></div>
    </section>
    <section class="p-live p-band" id="ov-care-band"><header class="p-band__head"><div><p class="eyebrow">For caregivers</p><h2>What the care policy asks for now</h2></div></header><div id="ov-care"></div></section>
    <section class="p-live p-band" id="ov-privacy-band" hidden><header class="p-band__head"><div><p class="eyebrow">Resident privacy</p><h2>Withdraw consent or erase household data</h2></div><p>Only this household's synthetic resident may send these. They act on this session's household and cannot be undone except by resetting the session.</p></header><div id="ov-privacy"></div></section>`);
}

function sensorClass(ch) {
  const f = ch.coverage_verification?.last_finding;
  if (!ch.usable) return "unavailable";
  return f === "coverage_confirmed" ? "verified" : f === "coverage_impaired" ? "partial" : "unknown";
}

function floorplan(audit, t) {
  const rooms = {};
  for (const ch of audit.channels || []) (rooms[ch.space] ??= []).push(ch);
  const names = Object.keys(rooms).sort();
  const html = `<div class="p-rooms" role="group" aria-label="Spaces declared by this household's channels">${names.map(space => `
    <div class="room p-room"><span class="room-name">${esc(nice(space))}</span>${rooms[space].map(ch => `<button class="sensor ${sensorClass(ch)}" type="button" data-channel="${esc(ch.channel_id)}" aria-label="${esc(nice(idParts(ch.channel_id).key))}, ${esc(nice(ch.modality))}, coverage ${esc(sensorClass(ch) === "unknown" ? "not verified" : sensorClass(ch))}"><i></i>${esc(nice(idParts(ch.channel_id).key))}</button>`).join("")}</div>`).join("")}</div>
    <aside class="space-inspector p-inspector" id="ov-inspector"></aside>`;
  paint($("#ov-floorplan"), html, t);
  const select = id => {
    const ch = audit.channels.find(c => c.channel_id === id); if (!ch) return;
    document.querySelectorAll("#ov-floorplan .sensor").forEach(b => b.classList.toggle("selected", b.dataset.channel === id));
    paint($("#ov-inspector"), `<span>Selected sensor</span><strong>${esc(nice(idParts(ch.channel_id).key))}</strong>
      ${dl([["Space", esc(nice(ch.space))], ["Modality", esc(nice(ch.modality))], ["Property", esc(nice(ch.property))],
        ["Placement", ch.placement?.verified ? "verified" : "not verified"], ["Coverage verification", esc(nice(ch.coverage_verification?.last_finding || "none recorded"))],
        ["Usable", ch.usable ? "yes" : "no"], ["Gaps", esc((ch.gap_classes || []).map(nice).join(", ") || "none")]])}
      <div id="ov-coverage-read" class="p-inline"></div>`, t);
    coverageRead(ch, t);
  };
  document.querySelectorAll("#ov-floorplan .sensor").forEach(b => b.addEventListener("click", () => select(b.dataset.channel)));
  if (audit.channels?.[0]) select(audit.channels.find(c => c.property === "presence")?.channel_id || audit.channels[0].channel_id);
}

async function coverageRead(ch, t) {
  const m = entryFor()?.memory?.[0]; const el = $("#ov-coverage-read");
  const [start, end] = m?.monitor_window || [];
  if (!start) return paint(el, "", t);
  paint(el, loading("Reading technical coverage for the monitoring window…"), t);
  try {
    const env = await read("coverage", {property: ch.property, space: ch.space, start, end, cutoff: m.first_cutoff}, t);
    const d = env.data;
    paint(el, `<p class="eyebrow">Technical coverage · ${esc(fmtDay(start))}–${esc(fmtDay(end))}</p>${(d.segments || []).map(s => `<div class="p-seg p-seg--${esc(s.capability)}"><strong>${esc(nice(s.capability))}</strong><span>${esc(fmtDay(s.start))}–${esc(fmtDay(s.end))} · ${esc(nice(s.completeness))}</span></div>`).join("")}<small>${esc(d.note || "")}</small>`, t);
  } catch (e) { paint(el, problem(e, "Coverage read"), t); }
}

function changePanel(m, t) {
  const c = m.change, ref = m.reference?.intervals?.count, cand = m.candidate?.intervals?.count;
  if (!c) return paint($("#ov-change"), `<p class="eyebrow">Meaningful change</p><h2>No change record returned</h2><p>The engine returned no change record for this memory request.</p>`, t);
  const s = c.sustained?.[0];
  paint($("#ov-change"), `<p class="eyebrow">Meaningful change</p>
    <p class="change-date">${esc(fmtDay(c.window?.[0]))}–${esc(fmtDay(c.window?.[1]))} · ${esc(nice(m.request.attribution))} level · ${esc((m.request.spaces || []).map(nice).join(", "))}</p>
    <h2>${esc(s ? `Recorded ${nice(s.key)} was ${nice(s.direction)} than the preserved reference` : nice(c.status))}</h2>
    <div class="change-compare" aria-label="Reference and recent comparison">
      <div><span>Reference rhythm</span><strong>${ref ? `${ref.low}–${ref.high}` : "—"}</strong><small>${esc(nice(m.request.construct))} / eligible day</small></div>
      <div class="current"><span>Recent eligible days</span><strong>${cand ? esc(cand.median) : "—"}</strong><small>median · ${esc(plural(s?.days?.length || 0, "departure day"))}</small></div>
    </div>
    <div class="plain-warning"><span>!</span><p><strong>Not a health conclusion.</strong><br>Cause: ${esc(nice(c.cause))}. The records do not identify a resident or explain why the pattern changed.</p></div>
    <div class="p-actions"><a class="button dark" href="#investigation">Open investigation <span>→</span></a>${receiptLink(c.id, "Why this change?")}</div>`, t);
  const note = document.querySelector(".overview-intro .understanding-note");
  if (note) paint(note, `<p class="note-label"><span class="pulse-dot"></span> Today’s understanding · ${esc(c.freshness === "current" ? "current" : nice(c.freshness))}</p>
    <p class="note-main" data-current-understanding>${esc(s ? `Household ${nice(s.key)} was ${nice(s.direction)} than its reference on ${plural(s.days.length, "eligible day")}.` : nice(c.status))}</p>
    <p class="note-sub">This is a change in household sensor records. The cause is ${esc(nice(c.cause))}.</p><a class="text-link" href="#investigation">Understand the change <span>→</span></a>`, t);
}

function known(m, audit, t) {
  const c = m.change, bounds = audit.unsupported_claims?.by_scientific_boundary || [];
  const prohibited = [...new Set(bounds.flatMap(b => b.prohibited_promotions || []))];
  paint($("#ov-known"), `<div><p class="eyebrow">What the evidence supports</p><h2>${esc(c ? cap(c.status) : "No change conclusion")}</h2>
      <p>${c ? `${esc(plural(c.sustained?.[0]?.days?.length || 0, "eligible day"))} outside the reference range (${esc(nice(c.comparison))} comparison). Rule ${esc(c.rule_version)}.` : ""}</p>${c ? graphLink(c.id, "Trace the evidence") : ""}</div>
    <div><p class="eyebrow unknown">Still unresolved</p><h2>Why the rhythm changed.</h2>
      <p>${esc(audit.statement || "")}</p>${prohibited.length ? `<p>The adopted science release rules out claiming: ${prohibited.map(p => chip(nice(p), "stop")).join(" ")}</p>` : ""}
      <p class="p-muted">${esc(plural(audit.gaps?.length || 0, "technical or epistemic gap"))} · <a class="text-link dark" href="#research">Open the self-audit →</a></p></div>`, t);
}

async function observability(t) {
  const host = $("#ov-obs"), e = entryFor(); if (!e) return paint(host, problem({error: {code: "no_entry_point"}, message: "No entry points for this household"}), t);
  const m = e.memory[0], o = e.observation[0];
  const cards = [
    ["observation_assessment", "Observation assessment", o && {property: o.property, space: o.space, start: o.window[0], end: o.window[1], cutoff: o.first_cutoff}, o && `${nice(o.predicate)} · ${nice(o.property)} in ${nice(o.space)}`],
    ["monitoring_summary", "Monitoring summary", m && {start: m.monitor_window[0], end: m.monitor_window[1], cutoff: m.first_cutoff}, m && `every channel · ${fmtDay(m.monitor_window[0])}–${fmtDay(m.monitor_window[1])}`],
    ["assessment_history", "Assessment history", m && {property: m.property, space: m.spaces[0], start: m.monitor_window[0], end: m.monitor_window[1], cutoff: m.first_cutoff}, m && `${nice(m.property)} in ${nice(m.spaces[0])}`],
  ];
  paint(host, cards.map(([k, title, , sub]) => `<article class="p-card" data-read="${k}"><p class="eyebrow">${esc(title)}</p><h3>${esc(sub || "No request published")}</h3><div class="p-card__body">${loading()}</div></article>`).join(""), t);
  for (const [k, , params] of cards) {
    const body = host.querySelector(`[data-read="${k}"] .p-card__body`);
    if (!params) { paint(body, problem({error: {code: "no_entry_point"}, message: "No request published"}), t); continue; }
    try {
      const env = await read(k, params, t), d = env.data;
      if (k === "observation_assessment") paint(body, `${statusStrip({source: "live", mode: "actual", freshness: d.freshness, knowledge: d.status})}${dl([["Result", esc(nice(d.result))], ["Capability", esc(nice(d.capability))], ["Completeness", esc(nice(d.aggregate_completeness))], ["Uncertainty", esc((d.uncertainty_reasons || []).map(nice).join(", ") || "none")]])}${receiptLink(d.id)}`, t);
      else if (k === "monitoring_summary") paint(body, (d || []).map(x => `<div class="p-seg p-seg--${esc(x.segments?.[0]?.capability)}"><strong>${esc(nice(x.spatial_scope))} · ${esc(nice(x.property))}</strong><span>${esc((x.segments || []).map(s => `${nice(s.capability)} ${fmtDay(s.start)}–${fmtDay(s.end)}`).join("; "))} · ${esc(nice(x.aggregate_completeness))}</span></div>`).join("") || "<p>No channels returned.</p>", t);
      else paint(body, (d || []).length ? `<ol class="p-timeline">${d.map(v => `<li>${esc(fmtTime(v.known_by))} · ${esc(nice(v.status))} · v${esc(v.version)}</li>`).join("")}</ol>` : "<p>No earlier versions returned.</p>", t);
    } catch (err) { paint(body, problem(err, "Engine read"), t); }
  }
}

async function careSummary(t) {
  const el = $("#ov-care");
  try {
    const env = await care(t), d = env.data, dec = d.decision, cases = Object.values(d.cases || {});
    paint(el, `<div class="p-grid2"><article class="p-card"><p class="eyebrow">Current care decision</p><h3>${esc(dec ? (dec.action_classes || []).map(nice).join(", ") || "No action" : "No decision returned")}</h3>
      ${dec ? dl([["Abstains because", esc((dec.abstain_reasons || []).map(r => nice(r.split(":")[0])).join(", ") || "—")], ["Placement basis", esc(nice(dec.placement_basis))], ["Policy", esc(dec.policy || cases[0]?.policy || "—")]]) : ""}
      <a class="text-link dark" href="#decision">Open care & revision →</a></article>
      <article class="p-card"><p class="eyebrow">Open cases</p>${cases.length ? `<ul class="p-list">${cases.map(c => `<li><strong>${esc(nice(c.action_class))}</strong> ${chip(nice(c.state), c.state === "OPEN" ? "warn" : "")}<small>${esc((c.obligations || []).map(nice).join(", "))}</small></li>`).join("")}</ul>` : "<p>No case returned.</p>"}</article></div>`, t);
  } catch (e) { paint(el, problem(e, "Care read"), t); }
}

function privacy(t) {
  const band = $("#ov-privacy-band"); band.hidden = app.actor?.role !== "resident";
  if (band.hidden) return;
  paint($("#ov-privacy"), `<div class="p-grid2">${["withdraw_consent", "erasure"].map(k => `<article class="p-card"><h3>${k === "erasure" ? "Erase household data" : "Withdraw consent"}</h3><p>${k === "erasure" ? "Erasure removes the household's records from every read; derived reasoning that rested on them becomes unavailable." : "After withdrawal every read for this household is refused; nothing is shown from memory."}</p><button type="button" class="button outline" data-privacy="${k}">Send ${esc(nice(k))}</button><div class="p-out"></div></article>`).join("")}</div>`, t);
  document.querySelectorAll("[data-privacy]").forEach(b => b.addEventListener("click", () => {
    if (!confirm(`Send ${nice(b.dataset.privacy)} for this household? Only a session reset restores it.`)) return;
    busy(b, async () => { const out = b.nextElementSibling; try { const cmd = await command(b.dataset.privacy, {scope: app.scope}, t); paint(out, commandResult(cmd), t); } catch (e) { paint(out, problem(e, "Privacy command"), t); } });
  }));
}

export async function load() {
  const t = ticket();
  const intro = document.querySelector(".overview-intro .eyebrow");
  if (intro) intro.textContent = `${app.scope ? nice(idParts(app.scope).key) : "Household"} · live engine session · synthetic`;
  ["#ov-floorplan", "#ov-change", "#ov-known", "#ov-care"].forEach(s => paint($(s), loading(), t));
  privacy(t);
  try {
    const [m, audit] = await Promise.all([memory(t), selfAudit(t).then(e => e.data)]);
    floorplan(audit, t); changePanel(m, t); known(m, audit, t);
  } catch (e) { ["#ov-floorplan", "#ov-change", "#ov-known"].forEach(s => paint($(s), problem(e, "Household read"), t)); }
  careSummary(t); observability(t);
}
