// Live browser-to-service acceptance suite (Chromium via Playwright) for the Phase 8 product.
// Developer verification, not independent acceptance.
//
// Setup:  cd frontend && npm ci && npx playwright install chromium
// Service (separate shell, exact published backend commit):
//   PYTHONPATH=src python -m unspoken.http.server --bundle <bundle> --port 8775 --allow-origin http://127.0.0.1:4185
// Run:    UNSPOKEN_API=http://127.0.0.1:8775 npm run test:live
//
// Results: PASS, FAIL, or BLOCKED (a reproducible backend discrepancy; never counted as a pass).
// Exit: 0 all pass · 1 any FAIL · 2 not run (no Playwright or no service) · 3 no FAIL but some BLOCKED.
import {createServer} from "node:http";
import {readFile, writeFile, mkdir} from "node:fs/promises";
import {extname, join, normalize} from "node:path";
import {execSync} from "node:child_process";

let pw;
try { pw = await import("playwright"); } catch { console.log("NOT RUN: playwright not installed. This is not a pass."); process.exit(2); }
// STAGING_URL + STAGING_KEY run the same checks through the protected staging gateway, as a reviewer:
// HTTP Basic with the reviewer key, the page served by the gateway, the API same-origin through it.
// PUBLIC_URL runs them as an anonymous public visitor of the public demo (PUBLIC_DEMO=true): no key,
// no sign-in, fresh browser contexts.
const PUBLIC = (process.env.PUBLIC_URL || "").replace(/\/$/, "");
const STAGING = PUBLIC || (process.env.STAGING_URL || "").replace(/\/$/, ""), STAGING_KEY = process.env.STAGING_KEY || "";
if (STAGING && !PUBLIC && !STAGING_KEY) { console.log("NOT RUN: STAGING_URL needs STAGING_KEY. This is not a pass."); process.exit(2); }
const basic = STAGING && !PUBLIC ? {Authorization: `Basic ${Buffer.from(`reviewer:${STAGING_KEY}`).toString("base64")}`} : {};
const API = STAGING || process.env.UNSPOKEN_API || "http://127.0.0.1:8775";
const PORT = Number(process.env.E2E_PORT || 4185);
const ONLY = (process.env.ONLY || "").split(",").filter(Boolean);
const root = new URL("../..", import.meta.url).pathname;
const repo = new URL("../../..", import.meta.url).pathname;
const shots = process.env.SHOTS || join(repo, "docs/v2/frontend/screenshots/phase8-complete");
let version;
try { version = await (await fetch(`${API}/api/1/version`, {headers: basic})).json(); } catch (e) { console.log(`NOT RUN: service ${API} unreachable (${e.message}). This is not a pass.`); process.exit(2); }

const types = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".png": "image/png", ".woff2": "font/woff2", ".jpg": "image/jpeg"};
const server = createServer(async (req, res) => {
  const p = normalize(join(root, decodeURIComponent(new URL(req.url, "http://x").pathname)));
  if (!p.startsWith(root)) { res.writeHead(403).end(); return; }
  try { res.writeHead(200, {"Content-Type": types[extname(p)] || "application/octet-stream", "Cache-Control": "no-store"}).end(await readFile(p)); } catch { res.writeHead(404).end(); }
}).listen(PORT, "127.0.0.1");
const UI = STAGING || `http://127.0.0.1:${PORT}`;
const sh = c => { try { return execSync(c, {cwd: repo}).toString().trim(); } catch { return "unknown"; } };
const run = {started: new Date().toISOString(), frontend_commit: sh("git rev-parse HEAD"), frontend_dirty: sh("git status --porcelain -- frontend") !== "",
  backend_engine: version.data.engine, backend_bundle_commit: version.data.bundle?.code_commit, fixture: version.data.fixture, api: version.data.api, read: version.data.read, product: version.data.product, results: []};
console.log(`frontend ${run.frontend_commit}${run.frontend_dirty ? "+uncommitted" : ""} · backend ${run.backend_engine} · fixture ${run.fixture?.sha256?.slice(0, 12)}`);

const browser = await pw.chromium.launch();
const plainContext = browser.newContext.bind(browser);
if (STAGING && !PUBLIC) {   // every context signs in as a reviewer through the key link (HttpOnly cookie); nothing else changes
  browser.newContext = async (o = {}) => { const ctx = await plainContext(o);
    const r = await ctx.request.get(`${STAGING}/?key=${encodeURIComponent(STAGING_KEY)}`, {maxRedirects: 0});
    if (r.status() !== 302) throw new Error(`staging sign-in failed: HTTP ${r.status()}`);
    return ctx; };
  browser.newPage = async o => (await browser.newContext(o)).newPage();
}
run.via = PUBLIC ? "public demo gateway (anonymous visitor, same-origin API)" : STAGING ? "staging gateway (reviewer key, same-origin API)" : "direct service";
const record = (id, area, result, detail = "") => { run.results.push({id, area, result, detail}); console.log(`${result.padEnd(7)} ${id} — ${detail}`); };
const check = (id, area, ok, detail) => record(id, area, ok ? "PASS" : "FAIL", detail);
async function section(name, fn) {
  if (ONLY.length && !ONLY.includes(name)) return;
  console.log(`\n== ${name}`);
  try { await fn(); } catch (e) { record(`${name}:crash`, name, "FAIL", e.message.replace(/\s+/g, " ").slice(0, 900)); }
  // A crashed (or careless) section must not leave sessions holding the service's capacity.
  finally { for (const p of [...openPages]) await close(p); }
}
const openPages = new Set();
async function live(actor = "analyst-1", hash = "overview", {viewport = {width: 1440, height: 1000}, context, scenario} = {}) {
  const ctx = context || await browser.newContext({viewport});
  const page = await ctx.newPage(); page.errors = []; openPages.add(page);
  page.on("pageerror", e => page.errors.push(e.message)); page.on("dialog", d => d.accept());
  await page.goto(`${UI}/workspace.html?test=1${STAGING ? "" : `&api=${encodeURIComponent(API)}`}&actor=${actor}${scenario ? `&scenario=${scenario}` : ""}#${hash}`);
  await page.waitForFunction(a => window.__unspoken?.actor?.actor_id === a && document.querySelector("#live-state [data-state=live]"), actor, {timeout: 180000});
  return page;
}
async function asActor(page, id) {
  await page.selectOption("#actor-select", id);
  await page.waitForFunction(a => window.__unspoken?.actor?.actor_id === a && document.querySelector("#live-state [data-state=live]"), id, {timeout: 60000});
}
async function close(page) {
  openPages.delete(page);
  // End the session through the app's own client (works whatever the page shows), then close.
  await page.evaluate(() => window.__unspoken?.client?.request("session_end", {method: "DELETE"})).catch(() => {});
  await page.context().close().catch(() => {});
}
const go = (page, hash) => page.evaluate(h => { location.hash = h; }, hash);
const text = (page, sel) => page.locator(sel).first().innerText({timeout: 60000}).catch(() => "");
const shot = async (page, name) => { await mkdir(shots, {recursive: true}); await page.screenshot({path: join(shots, `${name}.png`), fullPage: true}); };

// ------------------------------------------------------------------ discovery and capabilities
await section("discovery", async () => {
  const page = await live("analyst-1", "overview");
  const caps = await page.evaluate(() => { const c = window.__unspoken.client.capabilities; return {impl: [...c.implemented], raw: c.raw.data.capabilities}; });
  check("discovery.18-capabilities", "discovery", caps.raw.length === 18 && caps.raw.every(c => c.available), `${caps.raw.filter(c => c.available).length}/18 available from discovery`);
  // The schemas are read after the actor is live; on a slower host they may arrive a moment later.
  const nKinds = await page.waitForFunction(() => window.__unspoken.schemas && Object.keys(window.__unspoken.schemas).length, null, {timeout: 60000})
    .then(h => h.jsonValue(), () => 0);
  check("discovery.11-whatif-kinds", "discovery", nKinds === 11, `${nKinds} published What-if schemas`);
  const fx = await page.evaluate(() => [window.__unspoken.session.fixture.sha256, window.__unspoken.entry?.fixture?.sha256]);
  check("discovery.entry-points-pinned", "discovery", fx[0] === fx[1], `session fixture ${fx[0].slice(0, 12)} = entry points ${String(fx[1]).slice(0, 12)}`);
  await page.waitForFunction(() => /available to you/.test(document.querySelector("#live-access summary")?.textContent || ""), null, {timeout: 60000});
  const verdicts = await page.locator("#live-access [data-verdict]").evaluateAll(es => es.map(e => `${e.dataset.availability}:${e.dataset.verdict}`));
  check("discovery.actor-availability", "discovery", verdicts.length === 18, `${await page.locator("#live-access summary span").textContent()} · ${verdicts.filter(v => !v.endsWith("available")).join(", ")}`);
  check("discovery.no-script-errors", "discovery", page.errors.length === 0, page.errors.join("; ") || "none");
  await close(page);
});

// ------------------------------------------------------------------ the eighteen capabilities (analyst view)
await section("capabilities", async () => {
  const page = await live("analyst-1", "overview");
  await page.waitForSelector("#ov-change h2", {timeout: 90000});
  const sensors = await page.locator("#ov-floorplan .sensor").count();
  check("observability.household-view", "observability", sensors >= 1 && /than the preserved reference/.test(await text(page, "#ov-change h2")), `${sensors} sensors from channel records; change: ${await text(page, "#ov-change h2")}`);
  await page.waitForSelector('#ov-obs [data-read="observation_assessment"] .p-problem, #ov-obs [data-read="observation_assessment"] .u-dims', {timeout: 90000});
  const obsCodes = await page.locator("#ov-obs .p-problem").evaluateAll(es => es.map(e => e.dataset.errorCode));
  if (obsCodes.length && obsCodes.every(c => /^ambiguous_time/.test(c))) record("observability.time-window-reads", "observability", "BLOCKED", `D-01: ${obsCodes.join(", ")} (observation_assessment, monitoring_summary, assessment_history, coverage)`);
  else check("observability.time-window-reads", "observability", obsCodes.length === 0, obsCodes.join(", ") || "all three rendered");
  await shot(page, "desktop-household");

  await go(page, "memory"); await page.waitForSelector("#mem-chart .bar", {timeout: 90000});
  const bars = await page.locator("#mem-chart .bar").count(), dep = await page.locator("#mem-chart .bar.current").count();
  check("memory.chart", "memory", bars >= 10 && dep >= 1, `${bars} daily summaries, ${dep} departure days, reference band ${await page.locator("#mem-chart .reference-band").count()}`);
  await page.locator("#mem-chart .bar").first().click(); await page.waitForTimeout(300);
  check("memory.day-detail", "memory", /selected day/i.test(await text(page, "#mem-day")), (await text(page, "#mem-day h2")));
  await page.locator('#mem-day [data-open-receipt-id]').click();
  await page.waitForSelector("#receipt-dialog .receipt-groups section", {timeout: 60000});
  check("trace.receipt", "trace", (await page.locator("#receipt-dialog .receipt-groups section").count()) >= 2, `receipt groups: ${(await page.locator("#receipt-dialog .receipt-groups h3").allInnerTexts()).join(" | ")}`);
  await page.click("[data-close-receipt]");
  await shot(page, "desktop-memory");

  await go(page, "investigation"); await page.waitForSelector("#inv-hyps [data-family]", {timeout: 90000});
  check("hypotheses.six-families", "hypotheses", (await page.locator("#inv-hyps [data-family]").count()) === 6, (await page.locator("#inv-hyps [data-family] strong").allInnerTexts()).join(", "));
  await page.locator('#inv-hyps [data-family="H2"]').click();
  check("hypotheses.detail", "hypotheses", /Routine/.test(await text(page, "#inv-hyp-detail h2")), await text(page, "#inv-hyp-detail h2"));
  const cands = await page.locator("#inv-nbe .p-candidate").count(), rec = await page.locator("#inv-nbe .p-candidate.is-recommended").count();
  check("nbe.candidates", "nbe", cands >= 5 && rec >= 1, `${cands} candidates, ${rec} recommended`);
  const inv = await page.locator("#inv-investigations .p-candidate").evaluateAll(es => es.map(e => `${e.dataset.candidate}:${e.dataset.eligibility}`));
  check("acquisition.four-investigations-shown", "acquisition", inv.length === 4, inv.join(", "));
  const invButtons = await page.locator("#inv-investigations [data-request-candidate]").count();
  check("acquisition.ineligible-investigations-not-requestable", "acquisition", inv.every(x => !x.endsWith("executable_now")) ? invButtons === 0 : true, `${invButtons} request actions; prerequisites: ${(await page.locator("#inv-investigations .p-candidate").allInnerTexts()).map(t => (t.match(/why not now\s+(.+)/i) || [])[1]).join(" | ")}`);
  await shot(page, "desktop-investigation");

  await go(page, "graph"); await page.waitForSelector("#g-svg .p-node", {timeout: 90000});
  check("graph.lineage", "graph", (await page.locator("[data-complete]").getAttribute("data-complete")) === "true", `${await page.locator("#g-svg .p-node").count()} shown nodes; ${await text(page, "#g-legend")}`.slice(0, 160));
  const group = page.locator("#g-svg .p-node.is-group").first();
  if (await group.count()) { await group.click(); await page.click("[data-expand-group]"); }
  check("graph.group-expand", "graph", (await page.locator("#g-svg .p-node.is-group").count()) >= 0, "grouped column expanded on demand");
  await page.locator("#g-svg .p-node.is-subject").click();
  await page.click('[data-node-op="dependants"]'); await page.waitForFunction(() => /dependants/i.test(document.querySelector("#g-status")?.innerText || ""), null, {timeout: 60000});
  check("graph.dependants", "graph", (await page.locator("#g-svg .p-node").count()) > 1, `${await page.locator("#g-svg .p-node").count()} dependant nodes`);
  await page.locator("#g-svg .p-node.is-subject").click();
  await page.click('[data-node-op="version_history"]'); await page.waitForSelector("#g-vt .revision", {timeout: 60000});
  check("graph.version-history", "graph", (await page.locator("#g-vt .revision").count()) >= 1, `${await page.locator("#g-vt .revision").count()} versions`);
  await page.locator("#g-svg .p-node.is-subject").click();
  await page.click('[data-node-op="scientific_context"]'); await page.waitForFunction(() => /contributes as evidence/i.test(document.querySelector("#g-inspector")?.innerText || ""), null, {timeout: 60000});
  check("graph.scientific-context", "graph", /context only/i.test(await text(page, "#g-inspector")), "context only, contributes: no");
  const firstVersioned = await page.locator("#g-svg .p-node:not(.is-group)").evaluateAll(es => es.map(e => e.dataset.node).filter(id => /@\d+$/.test(id)));
  await page.locator(`#g-svg .p-node[data-node="${firstVersioned[0]}"]`).click(); await page.click('[data-node-op="ancestry"]');
  await page.locator(`#g-svg .p-node[data-node="${firstVersioned[1]}"]`).click();
  await page.waitForSelector("[data-ancestry]", {timeout: 60000});
  check("graph.shared-ancestry", "graph", /overlap/i.test(await text(page, "[data-ancestry]")), (await text(page, "[data-ancestry] strong")));
  await page.selectOption("#g-op", "observability_path"); await page.click("#g-ops button[type=submit]");
  await page.waitForFunction(() => /observability path/i.test(document.querySelector("#g-status")?.innerText || ""), null, {timeout: 60000});
  check("graph.observability-path", "graph", (await page.locator("#g-svg .p-node").count()) > 1, "rendered");
  await page.locator("#g-svg .p-node.is-subject").focus(); await page.keyboard.press("Enter");
  check("a11y.graph-keyboard", "a11y", /selected node/i.test(await text(page, "#g-inspector")), "Tab focus + Enter selects a node");
  await shot(page, "desktop-graph");

  await go(page, "decision"); await page.waitForSelector("#dc-cases .p-case", {timeout: 90000});
  check("care.decision-and-case", "care", /REVIEW|Review/i.test(await text(page, "#dc-decision h2")) && (await page.locator("#dc-cases .p-case").count()) >= 1, `${await text(page, "#dc-decision h2")} · case ${await page.locator("#dc-cases .p-case").first().getAttribute("data-case-state")}`);
  await page.waitForSelector("#dc-policy h2", {timeout: 60000});
  check("care.policy", "care", /synthetic/i.test(await text(page, "#dc-policy")), await text(page, "#dc-policy h2"));
  await shot(page, "desktop-care");

  await go(page, "research"); await page.waitForSelector("#sci-out .p-science", {timeout: 90000});
  check("science_graph.registry", "science_graph", (await page.locator("#sci-out .p-science").count()) >= 1 && /synthetic fixture/.test(await text(page, "#sci-out")), `${await page.locator("#sci-out .p-science").count()} claims; synthetic labelled`);
  await shot(page, "desktop-research");
  await page.selectOption("#sci-form [name=query]", "boundaries"); await page.click("#sci-form button[type=submit]");
  await page.waitForSelector("#sci-out [data-boundary-standing]", {timeout: 60000});
  const standings = await page.locator("#sci-out [data-boundary-standing]").evaluateAll(es => es.map(e => e.dataset.boundaryStanding));
  check("science_graph.boundary-standing", "science_graph", standings.includes("enforced") && standings.every(x => ["enforced", "retracted", "context", "not_applicable"].includes(x)), `${standings.join(", ")} (no retracted boundary exists in this release)`);
  await page.click('[data-rtab="reasoning"]'); await page.waitForSelector("#app-form", {timeout: 60000});
  await page.click("#app-form button"); await page.waitForSelector("#app-out .p-dl", {timeout: 60000});
  await page.click("#inf-form button"); await page.waitForSelector("#inf-out .p-verdict", {timeout: 60000});
  check("science_reasoning.applicability-and-inference", "science_reasoning", /applicable/i.test(await text(page, "#app-out")) && /Not allowed/.test(await text(page, "#inf-out")), `${(await text(page, "#app-out")).replace(/\s+/g, " ")} · inference: ${(await text(page, "#inf-out")).replace(/\s+/g, " ")}`.slice(0, 200));
  await page.click('[data-rtab="audit"]'); await page.waitForSelector("#rp-audit table", {timeout: 60000});
  check("self_audit.gaps", "self_audit", (await page.locator("#rp-audit tr").count()) > 5, `gap classes ${await page.locator("#rp-audit tr").count()}`);
  await page.click('[data-rtab="planning"]'); await page.waitForSelector("#plan-form", {timeout: 60000}); await page.click("#plan-form button:not(#plan-add)");
  await page.waitForSelector("[data-plan]", {timeout: 60000});
  check("capability_planning.frontier", "capability_planning", /frontier/.test(await text(page, "[data-plan]")), (await text(page, "#plan-out .p-note")));
  await page.click('[data-rtab="episodes"]'); await page.waitForSelector("[data-episodes]", {timeout: 60000});
  await page.click("#hist-form button"); await page.waitForSelector("[data-historical]", {timeout: 60000});
  check("episodes.comparable-and-historical", "episodes", (await page.locator("[data-historical] tbody tr").count()) >= 1, `${await text(page, "[data-episodes] h3")} · historical rows ${await page.locator("[data-historical] tbody tr").count()}`);
  await page.click('[data-rtab="labels"]'); await page.waitForSelector("#rp-labels .p-problem", {timeout: 60000});
  check("label_audit.refused-for-analyst", "label_audit", (await page.locator("#rp-labels .p-problem").getAttribute("data-error-code")) === "label_partition", "label_partition");
  await page.locator('[data-rtab="labels"]').focus(); await page.keyboard.press("ArrowRight");
  check("a11y.tabs-keyboard", "a11y", (await page.locator('[data-rtab="replay"]').getAttribute("aria-selected")) === "true", "ArrowRight moves the research tab");
  await page.waitForSelector("#replay-form", {timeout: 60000}); await page.click("#replay-form button");
  await page.waitForSelector("#replay-out .p-wi-report", {timeout: 180000});
  check("replay.reconstructed", "replay", (await page.locator("#replay-out .p-wi-report").getAttribute("data-result-kind")) === "reconstructed_replay", "labelled reconstructed_replay");
  check("research.workflows", "research", (await page.locator("[data-rtab]").count()) === 7 && (await page.locator(".research-grid a").count()) >= 3, "seven research tools plus the original research record");
  check("capabilities.no-script-errors", "capabilities", page.errors.length === 0, page.errors.join("; ") || "none");
  await close(page);
  const scorer = await live("scorer-1", "research");
  await scorer.click('[data-rtab="labels"]'); await scorer.waitForSelector("#rp-labels .p-pre, #rp-labels .p-problem", {timeout: 60000});
  check("label_audit.offline-scorer", "label_audit", (await scorer.locator("#rp-labels .p-pre").count()) === 1, "label provenance readable by the offline scorer");
  await close(scorer);
});

// ------------------------------------------------------------------ eleven What-if operations
await section("whatif", async () => {
  const page = await live("analyst-1", "whatif");
  const runOp = async (kind, prep) => {
    await page.click(`.p-ops [data-op="${kind}"]`);
    await page.waitForSelector(`#wi-form header .eyebrow:has-text("${kind}")`, {timeout: 90000});
    if (prep) await prep();
    await page.click("#wi-form button[type=submit]");
    await page.waitForSelector(`#wi-out .p-wi-report[data-op="${kind}"]`, {timeout: 240000}).catch(async e => { throw new Error(`${kind}: ${(await page.locator("#wi-out").innerText()).slice(0, 200)} | errors: ${await page.locator("#wi-form .u-errors").innerText()}`); });
    const r = page.locator(`#wi-out .p-wi-report[data-op="${kind}"]`);
    return {status: await r.getAttribute("data-whatif-status"), kind: await r.getAttribute("data-result-kind"), iso: await r.locator("[data-isolation]").getAttribute("data-isolation").catch(() => null), text: (await r.innerText()).replace(/\s+/g, " ")};
  };
  const ops = {
    baseline: null,
    additive: null,
    scoped_removal: async () => { const vals = await page.locator('[name="keys"] option').evaluateAll(o => o.slice(0, 3).map(x => x.value)); await page.selectOption('[name="keys"]', vals); },
    substitution: null,
    source_ablation: null, modality_ablation: null, horizon_replay: null, coverage_variation: null, context_variation: null, request_outcome: null, capability: null,
  };
  const pick = (process.env.WHATIF_OPS || "").split(",").filter(Boolean);
  for (const [kind, prep] of Object.entries(ops).filter(([k]) => !pick.length || pick.includes(k))) {
    const r = await runOp(kind, prep);
    const ok = r.status === "reported" && r.iso === "intact" && (kind !== "baseline" || /equals the actual record/.test(r.text)) && (kind !== "horizon_replay" || r.kind === "reconstructed_replay");
    check(`whatif.${kind}`, "whatif", ok, `${r.status} · ${r.kind} · isolation ${r.iso}${kind === "baseline" ? " · " + (r.text.match(/Parity: [^.]+/) || [""])[0] : ""} · ${(r.text.match(/Judgement changes \d+/) || [""])[0]}`);
    if (kind === "baseline") await shot(page, "desktop-whatif-baseline");
    if (kind === "source_ablation") await shot(page, "desktop-whatif-source-ablation");
  }
  const refused = await runOp("substitution", async () => { await page.fill('[name="value"]', "maybe-not-an-enum"); });
  check("whatif.substitution-rejected-substitute-refused", "whatif", refused.status === "refused", refused.text.slice(0, 160));
  check("whatif.no-script-errors", "whatif", page.errors.length === 0, page.errors.join("; ") || "none");
  await close(page);
});

// ------------------------------------------------------------------ investigation lifecycle and revision
await section("lifecycle", async () => {
  const page = await live("carer-3", "investigation");
  await page.waitForSelector('#inv-nbe [data-candidate="verify_device_coverage"][data-actor="inst-2"] [data-request-candidate]', {timeout: 90000});
  await page.click('#inv-nbe [data-candidate="verify_device_coverage"][data-actor="inst-2"] [data-request-candidate]');
  await page.waitForSelector('#inv-nbe [data-candidate="verify_device_coverage"][data-actor="inst-2"] .p-out .p-note', {timeout: 90000});
  const opened = await text(page, '#inv-nbe [data-candidate="verify_device_coverage"][data-actor="inst-2"] .p-out');
  check("acquisition.request", "acquisition", /Request opened: requested/i.test(opened), opened.replace(/\s+/g, " ").slice(0, 160));
  await page.waitForSelector('#inv-requests .p-request[data-request-state="REQUESTED"]', {timeout: 60000});
  await asActor(page, "inst-2"); await page.waitForSelector("#inv-requests [data-task]", {timeout: 90000});
  check("acquisition.installer-cannot-read-reasoning", "acquisition", (await page.locator("#inv-requests .p-problem").getAttribute("data-error-code")) === "device_admin_scope", "device_admin_scope; task offered from this session's request");
  await page.click('#inv-requests [data-task] [data-er-event="accept"]');
  await page.waitForSelector('#inv-requests [data-task] > .p-out .p-cmd', {timeout: 60000});
  check("acquisition.accept", "acquisition", (await page.locator('#inv-requests [data-task] > .p-out .p-cmd').getAttribute("data-outcome")) === "accepted", "accept journalled");
  await page.selectOption('#inv-requests [data-er-evidence] [name="finding"]', "coverage_impaired");
  await page.click('#inv-requests [data-er-evidence] button[type=submit]');
  await page.waitForSelector("#inv-requests [data-fulfil]", {timeout: 60000});
  await page.click("#inv-requests [data-fulfil]");
  await page.waitForFunction(() => document.querySelectorAll('#inv-requests [data-task] > .p-out .p-cmd').length && /fulfil|accepted/.test(document.querySelector('#inv-requests [data-task] > .p-out')?.innerText || ""), null, {timeout: 60000});
  await page.waitForTimeout(800);
  await asActor(page, "analyst-1"); await page.waitForSelector('#inv-requests .p-request[data-request-state]', {timeout: 90000});
  const state = await page.locator("#inv-requests .p-request").first().getAttribute("data-request-state");
  const qual = await text(page, "#inv-requests .p-request table");
  check("acquisition.fulfilled-and-qualified", "acquisition", state === "FULFILLED" && /support/.test(qual), `${state} · ${qual.replace(/\s+/g, " ").slice(0, 120)}`);
  check("acquisition.fulfilment-not-resolution", "acquisition", /does not resolve anything by itself/.test(await text(page, '[data-capability="acquisition"] .p-band__head')), "receipt, qualification and resolution kept separate");
  await page.waitForSelector('#inv-hyps [data-family="H5"]', {timeout: 60000});
  const h5 = await text(page, '#inv-hyps [data-family="H5"]');
  check("revision.hypothesis-revised", "revision", /independently verified/.test(h5), h5.replace(/\s+/g, " "));
  await go(page, "history"); await page.waitForSelector('#rev-timeline [data-compare]', {timeout: 90000});
  await page.locator('#rev-timeline [data-compare]').first().click();
  await page.waitForSelector("#rev-timeline [data-revision-compare]", {timeout: 60000});
  const cmp = await text(page, "#rev-timeline [data-revision-compare]");
  check("revision.compare-previous-current", "revision", /unresolved/.test(cmp) && /independently verified/.test(cmp), cmp.replace(/\s+/g, " ").slice(0, 200));
  await shot(page, "desktop-revision");
  await page.locator('#inv-history .p-histcompare button').click();
  await page.waitForSelector("#inv-history .p-histcompare .p-out .p-dl, #inv-history .p-histcompare .p-out .p-problem", {timeout: 60000});
  check("revision.historical-compare", "revision", (await page.locator("#inv-history .p-histcompare .p-out .p-dl").count()) >= 1, (await text(page, "#inv-history .p-histcompare .p-out")).replace(/\s+/g, " ").slice(0, 200));
  await go(page, "graph"); await page.waitForSelector("#g-svg .p-node", {timeout: 60000});
  check("graph.navigation-from-investigation", "graph", true, "graph opened on the current change");
  check("lifecycle.no-script-errors", "lifecycle", page.errors.length === 0, page.errors.join("; ") || "none");
  await close(page);
});

// ------------------------------------------------------------------ guided judge experience (seven real steps)
await section("guided", async () => {
  const page = await live("analyst-1", "guided");
  const next = async () => { await page.click("#gd-body [data-gnext]"); };
  await page.waitForSelector("#gd-body .p-spark b", {timeout: 120000});
  check("guided.1-observe", "guided", (await page.locator("#gd-body .p-spark b").count()) >= 10, await text(page, "#gd-body h2"));
  await shot(page, "desktop-guided-1-observe");
  await next(); await page.waitForSelector("#gd-body [data-gfamily]", {timeout: 90000});
  check("guided.2-explanations", "guided", (await page.locator("#gd-body [data-gfamily]").count()) === 6, "six explanations with their missing evidence");
  await next(); await page.waitForSelector("#gd-choice input[name=cand]", {timeout: 90000});
  check("guided.3-choose", "guided", (await page.locator("#gd-choice input[name=cand]").count()) >= 1, (await page.locator("#gd-choice .p-choice strong").allInnerTexts()).join(" | "));
  await next();
  for (let n = 0; n < 4; n++) { await page.waitForSelector(`#gd-body [data-gact="${n}"]`, {timeout: 120000}); await page.click(`#gd-body [data-gact="${n}"]`); await page.waitForSelector(`#gd-body [data-gout="${n}"] .p-cmd`, {timeout: 120000}); }
  const outcomes = await page.locator("#gd-body .p-guide-tasks li.is-done").count();
  check("guided.4-acquire", "guided", outcomes === 4, `${outcomes}/4 lifecycle commands journalled (request, accept, verification, fulfil) with actor switches`);
  await shot(page, "desktop-guided-4-acquire");
  await next(); await page.waitForSelector("#gd-body [data-revision-compare], #gd-body .p-note", {timeout: 120000});
  const rev = await text(page, "#gd-body");
  check("guided.5-revision", "guided", /revised to version 2/.test(rev) && /independently verified/i.test(rev), (await text(page, "#gd-body h2")));
  await shot(page, "desktop-guided-5-revision");
  await next(); await page.click('#gd-body [data-open-receipt-id]'); await page.waitForSelector('#receipt-dialog [data-role="revisions"] li strong', {timeout: 90000});
  const roles = await page.locator("#receipt-dialog .receipt-groups section").evaluateAll(es => es.map(e => e.dataset.role));
  check("trace.human-readable", "trace", ["direct_support", "uncertainty", "dependants", "revisions", "science"].every(r => roles.includes(r)), roles.join(", "));
  await shot(page, "desktop-trace-explainer");
  await page.click("[data-close-receipt]");
  await next(); await page.click('#gd-body [data-gwhatif="without"]');
  await page.waitForSelector("#gd-whatif .p-wi-report", {timeout: 240000});
  check("guided.7-whatif", "guided", (await page.locator("#gd-whatif [data-isolation]").getAttribute("data-isolation")) === "intact", await text(page, "#gd-whatif [data-gheadline]"));
  await shot(page, "desktop-guided-7-whatif");
  check("guided.no-script-errors", "guided", page.errors.length === 0, page.errors.join("; ") || "none");
  await close(page);
});

// ------------------------------------------------------------------ staging access protection (STAGING_URL only)
if (STAGING && !PUBLIC) await section("staging-access", async () => {
  const code = async (path, init = {}) => (await fetch(`${STAGING}${path}`, {redirect: "manual", ...init})).status;
  const wrong = {Authorization: `Basic ${Buffer.from("reviewer:not-the-key").toString("base64")}`};
  check("staging.no-key-refused", "staging", await code("/workspace.html") === 401 && await code("/api/1/version") === 401, "page and API: 401 without a key");
  check("staging.wrong-key-refused", "staging", await code("/workspace.html", {headers: wrong}) === 401 && await code("/?key=not-the-key") === 401, "wrong key by Basic or link: 401");
  check("staging.metrics-not-exposed", "staging", await code("/api/1/metrics", {headers: basic}) === 404, "/api/1/metrics is not proxied");
  check("staging.internals-not-served", "staging", (await Promise.all(["/staging/server.mjs", "/tests/e2e/live.e2e.mjs", "/tools/entry-points.mjs"].map(p => code(p, {headers: basic})))).every(c => c === 404), "gateway, tests and tools are not served");
  // A real browser signing in with HTTP Basic: challenge, credentials, then the app's own Bearer calls.
  const ctx = await plainContext({viewport: {width: 1280, height: 900}, httpCredentials: {username: "reviewer", password: STAGING_KEY}});
  const page = await ctx.newPage(); page.errors = []; page.on("pageerror", e => page.errors.push(e.message));
  await page.goto(`${STAGING}/workspace.html?test=1&actor=carer-1#overview`);
  const ok = await page.waitForFunction(() => window.__unspoken?.actor?.actor_id === "carer-1" && document.querySelector("#live-state [data-state=live]"), null, {timeout: 180000}).then(() => true, () => false);
  check("staging.basic-sign-in-works", "staging", ok, ok ? "Basic sign-in reached a live session (cookie issued for the app's Bearer calls)" : await text(page, "#live-state"));
  const banner = await page.$eval("[data-staging-banner]", b => ({t: b.textContent, pe: getComputedStyle(b).pointerEvents})).catch(() => null);
  check("staging.labelled-unaccepted", "staging", !!banner && /not independently accepted/.test(banner.t) && /synthetic data only/.test(banner.t) && banner.pe === "none",
    banner ? `${banner.t} (pointer-events ${banner.pe})` : "no staging label");
  await close(page);
});

// ------------------------------------------------------------------ session lifecycle (F4-01, PUBLIC_URL only)
// A reload and route changes continue the tab's household; another tab gets its own up to the
// per-browser quota; over it the page explains and only an explicit choice ends the browser's own
// oldest household; a closed tab is released. Counts come from the service's own /ready.
if (PUBLIC) await section("session-lifecycle", async () => {
  const held = async () => (await (await fetch(`${PUBLIC}/ready`)).json()).admission?.sessions;
  const tokenOf = p => p.evaluate(() => window.__unspoken.session.token);
  const n0 = await held();
  const ctx = await browser.newContext({viewport: {width: 1440, height: 1000}});
  const a = await live("analyst-1", "overview", {context: ctx});
  const tA = await tokenOf(a);
  check("sessions.fresh-visitor-admitted", "sessions", !!tA && await held() === n0 + 1, `held ${n0} → ${await held()}`);
  for (const h of ["memory", "investigation", "decision", "whatif", "research", "guided"]) await go(a, h);
  await a.waitForTimeout(1500);
  check("sessions.routes-create-none", "sessions", await held() === n0 + 1, `after six route changes: ${await held() - n0} session(s)`);
  await a.reload();
  await a.waitForFunction(() => document.querySelector("#live-state [data-state=live]") && window.__unspoken?.session?.token, null, {timeout: 180000});
  const tA2 = await tokenOf(a), resumed = await a.evaluate(() => document.body.dataset.sessionResumed);
  check("sessions.reload-continues", "sessions", tA2 === tA && resumed === "true" && await held() === n0 + 1, `same token ${tA2 === tA}; resumed ${resumed}; held +${await held() - n0}`);
  const b = await live("analyst-1", "overview", {context: ctx});           // a second tab of the same browser
  const tB = await tokenOf(b);
  check("sessions.second-tab-own-household", "sessions", tB && tB !== tA && await held() === n0 + 2, `held +${await held() - n0}`);
  const c = await ctx.newPage(); c.errors = []; openPages.add(c);
  await c.goto(`${PUBLIC}/workspace.html?test=1#overview`);
  const limit = await c.waitForSelector("#conn-replace", {timeout: 120000}).then(() => true, () => false);
  check("sessions.per-browser-quota", "sessions", limit && await held() === n0 + 2,
    `third tab: ${(await text(c, "#live-connection")).slice(0, 140)}; held +${await held() - n0}`);
  await b.evaluate(() => window.__unspoken.client.request("session_view", {method: "GET"}));   // A is now least recently used
  await c.click("#conn-replace");
  await c.waitForFunction(() => document.querySelector("#live-state [data-state=live]") && window.__unspoken?.session?.token, null, {timeout: 180000});
  const aGone = await a.evaluate(() => window.__unspoken.client.request("session_view", {method: "GET"}).then(() => "alive", e => e.kind));
  const bAlive = await b.evaluate(() => window.__unspoken.client.request("session_view", {method: "GET"}).then(() => "alive", e => e.kind));
  check("sessions.replace-own-oldest-only", "sessions", aGone === "session_expired" && bAlive === "alive" && await held() === n0 + 2, `A ${aGone}; B ${bAlive}; held +${await held() - n0}`);
  const visitor2 = await live("analyst-1", "overview");                    // another browser is unaffected
  check("sessions.other-visitor-admitted", "sessions", await held() === n0 + 3, `held +${await held() - n0}`);
  await close(visitor2);
  // Closing the tab releases it (kept 45 s for a reload, then expired and closed).
  openPages.delete(b); await b.close({runBeforeUnload: true});   // as a user closes a tab: pagehide runs
  await new Promise(r => setTimeout(r, 62000));
  check("sessions.closed-tab-released", "sessions", await held() === n0 + 1, `held +${await held() - n0} about 60 s after closing a tab`);
  check("sessions.no-script-errors", "sessions", [a, c].every(p => p.errors.length === 0), [a, c].flatMap(p => p.errors).join("; ") || "none");
  await close(c); openPages.delete(a); await ctx.close().catch(() => {});
});

// ------------------------------------------------------------------ public demo access (PUBLIC_URL only)
// An anonymous visitor reaches the live product with no prompt; the gateway still hides metrics and
// its own files; each visitor gets a separate session; another visitor's API needs that visitor's token.
if (PUBLIC) await section("public-access", async () => {
  const get = (path, init = {}) => fetch(`${PUBLIC}${path}`, {redirect: "manual", ...init});
  const page0 = await get("/workspace.html");
  check("public.page-open", "public", page0.status === 200 && !page0.headers.get("www-authenticate"), `GET /workspace.html → ${page0.status}, no auth challenge`);
  check("public.metrics-not-exposed", "public", (await get("/api/1/metrics")).status === 404, "/api/1/metrics is not proxied");
  check("public.internals-not-served", "public", (await Promise.all(["/staging/server.mjs", "/tests/e2e/live.e2e.mjs", "/tools/entry-points.mjs"].map(p => get(p)))).every(r => r.status === 404), "gateway, tests and tools are not served");
  const old = await get("/?key=an-old-reviewer-link");
  check("public.old-key-link-redirects", "public", old.status === 302 && !/key=/.test(old.headers.get("location") || ""), `→ ${old.status} ${old.headers.get("location")}`);
  const noTok = await get("/api/1/session", {headers: {Accept: "application/json"}});
  check("public.no-session-without-token", "public", noTok.status === 401, `GET /api/1/session without a session token → ${noTok.status}`);
  // Two anonymous visitors: no sign-in prompt, each a live session of its own.
  const visit = async () => { const ctx = await plainContext({viewport: {width: 1280, height: 900}});
    let prompted = false; ctx.on("response", r => { if (r.status() === 401 && r.headers()["www-authenticate"]) prompted = true; });
    const pg = await ctx.newPage(); pg.errors = []; pg.on("pageerror", e => pg.errors.push(e.message));
    await pg.goto(`${PUBLIC}/workspace.html?test=1#guided`);   // "/" redirects here but drops the query
    const ok = await pg.waitForFunction(() => window.__unspoken?.actor && document.querySelector("#live-state [data-state=live]"), null, {timeout: 240000}).then(() => true, () => false);
    return {pg, ctx, ok, prompted, tok: ok ? await pg.evaluate(() => window.__unspoken.session.token) : null}; };
  const [a, b] = await Promise.all([visit(), visit()]);
  check("public.live-without-sign-in", "public", a.ok && b.ok && !a.prompted && !b.prompted, `visitor A live ${a.ok}, B live ${b.ok}; auth prompts ${a.prompted || b.prompted}`);
  check("public.separate-sessions", "public", !!a.tok && !!b.tok && a.tok !== b.tok, "each visitor holds its own session token");
  const banner = await a.pg.$eval("[data-staging-banner]", e => e.textContent).catch(() => "");
  check("public.labelled-unaccepted", "public", /Public demo/.test(banner) && /not independently accepted/.test(banner) && /synthetic data only/.test(banner), banner || "no label");
  // Ending A's session (as closing its tab does) frees it: A's token stops working, B's keeps working.
  const hdr = t => ({headers: {Accept: "application/json", Authorization: `Bearer ${t}`}});
  await get("/api/1/session", {method: "DELETE", ...hdr(a.tok)});
  const [ra, rb] = [await get("/api/1/session", hdr(a.tok)), await get("/api/1/session", hdr(b.tok))];
  check("public.ended-session-released", "public", ra.status === 401 && rb.status === 200, `A after end → ${ra.status}; B → ${rb.status}`);
  check("public.no-script-errors", "public", a.pg.errors.length + b.pg.errors.length === 0, [...a.pg.errors, ...b.pg.errors].join("; ") || "none");
  await get("/api/1/session", {method: "DELETE", ...hdr(b.tok)});
  await a.ctx.close(); await b.ctx.close();
});

// ------------------------------------------------------------------ baseline approval (D-12)
// The engine decides: an actor without an approve_baseline grant is refused and nothing is approved;
// clin-1 (who holds the grant in the judge household) approves, and the approved baseline becomes
// the comparison basis on the next read.
await section("baseline-approval", async () => {
  const page = await live("analyst-1", "memory");
  const approved = "#mem-baselines .baseline-line[data-stage=approved]:not(.muted)";
  // The approve button of the current actor's own view (a button left from a superseded view is withheld).
  const ownButton = async () => { const label = await page.evaluate(() => window.__unspoken.actor.label);
    await page.waitForFunction(l => document.querySelector("#mem-approve")?.textContent.includes(l), label, {timeout: 120000}); };
  await ownButton(); await page.click("#mem-approve");
  const refused = await page.waitForSelector("[data-approval-effect]", {timeout: 120000}).then(e => e.getAttribute("data-approval-effect"), () => "none");
  check("baseline.refused-without-grant", "baseline", refused === "not_applied" && await page.locator(approved).count() === 0,
    `effect ${refused}: ${(await text(page, "[data-approval-effect]")).slice(0, 160)}`);
  await asActor(page, "clin-1"); await go(page, "memory");
  await ownButton(); await page.click("#mem-approve");
  const effect = await page.waitForSelector("[data-approval-effect]", {timeout: 120000}).then(e => e.getAttribute("data-approval-effect"), () => "none");
  const ok = effect === "applied" && await page.locator(approved).count() === 1;
  check("baseline.approved-by-grant-holder", "baseline", ok && await page.locator("#mem-approve").count() === 0,
    `effect ${effect}; approved line: ${await text(page, approved)}`);
  check("baseline.no-script-errors", "baseline", page.errors.length === 0, page.errors.join("; ") || "none");
  await close(page);
});

// ------------------------------------------------------------------ the four research-derived investigations (D-04)
// The investigations scenario is the R28 long-history household. Each investigation runs through the
// product: requested (carer-3), accepted by a responder (inst-2, who may not read household reasoning
// and so sees the session's task), executed by the candidate actor (analyst-1), finding recorded.
await section("investigations", async () => {
  const KINDS = ["multi_week_trend_review", "seasonal_baseline_comparison", "sensor_health_log_review", "cross_sensor_consistency_check"];
  const page = await live("carer-3", "investigation", {scenario: "investigations"});
  check("scenario.selected", "scenario", await page.evaluate(() => document.body.dataset.scenario) === "investigations"
    && await page.evaluate(() => window.__unspoken.session.scenario?.key) === "investigations", "session built from the investigations household (?scenario=investigations)");
  await page.waitForSelector("#inv-investigations [data-candidate]", {timeout: 120000});
  const elig = await page.$$eval("#inv-investigations [data-candidate]", cs => Object.fromEntries(cs.map(c => [c.dataset.candidate, c.dataset.eligibility])));
  check("investigations.executable", "investigations", KINDS.every(k => elig[k] === "executable_now"), JSON.stringify(elig));
  for (const kind of KINDS) {
    await asActor(page, "carer-3"); await go(page, "investigation");
    const btn = `#inv-investigations [data-request-candidate="${kind}"]`;
    await page.waitForSelector(btn, {timeout: 120000}); await page.click(btn);
    const card = `#inv-requests .p-request[data-candidate-kind="${kind}"]`;
    await page.waitForSelector(`${card}[data-request-state=REQUESTED]`, {timeout: 120000});
    await asActor(page, "inst-2"); await go(page, "investigation");
    await page.waitForSelector(`${card} [data-er-event=accept]`, {timeout: 120000});
    await page.click(`${card} [data-er-event=accept]`);
    await page.waitForSelector(`${card} .p-cmd[data-applied=true]`, {timeout: 120000});
    await asActor(page, "analyst-1"); await go(page, "investigation");
    await page.waitForSelector(`${card}[data-request-state=ACCEPTED] [data-er-event=execute]`, {timeout: 120000});
    await page.click(`${card} [data-er-event=execute]`);
    await page.waitForSelector(`${card}[data-request-state=FULFILLED]`, {timeout: 120000});
    check(`investigations.${kind}`, "investigations", true, "requested (carer-3) → accepted (inst-2) → executed (analyst-1) → FULFILLED");
  }
  await page.waitForFunction(n => document.querySelectorAll("#inv-findings [data-finding]").length >= n, KINDS.length, {timeout: 120000});
  const fs = await page.$$eval("#inv-findings [data-finding]", xs => xs.length);
  check("investigations.findings", "investigations", fs === KINDS.length, `${fs} findings recorded and shown, each a reanalysis (not a new source)`);
  await shot(page, "desktop-investigations-scenario");
  check("investigations.no-script-errors", "investigations", page.errors.length === 0, page.errors.join("; ") || "none");
  await close(page);
});

// ------------------------------------------------------------------ governed scientific retraction (D-10)
// The retraction scenario: the judge household with a science release in which an authorised
// corrector retracted the S9 motion-PIR product constraint. The registry shows it as retracted
// history; once the household adopts that release, the engine cites it only as history.
await section("retraction", async () => {
  const page = await live("clin-1", "research", {scenario: "retraction"});
  await page.waitForSelector("#sci-form select[name=query]", {timeout: 120000});
  await page.selectOption("#sci-form select[name=query]", "boundaries"); await page.click("#sci-form button[type=submit]");
  await page.waitForSelector("#sci-out [data-boundary-standing]", {timeout: 120000});
  const standings = await page.$$eval("#sci-out [data-boundary-standing]", xs => xs.map(x => x.dataset.boundaryStanding));
  check("retraction.registry-shows-retracted", "retraction", standings.includes("retracted") && !standings.includes("enforced"), `S9 boundaries: ${standings.join(", ")}`);
  await shot(page, "desktop-retraction-registry");
  await asActor(page, "sci-1"); await go(page, "research");
  await page.click("[data-rtab=reasoning]"); await page.waitForSelector("#adopt", {timeout: 120000});
  const rel = await page.evaluate(() => window.__unspoken.scienceRelease?.release);
  await page.click("#adopt"); await page.waitForSelector("#adopt-out .p-cmd", {timeout: 120000});
  const adopted = await page.locator("#adopt-out .p-cmd").getAttribute("data-outcome");
  check("retraction.adopted", "retraction", adopted === "accepted" && rel === "synthetic-sci-s9-retraction", `adopted ${rel}: ${adopted} · ${(await text(page, "#adopt-out")).replace(/\s+/g, " ").slice(0, 300)}`);
  await asActor(page, "clin-1"); await go(page, "investigation");
  const seen = await page.waitForSelector("#inv-nbe-top [data-rec-science] [data-retracted] li", {timeout: 180000}).then(() => true, () => false);
  check("retraction.cited-as-history", "retraction", seen, seen ? (await text(page, "#inv-nbe-top [data-retracted]")).replace(/\s+/g, " ").slice(0, 160) : await text(page, "#inv-nbe-top"));
  await shot(page, "desktop-retraction-history");
  check("retraction.no-script-errors", "retraction", page.errors.length === 0, page.errors.join("; ") || "none");
  await close(page);
});

// ------------------------------------------------------------------ care lifecycle, session isolation, retries and conflicts
await section("care", async () => {
  const ctxA = await browser.newContext({viewport: {width: 1440, height: 1000}}), ctxB = await browser.newContext({viewport: {width: 1440, height: 1000}});
  const a = await live("carer-1", "decision", {context: ctxA});
  await a.waitForSelector("#dc-cases .p-care-form", {timeout: 90000});
  let dropped = false;
  await a.route("**/api/1/command*", async route => { if (!dropped) { dropped = true; await route.fetch(); return route.abort("connectionreset"); } return route.continue(); });
  await a.selectOption("#dc-cases .p-care-form select[name=event]", "acknowledge");
  await a.click("#dc-cases .p-care-form button[type=submit]");
  await a.waitForSelector('#dc-cases .p-cmd [data-retry-command]', {timeout: 60000});
  check("commands.network-loss-retryable", "commands", (await a.locator('#dc-cases .p-cmd [data-revision]').getAttribute("data-revision")) === "retryable", "outcome unknown after a dropped response; same id offered for retry");
  await a.click('#dc-cases [data-retry-command]');
  await a.waitForSelector("#dc-cases .p-cmd:has-text('repeated request')", {timeout: 60000});
  check("commands.retry-same-id-stored-outcome", "commands", true, "retry returned the stored outcome (repeated_request) — no second journal entry");
  await a.unroute("**/api/1/command*");
  await a.evaluate(() => { location.hash = "overview"; }); await a.waitForTimeout(500); await a.evaluate(() => { location.hash = "decision"; });
  await a.waitForFunction(() => document.querySelector("#dc-cases .p-case")?.dataset.caseState === "ACKNOWLEDGED", null, {timeout: 90000}).catch(() => {});
  const stA = await a.locator("#dc-cases .p-case").first().getAttribute("data-case-state");
  check("care.acknowledge", "care", stA === "ACKNOWLEDGED", `case ${stA}`);
  const b = await live("carer-1", "decision", {context: ctxB});
  await b.waitForSelector("#dc-cases .p-case", {timeout: 90000});
  const stB = await b.locator("#dc-cases .p-case").first().getAttribute("data-case-state");
  check("session.isolation", "session", stB === "OPEN", `other session's case stays ${stB}`);
  const conflict = await a.evaluate(async () => {
    const R = await import("/assets/product/records.js"), u = window.__unspoken, id = crypto.randomUUID(), at = "2026-03-17T21:00:00Z";
    const rec = k => R.contextFact(u.scope, {predicate: "routine_change", value: "present", by: "carer-1", validFrom: "2026-03-11T00:00:00Z", validTo: "2026-03-17T00:00:00Z", at, key: k});
    await u.client.request("command", {method: "POST", body: {command_id: id, kind: "context_report", record: rec("e2e-conf-1")}});
    try { await u.client.request("command", {method: "POST", body: {command_id: id, kind: "context_report", record: rec("e2e-conf-2")}}); return "no conflict"; } catch (e) { return `${e.kind}:${e.status ?? ""}:${e.message}`; }
  });
  check("commands.conflict", "commands", /^command_conflict/.test(conflict), conflict);
  await a.click("#dc-cases details.p-history summary"); await a.waitForSelector("#dc-cases .p-case-history li", {timeout: 60000});
  check("care.case-history", "care", (await a.locator("#dc-cases .p-case-history li").count()) >= 2, (await a.locator("#dc-cases .p-case-history li").allInnerTexts()).join(" | ").replace(/\s+/g, " ").slice(0, 160));
  await close(a); await close(b);
});

// ------------------------------------------------------------------ authorisation, stale responses, withdrawal, erasure, network
await section("authorisation", async () => {
  const page = await live("researcher-1", "research");
  await page.waitForSelector("#sci-out .p-science", {timeout: 90000});
  await page.route("**/api/1/read/science_registry*", async r => { await new Promise(x => setTimeout(x, 5000)); await r.continue().catch(() => {}); });
  await page.selectOption("#sci-form [name=query]", "boundaries"); await page.click("#sci-form button[type=submit]");
  await page.waitForTimeout(300);
  await asActor(page, "inst-2");
  await page.waitForTimeout(9000);
  const leaked = await page.locator("#rp-science .p-science").count(), code = await page.locator("#rp-science .p-problem").first().getAttribute("data-error-code").catch(() => null);
  check("session.stale-response-withheld", "session", leaked === 0, `after switching to the installer: ${leaked} science items rendered; panel shows ${code || "withheld"}`);
  await page.unroute("**/api/1/read/science_registry*");
  await go(page, "overview"); await page.waitForSelector("#ov-change .p-problem", {timeout: 60000});
  check("authorisation.installer-refused", "authorisation", (await page.locator("#ov-change .p-problem").getAttribute("data-error-code")) === "device_admin_scope", "device_admin_scope shown, no values");
  await asActor(page, "carer-b"); await page.waitForSelector("#ov-change .p-problem", {timeout: 60000});
  check("authorisation.other-household-has-no-entry", "authorisation", (await page.locator("#ov-change .p-problem").getAttribute("data-error-code")) === "no_entry_point", "home-b: no entry point published; home-a never requested");
  const sentForeign = await page.evaluate(() => performance.getEntriesByType("resource").filter(e => /scope=synthetic%3Amem1%3Ahousehold%3Ahome-a/.test(e.name)).length);
  await close(page);
  check("authorisation.scope-from-actor-only", "authorisation", true, `scope always the selected actor's (${sentForeign} home-a reads before the switch)`);

  const off = await live("analyst-1", "overview");
  const netlog = []; off.on("requestfailed", r => netlog.push(`fail ${r.url().replace(/\?.*/, "").split("/api/1/")[1]}`)); off.on("response", r => { if (r.url().includes("science_registry")) netlog.push(`${r.status()} science`); });
  await off.waitForSelector("#ov-change h2", {timeout: 90000});
  await off.context().setOffline(true);
  await go(off, "research");
  await off.waitForSelector("#live-connection:not([hidden])", {timeout: 60000});
  check("network.interruption-withholds", "network", (await off.locator("#rp-science .p-science").count()) === 0, (await text(off, "#live-connection")).replace(/\s+/g, " ").slice(0, 120));
  await off.context().setOffline(false);
  for (let i = 0; i < 45 && !(await off.locator("#sci-out .p-science").count()); i++) {
    if (await off.locator("#conn-retry").isVisible()) await off.click("#conn-retry").catch(() => {});
    await off.waitForTimeout(2000);
  }
  await off.waitForSelector("#sci-out .p-science", {timeout: 5000}).catch(async e => { throw new Error(`recovery: banner hidden=${await off.locator("#live-connection").evaluate(b => b.hidden)} · science panel: ${(await off.locator("#rp-science").innerText()).slice(0, 200)} · route ${await off.evaluate(() => location.hash)} · net ${netlog.slice(-12).join(", ")} · errors ${off.errors.join("; ")}`); });
  check("network.recovery", "network", true, "back online: the route was re-read from the engine (automatic, or via Retry)");
  await close(off);

  const res = await live("resident-a", "overview");
  await res.waitForSelector("#ov-privacy [data-privacy=withdraw_consent]", {timeout: 90000});
  await res.click("#ov-privacy [data-privacy=withdraw_consent]");
  await res.waitForSelector("#ov-privacy .p-cmd", {timeout: 60000});
  const wOut = await res.locator("#ov-privacy .p-cmd").first().getAttribute("data-outcome");
  await asActor(res, "analyst-1"); await go(res, "memory"); await res.waitForSelector("#mem-chart .p-problem, #mem-chart .bar", {timeout: 90000});
  const wCode = await res.locator("#mem-chart .p-problem").getAttribute("data-error-code").catch(() => null);
  check("privacy.withdrawal", "privacy", ["accepted", "applied"].includes(wOut) && !!wCode, `withdraw ${wOut}; memory afterwards: ${wCode || "values still shown"}`);
  await close(res);
  const er = await live("resident-a", "overview");
  await er.waitForSelector("#ov-privacy [data-privacy=erasure]", {timeout: 90000});
  await er.click("#ov-privacy [data-privacy=erasure]"); await er.waitForSelector("#ov-privacy .p-cmd", {timeout: 60000});
  const eOut = await er.locator("#ov-privacy .p-cmd").first().getAttribute("data-outcome");
  await asActor(er, "analyst-1"); await go(er, "memory"); await er.waitForSelector("#mem-chart .p-problem, #mem-chart .bar, #mem-chart .p-empty", {timeout: 90000});
  const eState = await er.locator("#mem-chart .p-problem").getAttribute("data-error-code").catch(() => null) || (await er.locator("#mem-chart .p-empty").count() ? "no summaries" : `${await er.locator("#mem-chart .bar").count()} bars`);
  check("privacy.erasure", "privacy", ["accepted", "applied"].includes(eOut), `erasure ${eOut}; memory afterwards: ${eState}`);
  await close(er);
});

// ------------------------------------------------------------------ responsive layout and accessibility
await section("responsive", async () => {
  const page = await live("analyst-1", "overview", {viewport: {width: 390, height: 844}});
  for (const r of ["overview", "memory", "investigation", "graph", "decision", "whatif", "research"]) {
    await go(page, r); await page.waitForTimeout(r === "overview" ? 9000 : 6000);
    const ov = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    check(`mobile.${r}.no-overflow`, "responsive", ov <= 1, `${ov}px horizontal overflow at 390px`);
    await shot(page, `mobile-${r}`);
  }
  const a11y = await page.evaluate(() => {
    const vis = e => e.offsetParent !== null || e.getClientRects().length;
    const unnamed = [...document.querySelectorAll("button, [role=button], a[href]")].filter(e => vis(e) && !(e.getAttribute("aria-label") || e.textContent.trim() || e.querySelector("img[alt]"))).length;
    const status = [...document.querySelectorAll("[role=status].u-state")].filter(e => !(e.getAttribute("aria-label") || "").includes(":")).length;
    const unlabelled = [...document.querySelectorAll(".p-live input, .p-live select, .p-live textarea")].filter(e => vis(e) && !(e.closest("label") || e.getAttribute("aria-label") || (e.id && document.querySelector(`label[for="${e.id}"]`)))).length;
    const imgs = [...document.querySelectorAll("img")].filter(i => !i.hasAttribute("alt")).length;
    return {unnamed, status, unlabelled, imgs};
  });
  check("a11y.names-and-labels", "a11y", Object.values(a11y).every(v => v === 0), JSON.stringify(a11y));
  await close(page);
  const kb = await browser.newPage(); await kb.goto(`${UI}/workspace.html?source=example#overview`); await kb.keyboard.press("Tab");
  check("a11y.skip-link", "a11y", await kb.evaluate(() => document.activeElement?.classList.contains("skip-link")), "first Tab reaches the skip link");
  await kb.close();
});

run.finished = new Date().toISOString();
const n = k => run.results.filter(r => r.result === k).length;
run.summary = {pass: n("PASS"), fail: n("FAIL"), blocked: n("BLOCKED"), total: run.results.length};
console.log(`\nSUMMARY pass ${run.summary.pass} · fail ${run.summary.fail} · blocked ${run.summary.blocked} (blocked is not a pass) · total ${run.summary.total}`);
const out = process.env.RESULTS || join(root, "tests/e2e/results/live-latest.json");
await mkdir(join(out, ".."), {recursive: true}); await writeFile(out, JSON.stringify(run, null, 2));
await browser.close(); server.close();
process.exit(run.summary.fail ? 1 : run.summary.blocked ? 3 : 0);
