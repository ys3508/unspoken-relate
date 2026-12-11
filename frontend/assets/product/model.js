// Household model: the engine reads that several views share, cached per authorisation epoch and
// data generation. A command invalidates the generation; an epoch change discards everything.
import {app, read, post, entryFor, StaleResponse} from "./app.js";
import {logicalOf} from "./format.js";

const cache = new Map();
let generation = 0;
app.bus.addEventListener("epoch", () => cache.clear());
app.bus.addEventListener("command", () => invalidate());
export function invalidate() { generation += 1; cache.clear(); app.bus.dispatchEvent(new CustomEvent("data")); }

// A shared read belongs to the load that started it. If that load is superseded (a newer route load
// or a reconnection retry), its read is withdrawn; a caller whose own ticket is still live then reads
// again with its own ticket instead of inheriting the withdrawal (F-01: an empty panel, no error).
async function cached(key, t, fn) {
  const k = `${app.epoch}|${generation}|${key}`;
  if (!cache.has(k)) cache.set(k, fn().catch(e => { cache.delete(k); throw e; }));
  try { return await cache.get(k); }
  catch (e) { if (e instanceof StaleResponse && t?.live?.()) return cached(key, t, fn); throw e; }
}
export class NoEntry extends Error {
  constructor(what) { super(`No ${what} entry point is published for this household`); this.kind = "no_entry"; this.error = {code: "no_entry_point"}; }
}
export const cachedRead = (kind, params, t) => cached(`${kind}|${JSON.stringify(params)}`, t, () => read(kind, params, t));
export const cachedPost = (route, body, t) => cached(`POST ${route}|${JSON.stringify(body)}`, t, () => post(route, body, t));

/** Household knowledge time: when new records are placed. Starts at the bundle's first cut-off. */
export function clock() {
  const e = entryFor(); const first = e?.memory?.[0]?.first_cutoff || e?.care?.[0]?.first_cutoff || "2026-03-17T00:00:00Z";
  if (!app.clock || app.clock < first) app.clock = new Date(Date.parse(first) + 18 * 3600e3).toISOString();
  return app.clock;
}
export function advanceClock(iso) { if (!app.clock || iso > app.clock) app.clock = iso; }

export async function memory(t, asOf) {
  const req = entryFor()?.memory?.[0]; if (!req) throw new NoEntry("Living Memory");
  const env = await cachedRead("memory_objects", {request_id: req.request_id, ...(asOf ? {as_of: asOf} : {})}, t);
  const all = Object.values(env.data || {});
  const by = l => all.filter(x => x.label === l);
  const baselines = by("RoutineVersion");
  return {env, request: req, all, summaries: by("Feature").sort((a, b) => String(a.window?.[0]).localeCompare(String(b.window?.[0]))),
    baselines, reference: baselines.find(b => b.stage === "reference"), candidate: baselines.find(b => b.stage === "candidate"),
    approved: baselines.find(b => b.stage === "approved"), change: by("ChangeRecord")[0] || null};
}
export async function changeKey(t) { const m = await memory(t); if (!m.change) throw new NoEntry("change record"); return logicalOf(m.change.id); }
export async function hypotheses(t, asOf) {
  const key = await changeKey(t);
  return cachedRead("hypotheses", {change_key: key, ...(asOf ? {as_of: asOf} : {})}, t);
}
export async function evidenceRequests(t) { return cachedRead("evidence_requests", {change_key: await changeKey(t)}, t); }
export async function findings(t) { return cachedRead("investigation_findings", {change_key: await changeKey(t)}, t); }
export async function care(t, asOf) {
  const req = entryFor()?.care?.[0]; if (!req) throw new NoEntry("care decision");
  return cachedRead("care", {request_id: req.request_id, ...(asOf ? {as_of: asOf} : {})}, t);
}
export async function selfAudit(t) { return cachedRead("self_audit", {cutoff: clock()}, t); }
