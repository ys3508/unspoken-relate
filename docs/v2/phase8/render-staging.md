# Phase 8 staging and public demo on Render (Starter)

**Status:** unaccepted staging candidate, for independent product review. All data is synthetic. Every page carries a fixed label reading "Staging candidate · synthetic data only · not independently accepted" with the deployed commit.

This is not a competition release, and Gate 4 is not claimed.

## What runs

There is one Docker web service, built from `deploy/staging/Dockerfile` with the repository root as build context. It contains:

| Process | Listens on | Role |
|---|---|---|
| `python -m unspoken.http.server` | `127.0.0.1:8775` inside the container only | The real application service (`unspoken.api/1`) over native Relate. Not reachable from outside. |
| `frontend/staging/server.mjs` | `0.0.0.0:$PORT` (assigned by Render) | The reviewer gateway. It serves the frontend and proxies `/api/1/*`, `/health` and `/ready` only with the reviewer key. |

The entrypoint `deploy/staging/run.sh` starts the service, waits for `/health`, then starts the gateway.
- If either process exits, the container exits and Render restarts it.
- The synthetic bundle (three households, two science registries) is built during the image build by `tests/v2/make_phase8_bundle.py`. Start-up therefore only loads it, which measured about 1 s locally.

The `backend` image in `deploy/Dockerfile` is the service alone. It is not the reviewer staging, so do not deploy it.

## Dashboard settings (New Web Service)

| Field | Value |
|---|---|
| Source | `ys3508/unspoken-relate` |
| Name | `unspoken-relate` |
| Language / Runtime | Docker |
| Branch | `v2/phase8-product-integration` |
| Region | Ohio (US East) |
| Instance type | Starter (0.5 CPU, 512 MB RAM); the owner upgraded from Free on 2026-12-11. No persistent disk and no other paid services. |
| Root Directory | leave blank |
| Dockerfile Path | `./deploy/staging/Dockerfile` |
| Docker Build Context Directory | `.` (or leave blank, which means the root) |
| Docker Command | leave blank (the image's `ENTRYPOINT` is `run.sh`) |
| Pre-Deploy Command | leave blank |
| Health Check Path | `/healthz` (open, liveness only, reveals nothing) |
| Auto-Deploy | On Commit (each push redeploys; every verification report names the deployed commit) |
| Environment: `ACCESS_KEY` | secret, at least 16 characters (see below) |
| Environment: `PORT` | do not set; Render assigns it |
| Environment: `UNSPOKEN_MAX_SESSIONS` | optional; default `12` |
| Environment: `UNSPOKEN_TTL` | optional; default `900` seconds of inactivity |
| Persistent disk | none |

`render.yaml` records the same settings as a Blueprint.

### `ACCESS_KEY`

Generate the key on your own machine and paste it straight into the dashboard's value field. Never put it in chat, a commit, an issue or a screenshot:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(24))"
```

Alternatively, use the dashboard's "Generate" option for the value.

Rotating the key means changing the variable in the dashboard. That redeploys the service and makes every existing reviewer cookie invalid, because the cookie is derived from the key.

## Reviewer access

- **Link:** `https://<service>.onrender.com/?key=<ACCESS_KEY>`.
  - It sets an HttpOnly, Secure, SameSite=Lax cookie and redirects to the workspace, so the key leaves the address bar.
  - The gateway logs paths without query strings. Render's own request logs, visible only to the account owner, may record the query.
- **HTTP Basic:** any user name, with the key as the password.
- **Without a valid key:** every page and API call returns 401.
- **Never exposed:** `/api/1/metrics`, the gateway source, tests and tools all return 404.
- **Never forwarded:** the key is not passed to the service. Only the service's own per-session Bearer token is.

## Instance behaviour (declared, not worked around)

- **Native Relate is the store.** In ephemeral mode, each session gets its own native Relate store (in memory), built from the bundle's synthetic records through the ordinary ingest path. Its journal is in a private temporary directory. There is no JSON, SQLite or simulated fallback.
- **On-disk persistence versus durability across restarts** (the same on Free and Starter). These are different things.
  - Native Relate can persist a household on disk (`persistent` mode: `household.rl` plus journal, reopened on restart). That needs a durable disk; none is attached (a paid disk needs the owner's approval).
  - Without a disk, everything a visitor does lives only as long as the process. Suspension after inactivity, a redeploy or a restart discards it.
  - Durable hosting would need a paid persistent disk and `UNSPOKEN_MODE=persistent`. That mode serves only the judge household (no household selector, no reset).
- **No idle suspension on Starter.** A Starter service is not suspended when idle (the earlier Free plan suspended it after about 15 minutes). A redeploy or a platform restart still discards in-memory sessions. No keep-alive traffic is sent.
- **After a restart:**
  - The reviewer cookie remains valid, because it is derived from the key, not from a per-process secret.
  - The old session is gone. The workspace reports "The session is no longer valid" and withholds every live value, never showing stale data as current. Reloading starts a fresh synthetic household.
- **Reset.** A new session is a fresh, identical synthetic household, so reset is reproducible. The household selector (`?scenario=`) switches household by starting a new session.
- **Sessions.** At most `UNSPOKEN_MAX_SESSIONS` households are in memory at once. Each expires after `UNSPOKEN_TTL` seconds of inactivity, and further session requests are refused while the limit is reached.
- **Single instance only.** Sessions live in one process.

## Deployed identity

Render provides `RENDER_GIT_COMMIT` at run time. `run.sh` exports it as the engine commit, so every API envelope (`provenance.engine`), the start-up log line and the page label name the deployed commit.

If Render also passes it to the Docker build, the bundle records it as `code_commit`; otherwise the bundle says `unknown`. It is never guessed.

## Public demo mode (`PUBLIC_DEMO=true`)

The owner authorised a public competition demo. With `PUBLIC_DEMO=true` (set in the dashboard; no service recreation):

- **No sign-in.** Anyone can open the site: no key and no Basic prompt. `ACCESS_KEY` is ignored, and old `?key=` links redirect without the key.
- **A session per visitor.** Each page load builds that visitor's own synthetic household session, held only in that page's memory. Closing or reloading the tab ends the session at once (`DELETE /api/1/session`, keepalive), so its slot is freed.
- **Unchanged.** The real service, actor authorisation, session and household isolation, and evidence governance do not change. An API call needs the visitor's own session token, so another visitor's session is unreachable.
- **Still hidden.** `/api/1/metrics`, the gateway source, tests and tools still return 404.
- **Limits** (gateway environment variables, defaults shown):

  | Variable | Default | Meaning |
  |---|---|---|
  | `RATE_API_PER_MIN` | `600` | API requests per minute from one browser address |
  | `RATE_SESSIONS_PER_10MIN` | `20` | New households per 10 minutes from one address |
  | `MAX_INFLIGHT` | `24` | Requests in flight across all visitors; beyond it the gateway answers 503 |

  Requests over a limit get 429 with `Retry-After`. The full browser suite peaks at about 263 requests per minute and 16 sessions per run.
- **Capacity.** `UNSPOKEN_MAX_SESSIONS` (default 12) still caps the households held in memory. When every slot is taken, the workspace says so with the time until a slot frees and a Retry button (see *Session lifecycle and quotas* below). It never substitutes fixture data.
- **Label.** Every page reads "Public demo · synthetic data only · not independently accepted · commit …" until independent acceptance.
- **Returning to reviewer-only access.** Delete `PUBLIC_DEMO` (or set it to `false`) and keep `ACCESS_KEY`.

## Session lifecycle and quotas (Gate 4 F4-01, F4-04, F4-06)

**Render dashboard values override the image.** The service on Render was created in the dashboard, not from `render.yaml`. Its environment variables therefore win over the image defaults: on 2026-12-11 the live `/ready` still reported `max_sessions: 6` after the image default became 12. Set them in **Dashboard → Environment**:

| Variable | Value | Meaning |
|---|---|---|
| `UNSPOKEN_MAX_SESSIONS` | `12` | households in memory at once |
| `UNSPOKEN_TTL` | `900` | idle timeout in seconds (each use extends it) |
| `UNSPOKEN_SESSIONS_PER_VISITOR` | optional, default `2` | households one browser may hold |
| `UNSPOKEN_SESSIONS_PER_NETWORK` | optional, default half of the maximum | households one client address may hold |

**Lifecycle.**

| Event | What happens |
|---|---|
| First visit in a tab | A household is built (about 20 s on Render). The session token is kept in that tab's `sessionStorage`. |
| Reload, route change or hash change | The same session continues (`GET /api/1/session`). Nothing is rebuilt. |
| Another tab or window | That tab gets its own household, up to the per-browser quota. |
| A third tab (quota reached) | `429 visitor_session_limit`. The page explains this and offers **Start here instead**, which explicitly ends that browser's least recently used household. Another visitor's session is never ended to admit someone. |
| Tab closed or navigated away | `POST /api/1/session/release` (keepalive). The session is kept 45 s for a reload, then expires. |
| No use for `UNSPOKEN_TTL` seconds | Expires. A background sweeper closes its native Relate store and deletes its directory within about 15 s, without needing traffic. |
| Household selector changed | The old session is ended before the new household is built. |
| Expired, or service restarted or redeployed | The next call gets `401 session_invalid`. The page withholds values and offers **Start a new session**; nothing is shown from memory. In-memory sessions are not durable across restarts. The persistent native Relate judge artifact is separate and unaffected. |

**Admission (server side, one lock, so concurrent creation cannot overshoot).**
- A slot is reserved before the household is built. If the build fails, the slot is returned.
- Quotas are enforced in this order: per browser (`visitor_session_limit`, 429), per network (`network_session_limit`, 429), then overall capacity (`session_capacity`, 503).
- Each refusal carries `retry_after_seconds` and a `Retry-After` header: the time until the next idle session expires.
- **Visitor and network keys.** The gateway gives each browser an opaque random cookie (`unspoken_visitor`, no personal data). It gives each client address a salted hash (the address never reaches the service).
  - The service reads these keys only with `UNSPOKEN_TRUST_GATEWAY=1` (set by `run.sh`), and only when bound to localhost.
  - A client's own `X-Unspoken-*` headers are dropped by the gateway.
  - A script without cookies gets a fresh visitor id per request, so it is bounded by its network's quota.
- **Shared networks.** One address may hold half the slots (6 of 12). Several judges behind one office address are admitted, and a single address cannot take every slot.

**Readiness (F4-04).**
- `/healthz` (the gateway) and `/health` are liveness only. A full service stays healthy, so Render does not restart it.
- `/ready` reports:
  - `ready` (operational);
  - `serving_existing_sessions`;
  - `admission`: `accepting_new_sessions`, occupancy, quotas and the idle timeout, plus a `reason` and `retry_after_seconds` when full.

**Measured resources (local, macOS arm64, Python 3.14, relate-db 1.6.0, the deployed bundle; 2026-12-11).**
- **Physical footprint of the service process** (`footprint`; RSS is not used because macOS compresses memory):

  | Households | Footprint |
  |---|---|
  | 0 | 89 MB |
  | 6 | 104 MB |
  | 12 | 132 MB |
  | All 12 ended | 88 MB (released) |

  That is about 3.6 MB per household. 12 households are well inside the Starter instance's 512 MB.
- **What was not measured:** the transient memory of a What-if branch rebuild, which builds a second temporary household, and Linux memory on Render itself. The Render Metrics page is the authority there.
- **CPU is the constraint, not memory.** One household took 17–25 s to build on Render's 0.5 CPU. Locally, 3 simultaneous arrivals took about 53 s each, because the builds share the CPU.
  - Reusing sessions on reload and across routes is what keeps this to one build per tab.
  - More CPU (Render Standard, 1 CPU) would shorten builds. It is not needed for capacity or memory: an owner decision, not a requirement.
