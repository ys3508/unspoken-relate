# Phase 8 frontend

Plain ES modules; no build step. The live product is `workspace.html` (product views in `assets/product/`, platform layer in `assets/platform/`); `platform.html` is a diagnostic shell and `#diagnostics` shows every interface raw.

See [`docs/v2/frontend/phase8-product-completion.md`](../docs/v2/frontend/phase8-product-completion.md) for startup, the backend commit, the 18-capability and 11-operation matrices, the guided investigation, browser evidence, the discrepancy ledger and known limits.

```sh
npm ci
npx playwright install chromium
npm test                       # unit tests
npm run test:e2e               # unbound and snapshot browser checks
UNSPOKEN_API=http://127.0.0.1:8775 npm run test:live   # live service suite (serves this folder on :4185)
python3 -m http.server 4185 --bind 127.0.0.1
```

Open `http://127.0.0.1:4185/workspace.html?api=http://127.0.0.1:8775#guided`. Live errors fail closed; examples load only when `?source=example` is explicit. A missing Playwright install is reported as NOT RUN (exit 2), never as a pass.
