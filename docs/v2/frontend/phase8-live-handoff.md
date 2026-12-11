# Phase 8 live frontend handoff

> Superseded for current status by [`phase8-product-completion.md`](phase8-product-completion.md) (branch `v2/frontend-product-completion`, backend `9637e3e`). This document records the first live binding at `cc0441b`.

## Integration target

- Branch: `codex/phase8-live-frontend`
- Baseline: `v2/frontend-integration` at `2f7e134` (already contains `v2/product-experience` at `9afbf90`)
- Backend inspected: `v2/phase8-backend` at `149c0be`, plus Claude Code's uncommitted crash-recovery changes (read-only)
- Accepted APIs: `unspoken.api/1`, `unspoken.read/0.3-provisional`, `unspoken.product/0.1-provisional`
- Product UI: the inherited branded `workspace.html`; `platform.html` remains diagnostic.

The browser bootstraps from the two well-known endpoints, then uses the server-published route table. It creates a synthetic session, requires an actor, takes scope only from that actor, and never sends a grant. Live failure never falls back to examples. The old snapshot is available only through explicit `?source=example` mode.

## Local startup

The backend needs Python 3.11+ with `relate-db==1.6.0` and `jsonschema==4.26.0`.

```sh
cd /Users/sissi/Desktop/unspoken-relate-p8
python tests/v2/make_phase8_bundle.py /tmp/unspoken-phase8-bundle
PYTHONPATH=src python -m unspoken.http.server \
  --bundle /tmp/unspoken-phase8-bundle \
  --host 127.0.0.1 --port 8765 \
  --allow-origin http://127.0.0.1:4174

cd /Users/sissi/Desktop/unspoken-phase8-frontend/frontend
python3 -m http.server 4174 --bind 127.0.0.1
```

Open [the live workspace](http://127.0.0.1:4174/workspace.html). Select another service with `?api=https://service.example`. Static hosting alone cannot host the Python service.

## Capability matrix

| Capability | Surface | Real interface(s) | State |
|---|---|---|---|
| Household observability | Household | assessment, coverage, monitoring | Bound; backend time discrepancy is shown, never hidden |
| Living memory | Living Memory | memory objects, history, approval | Reads bound; command centre handles approval |
| Competing hypotheses | Investigation | hypotheses, history | Bound; exact engine key required |
| Next Best Evidence | Investigation | hypothesis NBE payload | Bound; no browser ranking |
| Evidence acquisition | Investigation | requests, findings, commands | Bound |
| TRACE | Evidence Graph | lineage, receipt, ancestry | Bound |
| Care decision | Care & Revision | care, case history, policy, commands | Bound |
| Belief revision | Care & Revision | version history, revision compare, status | Bound |
| Scientific graph | Research | science registry | Bound and browser-verified |
| Scientific reasoning | Research | applicability, inference, adoption | Bound |
| What-if | What-if Lab | schemas plus 11 operations | Bound; baseline browser-verified |
| Self-audit | Research | self audit | Bound |
| Capability planning | Research | capability plan | Bound |
| Episodes | Research | comparable episodes and as-of | Bound |
| Label audit | Research | label audit | Bound; actor refusal remains explicit |
| Research workflows | Research | science, What-if, labels | Bound |
| Home Replay | Research / What-if | horizon replay | Bound from published schema |
| Interactive graph | Evidence Graph | all 10 graph operations | Bound; engine ids required |

All 18 availability states come from discovery. Endpoint forms accept contract fields and render the returned envelope without deriving conclusions. Commands keep a stable client id on retry and display revision detail. What-if input starts from the published per-operation schema; server validation stays authoritative.

## Browser evidence

- Desktop: [Household](screenshots/desktop-phase8-live.png), [Research](screenshots/desktop-phase8-research.png), [What-if](screenshots/desktop-phase8-whatif.png)
- Mobile: [Household](screenshots/mobile-phase8-live.png), [Research](screenshots/mobile-phase8-research.png)

Chromium verification at 1440×1000 and 390×844 found 18 distinct capabilities, a real science registry response, baseline What-if parity, all four isolation flags, no script errors, and no desktop overflow.

## Discrepancies and known limits

1. The backend reports `149c0be+uncommitted`; Claude Code's crash-recovery work was not changed.
2. On that tree, time-window reads accept zoned query strings at the service boundary but pass `datetime` objects to a ReadAPI parser expecting strings. The result is `400 ambiguous_time:*`. The frontend exposes the typed error and invents nothing.
3. Session creation took roughly 8–13 seconds; baseline What-if took 9–15 seconds locally. Pending state is explicit.
4. Discovery does not publish per-read parameter schemas. Forms use the exact Phase 8 contract fields; object ids remain engine/user supplied.
5. This interface is synthetic and unauthenticated by contract. It is research software, not a medical or safety tool.
6. A 10 px mobile session-strip overflow found during the first run was fixed; independent acceptance should re-capture it.
7. Linux/container execution was unavailable locally. Backend deployment owns `deploy/verify-linux.sh`.

## Verification

```sh
cd frontend
npm ci
npx playwright install chromium
npm test
```

Unit result: 34/34. Live Chromium smoke covered discovery, session, actor selection, science registry, all 18 registrations and baseline What-if isolation. Gate 3/4 acceptance remains independent; this handoff does not self-declare either gate.
