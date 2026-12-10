// Product-polish round (docs/product-polish/plan_v1.md, owner approval 2026-12-06). Run: node --test web/tests/*.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fromV3, outsideUnder, spotlightEpisode, rhythmLines } from "../public/assets/notice.js";
import { summary } from "../public/assets/observability.js";
import { CARD_SOURCE } from "../public/assets/explain-page.js";

const read = (p) => readFileSync(new URL(p, import.meta.url), "utf8");
const page = (f) => read(`../public/${f}`);
const json = (f) => JSON.parse(read(`../public/data/${f}`));
const PAGES = ["index.html", "notice.html", "prioritize.html", "explain.html", "replay.html", "evidence.html", "limits.html"];
const ASSETS = ["notice.js", "care-review.js", "explain-page.js", "replay.js", "observability.js"];
const status = json("research-status.json").items;

test("the new public items are recorded as approved, and the per-ten yield comparison is still pending", () => {
  for (const k of ["rhythm_card_ordinary", "rhythm_p2_results", "observability_summary"]) assert.equal(status[k].status, "approved_for_integration", k);
  assert.equal(status.attention_yield_comparison.status, "evaluation_pending");
  assert.match(status.canonical_reporting_evidence_lab.note, /Prioritize page/);
});

test("Notice: the switch counts come from the frozen positions (3 personal, 9 other households) and the example is computed", () => {
  const m = fromV3(json("longitudinal-demo-v3.json"));
  assert.equal(outsideUnder(m, "switch").length, 3);
  assert.equal(outsideUnder(m, "population").length, 9);
  const ep = spotlightEpisode(m);
  assert.equal(ep.category, "BATHE");
  assert.equal(ep.personal.position, "inside");
  assert.equal(ep.population.position, "high");
  assert.match(read("../public/assets/notice.js"), /It does not mean lower risk or fewer problems\./);
});

test("no unvalidated scores anywhere: no health, safety or risk score", () => {
  for (const f of PAGES) assert.doesNotMatch(page(f), /(health|safety|risk|wellness)\s+score/i, f);
  for (const f of ASSETS) assert.doesNotMatch(read(`../public/assets/${f}`), /(health|safety|risk|wellness)\s+score/i, f);
});

test("timeline card: only the ordinary day, no usual ranges, no night exits, no sensor silence", () => {
  const r = json("rhythm-card.json");
  const keys = JSON.stringify(r, (k, v) => v, 0).match(/"([a-z_]+)":/g).join(" ");   // field names only; the selection rule text may say how the day was picked
  for (const bad of ["most_different", "night", "usual", "sensors_silent", "distance_score"]) assert.ok(!keys.includes(bad), bad);
  assert.deepEqual(Object.keys(r.card).sort(), ["first_activity", "household", "quiet_between_front_door_events", "quiet_minutes", "selection"]);
  const lines = rhythmLines(r.card);
  assert.match(lines[0].not, /Not a confirmed wake-up time/);
  for (const l of lines.slice(1)) assert.match(l.not, /Not confirmed as time out of the home/);
  const n = page("notice.html");
  assert.match(n, /Another home, another day/);
  assert.match(n, /It is not part of the day above\./);
  for (const f of PAGES) assert.doesNotMatch(page(f), /most different day|times? (she|they) got up|night-time exits:? \d/i, f);
});

test("study 2 figures match the report (rounded) and are never added to study 1", () => {
  const f = json("rhythm-card.json").first_activity;
  assert.equal(f.hh.homes, 11);
  assert.equal(f.hh.personal_minus_group.homes_personal_better, 8);
  assert.equal(f.hh.personal_minus_group.mean.toFixed(2), "-1.27");
  assert.deepEqual(f.hh.personal_minus_group.ci.map((x) => x.toFixed(2)), ["-2.31", "-0.45"]);
  assert.deepEqual(f.rw_transfer.personal_minus_group.ci.map((x) => x.toFixed(2)), ["-1.35", "0.07"]);
  assert.deepEqual(json("rhythm-card.json").traceability, { days: 16390, agree: 16390 });
  const n = page("notice.html");
  assert.match(n, /They are not combined, and their household counts should not be added\./);
  assert.match(n, /that interval includes zero/);
  for (const f2 of PAGES) assert.doesNotMatch(page(f2), /\b39\b households|\b(28|11)\s*\+\s*(11|28)\b/, f2);
});

test("conversation starters are general, never tied to an activity or a health inference", () => {
  const n = page("notice.html");
  const talk = /<ul class="ntalk__list">([\s\S]*?)<\/ul>/.exec(n)[1];
  for (const w of ["sleep", "bath", "toilet", "hygiene", "medicine", "dress", "longer", "shorter", "usual"]) assert.ok(!talk.toLowerCase().includes(w), w);
  assert.match(n, /not drawn from the data above, and they say nothing about health/);
  assert.match(n, /Intended use\. Not yet studied with families\./);
  assert.match(page("index.html"), /Intended use\. Not yet studied with families\./);
});

test("Prioritize: findings in the main area, all three baselines, and no per-ten ratio against random", () => {
  const p = page("prioritize.html");
  const fold = p.indexOf("Research behind this list");
  for (const id of ['id="band-figures"', 'id="challenge"', 'id="baselines"']) assert.ok(p.indexOf(id) > 0 && p.indexOf(id) < fold, `${id} before the research fold`);
  assert.doesNotMatch(p.slice(0, fold), /<details/, "the findings are not inside a fold");
  for (const k of ["p.random_1", "p.t_1", "p.td_1", "p.td_minus_t"]) assert.match(p, new RegExp(`data-fig="${k.replace(".", "\\.")}"`), k);
  assert.match(p, /Lower priority does not mean error-free\./);
  assert.doesNotMatch(p, /times (more|as many)|of every 10|per ten activities reviewed/i);
});

test("Explain: every card names its source as Observed, Computed or Unknown, and links to the record", () => {
  assert.deepEqual(CARD_SOURCE, { rec: "Observed", cmp: "Computed", rank: "Computed", unk: "Unknown" });
  assert.match(page("explain.html"), /Understand the reason, not just the ranking\./);
  assert.match(read("../public/assets/explain-page.js"), /See the recorded events/);
});

test("Replay is behind the scenes: out of the top navigation, last tab, with the audit's own classes", () => {
  for (const f of ["notice.html", "prioritize.html", "explain.html", "replay.html", "limits.html", "evidence.html"]) {
    const nav = /<nav class="nav" aria-label="Site">([\s\S]*?)<\/nav>/.exec(page(f))[1];
    assert.ok(!nav.includes("replay.html"), `${f}: no Replay in the top navigation`);
  }
  for (const f of ["notice.html", "prioritize.html", "explain.html", "replay.html"]) {
    assert.match(page(f), /<span class="ws__name">Replay<\/span><span class="ws__q">Behind the scenes<\/span><\/a><\/li><\/ul>/, `${f}: Replay is the last tab`);
  }
  assert.ok(!/<ul class="nav__links[\s\S]*?replay\.html[\s\S]*?<\/ul>/.test(page("index.html").split('class="menu__links')[0]), "homepage top navigation");
  assert.match(page("replay.html"), /<h1 id="intro-title">See how Unspoken sees a home<\/h1>/);
  const obs = json("observability.json");
  const s = summary(obs);
  assert.deepEqual(s.map((g) => g.label), ["Directly observable", "Inferred and checked", "Descriptive only", "Not observable with this data"]);
  assert.deepEqual(s[1].items, ["Whether a personal range holds on days it has not seen"], "already-used or negative laboratory rows stay out of the summary");
  for (const r of obs.rows) assert.ok(["A", "B", "C", "D"].includes(r.class));
  assert.ok(obs.rows.some((r) => r.item.startsWith("A fall") && r.class === "D"));
});

test("homepage: four uses with Notice as the main entry, an accurate verification line and one core negative result", () => {
  const h = page("index.html");
  for (const t of ["Understand their day, and their normal.", "Know where to look first.", "See the evidence behind every note.", "Start better conversations."]) assert.ok(h.includes(t), t);
  assert.ok(!h.includes("Reproducible in one command"));
  assert.match(h, /Published figures re-checked in one command/);
  assert.match(h, /did not rank better than a simple task-and-time baseline/);
  for (const t of ["Hear what they", "No cameras.", "Nothing to wear.", "Nothing to press."]) assert.ok(h.includes(t), t);
});
