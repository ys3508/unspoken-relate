// Actual browser tests (Chromium via Playwright). These are distinct from the static checks in
// tests/*.test.mjs, which inspect generated HTML and CSS text without a browser.
// Setup (reproducible): cd frontend && npm ci && npx playwright install chromium
// Run: npm run test:e2e   (serves frontend/ itself on a free port)
import {createServer} from "node:http";
import {readFile} from "node:fs/promises";
import {extname, join, normalize} from "node:path";
let pw;
try { pw = await import("playwright"); } catch { console.log("SKIPPED: playwright not installed (npm ci && npx playwright install chromium)"); process.exit(0); }
const root = new URL("../..", import.meta.url).pathname;
const types = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json"};
const server = createServer(async (req, res) => {
  const p = normalize(join(root, decodeURIComponent(new URL(req.url, "http://x").pathname)));
  if (!p.startsWith(root)) { res.writeHead(403).end(); return; }
  try { res.writeHead(200, {"Content-Type": types[extname(p)] || "application/octet-stream"}).end(await readFile(p)); } catch { res.writeHead(404).end(); }
}).listen(0);
const base = `http://localhost:${server.address().port}`;
const browser = await pw.chromium.launch();
const results = [];
const check = (name, ok, detail = "") => { results.push(ok); console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail ? ` (${detail})` : ""}`); };
for (const vp of [{width: 1280, height: 900}, {width: 390, height: 844}]) {
  const page = await browser.newPage({viewport: vp});
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  await page.goto(`${base}/platform.html`);
  const caps = await page.locator("[data-capability]").count();
  const distinct = await page.locator("[data-capability]").evaluateAll(els => new Set(els.map(e => e.dataset.capability)).size);
  const unavailable = await page.locator('[data-capability] [data-state="unavailable"]').count();
  check(`${vp.width}px renders all 18 capabilities, all unavailable while unbound`, distinct === 18 && unavailable === caps, `${distinct} distinct, ${unavailable}/${caps} unavailable`);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  check(`${vp.width}px has no horizontal overflow`, overflow <= 1, `${overflow}px`);
  const named = await page.locator('[role="status"]').evaluateAll(els => els.every(e => (e.getAttribute("aria-label") || "").includes(":")));
  check(`${vp.width}px every status badge has an accessible name`, named);
  check(`${vp.width}px no script errors`, errors.length === 0, errors.join("; "));
  await page.close();
}
// ---- product workspace (actual page) ----
for (const vp of [{width: 1280, height: 900}, {width: 390, height: 844}]) {
  const page = await browser.newPage({viewport: vp});
  const errors = []; page.on("pageerror", e => errors.push(e.message));
  await page.goto(`${base}/workspace.html#decision`);
  await page.waitForSelector('.decision-workspace[data-product="mounted"]');
  const dec = await page.locator('[data-route="decision"] .u-panel').evaluateAll(els => els.map(e => e.dataset.state));
  check(`${vp.width}px decision: care, NBE and revision panels report unavailable`, dec.length === 3 && dec.every(s => s === "unavailable"), dec.join(","));
  const live = await page.locator('[data-route="decision"] [data-state="live"], [data-route="whatif"] [data-state="live"]').count();
  check(`${vp.width}px no live state shown anywhere while unbound`, live === 0, `${live}`);
  await page.goto(`${base}/workspace.html#whatif`);
  await page.waitForSelector('.whatif-shell[data-product="mounted"]');
  const radios = await page.locator('input[name="whatif-op"]').count();
  check(`${vp.width}px What-if lists all eleven operations`, radios === 11, `${radios}`);
  let all = true;
  for (const kind of ["baseline", "substitution", "horizon_replay", "capability"]) {
    await page.locator(`input[name="whatif-op"][value="${kind}"]`).check();
    const t = await page.locator("#whatif-form").innerText();
    all = all && /input schema/.test(t) && (await page.locator("#whatif-form form").count()) === 0;
  }
  check(`${vp.width}px each operation explains itself and offers no form without a schema`, all);
  await page.goto(`${base}/workspace.html#research`);
  await page.waitForSelector(".u-workflows [role=tab]");
  await page.locator('[data-workflow="caregiver"]').focus();
  await page.keyboard.press("ArrowRight");
  const sel = await page.locator('[role=tab][aria-selected="true"]').getAttribute("data-workflow");
  const focused = await page.evaluate(() => document.activeElement?.dataset.workflow);
  check(`${vp.width}px workflow tabs move with the keyboard`, sel === "investigator" && focused === "investigator", `${sel}/${focused}`);
  const caps = await page.locator("#wf-panel [data-capability]").count();
  const unav = await page.locator('#wf-panel [data-capability] [data-state="unavailable"]').count();
  check(`${vp.width}px investigator capabilities all unavailable`, caps > 0 && caps === unav, `${unav}/${caps}`);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  check(`${vp.width}px workspace has no horizontal overflow`, overflow <= 1, `${overflow}px`);
  check(`${vp.width}px workspace has no script errors`, errors.length === 0, errors.join("; "));
  await page.close();
}
await browser.close();
server.close();
process.exit(results.every(Boolean) ? 0 : 1);
