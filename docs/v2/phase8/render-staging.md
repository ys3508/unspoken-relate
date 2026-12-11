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
- **Capacity.** `UNSPOKEN_MAX_SESSIONS` (default 6) still caps the households held in memory. When every slot is taken, the workspace says "The demo is at capacity" with a Retry button. It never substitutes fixture data.
- **Label.** Every page reads "Public demo · synthetic data only · not independently accepted · commit …" until independent acceptance.
- **Returning to reviewer-only access.** Delete `PUBLIC_DEMO` (or set it to `false`) and keep `ACCESS_KEY`.

## Session capacity (measured 2026-12-11)

- **Idle timeout.** `UNSPOKEN_TTL` is an idle timeout: every use of a session extends it. An active visitor is never cut off. A session whose tab closed without ending it frees its slot after 15 minutes of inactivity.
  - Before this change, sessions expired a fixed time after creation, so abandoned sessions held slots for the full hour.
  - That exhausted the 6 slots on Render during the browser runs, which then returned 503 `session_capacity` to new visitors.
- **The browser suite cleans up.** It now ends every session it opens, including when a section fails.
- **Memory.**
  - Locally (macOS RSS, approximate), the service used about 57 MB with no sessions and 60–72 MB with 1–6 households.
  - Service RSS peaked at about 83 MB during a full suite run.
  - The Starter instance has 512 MB, so 12 concurrent households is a conservative limit.
  - CPU (0.5) is the tighter constraint: one household took about 17 s to build on Render.
  - The Render Metrics page is the authority for production memory.
