import test from "node:test";
import assert from "node:assert/strict";
import {status, isCurrentAnswer, withholds, statusStrip} from "../assets/platform/status.js";
import {INTERACTIONS, validate, renderOperationForm} from "../assets/platform/whatif-forms.js";
import {WHATIF_OPERATIONS} from "../assets/platform/whatif.js";
import {buildModel, mergeExpansion, reach, diff, ancestryHighlight} from "../assets/platform/graph.js";

test("five dimensions are represented independently and simultaneously", () => {
  const s = status({source: "snapshot", mode: "historical", freshness: "superseded", knowledge: "unresolved", outcome: "accepted"});
  assert.deepEqual(s, {source: "snapshot", mode: "historical", freshness: "superseded", knowledge: "unresolved", outcome: "accepted"});
  const html = statusStrip(s);
  for (const d of ["source", "mode", "freshness", "knowledge", "outcome"]) assert.match(html, new RegExp(`data-dim="${d}"`));
  assert.match(html, /aria-label="Status: Source Pinned snapshot, Mode Historical \(as of\), Freshness Superseded, Knowledge Unresolved, Request Accepted"/);
});
test("an unknown value is unknown only in its own dimension", () => {
  assert.deepEqual(status({source: "live", freshness: "brand_new", knowledge: "supported"}), {source: "live", freshness: "unknown", knowledge: "supported"});
});
test("current answer needs every dimension to agree; any one dimension can disqualify it", () => {
  const ok = {source: "live", mode: "actual", freshness: "current", knowledge: "contradicted", outcome: "ok"};
  assert.equal(isCurrentAnswer(ok), true, "knowledge can be contradicted and still be the current answer");
  for (const [d, v] of [["source", "snapshot"], ["mode", "hypothetical"], ["mode", "historical"], ["freshness", "stale"], ["outcome", "refused"]])
    assert.equal(isCurrentAnswer({...ok, [d]: v}), false, `${d}=${v}`);
  assert.equal(withholds({freshness: "pending_revision", knowledge: "supported"}), true);
  assert.equal(withholds({freshness: "superseded", source: "snapshot"}), false, "superseded history stays readable");
});

const SCHEMA = {type: "object", required: ["position"], additionalProperties: false,
  properties: {position: {type: "integer", minimum: 1, maximum: 120, title: "Journal position", description: "Replay up to this entry", "x-unspoken-role": "position"},
               note: {type: "string", minLength: 1}}};
test("every operation has a purpose-built interaction", () => {
  assert.deepEqual(Object.keys(INTERACTIONS).sort(), WHATIF_OPERATIONS.map(o => o.kind).sort());
  for (const k of Object.keys(INTERACTIONS)) assert.ok(INTERACTIONS[k].intro.length > 20, k);
});
test("schema validation: required, range, type, additional properties", () => {
  assert.deepEqual(validate(SCHEMA, {position: 5}), []);
  assert.deepEqual(validate(SCHEMA, {}), ["position: required"]);
  assert.deepEqual(validate(SCHEMA, {position: 500}), ["position: above 120"]);
  assert.deepEqual(validate(SCHEMA, {position: 1.5}), ["position: expected integer"]);
  assert.deepEqual(validate(SCHEMA, {position: 2, extra: 1}), ["extra: not allowed"]);
});
test("forms use purpose-built widgets from schema roles, labels and help text, never a JSON editor", () => {
  const f = renderOperationForm("horizon_replay", SCHEMA);
  assert.match(f, /data-widget="journal-scrubber"/); assert.match(f, /type="range" min="1" max="120"/);
  assert.match(f, /<label for="wf-position">Journal position/); assert.match(f, /aria-describedby="wf-position-h"/);
  assert.match(f, /role="alert"/); assert.doesNotMatch(f, /textarea/);
  assert.match(renderOperationForm("substitution", null), /available when the engine publishes its input schema/);
  assert.doesNotMatch(renderOperationForm("substitution", null), /<form/);
});

test("typed expansion merges only response content; dependency inspection follows reverse edges", () => {
  let m = buildModel({nodes: [{id: "d"}, {id: "o1"}], edges: [{from: "d", to: "o1", rel: "SUPPORTED_BY"}]});
  m = mergeExpansion(m, {nodes: [{id: "o1"}, {id: "c1"}], edges: [{from: "d", to: "o1", rel: "SUPPORTED_BY"}, {from: "o1", to: "c1", rel: "COVERAGE_BASIS"}]});
  assert.equal(m.nodes.length, 3); assert.equal(m.edges.length, 2);
  assert.deepEqual([...reach(m, "d")].sort(), ["c1", "o1"]);
  assert.deepEqual([...reach(m, "c1", {reverse: true})].sort(), ["d", "o1"]);
});
test("version and hypothetical comparison is a structural diff of two responses", () => {
  const a = buildModel({nodes: [{id: "x"}, {id: "y"}], edges: [{from: "x", to: "y", rel: "SUPPORTED_BY"}]});
  const b = buildModel({nodes: [{id: "x"}, {id: "z"}], edges: [{from: "x", to: "z", rel: "SUPPORTED_BY"}]});
  const d = diff(a, b);
  assert.deepEqual([d.addedNodes, d.removedNodes, d.addedEdges.length, d.removedEdges.length], [["z"], ["y"], 1, 1]);
});
test("shared ancestry classification comes from the engine, defaulting to unknown", () => {
  assert.equal(ancestryHighlight({}).classification, "unknown");
  assert.equal(ancestryHighlight({classification: "known_shared", shared_ids: ["o1"]}).shared.has("o1"), true);
});
