import { loadJSON, showState } from "./core.js";

export const CONTRACT = "unspoken.read/0.1-provisional";
const EXAMPLES = {
  capabilities: "data/v2-trace/01_capabilities.json",
  memory: "data/v2-trace/02_memory_objects_current.json",
  receipt: "data/v2-trace/03_receipt_change_record_current.json",
  lineage: "data/v2-trace/05_lineage_day_summary.json",
  monitoring: "data/v2-trace/08_monitoring_summary.json",
};

export function validateEnvelope(value, kind) {
  if (!value || value.contract !== CONTRACT) throw new Error("Unsupported or missing ReadAPI contract");
  if (value.kind === "error") throw new Error(value.error?.code || value.error?.type || "ReadAPI error");
  if (value.kind !== kind) throw new Error(`Expected ${kind}, received ${value.kind || "unknown"}`);
  if (value.synthetic !== true && value.synthetic !== false) throw new Error("ReadAPI source label is missing");
  return value;
}

export function partitionMemory(envelope) {
  validateEnvelope(envelope, "memory_objects");
  const values = Object.values(envelope.data || {});
  return {
    summaries: values.filter(item => item.label === "Feature"),
    baselines: values.filter(item => item.label === "RoutineVersion"),
    changes: values.filter(item => item.label === "ChangeRecord"),
  };
}

class PreviewAdapter {
  async read(kind) { return validateEnvelope(await loadJSON(EXAMPLES[kind]), kind === "memory" ? "memory_objects" : kind === "monitoring" ? "monitoring_summary" : kind); }
}

class HttpAdapter {
  async read(kind) {
    const routes = { capabilities: "/api/v1/capabilities", monitoring: "/api/v1/households/synthetic:mem1:household:home-a/overview" };
    if (!routes[kind]) throw new Error(`${kind} requires a session-scoped ReadAPI route that is not configured`);
    return validateEnvelope(await loadJSON(routes[kind]), kind === "monitoring" ? "monitoring_summary" : kind);
  }
}

const nice = value => String(value || "unknown").replaceAll("_", " ");
const date = value => value ? new Intl.DateTimeFormat("en", { month:"short", day:"numeric", timeZone:"UTC" }).format(new Date(value)) : "Unknown";
const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]);

function renderOverview(monitoring, memory) {
  const change = memory.changes[0];
  const reference = memory.baselines.find(x => x.stage === "reference");
  const range = reference?.intervals?.count;
  document.getElementById("overview-summary").textContent = change?.status === "observed_pattern_change" ? "A sustained household-level pattern changed." : "No current change conclusion was returned.";
  document.getElementById("overview-facts").innerHTML = [
    ["Standing", nice(change?.freshness)],
    ["Reference", range ? `${range.low}–${range.high}` : "Unavailable"],
    ["Attribution", nice(reference?.attribution)],
  ].map(([k,v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join("");
  document.getElementById("coverage-list").innerHTML = monitoring.data.map(item => `<article class="v2-coverage__card"><i class="v2-coverage__mark" aria-hidden="true"></i><div><h3>${esc(nice(item.spatial_scope))}</h3><p>${esc(nice(item.property))} · ${esc(nice(item.segments?.[0]?.capability))}</p><p>${esc(nice(item.aggregate_completeness))} aggregate coverage</p></div></article>`).join("");
  document.getElementById("overview-state").textContent = "";
  document.getElementById("overview-content").hidden = false;
}

function renderMemory(memory) {
  const reference = memory.baselines.find(x => x.stage === "reference");
  const candidate = memory.baselines.find(x => x.stage === "candidate");
  const change = memory.changes[0];
  const r = reference?.intervals?.count;
  const c = candidate?.intervals?.count;
  document.getElementById("memory-range").textContent = r ? `${r.low}–${r.high} events` : "Reference unavailable";
  document.getElementById("memory-copy").textContent = change?.sustained?.length ? `${change.sustained[0].days.length} monitoring days were higher than the preserved reference. Cause was not assessed.` : "No sustained comparison was returned.";
  const rows = memory.summaries.slice().sort((a,b) => String(a.window?.[0]).localeCompare(String(b.window?.[0])));
  const max = Math.max(1, ...rows.map(row => Number(row.values?.count ?? row.value ?? 0)));
  document.getElementById("memory-timeline").innerHTML = rows.map(row => {
    const value = Number(row.values?.count ?? row.value ?? 0);
    const missing = row.eligible === false || row.status === "unusable";
    const monitoring = reference?.window?.[1] && row.window?.[0] >= reference.window[1];
    return `<li class="v2-day ${monitoring ? "is-monitoring" : ""} ${missing ? "is-missing" : ""}" title="${esc(date(row.window?.[0]))}: ${missing ? "missing or unusable" : value}"><span class="v2-day__bar" style="height:${missing ? 36 : Math.max(8, value/max*180)}px"></span><span class="v2-day__label">${esc(date(row.window?.[0]))}</span></li>`;
  }).join("");
  document.getElementById("baseline-list").innerHTML = [reference,candidate].filter(Boolean).map(item => { const x=item.intervals?.count; return `<article class="v2-baseline"><h3>${esc(nice(item.stage))} version</h3><p>${x ? `${x.low}–${x.high}, median ${x.median}` : "No interval"}</p><p>${esc(item.support_days)} eligible days · ${esc(nice(item.status))}</p><p>${esc(item.rule_version)} · validated: ${item.params?.validated === true ? "yes" : "no"}</p></article>`; }).join("");
  document.getElementById("memory-state").textContent = "";
  document.getElementById("memory-content").hidden = false;
}

function renderReceipt(envelope) {
  const r = envelope.data;
  document.getElementById("change-answer").innerHTML = `<p><strong>${esc(nice(r.conclusion?.status))}</strong></p><p>${esc(r.conclusion?.sustained?.[0]?.days?.length || 0)} days were ${esc(nice(r.conclusion?.sustained?.[0]?.direction))} for ${esc(nice(r.conclusion?.sustained?.[0]?.key))}.</p><span class="v2-unavailable">Cause: ${esc(nice(r.conclusion?.cause))}</span>`;
  const fields = [["Standing",r.current_standing?.fitness],["Reproducibility",r.reproducibility],["Knowledge cutoff",r.knowledge_horizon?.cutoff],["Known by",r.knowledge_horizon?.known_by],["Receipt",r.receipt_id],["Subject",r.subject?.label],["Lineage",r.lineage_access],["Withheld outside scope",r.missing_disputed_unavailable?.withheld_outside_scope]];
  document.getElementById("receipt-content").innerHTML = fields.map(([k,v]) => `<div><dt>${esc(k)}</dt><dd>${esc(nice(v))}</dd></div>`).join("");
}

function renderGraph(envelope) {
  const data = envelope.data;
  const nodes = Array.isArray(data.nodes) ? data.nodes : Object.values(data.nodes || {});
  const wanted = ["Observation","ObservationAssessment","Feature","RoutineVersion","ChangeRecord"];
  const chosen = wanted.map(label => nodes.find(n => n.label === label)).filter(Boolean).slice(0,4);
  document.getElementById("graph-content").innerHTML = chosen.length ? chosen.map(node => `<article class="v2-node"><span class="v2-node__type">${esc(node.label)}</span><h3>${esc(nice(node.role || node.state || node.result || "evidence record"))}</h3><p>${esc(node.id)}</p></article>`).join("") : `<p>No lineage nodes were returned.</p>`;
  document.getElementById("graph-note").textContent = `${nodes.length} returned nodes · ${(data.edges || []).length} exact edges · ${data.withheld_outside_scope || 0} inputs withheld outside scope.`;
}

function renderCapabilities(envelope) {
  const data=envelope.data;
  document.getElementById("capabilities-built").innerHTML=(data.implemented||[]).map(x=>`<li>${esc(nice(x))}</li>`).join("");
  document.getElementById("capabilities-future").innerHTML=(data.not_implemented||[]).map(x=>`<li>${esc(nice(x))}</li>`).join("");
}

async function start() {
  const mode = new URLSearchParams(location.search).get("source") === "api" ? "api" : "preview";
  document.querySelector(`[data-source-link="${mode}"]`)?.setAttribute("aria-current","true");
  const adapter = mode === "api" ? new HttpAdapter() : new PreviewAdapter();
  if (mode === "api") {
    document.getElementById("source-label").textContent="Live ReadAPI";
    document.getElementById("source-detail").textContent="No fixture fallback. If the transport is unavailable, values remain withheld.";
  }
  try {
    const capabilities=await adapter.read("capabilities");
    renderCapabilities(capabilities);
    if (mode === "api") throw new Error("Live overview transport is not available on this local static server");
    const [monitoringEnvelope,memoryEnvelope,receipt,lineage]=await Promise.all([adapter.read("monitoring"),adapter.read("memory"),adapter.read("receipt"),adapter.read("lineage")]);
    const memory=partitionMemory(memoryEnvelope);
    renderOverview(monitoringEnvelope,memory); renderMemory(memory); renderReceipt(receipt); renderGraph(lineage);
  } catch (error) {
    showState(document.getElementById("overview-state"),"error",`Values withheld: ${error.message}`);
    showState(document.getElementById("memory-state"),"error","Living Memory is unavailable from the selected source. No fixture was substituted.");
  }
}

if (typeof document !== "undefined") start();
