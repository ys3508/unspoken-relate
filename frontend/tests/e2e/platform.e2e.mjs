// Actual browser tests (Chromium via Playwright). These are distinct from the static checks in
// tests/*.test.mjs, which inspect generated HTML and CSS text without a browser.
// Setup (reproducible): cd frontend && npm ci && npx playwright install chromium
// Run: npm run test:e2e   (serves frontend/ itself on a free port)
import {createServer} from "node:http";
import {readFile} from "node:fs/promises";
import {extname, join, normalize} from "node:path";
let pw;
// A missing browser runtime is NOT a pass: report NOT RUN and exit non-zero so no caller can count it.
try { pw = await import("playwright"); } catch { console.log("NOT RUN: playwright not installed (npm ci && npx playwright install chromium). This is not a pass."); process.exit(2); }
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
// ---- product workspace explicit snapshot mode (live service is tested separately) ----
for (const vp of [{width: 1280, height: 900}, {width: 390, height: 844}]) {
  const page = await browser.newPage({viewport: vp});
  const errors = []; page.on("pageerror", e => errors.push(e.message));
  await page.goto(`${base}/workspace.html?source=example#overview`);
  await page.waitForSelector('#live-state [data-state="snapshot"]');
  const logo = await page.locator('.brand img').getAttribute('src');
  check(`${vp.width}px preserves the inherited Unspoken logo`, logo === 'assets/logo-unspoken.png', logo);
  check(`${vp.width}px snapshot mode is explicit`, /snapshot/i.test(await page.locator('#live-state').innerText()));
  check(`${vp.width}px snapshot mode does not mount live capability controls`, await page.locator('.live-workbench').count() === 0);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  check(`${vp.width}px workspace has no horizontal overflow`, overflow <= 1, `${overflow}px`);
  check(`${vp.width}px workspace has no script errors`, errors.length === 0, errors.join("; "));
  await page.close();
}
await browser.close();
server.close();
process.exit(results.every(Boolean) ? 0 : 1);
