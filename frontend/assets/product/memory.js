// Living Memory: daily household summaries against preserved and candidate baselines.
import {app, ticket, paint, command} from "./app.js";
import {esc, nice, fmtDay, fmtTime, logicalOf, idParts, plural} from "./format.js";
import {loading, problem, chip, dl, receiptLink, graphLink, commandResult, busy, statusStrip, rawDetails} from "./ui.js";
import {memory, clock, advanceClock} from "./model.js";
import {baselineApproval, nextTime} from "./records.js";

const $ = (s, r = document) => r.querySelector(s);
let asOf = null;

export function mount(route) {
  for (const el of route.children) if (!el.classList.contains("page-intro")) el.hidden = true;
  route.insertAdjacentHTML("beforeend", `<section class="memory-shell p-live" data-live-view="memory" data-capability="memory">
    <div class="memory-toolbar"><div class="segmented" role="group" aria-label="Memory construct" id="mem-constructs"></div>
      <form class="p-asof" id="mem-asof"><label>Knowledge as of <input type="datetime-local" step="60" id="mem-asof-input"></label><button type="submit" class="button outline small">Show historical</button><button type="button" class="button outline small" id="mem-asof-clear">Current</button></form></div>
    <div id="mem-state"></div>
    <div class="memory-chart-wrap" id="mem-chart" aria-live="polite"></div>
    <div class="memory-detail-grid"><article class="day-detail" id="mem-day"></article><article class="baseline-stack" id="mem-baselines"></article></div>
    <div id="mem-raw"></div></section>`);
  $("#mem-asof").addEventListener("submit", ev => { ev.preventDefault(); const v = $("#mem-asof-input").value; asOf = v ? new Date(v + "Z").toISOString() : null; load(); });
  $("#mem-asof-clear").addEventListener("click", () => { asOf = null; $("#mem-asof-input").value = ""; load(); });
}

function chart(m, t) {
  const ref = m.reference?.intervals?.count, key = "count";
  const departures = new Set((m.change?.sustained || []).flatMap(s => s.days || []).map(logicalOf));
  const refIds = new Set((m.reference?.eligible_ids || []).map(logicalOf));
  const values = m.summaries.map(s => s.values?.[key]).filter(v => typeof v === "number");
  const max = Math.max(10, ...values, ref?.high || 0);
  const pct = v => `${Math.round((v / max) * 100)}%`;
  const bars = m.summaries.map((s, i) => {
    const v = s.values?.[key];
    const cls = typeof v !== "number" ? "missing" : !s.eligible ? "ineligible" : departures.has(logicalOf(s.id)) ? "current" : "ok";
    const label = typeof v !== "number" ? "Missing" : `${v}${s.eligible ? "" : "*"}`;
    return `<button class="bar ${cls}${refIds.has(logicalOf(s.id)) ? " is-reference" : ""}" type="button" data-day="${i}" style="--v:${typeof v === "number" ? pct(v) : "100%"}" aria-label="${esc(fmtDay(s.window?.[0]))}: ${esc(label)} ${esc(nice(cls === "current" ? "departure" : cls))}"><i>${esc(label)}</i><small>${esc(i === 0 ? fmtDay(s.window?.[0]) : new Date(s.window?.[0]).getUTCDate())}</small></button>`;
  }).join("");
  const band = ref ? `<div class="reference-band" style="bottom:calc(30px + (100% - 45px) * ${ref.low / max});height:calc((100% - 45px) * ${(ref.high - ref.low) / max})"><span>Preserved reference ${ref.low}–${ref.high}</span></div>` : "";
  paint($("#mem-chart"), `<div class="chart-summary">
      <div><p class="eyebrow">Reference baseline</p><strong>${ref ? `${ref.low}–${ref.high}` : "—"}</strong><span>${esc(nice(m.request.construct))} / eligible day · ${esc(plural(m.reference?.support_days || 0, "support day"))}</span></div>
      <div><p class="eyebrow">Current pattern</p><strong>${esc(m.candidate?.intervals?.count?.median ?? "—")}</strong><span>${esc(plural(departures.size, "departure day"))} · ${esc(nice(m.change?.status || "no change record"))}</span></div>
      <div><p class="eyebrow">Candidate baseline</p><strong>${m.approved ? "Approved" : m.candidate ? "Not approved" : "None"}</strong><span>Never applied without approval</span></div></div>
    <div class="axis-label">${esc(nice(m.request.construct))} <span>engine household summaries · ${esc(nice(m.request.attribution))} level · ${esc((m.request.spaces || []).map(nice).join(", "))}</span></div>
    <div class="memory-chart"><div class="y-axis">${[1, .75, .5, .25, 0].map(f => `<span>${Math.round(max * f)}</span>`).join("")}</div><div class="plot" style="--days:${m.summaries.length}">${band}${bars}</div></div>
    <div class="chart-legend"><span><i class="swatch reference"></i>Reference range</span><span><i class="swatch current"></i>Departure day</span><span><i class="swatch missing"></i>Missing, not zero</span><span><i class="swatch ineligible"></i>Observed but ineligible</span></div>`, t);
  document.querySelectorAll("#mem-chart .bar[data-day]").forEach(b => b.addEventListener("click", () => day(m.summaries[Number(b.dataset.day)], departures, t)));
  const last = [...m.summaries].reverse().find(s => departures.has(logicalOf(s.id))) || m.summaries.at(-1);
  if (last) day(last, departures, t);
}

function day(s, departures, t) {
  document.querySelectorAll("#mem-chart .bar").forEach(b => b.classList.toggle("selected", b.getAttribute("aria-label")?.startsWith(fmtDay(s.window?.[0]) + ":")));
  paint($("#mem-day"), `<p class="eyebrow">Selected day · ${esc(fmtDay(s.window?.[0]))}</p><h2>${departures.has(logicalOf(s.id)) ? "Part of the sustained change" : s.eligible ? "Eligible for memory" : "Not eligible for a baseline"}</h2>
    ${dl([["Recorded value", esc(s.values?.count ?? "missing")], ["Verified coverage", `${Math.round((s.verified_seconds || 0) / 3600)} h of ${Math.round((s.period_seconds || 0) / 3600)} h`],
      ["Completeness", esc(nice(s.completeness))], ["Eligibility", s.eligible ? '<span class="yes">Eligible</span>' : esc((s.reasons || []).map(nice).join(", ") || "Ineligible")],
      ["Supporting observations", esc(s.supporting_ids?.length || 0)], ["Disputed", esc(s.disputed_ids?.length || 0)], ["Freshness", esc(nice(s.freshness))]])}
    <div class="p-actions">${receiptLink(s.id, "Why was this included?")}${graphLink(s.id, "Trace this day")}</div>`, t);
}

// The last approval this page sent. Its effect is read back from the engine's memory, never assumed:
// a journal "accepted" only means the record was stored, not that the engine applied it.
let lastApproval = null;
function approvalEffect(m) {
  const a = lastApproval;
  if (!a || a.actor !== app.actor?.actor_id || !m.candidate || a.target !== logicalOf(m.candidate.id) || a.version !== m.candidate.version) return "";
  const applied = !!m.approved;
  return `<div class="p-note" data-approval-effect="${applied ? "applied" : "not_applied"}">${applied
    ? `The engine applied the approval: the approved baseline is now the comparison basis.`
    : `The approval was recorded in the journal, but the engine's memory shows no approved baseline afterwards: it did not take effect for ${esc(a.label)}.`}</div>`;
}
function baselines(m, t) {
  const line = (b, stage, active) => b ? `<div class="baseline-line ${active ? "active" : ""}" data-stage="${stage}"><span>${esc(nice(stage))} · v${esc(b.version)}</span><strong>${esc(stage === "reference" ? "Current comparison" : stage === "candidate" ? (m.approved ? "Superseded by approval" : "Not approved") : "Approved")}</strong><small>${esc(fmtDay(b.window?.[0]))}–${esc(fmtDay(b.window?.[1]))} · ${esc(plural(b.support_days || 0, "support day"))} · ${esc(nice(b.status))}${b.intervals?.count ? ` · median ${esc(b.intervals.count.median)}` : ""}</small><span class="p-baseline-trace">${graphLink(b.id, "Days it rests on")}</span></div>`
    : `<div class="baseline-line muted" data-stage="${stage}"><span>${esc(nice(stage))} baseline</span><strong>None</strong><small>${stage === "approved" ? "No approval record" : "Not returned"}</small></div>`;
  const canApprove = m.candidate && !m.approved && !asOf;
  // Relate: each baseline and the change record are graph nodes linked to the day summaries they rest on.
  const linked = m.change ? `<p class="p-muted p-linked" data-linked-change>The change record compares recent days with these baselines: ${graphLink(m.change.id, "trace the change to its days and sensors")}</p>` : "";
  paint($("#mem-baselines"), `${line(m.reference, "reference", !m.approved)}${line(m.candidate, "candidate", false)}${line(m.approved, "approved", !!m.approved)}${linked}${approvalEffect(m)}
    ${canApprove ? `<div class="p-approve"><p class="eyebrow">Baseline approval</p><p>Approving makes the candidate the comparison basis. It needs an <code>approve_baseline</code> grant; the engine refuses anyone else.</p>
      <label>Approval time <input type="datetime-local" id="mem-approve-at" value="${esc(nextTime(clock()).slice(0, 16))}"></label>
      <button type="button" class="button dark" id="mem-approve">Approve candidate as ${esc(app.actor?.label || "actor")}</button><div id="mem-approve-out"></div></div>` : ""}`, t);
  $("#mem-approve")?.addEventListener("click", ev => busy(ev.currentTarget, async () => {
    const at = new Date($("#mem-approve-at").value + "Z").toISOString(); advanceClock(at);
    try {
      const cmd = await command("baseline_approval", {record: baselineApproval(app.scope, {target: logicalOf(m.candidate.id), version: m.candidate.version, approver: app.actor.actor_id, at})}, t);
      lastApproval = {actor: app.actor.actor_id, label: app.actor.label, target: logicalOf(m.candidate.id), version: m.candidate.version};
      paint($("#mem-approve-out"), commandResult(cmd), t);
      setTimeout(() => load(), 300);
    } catch (e) { paint($("#mem-approve-out"), problem(e, "Approval"), t); }
  }));
}

export async function load() {
  const t = ticket();
  paint($("#mem-constructs"), ["detection_count", "room_transitions", "time_of_day", "room_share"].map(c => `<button type="button" class="${c === "detection_count" ? "active" : ""}" ${c === "detection_count" ? "" : "disabled title=\"No memory request for this construct in this household\""}>${esc(nice(c))}</button>`).join(""), t);
  paint($("#mem-chart"), loading("Reading household memory…"), t); paint($("#mem-day"), "", t); paint($("#mem-baselines"), "", t);
  try {
    const m = await memory(t, asOf);
    paint($("#mem-constructs"), ["detection_count", "room_transitions", "time_of_day", "room_share"].map(c => `<button type="button" class="${c === m.request.construct ? "active" : ""}" ${c === m.request.construct ? 'aria-pressed="true"' : 'disabled title="No memory request for this construct in this household"'}>${esc(nice(c))}</button>`).join(""), t);
    const pending = m.all.some(x => x.freshness === "pending_revision");
    paint($("#mem-state"), `${statusStrip({source: "live", mode: asOf ? "historical" : "actual", freshness: pending ? "pending_revision" : m.change?.freshness || "current"})}${asOf ? `<p class="p-note">Historical: what the system knew at ${esc(fmtTime(asOf))}. Not a current judgement.</p>` : ""}${pending ? `<p class="p-note p-note--warn">A revision is pending. Values that rest on it are withheld by the engine.</p>` : ""}`, t);
    if (!m.summaries.length) { paint($("#mem-chart"), `<p class="p-empty">The engine returned no household summaries${asOf ? " at that time" : ""}.</p>`, t); }
    else chart(m, t);
    baselines(m, t);
    paint($("#mem-raw"), rawDetails(m.env, "memory_objects response"), t);
  } catch (e) { paint($("#mem-chart"), problem(e, "Living Memory"), t); }
}
