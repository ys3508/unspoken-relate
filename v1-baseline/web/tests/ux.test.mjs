// Experience-round checks (plan v3, step 10). Run: node --test web/tests/*.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

const read = (p) => readFileSync(new URL(p, import.meta.url), "utf8");
const page = (f) => read(`../public/${f}`);
const OBSERVER = [/One prompt/i, /1:29\.0/, /first prompt/i, /experimenter (gave|stepped)/i, /cannot establish why/i];
// What a visitor or a screen reader meets before any click: no scripts, no comments, no closed folds, no hidden blocks.
const visible = (html) => {
  let t = html.replace(/<(script|style)\b[\s\S]*?<\/\1>/g, "").replace(/<!--[\s\S]*?-->/g, "");
  t = t.replace(/<section class="contrast"[^>]*\shidden[\s\S]*?<\/section>/g, "");
  let prev;
  do { prev = t; t = t.replace(/<details\b(?![^>]*\sopen)[^>]*>(?:(?!<details\b)[\s\S])*?<\/details>/g, ""); } while (t !== prev);
  return t.replace(/<(p|div|span)\b[^>]*\shidden\b[^>]*>[^<]*(?:<(?!\/\1>)[^<]*)*<\/\1>/g, "");
};

test("before Reveal, no observer content is in the homepage or Replay page markup", () => {
  for (const f of ["index.html", "replay.html"]) {
    const html = page(f);
    for (const rx of OBSERVER) assert.doesNotMatch(visible(html), rx, `${f}: ${rx}`);
  }
  const home = page("index.html");
  assert.match(home, /<div class="sig__result" id="sig-result" hidden[^>]*><\/div>/, "the homepage result box starts empty and hidden");
  assert.match(home, /<p class="sig__veil" id="sig-veil">Hidden until you reveal it\.<\/p>/);
  const rp = page("replay.html");
  assert.match(rp, /<section class="contrast" id="contrast" hidden/);
  for (const id of ["c-sensor-big", "c-observer-big", "c-line", "c-observer-text", "c-model", "plan-observer-time"])
    assert.match(rp, new RegExp(`id="${id}"[^>]*></`), `${id} starts empty`);
});

test("observer text is written only by the Reveal handlers, never on load or scroll", () => {
  const home = read("../public/assets/home-linea.js");
  const click = home.indexOf('btn.addEventListener("click"');
  assert.ok(click > 0);
  for (const s of ["One prompt, at", "the experimenter gave the first prompt"]) assert.ok(home.indexOf(s) > click, `home: ${s}`);
  assert.doesNotMatch(home, /IntersectionObserver|addEventListener\("scroll"/);
  const rp = read("../public/assets/replay.js");
  const fn = rp.indexOf("function writeObserver()"), end = rp.indexOf("function clearObserver()");
  for (const s of ["One prompt, at", "the experimenter gave the first prompt", "This is the moment the experimenter stepped in"]) {
    const i = rp.indexOf(s); assert.ok(i > fn && i < end, `replay: ${s} outside writeObserver`);
  }
  assert.match(rp, /if \(revealed\) writeObserver\(\); else clearObserver\(\);/);
  assert.match(rp, /if \(!reduceMotion && evParam == null\) setTimeout/, "autoplay respects reduced motion");
});

test("old Replay anchors and addresses go to replay.html", () => {
  const src = read("../public/assets/legacy-redirect.js");
  const go = (pathname, search = "", hash = "") => {
    let to = null;
    vm.runInNewContext(src, { location: { pathname, search, hash, replace: (u) => { to = u; } } });
    return to;
  };
  assert.equal(go("/explain.html", "", "#intro-title"), "replay.html");
  assert.equal(go("/explain.html", "", "#replay"), "replay.html");
  assert.equal(go("/explain.html", "?activity=r03&ev=4", ""), "replay.html?activity=r03&ev=4");
  assert.equal(go("/index.html", "?activity=r03", ""), "replay.html?activity=r03");
  assert.equal(go("/explain.html", "?activity=r03", ""), null, "an Explain card link stays on Explain");
  assert.equal(go("/care-review.html", "", "#journal"), "prioritize.html#journal");
  for (const f of ["index.html", "notice.html", "prioritize.html", "explain.html", "limits.html", "evidence.html", "replay.html"])
    assert.doesNotMatch(page(f), /explain\.html#(intro-title|replay)/, `${f} links to an old anchor`);
});

test("the activity ID travels from Prioritize to Explain, and Explain opens that activity", async () => {
  assert.match(read("../public/assets/care-review.js"), /href="explain\.html\?activity=\$\{encodeURIComponent\(a\.key\)\}"/);
  const ex = read("../public/assets/explain-page.js");
  assert.match(ex, /new URLSearchParams\(location\.search\)\.get\("activity"\)/);
  assert.match(ex, /acts\.find\(\(x\) => x\.key === key\)\) \|\| acts\[0\]/, "direct entry opens the first activity");
  const { cardFacts, HIGHEST } = await import("../public/assets/explain-page.js");
  const sample = JSON.parse(page("data/review-sample.json")), props = JSON.parse(page("data/task-proportions.json"));
  for (const a of sample.activities) {
    const f = cardFacts(a, props), t = props.tasks[String(a.task)];
    assert.equal(f.share, `${t.with_error} / ${t.n}`);
    assert.equal(f.rankTitle, a.sample_rank === 1 ? "Why this appears first" : `Why this is number ${a.sample_rank} in the order`);
    const top = Math.max(...Object.values(props.tasks).map((x) => x.with_error / x.n));
    assert.equal(f.highest, t.with_error / t.n === top, `task ${a.task}: the highest-proportion sentence only where the data makes it true`);
  }
  assert.match(HIGHEST, /eight studied task types in the development data/);
});

test("the three explanation status labels are the same everywhere", async () => {
  const { DISPLAY_STATUS } = await import("../public/assets/status-labels.js");
  assert.deepEqual(DISPLAY_STATUS, { record: "In use in this demo", e0: "Selected default · Not evaluated with people", trace: "Verifier engineering-tested · Formal evaluation not run" });
  let seen = 0;
  for (const f of ["index.html", "notice.html", "prioritize.html", "explain.html", "limits.html", "evidence.html", "replay.html"]) {
    const html = page(f);
    assert.doesNotMatch(html, /data-status="explanation_(e0|trace_e3)"/, `${f}: research-status label used for E0/TRACE`);
    for (const m of html.matchAll(/data-display-status="(record|e0|trace)">([^<]*)</g)) { assert.equal(m[2], DISPLAY_STATUS[m[1]], `${f}: ${m[1]}`); seen++; }
  }
  assert.ok(seen >= 5, `only ${seen} status labels found`);
  const ev = read("../public/assets/evidence.js");
  assert.match(ev, /DISPLAY_STATUS\.trace/); assert.match(ev, /DISPLAY_STATUS\.e0/);
});

test("demo tabs: Notice, Prioritize, Explain and Replay are four switchable views, each with its data source", () => {
  const SRC = { "notice.html": "One rounded day from a real household study.",
    "prioritize.html": "completed laboratory activities, from different people than the Notice example.",
    "explain.html": "completed laboratory activities, from different people than the Notice example.",
    "replay.html": "One laboratory recording from a separate study of experimenter prompts." };
  for (const [f, src] of Object.entries(SRC)) {
    const html = page(f);
    assert.match(html, /<nav class="ws__tabs" aria-label="Demo views">/);
    for (const t of Object.keys(SRC)) assert.match(html, new RegExp(`<a href="${t.replace(".", "\\.")}"( aria-current="page")?><span class="ws__name">`), `${f}: tab ${t}`);
    const cur = html.match(/<nav class="ws__tabs"[\s\S]*?<\/nav>/)[0].match(/<a href="([^"]+)" aria-current="page">/g) || [];
    assert.deepEqual(cur, [`<a href="${f}" aria-current="page">`], `${f}: exactly its own tab is current`);
    assert.ok(html.includes(src), `${f}: data source`);
    assert.match(html, /Research demo/);
    assert.doesNotMatch(html, /ws__next|ws__n"|aria-current="step"|Next: /, `${f}: no linear step flow`);
  }
  assert.ok(page("prioritize.html").includes("Prioritize, Explain and Replay use laboratory recordings, because only they include errors recorded by a study observer. They are different people from the Notice day."));
});

test("Prioritize offers 2 activities, 5 activities and All 16, computed from the sample with the same ranking", async () => {
  const html = page("prioritize.html");
  assert.match(html, /value="0\.1" checked><span><span data-fig="sample\.review10"[^>]*>\d+<\/span>&nbsp;activities/);
  assert.match(html, /value="0\.3"><span><span data-fig="sample\.review30"[^>]*>\d+<\/span>&nbsp;activities/);
  assert.match(html, /value="1"><span>All&nbsp;<span data-fig="sample\.n"/);
  const { budgetCount } = await import("../public/assets/core.js");
  const n = JSON.parse(page("data/review-sample.json")).activities.length;
  assert.deepEqual([budgetCount(0.1, n), budgetCount(0.3, n), budgetCount(1, n)], [2, 5, 16]);
  assert.ok(html.includes("Lower priority does not mean error-free."));
});

test("Explain is organised around three questions; research notes are folded and never imply a live engine", () => {
  const ex = read("../public/assets/explain-page.js");
  for (const q of ['"What we know"', '"Why it ranks higher"', '"What we don\'t know"']) assert.ok(ex.includes(q), q);
  const html = page("explain.html");
  const research = html.indexOf('id="method-title" class="pg__fold-title">Research behind this page');
  assert.ok(research > html.indexOf('id="why-body"'), "research sits below the three questions");
  assert.ok(html.indexOf("E0, a deterministic") > research, "E0 is described only in the research fold");
  assert.match(html, /nothing on this page is generated live/);
});

test("Replay: readable event names, P1 labelled as a task and elapsed-time baseline, reveal at playback end through the same handler", () => {
  const rp = read("../public/assets/replay.js"), html = page("replay.html");
  assert.match(html, /It does not read sensor events\./);
  assert.match(rp, /"Movement detected" : "Movement stopped"/);
  assert.match(rp, /onEnd = \(\) => \{ if \(!revealed\)[^\n]*setRevealed\(true, true\)/);
  assert.match(rp, /\$\("reveal"\)\.addEventListener\("click", \(\) => setRevealed\(!revealed, false\)\)/);
  const fn = rp.indexOf("function writeObserver()"), end = rp.indexOf("function clearObserver()");
  for (const s of ["No alert before the prompt", "confirmed request for help"]) { const i = rp.indexOf(s); assert.ok(i > fn && i < end, s); }
  for (const id of ["c-observer-sub", "c-model-big", "c-model-sub"]) assert.match(html, new RegExp(`id="${id}"[^>]*></`), `${id} starts empty`);
  assert.match(rp, /\$\("no-observer"\)\.hidden = false/, "review-sample replays still say there is no observer record");
});

test("the clean-clone timing sentence is shown only with a recorded run that ended with the expected line", () => {
  const vr = JSON.parse(page("data/verification-run.json"));
  assert.equal(vr.result, "RESULT: PUBLIC LEVEL-1 CHECKS PASSED; LEVEL 2/3 CHECKS LISTED ABOVE WERE NOT EXECUTED");
  assert.ok(Number.isFinite(vr.seconds) && vr.seconds > 0);
  assert.match(vr.commit, /^[0-9a-f]{40}$/);
  const doc = read("../docs/verification-run.md");
  assert.ok(doc.includes(vr.commit) && doc.includes(vr.result) && doc.includes(`${vr.seconds.toFixed(1)} s`));
  assert.doesNotMatch(doc, /\/Users\/|\/home\/|\/private\/|\/tmp\//, "no local path in the run record");
  assert.match(page("evidence.html"), /In one clean-clone test, setup and Level 1 verification completed in <span data-fig="vr\.seconds"[^>]*>[^<]*<\/span> seconds\. This verifies the published results; it does not re-run the experiments\./);
});

test("Evidence Lab: one Expand all control opens every fold on the page", () => {
  const ev = read("../public/assets/evidence.js");
  assert.match(ev, /document\.querySelectorAll\("main details"\)/);
  assert.match(page("evidence.html"), /<button type="button" class="btn btn--ghost" id="expand-all" aria-expanded="false">Expand all<\/button>/);
  assert.match(page("evidence.html"), /<summary>Show the full architecture<\/summary>/);
  assert.ok(page("evidence.html").replace(/<[^>]+>/g, "").includes("facts from the record in this demo; E0 selected, not displayed"));
});
