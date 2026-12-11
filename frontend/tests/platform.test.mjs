import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {STATES, stateOf, stateBadge, presentable} from "../assets/platform/states.js";
import {createClient, TransportError} from "../assets/platform/transport.js";
import {CommandTracker} from "../assets/platform/commands.js";
import {CAPABILITIES, availability, forWorkflow} from "../assets/platform/capabilities.js";
import {WHATIF_OPERATIONS, recordOutcome} from "../assets/platform/whatif.js";
import {buildModel, layout, filterRoles} from "../assets/platform/graph.js";
import * as C from "../assets/platform/components.js";

const BIND = {api: "unspoken.api/1", accepted: ["unspoken.read/0.3-provisional"], routes: {capabilities: "/caps", command: "/cmd", command_status: "/cmd/status", thing: "/thing"}};
const env = (data, extra = {}) => ({contract: "unspoken.read/0.3-provisional", kind: "x", synthetic: true, data, ...extra});
const fakeFetch = responses => { const calls = []; const f = async (url, init) => { calls.push({url, init}); const r = responses.shift(); if (r instanceof Error) throw r; return {ok: r.status < 400, status: r.status, json: async () => r.body}; }; f.calls = calls; return f; };

// ---------------------------------------------------------------- states
test("all eleven execution states exist and unknown engine freshness never becomes live", () => {
  assert.deepEqual(Object.keys(STATES).sort(), ["failed", "historical", "hypothetical", "live", "pending", "refused", "snapshot", "stale", "superseded", "unavailable", "unknown"]);
  assert.equal(stateOf({freshness: "current"}), "live");
  assert.equal(stateOf({freshness: "pending_revision", source: "snapshot"}), "pending");
  assert.equal(stateOf({freshness: "something_new"}), "unknown");
  assert.equal(stateOf({}), "unknown");
  assert.equal(stateOf({freshness: "current", source: "snapshot"}), "snapshot");
  assert.equal(stateOf({freshness: "current", refused: true}), "refused");
  assert.equal(presentable("pending").showValue, false);
  assert.equal(presentable("snapshot").asCurrent, false);
});
test("state badges carry a text label and an accessible description (not colour alone)", () => {
  for (const s of Object.keys(STATES)) {
    const html = stateBadge(s);
    assert.match(html, /role="status"/); assert.match(html, new RegExp(`>${STATES[s].label}<`)); assert.match(html, /aria-label="[^"]+: [^"]+"/);
  }
  assert.match(stateBadge("bogus"), /data-state="unknown"/);
});

// ---------------------------------------------------------------- transport
test("an unbound client refuses every call instead of synthesising data", async () => {
  const c = createClient({fetchImpl: fakeFetch([])});
  await assert.rejects(c.request("thing"), e => e.kind === "contract_not_bound");
  assert.throws(() => c.bind({api: "x"}), TransportError);
});
test("contract validation: same major accepted, other major rejected, synthetic flag required", async () => {
  const c = createClient({fetchImpl: fakeFetch([{status: 200, body: env({})}, {status: 200, body: {...env({}), contract: "unspoken.read/1.0"}}, {status: 200, body: {contract: "unspoken.read/0.4", kind: "x", data: {}}}])}).bind(BIND);
  assert.equal((await c.request("thing")).kind, "x");
  await assert.rejects(c.request("thing"), e => e.kind === "contract_mismatch");
  await assert.rejects(c.request("thing"), e => e.kind === "malformed");
});
test("HTTP errors map to typed kinds; refusals are not empty data", async () => {
  const f = fakeFetch([{status: 403, body: {error: {code: "scope_not_granted"}}}, {status: 406, body: {error: {supported: ["unspoken.read/0.3"]}}},
                       {status: 409, body: {error: {code: "command_conflict"}}}, {status: 401, body: {}}, {status: 500, body: {}}, new Error("offline")]);
  const c = createClient({fetchImpl: f}).bind(BIND);
  c.setSession({token: "t"});
  for (const kind of ["refused", "unsupported_version", "command_conflict", "session_expired", "http", "network"])
    await assert.rejects(c.request("thing"), e => e.kind === kind, kind);
  assert.equal(c.session, null, "a rejected session is dropped");
  assert.match(f.calls[0].init.headers["Authorization"], /^Bearer t$/);
  assert.equal(f.calls[0].init.headers["Accept-Contract"], "unspoken.read/0.3-provisional");
});
test("capability discovery drives availability; unbound means unavailable for all eighteen", async () => {
  const c = createClient({fetchImpl: fakeFetch([{status: 200, body: env({implemented: ["observation_assessment", "coverage", "monitoring_summary"]})}])});
  assert.ok(CAPABILITIES.every(cap => availability(cap, c) === "unavailable"));
  c.bind(BIND); await c.discover();
  assert.equal(availability(CAPABILITIES.find(x => x.id === "observability"), c), "live");
  assert.equal(availability(CAPABILITIES.find(x => x.id === "whatif"), c), "unavailable");
});
test("an expired session is refused before any request", async () => {
  const f = fakeFetch([]);
  const c = createClient({fetchImpl: f}).bind(BIND);
  c.setSession({token: "t", expiresAt: "2000-01-01T00:00:00Z"});
  await assert.rejects(c.request("thing"), e => e.kind === "session_expired");
  assert.equal(f.calls.length, 0);
});

// ---------------------------------------------------------------- commands
test("a retried command re-sends the same id; a reused id for a different body is refused", async () => {
  const f = fakeFetch([new Error("offline"), {status: 200, body: env({outcome: "accepted", revision: "pending"})}]);
  const t = new CommandTracker({client: createClient({fetchImpl: f}).bind(BIND), idFactory: () => "cmd-1"});
  const first = await t.submit("care_event", {a: 1});
  assert.equal(first.revision, "retryable");
  const second = await t.retry("cmd-1");
  assert.deepEqual([second.outcome, second.revision, second.attempts], ["accepted", "pending", 2]);
  assert.deepEqual(f.calls.map(c => JSON.parse(c.init.body).command_id), ["cmd-1", "cmd-1"]);
  await assert.rejects(t.submit("care_event", {a: 2}, {id: "cmd-1"}));
});
test("unknown revision strings from the service are not adopted", async () => {
  const t = new CommandTracker({client: createClient({fetchImpl: fakeFetch([{status: 200, body: env({outcome: "accepted", revision: "done-ish"})}])}).bind(BIND), idFactory: () => "c"});
  assert.equal((await t.submit("k", {})).revision, null);
});

// ---------------------------------------------------------------- registry
test("eighteen capabilities, each in at least one workflow, each with backend needs", () => {
  assert.equal(CAPABILITIES.length, 18);
  assert.equal(new Set(CAPABILITIES.map(c => c.id)).size, 18);
  for (const c of CAPABILITIES) { assert.ok(c.workflows.length && c.needs.length, c.id); }
  for (const w of ["caregiver", "investigator", "researcher"]) assert.ok(forWorkflow(w).length >= 3, w);
});
test("eleven What-if operations: ten transformations plus the baseline parity control", () => {
  assert.equal(WHATIF_OPERATIONS.length, 11);
  assert.deepEqual(WHATIF_OPERATIONS.filter(o => o.role === "control").map(o => o.kind), ["baseline"]);
  assert.deepEqual(WHATIF_OPERATIONS.map(o => o.kind), ["baseline", "additive", "scoped_removal", "substitution", "source_ablation", "modality_ablation", "horizon_replay", "coverage_variation", "context_variation", "request_outcome", "capability"]);
  assert.equal(recordOutcome("applied"), "applied"); assert.equal(recordOutcome("removed"), "unknown");
});

// ---------------------------------------------------------------- graph
test("graph model keeps only response edges; dangling edges are reported, not invented", () => {
  const m = buildModel({nodes: [{id: "a"}, {id: "b"}, {id: "c"}], edges: [{from: "a", to: "b", rel: "SUPPORTED_BY"}, {from: "a", to: "z", rel: "CONTEXT_FOR"}, {from: "b", to: "c", rel: "NEW_ROLE"}]});
  assert.equal(m.nodes.length, 3); assert.equal(m.edges.length, 2); assert.deepEqual(m.dangling.map(e => e.to), ["z"]);
  assert.deepEqual(m.edges.map(e => e.role), ["supporting", "other"]);
  const p = layout(m, "a");
  assert.deepEqual([p.get("a").depth, p.get("b").depth, p.get("c").depth], [0, 1, 2]);
  assert.deepEqual(layout(m, "a"), p, "deterministic");
  assert.equal(filterRoles(m, ["supporting"]).edges.length, 1);
  const iso = layout(buildModel({nodes: [{id: "a"}, {id: "q"}], edges: []}), "a");
  assert.equal(iso.get("q").reachable, false);
});

// ---------------------------------------------------------------- components (a11y, withholding)
test("pending values are withheld; refusal and notification separation are rendered", () => {
  const html = C.careView({cases: [{case_key: "k#1", state: "OPEN", refusal: "not_authorised:no_grant_for_actor"}], notifications: [{notification_key: "n", state: "DELIVERED"}]}, "pending");
  assert.match(html, /withheld/); assert.doesNotMatch(html, />OPEN</); assert.match(html, /refused: not_authorised/); assert.match(html, /separate lifecycle/);
});
test("synthetic scientific fixtures are labelled as not genuine review", () => {
  assert.match(C.scienceClaim({id: "c1", source_origin: "SYNTHETIC_FIXTURE", review_basis: "fixture", status: "candidate"}, "live"), /synthetic fixture/);
});
test("tables have captions and header scope; graph nodes are keyboard reachable with labels", () => {
  const t = C.evidenceRequests([{id: "r", state: "OPEN"}], "live");
  assert.match(t, /<caption>/); assert.match(t, /scope="col"/);
  const m = buildModel({nodes: [{id: "a", label: "Obs"}, {id: "b", label: "Cov"}], edges: [{from: "a", to: "b", rel: "COVERAGE_BASIS"}]});
  const svg = C.graphSvg(m, layout(m, "a"), {selected: "a"});
  assert.match(svg, /role="img"/); assert.match(svg, /tabindex="0" role="button" aria-label="Obs a"/); assert.match(svg, /<title>COVERAGE_BASIS<\/title>/);
});
test("a refused What-if branch is shown as refused with its reason, never as hypothetical", () => {
  const h = C.whatifReport({refused: true, refusal_reason: "substitute_rejected", hypothetical_records: [{id: "x", outcome: "rejected"}]});
  assert.match(h, /data-state="refused"/); assert.match(h, /substitute_rejected/); assert.match(h, /x · rejected/);
  assert.equal((C.whatifPicker("baseline").match(/type="radio"/g) || []).length, 11);
});
test("responsive and reduced-motion rules exist", async () => {
  const css = await readFile(new URL("../assets/platform/platform.css", import.meta.url), "utf8");
  assert.match(css, /@media \(max-width:760px\)/); assert.match(css, /prefers-reduced-motion/);
});
test("the integration shell states it is not connected and binds no contract", async () => {
  const html = await readFile(new URL("../platform.html", import.meta.url), "utf8");
  assert.match(html, /not connected/i); assert.doesNotMatch(html, /\.bind\(/);
});
