// Graph model and layout for engine-supplied lineage. The browser never creates an edge: every
// edge drawn must come from the response. Unknown roles are kept and labelled, never dropped.
export const ROLE_CLASSES = {supporting: ["SUPPORTED_BY", "SUMMARISES", "BASELINE_FROM", "APPROVED_FROM", "COMPARED_AGAINST", "MONITORED"],
  contradicting: ["CONTRADICTED_BY"], coverage: ["COVERAGE_BASIS"], context: ["CONTEXT_FOR", "READ_REGISTRY"], excluded: ["EXCLUDED"],
  dependency: ["DEPENDS_ON"], revision: ["SUPERSEDES"]};
export function roleClass(rel) {
  for (const [k, v] of Object.entries(ROLE_CLASSES)) if (v.includes(rel)) return k;
  return "other";
}

/** Build a model from generic {nodes:[{id,...}], edges:[{from,to,rel}]}. Edges to nodes not in
 *  the response are reported (`dangling`), never invented as nodes. */
export function buildModel({nodes = [], edges = []} = {}) {
  const byId = new Map(nodes.map(n => [n.id, n]));
  const kept = [], dangling = [];
  for (const e of edges) (byId.has(e.from) && byId.has(e.to) ? kept : dangling).push({...e, role: roleClass(e.rel)});
  return {nodes: [...byId.values()], edges: kept, dangling};
}

/** Deterministic layered layout (longest path from the root, along response edges only). */
export function layout(model, rootId, {dx = 220, dy = 64} = {}) {
  const out = new Map(model.edges.map(e => [e.from, []]));
  for (const e of model.edges) out.get(e.from).push(e.to);
  const depth = new Map([[rootId, 0]]);
  const queue = [rootId];
  while (queue.length) {
    const id = queue.shift();
    for (const t of (out.get(id) || []).slice().sort()) {
      const d = depth.get(id) + 1;
      if (!depth.has(t) || depth.get(t) < d && d <= model.nodes.length) { depth.set(t, d); queue.push(t); }
    }
  }
  const cols = new Map();
  for (const n of model.nodes.slice().sort((a, b) => String(a.id).localeCompare(String(b.id)))) {
    const d = depth.has(n.id) ? depth.get(n.id) : -1;          // unreachable: own column, flagged
    if (!cols.has(d)) cols.set(d, []);
    cols.get(d).push(n.id);
  }
  const pos = new Map();
  for (const [d, ids] of cols) ids.forEach((id, i) => pos.set(id, {x: (d + 1) * dx, y: (i + 1) * dy, depth: d, reachable: d >= 0}));
  return pos;
}

/** Filter by role class without touching the response (for the role filter control). */
export function filterRoles(model, classes) {
  const keep = new Set(classes);
  return {...model, edges: model.edges.filter(e => keep.has(e.role))};
}

/** Merge an engine expansion response into a model (typed expansion). Nodes and edges are
 *  de-duplicated by id and (from, to, rel); nothing outside the response is added. */
export function mergeExpansion(model, response) {
  const more = buildModel({nodes: [...model.nodes, ...(response.nodes || [])],
                           edges: [...model.edges, ...model.dangling, ...(response.edges || [])].map(({role, ...e}) => e)});
  const seen = new Set();
  more.edges = more.edges.filter(e => { const k = `${e.from}\u0000${e.to}\u0000${e.rel}`; if (seen.has(k)) return false; seen.add(k); return true; });
  const nodes = new Map(more.nodes.map(n => [n.id, n]));
  return {...more, nodes: [...nodes.values()]};
}

/** Ids reachable from `id` along response edges (dependency inspection is the reverse direction). */
export function reach(model, id, {reverse = false} = {}) {
  const adj = new Map();
  for (const e of model.edges) { const [a, b] = reverse ? [e.to, e.from] : [e.from, e.to]; if (!adj.has(a)) adj.set(a, []); adj.get(a).push(b); }
  const out = new Set(), stack = [id];
  while (stack.length) for (const n of adj.get(stack.pop()) || []) if (!out.has(n)) { out.add(n); stack.push(n); }
  return out;
}

/** Diff of two models (version comparison or actual vs hypothetical). Purely structural: the
 *  engine decides what each side is; the browser only shows what differs between the responses. */
export function diff(a, b) {
  const ek = e => `${e.from}\u0000${e.to}\u0000${e.rel}`;
  const an = new Set(a.nodes.map(n => n.id)), bn = new Set(b.nodes.map(n => n.id));
  const ae = new Set(a.edges.map(ek)), be = new Set(b.edges.map(ek));
  return {addedNodes: [...bn].filter(x => !an.has(x)).sort(), removedNodes: [...an].filter(x => !bn.has(x)).sort(),
          addedEdges: b.edges.filter(e => !ae.has(ek(e))), removedEdges: a.edges.filter(e => !be.has(ek(e)))};
}

/** Highlight sets for an engine shared-ancestry answer; the classification comes from the engine
 *  (known shared, no known shared, unknown), never from absence of drawn edges. */
export function ancestryHighlight(answer) {
  const shared = new Set(answer?.shared_ids || []);
  return {shared, classification: answer?.classification || "unknown"};
}

/** A returned subgraph is complete only if the engine says so; otherwise it is partial and must be
 *  labelled as such (depth or fan-out limits, unauthorised or erased regions). */
export function completeness(response) {
  return response?.complete === true ? "complete" : "partial";
}
/** Client-side differences are structural only; they are not the engine's revision result. */
export function labelledDiff(a, b) { return {...diff(a, b), kind: "structural", authoritative: false}; }
