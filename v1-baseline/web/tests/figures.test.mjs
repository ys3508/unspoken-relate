// Every [data-fig] slot is filled from the real data/evidence.json (frozen aggregates), never typed into a page.
// Run: node --test web/tests/*.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { FIGURES, fillFigures } from "../public/assets/figures.js";

const ev = JSON.parse(readFileSync(new URL("../public/data/evidence.json", import.meta.url)));
// The loader in figures.js attaches the separate longitudinal aggregates the same way.
ev.longitudinal = JSON.parse(readFileSync(new URL("../public/data/longitudinal-results.json", import.meta.url)));
ev.canonical = JSON.parse(readFileSync(new URL("../public/data/canonical-reporting.json", import.meta.url)));
for (const [k, f] of [["sample", "review-sample"], ["noticeDay", "longitudinal-demo-v3"], ["replay", "replay-example"], ["layout", "sensor-layout"], ["taskProps", "task-proportions"], ["verification", "verification-run"], ["rhythm", "rhythm-card"]])
  ev[k] = JSON.parse(readFileSync(new URL(`../public/data/${f}.json`, import.meta.url)));

test("every figure renders from evidence.json", () => {
  for (const [key, fn] of Object.entries(FIGURES)) {
    const s = fn(ev);
    assert.equal(typeof s, "string", key);
    assert.ok(s.length && !/NaN|undefined/.test(s), `${key}: ${s}`);
  }
});

test("figures match the frozen results as previously published", () => {
  const f = (k) => FIGURES[k](ev);
  assert.equal(f("a.m0"), "24.8%");
  assert.equal(f("a.m0_ci"), "[17.5%, 32.2%]");
  assert.equal(f("a.m0_alerts_ci"), "[5.0, 11.3]");
  assert.equal(f("a.m0_missed"), "72%");
  assert.equal(f("a.delay_min"), "6½");
  assert.equal(f("a.top_rate"), "65%");
  assert.equal(f("a.routine_ci"), "[15%, 24%]");
  assert.equal(f("b.p1_ci"), "[7.5%, 27.3%]");
  assert.equal(f("llm.gap_range"), "0.13 to 0.18");
  assert.equal(f("llm.baseline"), "0.775 [0.720, 0.825]");   // canonical L0
  assert.equal(f("llm.spend"), "USD 7.55");
  assert.equal(f("steps.with_sensor") + "/" + f("steps.total"), "7/53");
});

test("longitudinal figures read as the owner's final integration decision states them", () => {
  const f = (k) => FIGURES[k](ev);
  assert.equal(f("lg.households"), "28");
  assert.equal(f("lg.activities"), "85,801");
  assert.equal(f("lg.is_m0") + " vs " + f("lg.is_m1"), "4.035 vs 3.522");
  assert.equal(f("lg.is_diff"), "−0.513");
  assert.equal(f("lg.is_diff_ci"), "[−0.672, −0.373]");
  assert.equal(f("lg.gap_m0") + " vs " + f("lg.gap_m1"), "5.29 vs 1.63");
  assert.equal(f("lg.gap_diff") + " " + f("lg.gap_diff_ci"), "−3.65 [−4.95, −2.35]");
  assert.equal(f("lg.is_relative"), "12.7%");
  assert.equal(f("lg.hc_unfav") + "/" + f("lg.hc_total"), "61/278");
  assert.equal(f("lg.flags_diff_ci"), "[−9.92, +1.43]");
  assert.equal(f("lg.abstain_rate") + " / " + f("lg.abstain_home_mean"), "6.83% / 11.67%");
});

test("missing data shows a dash, never a guess", () => {
  const els = [{ dataset: { fig: "a.m0" }, textContent: "…" }, { dataset: { fig: "no.such" }, textContent: "…" }];
  const root = { querySelectorAll: () => els };
  const orig = console.error; console.error = () => {};
  try {
    assert.deepEqual(fillFigures(root, null), ["a.m0", "no.such"]);
    assert.equal(els[0].textContent, "—");
    assert.deepEqual(fillFigures(root, ev), ["no.such"]);
    assert.equal(els[0].textContent, "24.8%");
  } finally { console.error = orig; }
});

test("numbers written into the pages are exactly what the data files produce", async () => {
  const { bake, pages, loadEvidence } = await import("../scripts/bake_figures.mjs");
  const e = loadEvidence();
  let slots = 0;
  for (const f of pages()) {
    const src = readFileSync(new URL(`../public/${f}`, import.meta.url), "utf8");
    assert.equal(bake(src, e), src, `${f}: run node web/scripts/bake_figures.mjs`);
    assert.ok(!/data-fig="[^"]+"[^>]*>…</.test(src), `${f}: an unfilled figure slot`);
    slots += (src.match(/data-baked/g) || []).length;
  }
  assert.ok(slots > 100, `only ${slots} baked slots`);
});

test("a figure written at build time is kept when the data cannot be loaded", () => {
  const els = [{ dataset: { fig: "a.m0", baked: "" }, textContent: "24.8%" }];
  const root = { querySelectorAll: (sel) => (sel === "[data-fig]" ? els : []) };
  const orig = console.error; console.error = () => {};
  try {
    assert.deepEqual(fillFigures(root, {}), ["a.m0"]);
    assert.equal(els[0].textContent, "24.8%");
  } finally { console.error = orig; }
});
