#!/bin/bash
# Staging entrypoint: the service on localhost, then the gateway on $PORT. If either exits, the
# container exits so the platform restarts it (sessions are in-process and are lost on restart).
set -euo pipefail
# PUBLIC_DEMO=true opens the product to everyone (no key); otherwise the reviewer key is required.
case "${PUBLIC_DEMO:-}" in
  1|true|TRUE|True|yes) ;;
  *) : "${ACCESS_KEY:?ACCESS_KEY (16+ characters) must be set as a platform secret, or set PUBLIC_DEMO=true}"
     [ "${#ACCESS_KEY}" -ge 16 ] || { echo "ACCESS_KEY must be at least 16 characters" >&2; exit 1; } ;;
esac
# The deployed commit, as the platform states it (Render: RENDER_GIT_COMMIT); "unknown" otherwise.
if [ -z "${UNSPOKEN_ENGINE_COMMIT:-}" ] || [ "${UNSPOKEN_ENGINE_COMMIT}" = "unknown" ]; then
  export UNSPOKEN_ENGINE_COMMIT="${RENDER_GIT_COMMIT:-unknown}"
fi
echo "{\"event\": \"staging_start\", \"engine_commit\": \"${UNSPOKEN_ENGINE_COMMIT}\", \"mode\": \"${UNSPOKEN_MODE:-}\", \"max_sessions\": \"${UNSPOKEN_MAX_SESSIONS:-}\", \"public_demo\": \"${PUBLIC_DEMO:-false}\"}"
# The service must not see the platform's PORT: it listens on UNSPOKEN_PORT, on localhost only.
# UNSPOKEN_TRUST_GATEWAY: the service reads the gateway's visitor and network keys for its session
# quotas (F4-01); it is bound to localhost, so only the gateway can reach it.
env -u PORT -u ACCESS_KEY -u PUBLIC_DEMO UNSPOKEN_TRUST_GATEWAY=1 python -m unspoken.http.server &
SVC=$!
for _ in $(seq 1 120); do
  python -c "import urllib.request,sys; urllib.request.urlopen('http://127.0.0.1:${UNSPOKEN_PORT}/health', timeout=2)" \
    2>/dev/null && break
  kill -0 "$SVC" 2>/dev/null || { echo "service exited during start-up" >&2; exit 1; }
  sleep 1
done
HOST=0.0.0.0 BACKEND="http://127.0.0.1:${UNSPOKEN_PORT}" START="/workspace.html#guided" node "${APP_DIR:-/app}/frontend/staging/server.mjs" &
GW=$!
# Portable "wait for either" (bash 3.2 has no wait -n): poll both processes.
while kill -0 "$SVC" 2>/dev/null && kill -0 "$GW" 2>/dev/null; do sleep 2; done
echo "a staging process exited; stopping the container" >&2
kill "$SVC" "$GW" 2>/dev/null || true
exit 1
