// Belief revision: version histories and engine-computed comparisons. History is never rewritten;
// a superseded version is shown as history only.
import {ticket, paint, read, post} from "./app.js";
import {esc, nice, fmtTime, logicalOf, familyName, shortId, toneOf} from "./format.js";
import {loading, problem, chip, dl, idChip, graphLink, empty} from "./ui.js";

const statusChip = (label, s) => `<span class="p-status p-status--${toneOf(s)}" data-status="${esc(s)}"><small>${esc(label)}</small>${esc(nice(s))}</span>`;

export function compareHTML(d) {
  const [a, b] = d.versions || [];
  const keys = [...new Set([...Object.keys(a?.conclusion || {}), ...Object.keys(b?.conclusion || {})])];
  return `<div class="p-compare" data-revision-compare="${esc(d.logical_id)}">
    <div class="revision-compare">${[a, b].map((v, i) => v ? `<div class="${i ? "is-after" : "is-before"}"><small>${i ? "Newer" : "Older"} · v${esc(v.version)}</small><strong>${esc(nice(v.conclusion?.presence_status || v.conclusion?.status || v.state))}</strong>${Object.entries(v.conclusion || {}).map(([k, x]) => `<span>${esc(nice(k))}: <b>${esc(nice(x))}</b></span>`).join("")}</div>` : "").join("")}</div>
    ${keys.length ? `<table class="u-table"><caption>Judgement change (engine comparison of stored versions)</caption><thead><tr><th scope="col">Field</th><th scope="col">Older</th><th scope="col">Newer</th></tr></thead><tbody>${keys.map(k => `<tr class="${a?.conclusion?.[k] !== b?.conclusion?.[k] ? "is-changed" : ""}"><td>${esc(nice(k))}</td><td>${esc(nice(a?.conclusion?.[k]))}</td><td>${esc(nice(b?.conclusion?.[k]))}</td></tr>`).join("")}</tbody></table>` : ""}
    ${dl([["Trigger", esc(nice(d.trigger || "—"))], ["Evidence only in newer lineage", (d.lineage_only_in_newer || []).map(idChip).join(" ") || "—"], ["Only in older lineage", (d.lineage_only_in_older || []).map(idChip).join(" ") || "—"], ["Supersedes", (d.supersedes || []).map(idChip).join(" ") || "—"], ["Authority", esc(d.authority || "engine")]])}
  </div>`;
}

async function compare(host, a, b, t) {
  paint(host, loading("Engine revision compare…"), t);
  try { const env = await post("graph_revision_compare", {version_a: a, version_b: b}, t); paint(host, compareHTML(env.data), t); }
  catch (e) { paint(host, problem(e, "Revision compare"), t); }
}

/** One logical object's versions as a timeline, newest first, with compare and historical points. */
export async function versionTimeline(host, logicalId, title, t = ticket(), historyKind = "hypothesis_history") {
  paint(host, loading(), t);
  try {
    // Knowledge horizons (`known_by`) come from the graph's version history; statuses from the
    // object's own history read where one exists (hypothesis_history carries no known_by).
    const [env, gh] = await Promise.all([historyKind ? read(historyKind, {logical_id: logicalId}, t) : null, post("graph_version_history", {version_id: logicalId + "@1"}, t)]);
    const horizon = Object.fromEntries((gh.data.versions || []).map(v => [v.id, v]));
    let versions = (env ? env.data : gh.data.versions).map(v => ({...horizon[v.id], ...v, known_by: v.known_by || horizon[v.id]?.known_by}));
    versions = [...versions].sort((x, y) => (y.version || 0) - (x.version || 0));
    paint(host, `<div class="revision-timeline" data-timeline="${esc(logicalId)}">${versions.map((v, i) => `<article class="revision ${i === 0 ? "current-revision" : ""}"><div class="revision-marker"><span>${esc(v.version)}</span></div><div class="revision-card">
      <div class="revision-meta"><span class="status-pill ${i === 0 ? "current" : "historical"}">${i === 0 ? "Latest" : "Superseded · history"}</span><time>${esc(fmtTime(v.known_by))} (knowledge horizon)</time></div>
      <h3>${esc(title)} · v${esc(v.version)}</h3>
      <div class="revision-diff">${v.presence_status ? statusChip("presence", v.presence_status) + statusChip("relationship", v.relationship_status) : v.status ? chip(nice(v.status)) : v.state ? chip(nice(v.state)) : ""}</div>
      ${i < versions.length - 1 ? `<button type="button" class="text-button" data-compare="${esc(versions[i + 1].id)}|${esc(v.id)}">Compare with v${esc(versions[i + 1].version)} <span>→</span></button>` : ""}${graphLink(v.id, "Graph")}
      <div class="p-out"></div></div></article>`).join("")}</div>
      ${versions.length > 1 && versions.every(v => v.known_by) ? `<form class="p-histcompare"><p class="eyebrow">Historical compare</p><p>Which version was the latest known at two points on the journal's knowledge horizon (the engine's <code>known_by</code> clock, not record availability time)?</p>
        <label>Point A <select name="a">${versions.map(v => `<option value="${esc(v.known_by)}">when v${esc(v.version)} became known</option>`).reverse().join("")}</select></label>
        <label>Point B <select name="b">${versions.map(v => `<option value="${esc(v.known_by)}">when v${esc(v.version)} became known</option>`).join("")}</select></label>
        <button type="submit" class="button outline small">Compare as known</button><div class="p-out"></div></form>` : ""}`, t);
    host.querySelectorAll("[data-compare]").forEach(btn => btn.addEventListener("click", () => { const [a, b] = btn.dataset.compare.split("|"); compare(btn.parentElement.querySelector(".p-out"), a, b, t); }));
    const form = host.querySelector(".p-histcompare");
    form?.addEventListener("submit", async ev => {
      ev.preventDefault(); const fd = new FormData(form), out = form.querySelector(".p-out");
      paint(out, loading(), t);
      try {
        const env2 = await post("graph_historical_compare", {version_id: versions[0].id, as_of_a: fd.get("a"), as_of_b: fd.get("b")}, t), d = env2.data;
        paint(out, `${dl([["Status", esc(nice(d.status))], ["Version at A", d.version_at?.[0] ? idChip(d.version_at[0]) : "not known"], ["Version at B", d.version_at?.[1] ? idChip(d.version_at[1]) : "not known"]])}${d.comparison ? compareHTML(d.comparison) : ""}`, t);
      } catch (e) { paint(out, problem(e, "Historical compare"), t); }
    });
  } catch (e) { paint(host, problem(e, "Version history"), t); }
}

/** Revision overview for the change's hypotheses (investigation history tab). */
export function renderRevisions(host, h, t) {
  if (!host) return;
  const revised = h.hypotheses.filter(x => x.version > 1);
  paint(host, `<p class="p-lede">${revised.length ? `${revised.length} hypothes${revised.length === 1 ? "is has" : "es have"} been revised in this session.` : "No hypothesis has been revised yet. Revisions appear here after new evidence is accepted."}</p>
    <div class="p-tabs" role="tablist">${h.hypotheses.map((x, i) => `<button type="button" role="tab" aria-selected="${i === 0 ? "true" : "false"}" data-hist="${esc(logicalOf(x.id))}" data-title="${esc(familyName(x.family, x.family_key))}">${esc(x.family)} · v${esc(x.version)}</button>`).join("")}</div><div id="rev-timeline"></div>`, t);
  const tabs = host.querySelectorAll("[data-hist]");
  const show = b => { tabs.forEach(x => x.setAttribute("aria-selected", String(x === b))); versionTimeline(host.querySelector("#rev-timeline"), b.dataset.hist, b.dataset.title, t); };
  tabs.forEach(b => b.addEventListener("click", () => show(b)));
  const first = [...tabs].find(b => revised.some(x => logicalOf(x.id) === b.dataset.hist)) || tabs[0];
  if (first) show(first);
}
