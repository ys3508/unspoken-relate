// Interactive evidence graph. Every node and edge drawn comes from an engine graph response; the
// browser groups large same-type columns for legibility (a presentation choice, labelled) and
// never adds a relationship. A subgraph is "complete" only when the engine says so.
import {app, ticket, paint, post} from "./app.js";
import {esc, nice, fmtTime, shortId, idParts, logicalOf} from "./format.js";
import {loading, problem, chip, dl, idChip, statusStrip, openReceipt, rawDetails} from "./ui.js";
import {roleClass, ROLE_CLASSES} from "../platform/graph.js";
import {compareHTML, versionTimeline} from "./revision.js";
import {memory} from "./model.js";

const $ = (s, r = document) => r.querySelector(s);
const st = {subject: null, op: "lineage", resp: null, nodes: [], edges: [], expanded: new Set(), selected: null, roles: new Set(Object.keys(ROLE_CLASSES).concat("other")), pickSecond: false, view: null};
const RELS = ["DEPENDS_ON", "SUPPORTED_BY", "COVERAGE_BASIS", "SUMMARISES", "BASELINE_FROM", "MONITORED", "COMPARED_AGAINST", "READ_REGISTRY", "CONTEXT_FOR", "CONTRADICTED_BY", "SUPERSEDES", "EXCLUDED"];
const OPS = [["lineage", "Lineage"], ["observability_path", "Observability path"], ["dependants", "Dependants (reverse impact)"], ["expand", "Expand by relation"], ["version_history", "Version history"], ["scientific_context", "Scientific context"], ["shared_ancestry", "Shared ancestry"], ["hypothetical_diff", "Hypothetical difference"]];

export function mount(route) {
  const view = route.querySelector('[data-investigation-view="graph"]');
  for (const el of view.children) el.hidden = true;
  view.insertAdjacentHTML("beforeend", `<section class="graph-layout p-live" data-live-view="graph" data-capability="graph">
    <div class="graph-canvas">
      <div class="graph-toolbar"><div><p class="eyebrow">Evidence graph · typed engine queries</p><h2 id="g-title">From observation to current understanding</h2></div>
        <form class="p-graph-ops" id="g-ops"><label>Query <select id="g-op">${OPS.map(([v, l]) => `<option value="${v}">${esc(l)}</option>`).join("")}</select></label>
          <label id="g-rel-wrap" hidden>Relation <select id="g-rel">${RELS.map(r => `<option>${r}</option>`).join("")}</select></label>
          <label>Depth <input id="g-depth" type="number" min="1" max="12" value="4"></label><label>Fan-out <input id="g-fanout" type="number" min="1" max="1000" value="200"></label>
          <button type="submit" class="button dark small">Run</button></form></div>
      <div class="graph-filters" id="g-filters" aria-label="Relationship role filters"></div>
      <div id="g-status" aria-live="polite"></div>
      <div class="graph-stage p-graph-stage" id="g-stage" aria-label="Interactive evidence graph"></div>
      <div class="graph-legend" id="g-legend"></div>
    </div>
    <aside class="node-inspector" id="g-inspector" aria-live="polite"></aside>
  </section>`);
  $("#g-op").addEventListener("change", () => { $("#g-rel-wrap").hidden = $("#g-op").value !== "expand"; });
  $("#g-ops").addEventListener("submit", ev => { ev.preventDefault(); run($("#g-op").value); });
}

// A new authorisation context starts from nothing: no subject, nodes or selection survive it.
app.bus.addEventListener("epoch", () => Object.assign(st, {subject: null, resp: null, nodes: [], edges: [], selected: null, pickSecond: false, layout: null}));

export function focus(id) { st.subject = id; st.selected = id; st.expanded.clear(); }

function limits() { return {depth: Number($("#g-depth").value) || 4, fanout: Number($("#g-fanout").value) || 200}; }

async function run(op, extra = {}) {
  const t = ticket(); st.op = op;
  if (!st.subject) return paint($("#g-status"), problem({error: {code: "no_subject"}, message: "Choose a subject from an investigation, finding, claim or care decision"}), t);
  paint($("#g-status"), loading(`Engine graph query: ${nice(op)}…`), t);
  try {
    let body = {version_id: st.subject};
    if (["dependants", "expand"].includes(op)) body = {...body, ...limits()};
    if (op === "expand") body.rel = $("#g-rel").value;
    if (op === "shared_ancestry") body = {version_ids: extra.ids};
    if (op === "hypothetical_diff") body = {operation: extra.operation || {kind: "baseline", params: {}}};
    const env = await post(`graph_${op}`, body, t), d = env.data;
    st.resp = d;
    if (["lineage", "observability_path", "dependants", "expand"].includes(op)) {
      if (op === "expand" && extra.merge) mergeInto(d); else { st.nodes = d.nodes || []; st.edges = d.edges || []; }
      draw(t);
    }
    paint($("#g-status"), statusHTML(op, d, env), t);
    if (op === "version_history") versionsPanel(d, t);
    if (op === "scientific_context") sciencePanel(d, t);
    if (op === "shared_ancestry") ancestryPanel(d, t);
    if (op === "hypothetical_diff") hypoPanel(d, t);
  } catch (e) { paint($("#g-status"), problem(e, `Graph ${nice(op)}`), t); }
}

function statusHTML(op, d, env) {
  const complete = d.complete === true;
  const trunc = (d.truncated || []).map(nice).join(", ");
  return `<div class="p-graph-status">${statusStrip({source: "live", mode: op === "hypothetical_diff" ? "hypothetical" : "actual"})}
    ${["lineage", "observability_path", "dependants", "expand", "version_history"].includes(op) ? completenessHTML(d) : ""}
    ${d.horizon_breaches?.length ? chip(`${d.horizon_breaches.length} knowledge-horizon breaches`, "stop") : ""}
    <span class="p-muted">Subject ${idChip(st.subject)} · ${esc(nice(op))}${d.limits ? ` · limits depth ${esc(d.limits.depth ?? "—")}, fan-out ${esc(d.limits.fanout ?? "—")}` : ""}</span>
    ${d.note ? `<small>${esc(d.note)}</small>` : ""}${rawDetails(env, "Graph response")}</div>`;
}

/** Completeness in plain language. Complete only when the engine says so; the browser never fills in
 *  unavailable inputs and never says whether they are missing or belong elsewhere. */
export function completenessHTML(d) {
  const na = Number(d.inputs_not_available_to_caller) || 0, trunc = (d.truncated || []).map(nice);
  const complete = d.complete === true;
  const why = [na ? `${na} input${na === 1 ? " is" : "s are"} not available to you` : "", trunc.length ? `the view stops at the ${trunc.join(" and ")} limit` : ""].filter(Boolean).join("; ");
  return `<span class="p-complete ${complete ? "is-complete" : "is-partial"}" data-complete="${complete}" data-not-available="${na}">${complete ? "Complete: the engine returned every connected record you may see" : `Incomplete evidence trail${why ? `: ${esc(why)}` : ""}. Missing parts are not drawn or guessed`}</span>`;
}

function mergeInto(d) {
  const ids = new Set(st.nodes.map(n => n.id));
  for (const n of d.nodes || []) if (!ids.has(n.id)) st.nodes.push(n);
  const ek = e => `${e.from}|${e.to}|${e.rel}`, seen = new Set(st.edges.map(ek));
  for (const e of d.edges || []) if (!seen.has(ek(e))) st.edges.push(e);
}

/** Layered layout. Depth from the engine when given, else breadth-first distance along response edges. */
function layout() {
  const depth = new Map();
  for (const n of st.nodes) if (Number.isInteger(n.depth)) depth.set(n.id, n.depth);
  if (depth.size < st.nodes.length) {
    const adj = new Map(); for (const e of st.edges) { (adj.get(e.from) || adj.set(e.from, []).get(e.from)).push(e.to); (adj.get(e.to) || adj.set(e.to, []).get(e.to)).push(e.from); }
    const q = [st.subject]; if (!depth.has(st.subject)) depth.set(st.subject, 0);
    while (q.length) { const id = q.shift(); for (const x of adj.get(id) || []) if (!depth.has(x)) { depth.set(x, depth.get(id) + 1); q.push(x); } }
  }
  // Group large same-label columns (presentation only); a group expands on demand.
  const cols = new Map();
  for (const n of st.nodes) { const d = depth.get(n.id) ?? -1; const k = `${d}|${n.label}`; (cols.get(k) || cols.set(k, []).get(k)).push(n); }
  const shown = [], groupOf = new Map();
  for (const [k, ns] of cols) {
    if (ns.length > 8 && !st.expanded.has(k) && !ns.some(n => n.id === st.subject)) {
      const g = {id: `group:${k}`, label: ns[0].label, group: true, count: ns.length, members: ns, depth: Number(k.split("|")[0]), state: ns.every(n => n.state === "present") ? "present" : "mixed"};
      shown.push(g); ns.forEach(n => groupOf.set(n.id, g.id));
    } else ns.forEach(n => shown.push({...n, depth: depth.get(n.id) ?? -1}));
  }
  const byDepth = new Map(); for (const n of shown) (byDepth.get(n.depth) || byDepth.set(n.depth, []).get(n.depth)).push(n);
  const W = 190, H = 58, GX = 80, GY = 22, pos = new Map();
  const depths = [...byDepth.keys()].sort((a, b) => a - b);
  depths.forEach((d, ci) => byDepth.get(d).sort((a, b) => String(a.label + a.id).localeCompare(String(b.label + b.id))).forEach((n, i) => pos.set(n.id, {x: 30 + ci * (W + GX), y: 30 + i * (H + GY)})));
  const edges = new Map();
  for (const e of st.edges) {
    const from = groupOf.get(e.from) || e.from, to = groupOf.get(e.to) || e.to;
    if (from === to || !pos.has(from) || !pos.has(to)) continue;
    const k = `${from}|${to}|${e.rel}`; const x = edges.get(k); if (x) x.count += 1; else edges.set(k, {from, to, rel: e.rel, count: 1});
  }
  return {shown, pos, edges: [...edges.values()], W, H, width: 60 + depths.length * (W + GX), height: 60 + Math.max(...[...byDepth.values()].map(v => v.length)) * (H + GY)};
}

function draw(t) {
  const L = layout(); st.layout = L;
  const visible = e => st.roles.has(roleClass(e.rel));
  const path = e => { const a = L.pos.get(e.from), b = L.pos.get(e.to), x1 = a.x + L.W, y1 = a.y + L.H / 2, x2 = b.x, y2 = b.y + L.H / 2;
    return x2 >= x1 ? `M${x1},${y1} C${(x1 + x2) / 2},${y1} ${(x1 + x2) / 2},${y2} ${x2},${y2}` : `M${a.x},${y1} C${a.x - 60},${y1} ${b.x + L.W + 60},${y2} ${b.x + L.W},${y2}`; };
  paint($("#g-stage"), `<div class="graph-controls"><button type="button" data-z="out" aria-label="Zoom out">−</button><button type="button" data-z="in" aria-label="Zoom in">+</button><button type="button" data-z="fit">Fit</button></div>
    <svg id="g-svg" viewBox="0 0 ${L.width} ${L.height}" role="group" aria-label="Evidence graph: ${L.shown.length} shown nodes, ${st.nodes.length} engine nodes, ${st.edges.length} engine edges">
      <defs><marker id="g-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#8d968c"/></marker></defs>
      <g class="graph-world">${L.edges.map((e, i) => `<g class="p-edge p-edge--${roleClass(e.rel)}${visible(e) ? "" : " is-filtered"}" data-edge="${i}"><path class="graph-edge-hit" d="${path(e)}"/><path class="graph-edge-line" d="${path(e)}" marker-end="url(#g-arrow)"><title>${esc(e.rel)}${e.count > 1 ? ` ×${e.count}` : ""}</title></path></g>`).join("")}
      ${L.shown.map(n => { const p = L.pos.get(n.id); return `<g class="graph-svg-node p-node p-node--${esc(n.state || "present")}${n.id === st.selected ? " is-selected" : ""}${n.id === st.subject ? " is-subject" : ""}${n.group ? " is-group" : ""}" data-node="${esc(n.id)}" transform="translate(${p.x} ${p.y})" tabindex="0" role="button" aria-label="${esc(n.group ? `${n.count} ${n.label} nodes, grouped` : `${n.label} ${shortId(n.id)}, ${n.state || "present"}`)}"><rect width="${L.W}" height="${L.H}" rx="12"/><text class="node-type" x="12" y="18">${esc(n.group ? `${n.label} ×${n.count}` : n.label)}</text><text class="node-name" x="12" y="37">${esc(n.group ? "grouped · select to expand" : shortId(n.id).slice(0, 26))}</text><text x="12" y="51" font-size="9">${esc(n.group ? "" : `${nice(n.state || "")}${n.version ? " · v" + n.version : ""}`)}</text></g>`; }).join("")}</g></svg>`, t);
  const svg = $("#g-svg"); let view = {x: 0, y: 0, w: L.width, h: L.height};
  const apply = () => svg.setAttribute("viewBox", `${view.x} ${view.y} ${view.w} ${view.h}`);
  const zoom = f => { const nw = view.w * f, nh = view.h * f; view.x += (view.w - nw) / 2; view.y += (view.h - nh) / 2; view.w = nw; view.h = nh; apply(); };
  $("#g-stage").querySelectorAll("[data-z]").forEach(b => b.onclick = () => b.dataset.z === "in" ? zoom(.8) : b.dataset.z === "out" ? zoom(1.25) : (view = {x: 0, y: 0, w: L.width, h: L.height}, apply()));
  let drag = null;
  svg.addEventListener("pointerdown", ev => { if (ev.target.closest(".p-node,[data-edge]")) return; drag = {x: ev.clientX, y: ev.clientY, s: {...view}}; svg.setPointerCapture(ev.pointerId); });
  svg.addEventListener("pointermove", ev => { if (!drag) return; view.x = drag.s.x - (ev.clientX - drag.x) * view.w / svg.clientWidth; view.y = drag.s.y - (ev.clientY - drag.y) * view.h / svg.clientHeight; apply(); });
  svg.addEventListener("pointerup", () => drag = null);
  svg.addEventListener("wheel", ev => { ev.preventDefault(); zoom(ev.deltaY > 0 ? 1.1 : .9); }, {passive: false});
  svg.querySelectorAll(".p-node").forEach(g => { const act = () => selectNode(g.dataset.node, t); g.addEventListener("click", act); g.addEventListener("keydown", ev => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); act(); } }); });
  svg.querySelectorAll("[data-edge]").forEach(g => g.addEventListener("click", () => selectEdge(L.edges[Number(g.dataset.edge)], t)));
  const counts = {}; for (const e of st.edges) { const c = roleClass(e.rel); counts[c] = (counts[c] || 0) + 1; }
  paint($("#g-filters"), Object.keys(counts).sort().map(c => `<button type="button" class="${st.roles.has(c) ? "active" : ""}" data-role="${c}" aria-pressed="${st.roles.has(c)}">${esc(nice(c))} <small>${counts[c]}</small></button>`).join(""), t);
  $("#g-filters").querySelectorAll("[data-role]").forEach(b => b.addEventListener("click", () => { st.roles.has(b.dataset.role) ? st.roles.delete(b.dataset.role) : st.roles.add(b.dataset.role); draw(t); }));
  const labels = {}; for (const n of st.nodes) labels[n.label] = (labels[n.label] || 0) + 1;
  paint($("#g-legend"), `<span>${st.nodes.length} engine nodes</span><span>${st.edges.length} engine edges</span>${Object.entries(labels).map(([k, v]) => `<span>${esc(k)} ${v}</span>`).join("")}<span>Pan · zoom · Tab to a node, Enter to select</span>`, t);
  if (st.selected) selectNode(st.selected, t, true);
}

function selectNode(id, t, quiet = false) {
  const L = st.layout; const g = L?.shown.find(n => n.id === id);
  document.querySelectorAll("#g-svg .p-node").forEach(e => e.classList.toggle("is-selected", e.dataset.node === id));
  if (g?.group) {
    const key = id.replace(/^group:/, "");
    return paint($("#g-inspector"), `<p class="eyebrow">Grouped nodes</p><h2>${esc(g.count)} ${esc(g.label)}</h2><p class="inspector-copy">Grouped by the browser for legibility. Every member is an engine node.</p>
      <button type="button" class="button dark" data-expand-group="${esc(key)}">Show all ${esc(g.count)} in the graph</button>
      <ul class="p-list p-scroll">${g.members.slice(0, 60).map(n => `<li><button type="button" class="text-button" data-pick="${esc(n.id)}">${esc(shortId(n.id))}</button> ${chip(nice(n.state))}</li>`).join("")}</ul>`, t) && wireInspector(t);
  }
  const n = st.nodes.find(x => x.id === id); if (!n) return;
  st.selected = id;
  paint($("#g-inspector"), `<p class="eyebrow">Selected node</p><span class="status-pill ${n.state === "present" ? "current" : "historical"}" data-node-state="${esc(n.state)}">${esc(nice(n.state || "present"))}</span>
    <h2>${esc(n.label)}</h2><p class="inspector-copy"><code>${esc(n.id)}</code></p>
    ${dl([["Kind", esc(nice(n.kind))], ["Version", esc(n.version ?? "registry")], ["Depth", esc(n.depth ?? "—")], ["Evidence roles", esc((n.roles || []).map(nice).join(", ") || "—")],
      ["Status", esc(nice(n.status || "—"))], ["Available at", esc(fmtTime(n.available_at))], ["Known by", esc(fmtTime(n.known_by))], ["Recorded at", esc(fmtTime(n.recorded_at))]])}
    <div class="p-node-actions">
      ${n.version ? `<button type="button" class="button dark small" data-node-op="receipt">Evidence receipt</button>` : ""}
      <button type="button" class="button outline small" data-node-op="lineage">Lineage from here</button>
      <button type="button" class="button outline small" data-node-op="dependants">What depends on this</button>
      <button type="button" class="button outline small" data-node-op="expand">Expand ${esc($("#g-rel")?.value || "DEPENDS_ON")}</button>
      ${n.version ? `<button type="button" class="button outline small" data-node-op="version_history">Versions</button><button type="button" class="button outline small" data-node-op="scientific_context">Scientific context</button><button type="button" class="button outline small" data-node-op="ancestry">Shared ancestry with…</button>` : ""}
    </div><div id="g-panel"></div>`, t);
  wireInspector(t);
  if (st.pickSecond && st.pickSecond !== id) { const a = st.pickSecond; st.pickSecond = false; run("shared_ancestry", {ids: [a, id]}); }
}

function wireInspector(t) {
  const ins = $("#g-inspector");
  ins.querySelector("[data-expand-group]")?.addEventListener("click", ev => { st.expanded.add(ev.currentTarget.dataset.expandGroup); draw(t); });
  ins.querySelectorAll("[data-pick]").forEach(b => b.addEventListener("click", () => { const id = b.dataset.pick; const k = [...st.layout.shown].find(g => g.group && g.members.some(m => m.id === id))?.id.replace(/^group:/, ""); if (k) st.expanded.add(k); st.selected = id; draw(t); }));
  ins.querySelectorAll("[data-node-op]").forEach(b => b.addEventListener("click", () => {
    const op = b.dataset.nodeOp, id = st.selected;
    if (op === "receipt") return openReceipt(id);
    if (op === "ancestry") { st.pickSecond = id; return paint($("#g-panel"), `<p class="p-note">Select a second versioned node to ask the engine for shared ancestry.</p>`, t); }
    if (op === "expand") { const keep = st.subject; st.subject = id; run("expand", {merge: true}).then(() => { st.subject = keep; }); return; }
    if (["version_history", "scientific_context"].includes(op)) { const keep = st.subject; st.subject = id; run(op).then(() => { st.subject = keep; }); return; }
    focus(id); $("#g-op").value = op; run(op);
  }));
}

function selectEdge(e, t) {
  document.querySelectorAll("#g-svg .p-node").forEach(x => x.classList.remove("is-selected"));
  paint($("#g-inspector"), `<p class="eyebrow">Selected relationship</p><span class="status-pill current">Exact engine edge${e.count > 1 ? `s ×${e.count}` : ""}</span><h2>${esc(e.rel)}</h2>
    ${dl([["Role class", esc(nice(roleClass(e.rel)))], ["From", idChip(e.from)], ["To", idChip(e.to)]])}<p class="inspector-copy">A missing edge is not evidence of independence.</p>`, t);
}

function panelHost() { return $("#g-panel") || $("#g-inspector"); }
function versionsPanel(d, t) {
  const host = panelHost();
  paint(host, `<div class="p-panel-block"><p class="eyebrow">Version history · ${esc(shortId(d.logical_id))}</p><div id="g-vt"></div></div>`, t);
  const label = d.versions?.[0]?.label;
  versionTimeline($("#g-vt"), d.logical_id, label || "Version", t, label === "Hypothesis" ? "hypothesis_history" : null);
}
function sciencePanel(d, t) {
  paint(panelHost(), `<div class="p-panel-block"><p class="eyebrow">Scientific context · context only</p>${dl([["Status", esc(nice(d.status))], ["Contributes as evidence", d.contributes ? "yes" : "no — context only"]])}${d.science_context ? `<pre class="p-pre">${esc(JSON.stringify(d.science_context, null, 2))}</pre>` : "<p>No scientific context is recorded on this version.</p>"}</div>`, t);
}
const OVERLAP = {independence_unknown: "Independence is unknown: at least one evidence trail is incomplete for you, and an incomplete trail proves nothing.",
  known_shared_evidence: "They rest on some of the same evidence, so they are not independent confirmations.", known_shared_source: "They rest on the same sensor or device, so they are one source, not two.",
  shared_coverage_basis: "They share only the coverage records that decide what could be observed.",
  no_known_overlap: "Nothing shared in complete evidence trails. That is not verified independence."};
function ancestryPanel(d, t) {
  paint(panelHost(), `<div class="p-panel-block" data-ancestry><p class="eyebrow">Shared ancestry · engine classification</p>${(d.pairs || []).map(p => `<article class="p-card">${dl([["A", idChip(p.a)], ["B", idChip(p.b)], ["Overlap", `<strong>${esc(nice(p.overlap_status))}</strong>`], ["In plain words", esc(OVERLAP[p.overlap_status] || nice(p.overlap_status))], ["Independent direct sources", p.independent_direct_sources ? "yes" : "no"], ["Device relation", p.device_relation_unknown ? "unknown — not assumed independent" : "known"], ["Evidence trails complete", p.lineage_complete ? "yes" : "no — some inputs are not available to you, so independence is unknown"]])}
    ${Object.entries(p.shared_by_role || {}).map(([r, ids]) => `<details><summary>${esc(nice(r))} · ${ids.length} shared</summary><p>${ids.slice(0, 30).map(idChip).join(" ")}</p></details>`).join("")}</article>`).join("") || "<p>No pairs returned.</p>"}</div>`, t);
  const ids = new Set((d.pairs || []).flatMap(p => Object.values(p.shared_by_role || {}).flat()));
  document.querySelectorAll("#g-svg .p-node").forEach(g => g.classList.toggle("is-shared", ids.has(g.dataset.node)));
}
function hypoPanel(d, t) {
  const changed = Object.keys(d.comparison?.changed || {}).map(k => k.split("|")[1]);
  paint(panelHost(), `<div class="p-panel-block"><p class="eyebrow">Hypothetical difference · ${esc(nice(d.result_kind))}</p><p>${esc(d.statement)}</p>${dl([["Status", esc(nice(d.status))], ["Changed objects", esc(changed.length)], ["Only actual", esc(d.comparison?.only_actual?.length || 0)], ["Only hypothetical", esc(d.comparison?.only_hypothetical?.length || 0)], ["Isolation", esc(Object.entries(d.isolation || {}).map(([k, v]) => `${k} ${v ? "unchanged" : "CHANGED"}`).join(" · "))]])}</div>`, t);
  const ids = new Set(changed.map(logicalOf));
  document.querySelectorAll("#g-svg .p-node").forEach(g => g.classList.toggle("is-hypo-changed", ids.has(logicalOf(g.dataset.node))));
}

/** Open the graph on an engine id (from investigations, findings, claims and care decisions). */
export async function open(id, op = "lineage") {
  focus(id);
  if (location.hash !== "#graph") location.hash = "#graph";
  $("#g-op").value = op; $("#g-rel-wrap").hidden = op !== "expand";
  $("#g-title").textContent = `Evidence for ${shortId(id)}`;
  await run(op);
}

export async function load() {
  const t = ticket();
  if (st.subject) return run(st.op === "hypothetical_diff" ? "lineage" : st.op);
  paint($("#g-stage"), loading("Finding the household's current change record…"), t);
  try { const m = await memory(t); if (m.change) { focus(m.change.id); return run("lineage"); } paint($("#g-stage"), "<p class='p-empty'>No change record to start from.</p>", t); }
  catch (e) { paint($("#g-stage"), problem(e, "Graph"), t); }
}
export function hypotheticalDiff(operation) { if (!st.subject) return; return run("hypothetical_diff", {operation}); }
