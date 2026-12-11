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
