// Presentation regression tests for the shared evidence format (Notice, Prioritize, Explain).
// Inputs are SYNTHETIC: the frozen TRACE contract's output on TRACE's synthetic fixture, hand-written records and
// hand-written Notice episodes. These tests check presentation rules only. They are not clinical or
// human-subject validation. Run: node --test web/tests/*.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";

// ---- a minimal DOM, enough for the real render functions
class Node {
  constructor(tag) { this.tag = tag; this.children = []; this.className = ""; this.dataset = {}; this.attrs = {}; this._text = ""; }
  appendChild(c) { this.children.push(typeof c === "string" ? new Text(c) : c); return c; }
  append(...cs) { cs.forEach((c) => this.appendChild(c)); }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  set textContent(t) { this.children = []; this._text = t == null ? "" : String(t); }
  get textContent() { return this._text + this.children.map((c) => c.textContent).join(""); }
  all(pred, out = []) { if (pred(this)) out.push(this); this.children.forEach((c) => c.all && c.all(pred, out)); return out; }
  cls(name) { return this.all((n) => (n.className || "").split(" ").includes(name)); }
}
class Text { constructor(t) { this.textContent = t; } }
// Import first (the page scripts only auto-run when a document exists), then install the stand-in DOM.
const { renderEvidence, traceToItems, validateTraceDisplay, groupItems, CONTEXT_NOTE, TRACE_QUALIFICATION, TRACE_KIND, FINAL_MESSAGE } =
  await import("../public/assets/evidence-format.js");
const { existingItems, approvedItems, renderExplanation } = await import("../public/assets/explain.js");
const { evidenceLines, fromSynthetic, fromV3, validateV3Demo } = await import("../public/assets/notice.js");
globalThis.document = { createElement: (t) => new Node(t), createTextNode: (t) => new Text(t), createElementNS: (_, t) => new Node(t) };

const trace = () => JSON.parse(readFileSync(new URL("./fixtures/trace-display-synthetic.json", import.meta.url)));
const SKIP = "This does not show that the step was skipped.";
const activity = () => ({ key: "syn-1", task: 2, task_title: "Synthetic task", duration_s: 300, n_events: 7,
  typical_duration_range_s: [120, 240], priority_band: "review_first", sample_rank: 1, band_development_error_rate: 0.5 });
const ctx = { n: 16, documented_steps: "7 of the 53 documented task steps (tasks 1–8)" };

// ---------------------------------------------------------------- 1. mandatory qualifiers preserved
test("TRACE sentences keep their exact text, citations and evidence limitations in one block", () => {
  const d = trace();
  const r = traceToItems(d);
  assert.equal(r.ok, true, r.errors.join("; "));
  assert.deepEqual(r.items.map((i) => i.text), d.sentences.map((s) => s.text), "text unchanged, order unchanged");
  const root = new Node("div");
  renderEvidence(root, r.items, { qualifiers: r.qualifiers });
  const blocks = root.cls("evi");
  assert.equal(blocks.length, d.sentences.length);
  const lim = Object.fromEntries(d.evidence.map((e) => [e.id, e.limitation]));
  d.sentences.forEach((s) => {
    const b = blocks.find((x) => x.cls("evi__text")[0].textContent === s.text);
    assert.ok(b, `block for: ${s.text.slice(0, 40)}`);
    for (const id of s.ids) assert.ok(b.cls("evi__cite").some((c) => c.textContent === id), `citation ${id} in the same block`);
    for (const id of s.ids) assert.ok(b.cls("evi__qual").some((q) => q.textContent === lim[id]), `limitation of ${id} in the same block`);
  });
});

test("the frozen qualification is shown whole, and a changed one is refused", () => {
  const r = traceToItems(trace());
  const root = new Node("div");
  renderEvidence(root, r.items, { qualifiers: r.qualifiers });
  assert.deepEqual(root.cls("evf__qual").map((q) => q.textContent), [TRACE_QUALIFICATION]);
  const cut = trace(); cut.qualification = cut.qualification.split(". ")[0] + ".";
  assert.equal(validateTraceDisplay(cut).ok, false, "a shortened qualification is not accepted");
  assert.equal(traceToItems(cut).items.length, 0, "nothing is shown from a refused output");
});

test("a missing-sensor statement keeps its frozen wording, including that a skip is not shown", () => {
  const r = traceToItems(trace());
  const ccs = r.items.filter((i) => i.source === "CANNOT_CONFIRM_STEP");
  assert.ok(ccs.length >= 1);
  const silent = ccs.find((i) => i.text.includes("recorded no event"));
  assert.ok(silent.text.includes(SKIP), "the qualifier stays inside the sentence");
  assert.equal(silent.kind, "unknown");
  assert.ok(silent.qualifiers.includes("No recorded event in this window does not establish an omitted action."));
});

// ---------------------------------------------------------------- 2. missing evidence and insufficient history
test("an empty or failed TRACE output shows its abstention and no statements", () => {
  const d = trace(); d.status = "empty"; d.sentences = []; d.evidence = []; d.abstention = "No substantive verified explanation.";
  const r = traceToItems(d);
  assert.equal(r.ok, true);
  const root = new Node("div");
  renderEvidence(root, r.items, { qualifiers: r.qualifiers, abstention: r.abstention });
  assert.equal(root.cls("evi").length, 0);
  assert.equal(root.cls("evf__abstain")[0].textContent, "No substantive verified explanation.");
  assert.equal(root.cls("evf__qual")[0].textContent, TRACE_QUALIFICATION, "the qualification still shows");
  const bad = trace(); bad.sentences[0].ids = ["ffffff:99"];
  assert.equal(validateTraceDisplay(bad).ok, false, "a sentence citing missing evidence is refused");
});

test("insufficient personal history and missing references are stated, never filled in", () => {
  const syn = fromSynthetic({ contract_version: "0.2-provisional", data_kind: "synthetic_illustration", label: "SYNTHETIC",
    provenance: "test.", focus_category: "SLEEP", reference_coverage: 0.8, episodes: [
      { order: 1, category: "BATHE", time_of_day: "evening", recorded_min: 50, personal: null, population: { lo: 10, hi: 40 } },
      { order: 2, category: "COOK", time_of_day: "evening", recorded_min: 20, personal: null, population: null }] });
  const a = evidenceLines(syn.episodes[0], "switch", false);
  assert.ok(a.some((l) => l.kind === "unknown" && /Personal reference not yet available: fewer than 20/.test(l.text)));
  assert.ok(a.some((l) => l.kind === "computed" && /population reference/.test(l.text)));
  assert.ok(a.some((l) => l.kind === "unknown" && /not known/.test(l.text)), "the reason for a difference is unknown");
  const b = evidenceLines(syn.episodes[1], "population", false);
  assert.ok(b.some((l) => l.kind === "unknown" && /No reference available/.test(l.text)));
  assert.ok(!b.some((l) => l.kind === "computed"));
});

test("Notice: annotated duration, computed comparison and unknown reason are separate kinds; a boundary note stays with its mark", () => {
  const f = { focus_category: "SLEEP", notice: "n", display_note: "d", episodes: [
    { order: 1, local_start_approx: "07:00", category: "TOILET", observed_approx: "3.9 min",
      m0: { reference_approx: ["0.4 min", "3.9 min"], position: "high", boundary_note: "Synthetic: equal after rounding; the unrounded value is above." },
      m1: { reference_approx: ["0.4 min", "4.1 min"], position: "inside" } }] };
  assert.equal(validateV3Demo(f).ok, true);
  const lines = evidenceLines(fromV3(f).episodes[0], "both", true);
  assert.deepEqual(lines.map((l) => l.kind), ["observed", "computed", "computed", "unknown"]);
  assert.equal(lines[0].text, "Annotated duration 3.9 min.", "the supplied string, not reformatted");
  const pop = lines.find((l) => /population/.test(l.text));
  assert.match(pop.text, /^Longer than/, "the frozen position is used, not recomputed from rounded values");
  assert.equal(pop.note, f.episodes[0].m0.boundary_note);
  for (const l of lines) assert.doesNotMatch(l.text, /error|alert|warning|abnormal|danger|risk|emergency|skipped/i);
});

// ---------------------------------------------------------------- 3. ranking attribution kept apart from context
test("Prioritize/Explain: only task and duration are ranking inputs; sensor counts are recorded context", () => {
  const items = existingItems(activity(), ctx);
  const rank = items.filter((i) => i.kind === "ranking"), obs = items.filter((i) => i.kind === "observed");
  assert.ok(rank.some((i) => /two inputs only: the documented task and the recorded duration/.test(i.text)));
  assert.ok(!rank.some((i) => /sensor events were recorded/.test(i.text)), "sensor observations are not ranking items");
  assert.ok(obs.some((i) => /sensor events were recorded/.test(i.text)));
  const root = new Node("div");
  renderExplanation(root, activity(), ctx, { state: 1 }, null);
  const sec = root.all((n) => n.dataset && n.dataset.kind === "ranking" && n.tag === "section")[0];
  assert.equal(sec.cls("evg__note")[0].textContent, CONTEXT_NOTE);
  assert.deepEqual(root.all((n) => n.tag === "section").map((s) => s.dataset.kind), ["ranking", "observed", "computed", "unknown"]);
});

test("TRACE sensor context is never placed among ranking reasons", () => {
  const r = traceToItems(trace());
  for (const i of r.items) {
    if (["GAP_IS", "SENSOR_COUNT_IS", "ORDER_OBSERVED", "REPEAT_OBSERVED", "SENSOR_NOT_RECORDED"].includes(i.source)) assert.notEqual(i.kind, "ranking", i.source);
  }
  assert.deepEqual(Object.entries(TRACE_KIND).filter(([, k]) => k === "ranking").map(([t]) => t).sort(), ["RANK_DURATION_EFFECT", "RANK_REASON"]);
  const e = { evidence: [{ id: "x1", type: "event", provenance: "p", event_index: 3, t_s: 1 }], ranking_rationale: [{ id: "r", text: "R.", evidence_ids: [] }],
    verified_statements: [], sensor_context: [{ id: "c", text: "Context.", evidence_ids: ["x1"] }], uncertainty_statements: [] };
  const ctxItem = approvedItems(activity(), e).find((i) => i.text === "Context.");
  assert.equal(ctxItem.kind, "observed");
  assert.deepEqual(ctxItem.qualifiers, ["Context for human review. It did not influence the priority."]);
});

test("the site never writes a cannot-confirm-step statement of its own", () => {
  const dir = new URL("../public/assets/", import.meta.url);
  for (const f of readdirSync(dir).filter((x) => x.endsWith(".js") && x !== "evidence-format.js")) {
    const src = readFileSync(new URL(f, dir), "utf8");
    assert.doesNotMatch(src, /CANNOT_CONFIRM_STEP|cannot be confirmed from the sensors/, f);
    // "skipped" may appear only in a denial ("cannot show that a step was skipped")
    for (const m of src.matchAll(/.{0,40}\bskipped\b/g)) assert.match(m[0], /(cannot|not|never) (show|infer|establish)[^.]*skipped/, `${f}: ${m[0]}`);
  }
  const items = existingItems(activity(), ctx);
  assert.ok(!items.some((i) => i.source === "CANNOT_CONFIRM_STEP"));
  assert.ok(items.some((i) => i.kind === "unknown" && /Which task steps were carried out/.test(i.text)), "the general limit stays general");
});

// ---------------------------------------------------------------- 4. nothing hidden or shortened
test("every kind keeps its items; grouping drops nothing", () => {
  const r = traceToItems(trace());
  assert.equal(groupItems(r.items).reduce((n, g) => n + g.items.length, 0), r.items.length);
  assert.equal(FINAL_MESSAGE, "Unspoken defines not only what it can infer, but what it is not allowed to infer.");
});
