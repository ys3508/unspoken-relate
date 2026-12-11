# Hosted staging: backend requirements for Devin Session 2

Devin Session 2 owns the externally accessible staging deployment. This page gives what the backend
needs and how to check it. The backend team is not running a competing deployment.

## Image

```bash
docker build -f deploy/Dockerfile --build-arg ENGINE_COMMIT=$(git rev-parse HEAD) -t unspoken-service .
```

- **Base image:** `python:3.14.0-slim-bookworm`, pinned by its multi-architecture index digest. The
  image builds on x86_64 and on arm64.
- **Bundle:** the synthetic release bundle is generated at build time from the committed
  generators. No data is downloaded and no secrets are needed.
- **User:** the container runs as the unprivileged user `unspoken`.
- **Linux verification:** `deploy/verify-linux.sh` runs inside the image (see the workflow
  `phase8-linux`). Item 5 checks the configuration below through the image's own entrypoint.

## Configuration (environment; command-line flags override)

| Variable | Default in the image | Meaning |
|---|---|---|
| `PORT` | `8765` | Listening port. Most platforms assign it. `UNSPOKEN_PORT` is used when `PORT` is unset. |
| `UNSPOKEN_ALLOW_ORIGIN` | unset (no CORS) | The frontend origins, comma-separated: for example `https://<staging-frontend>,http://localhost:5173`. A wildcard is refused at start-up. |
| `UNSPOKEN_MODE` | `ephemeral` | `ephemeral`: each session gets its own synthetic household, discarded at expiry or restart. `persistent`: one shared store, which needs `UNSPOKEN_DATA` on a volume. |
| `UNSPOKEN_DATA` | unset | Data directory for persistent mode. It must be a persistent volume. |
| `UNSPOKEN_TTL` | `1800` | Session lifetime in seconds. |
| `UNSPOKEN_MAX_SESSIONS` | `8` | Concurrent sessions. Beyond it, `POST /api/1/session` answers 503 `session_capacity`, and the UI should say "busy, retry later". |
| `UNSPOKEN_HOST` | `0.0.0.0` | Bind address. |
| `UNSPOKEN_BUNDLE` | `/app/bundle` | Built into the image. Do not change it. |

**Cross-origin behaviour:**
- An allow-listed `Origin` is echoed in `Access-Control-Allow-Origin`, with `Vary: Origin`.
- The browser can read `X-Request-Id` and `X-Api-Contract`, because they are listed in
  `Access-Control-Expose-Headers`.
- A preflight from any other origin gets 403 and no CORS headers.

**Authentication:** a bearer token from `POST /api/1/session`, sent in an `Authorization` header.
Cookies are not used, so credentials mode is not needed.

## Platform requirements

- **Exactly one replica.** Sessions, stores and the command queue live in the process, and Relate
  connections belong to the thread that opened them. Scaling out, or a load balancer spreading one
  session over several instances, would break sessions. Do not autoscale above 1.
- **TLS** is terminated by the platform. The service speaks plain HTTP inside.
- **Health checks:** `GET /health` for liveness and `GET /ready` for readiness. On a small instance,
  building the first session's household takes several seconds, so allow a start period of about
  60 s, as the Dockerfile `HEALTHCHECK` does.
- **Restart:** in ephemeral mode a restart ends every session. The frontend must handle 401
  `session_invalid` by creating a new session; it must not retry the old token. In persistent mode,
  a restart recovers queued commands through the two-phase command log (crash drills in
  `CrashRecovery`).
- **Synthetic only.** Every response carries `synthetic: true`. The service sends no notifications
  and takes no real-world action, and no environment variable enables either.

## After deploying: checks to run against the staging URL

1. `GET /ready` returns 200. `GET /api/1/version`: `engine` equals the commit that was built.
2. A preflight from the staging frontend origin returns 204 with that origin. A preflight from any
   other origin returns 403.
3. Replay the four-way parity requests (`docs/v2/phase8/parity/README.md`) from the browser against
   one staging session. Every row must agree with the service's own answer in that session.
4. `GET /api/1/capabilities/availability?scope=…` for each demo actor. Show "not built",
   "not permitted", "nothing to act on yet" and "available" as different states.

Send the backend team the staging URL, the engine commit from `/api/1/version`, and the result of
check 3. A mismatch or an unexpected refusal is a backend issue, and is fixed here rather than worked
around in the frontend.
