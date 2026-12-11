# Phase 8 frontend

Plain ES modules; no build step. The live product is `workspace.html`; `platform.html` is a diagnostic shell.

See [`docs/v2/frontend/phase8-live-handoff.md`](../docs/v2/frontend/phase8-live-handoff.md) for service startup, contracts, the 18-capability matrix, browser evidence, discrepancies and known limits.

```sh
npm ci
npx playwright install chromium
npm test
python3 -m http.server 4174 --bind 127.0.0.1
```

Use `http://127.0.0.1:4174/workspace.html` with the Phase 8 service on port 8765. Live errors fail closed; examples load only when `?source=example` is explicit.
