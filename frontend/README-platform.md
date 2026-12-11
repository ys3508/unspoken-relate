# Frontend platform layer: development and tests

The modules in `assets/platform/` are plain ES modules (no build step), shared by the browser and Node.

## Test layers

| Layer | What it is | Command |
|---|---|---|
| Static unit, component, accessibility and responsive checks | Node `node:test` over modules and generated HTML/CSS text. **No browser.** Accessibility and responsive checks here are text assertions (labels, roles, captions, media queries) | `npm test` |
| Actual browser tests | Chromium via Playwright, serving `frontend/` locally. Checks rendering at 1280 px and 390 px, horizontal overflow, accessible names on status badges, and script errors | `npm run test:e2e` |

## Reproducible setup

```
cd frontend
npm ci                              # installs playwright 1.48.2 from package-lock.json
npx playwright install chromium     # downloads the matching Chromium build (cached per user)
npm test && npm run test:e2e
```

Node 24 was used (tested with 24.19.0). Without Playwright, `npm run test:e2e` prints `SKIPPED` and exits 0; that is not a pass.

## Not yet connected

No route, schema or engine field is bound. `platform.html` is a development integration shell, not the product experience. Binding waits for the agreed backend contract (`docs/v2/frontend/contract-requirements.md`).
