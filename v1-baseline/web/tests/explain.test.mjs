// Unit tests for the explanation adapter and shared helpers. Run: node --test web/tests/
// The fixture below is SYNTHETIC test data for the contract shape only. It is not an explanation of any real
// activity, it is not a TRACE or E0 output, and it is never served by the site.
import { test } from "node:test";
import assert from "node:assert/strict";
import { validateExplanationFile, resolveState, existingEvidence, CONTRACT_VERSION } from "../public/assets/explain.js";
import { makeStatus, compareToRange, budgetCount, loadJSON } from "../public/assets/core.js";

const synthetic = () => ({
  contract_version: CONTRACT_VERSION,
  method: "E3",
  algorithm_version: "synthetic-test-0",
  evaluation_status: "approved_for_integration",
  explanations: [{
    activity_ref: "r99",
    verification_status: "verified",
    ranking_rationale: [{ id: "k1", text: "SYNTHETIC ranking line.", evidence_ids: ["v1"] }],
    verified_statements: [{ id: "s1", kind: "observed_fact", text: "SYNTHETIC fact.", evidence_ids: ["v2"] }],
    sensor_context: [],
    uncertainty_statements: [{ id: "u1", text: "SYNTHETIC uncertainty.", evidence_ids: [] }],
    evidence: [
      { id: "v1", type: "ranking", provenance: "synthetic" },
      { id: "v2", type: "event", provenance: "synthetic", event_index: 3, t_s: 12.5 },
    ],
  }],
});

const status = (state, e3 = "approved_for_integration", e0 = "implemented_not_evaluated") => makeStatus({
  status_labels: { approved_for_integration: "Approved for integration", implemented_not_evaluated: "Implemented but not evaluated" },
  items: { explanation_trace_e3: { status: e3 }, explanation_e0: { status: e0 } },
  explanation: { state },
});

test("a well-formed file passes the contract check", () => {
  const v = validateExplanationFile(synthetic(), "E3");
  assert.deepEqual(v.errors, []);
  assert.equal(v.ok, true);
});

test("unknown fields, free text and dangling evidence are rejected", () => {
  const f = synthetic();
  f.explanations[0].free_text = "anything";
  f.explanations[0].verified_statements[0].evidence_ids = ["nope"];
  f.explanations[0].verified_statements[0].confidence = 0.9;
  f.extra = 1;
  const v = validateExplanationFile(f, "E3");
  assert.equal(v.ok, false);
  assert.ok(v.errors.some((e) => e.includes("unknown field free_text")));
  assert.ok(v.errors.some((e) => e.includes("evidence nope")));
  assert.ok(v.errors.some((e) => e.includes("unknown field confidence")));
  assert.ok(v.errors.some((e) => e.includes("unknown file field: extra")));
});

test("missing fields, empty text, unknown kinds and wrong method are rejected", () => {
  const f = synthetic();
  delete f.explanations[0].evidence;
  f.explanations[0].verified_statements[0].text = "  ";
  f.explanations[0].verified_statements[0].kind = "inference";
  const v = validateExplanationFile(f, "E0");
  assert.equal(v.ok, false);
  assert.ok(v.errors.some((e) => e.includes("method must be E0")));
  assert.ok(v.errors.some((e) => e.includes("missing field evidence")));
  assert.ok(v.errors.some((e) => e.includes("text must be non-empty")));
  assert.ok(v.errors.some((e) => e.includes("unknown kind")));
});

test("a factual statement without evidence is rejected; an uncertainty statement may have none", () => {
  const f = synthetic();
  f.explanations[0].verified_statements[0].evidence_ids = [];
  const v = validateExplanationFile(f, "E3");
  assert.ok(v.errors.some((e) => e.includes("needs at least one evidence id")));
  assert.ok(!v.errors.some((e) => e.includes("uncertainty_statements")));
});

test("state resolution never goes past research status or a failed contract check", () => {
  assert.equal(resolveState(status(1), synthetic()).state, 1);
  assert.equal(resolveState(status(3, "implemented_not_evaluated"), synthetic()).state, 1);
  assert.equal(resolveState(status(3), null).state, 1);
  const bad = synthetic(); bad.contract_version = "9";
  assert.equal(resolveState(status(3), bad).state, 1);
  assert.equal(resolveState(status(3), synthetic()).state, 3);
  assert.equal(resolveState(status(1), synthetic()).fallback, undefined, "a chosen state 1 is not a fallback");
  assert.match(resolveState(status(3, "implemented_not_evaluated"), synthetic()).reason, /not approved/);
  assert.equal(resolveState(status(3), null).fallback, true);
  assert.equal(resolveState(status(2, "approved_for_integration", "implemented_not_evaluated"), synthetic()).state, 1);
});

test("unknown research-status items are unavailable, never approved", () => {
  const s = makeStatus({ items: {} });
  assert.equal(s.status("anything"), "unavailable");
  assert.equal(s.approved("anything"), false);
  assert.equal(makeStatus({ explanation: { state: 7 } }).explanationState(), 1);
});

test("existing evidence states facts and limits, and never ties sensors to the ranking", () => {
  const a = { key: "r01", sample_rank: 1, task: 7, task_title: "Prepare soup", duration_s: 700,
    typical_duration_range_s: [256, 590], priority_band: "review_first", band_development_error_rate: 0.7, n_events: 99 };
  const f = existingEvidence(a, { n: 16, documented_steps: "7 of the 53 documented task steps" });
  assert.match(f.reference[0], /is above this range/);
  assert.match(f.ranking[1], /Sensor events are not an input/);
  assert.ok(f.unconfirmed.some((l) => /health, safety/.test(l)));
  const all = [...f.ranking, ...f.observed, ...f.reference].join(" ");
  assert.doesNotMatch(all, /because|caused|increased the|\bsafe\b|(was|is|were) error-free/i);
});

test("helpers: range comparison and budget counts", () => {
  assert.equal(compareToRange(5, [6, 9]), "below");
  assert.equal(compareToRange(7, [6, 9]), "within");
  assert.equal(compareToRange(10, [6, 9]), "above");
  assert.equal(compareToRange(10, null), "unavailable");
  assert.equal(budgetCount(0.1, 16), 2);
  assert.equal(budgetCount(0.3, 16), 5);
  assert.equal(budgetCount(1, 16), 16);
  assert.equal(budgetCount(0.1, 3), 1);
});

test("loadJSON reports HTTP and parse failures as readable errors", async () => {
  await assert.rejects(loadJSON("x.json", async () => ({ ok: false, status: 404 })), /unavailable \(HTTP 404\)/);
  await assert.rejects(loadJSON("x.json", async () => ({ ok: true, json: async () => { throw new Error(); } })), /not valid data/);
  await assert.rejects(loadJSON("x.json", async () => { throw new Error(); }), /Could not reach/);
});

// Integration gate: any explanation file actually shipped in public/data must pass the contract and fit the real
// review sample (known activity keys, event indexes inside that activity's timeline). Skipped while none is shipped.
test("shipped explanation files pass the contract and match the review sample", async () => {
  const { readFileSync, existsSync } = await import("node:fs");
  const data = new URL("../public/data/", import.meta.url);
  const sample = JSON.parse(readFileSync(new URL("review-sample.json", data)));
  const byKey = Object.fromEntries(sample.activities.map((a) => [a.key, a]));
  for (const [name, method] of [["explanations-e0.json", "E0"], ["explanations-e3.json", "E3"]]) {
    const url = new URL(name, data);
    if (!existsSync(url)) continue;
    const file = JSON.parse(readFileSync(url));
    const v = validateExplanationFile(file, method);
    assert.ok(v.ok, `${name}: ${v.errors.join("; ")}`);
    for (const e of file.explanations) {
      const a = byKey[e.activity_ref];
      assert.ok(a, `${name}: unknown activity_ref ${e.activity_ref}`);
      for (const ev of e.evidence) {
        if (ev.type === "event") assert.ok(ev.event_index >= 0 && ev.event_index < a.timeline.length, `${name}: ${e.activity_ref} event_index ${ev.event_index} out of range`);
      }
    }
  }
});
