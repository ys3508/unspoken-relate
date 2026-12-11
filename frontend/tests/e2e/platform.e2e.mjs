// Browser end-to-end harness. Runs with Playwright when installed (`npm i -D playwright` in a dev
// environment); otherwise it reports SKIPPED explicitly. Serve `frontend/` first, e.g.
// `python3 -m http.server -d frontend 8080`, then: `UNSPOKEN_E2E_URL=http://localhost:8080 node tests/e2e/platform.e2e.mjs`.
let pw;
try { pw = await import("playwright"); } catch { console.log("SKIPPED: playwright not installed"); process.exit(0); }
const base = process.env.UNSPOKEN_E2E_URL || "http://localhost:8080";
const browser = await pw.chromium.launch();
let failed = 0;
for (const vp of [{width: 1280, height: 900}, {width: 390, height: 844}]) {
  const page = await browser.newPage({viewport: vp});
  await page.goto(`${base}/platform.html`);
  const caps = await page.locator("[data-capability]").count();
  const unavailable = await page.locator('[data-capability] [data-state="unavailable"]').count();
  const ok = caps >= 18 && unavailable === caps;
  console.log(`${ok ? "PASS" : "FAIL"} ${vp.width}px: ${caps} capability entries, ${unavailable} unavailable (unbound)`);
  failed += ok ? 0 : 1;
}
await browser.close();
process.exit(failed ? 1 : 0);
