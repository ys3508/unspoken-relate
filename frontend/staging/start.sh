#!/usr/bin/env bash
# Start the reviewable staging stack: the Phase 8 service at an exact published commit (localhost
# only), the authenticated gateway, and an HTTPS quick tunnel. Synthetic data only.
#   BACKEND_TREE  a clean detached checkout of v2/phase8-backend at BACKEND_COMMIT
#   PYTHON        Python with relate-db 1.6.0 and jsonschema 4.26.0
#   KEY_FILE      reviewer key (16+ characters, never committed), default ~/.config/unspoken-staging/key
set -euo pipefail
BACKEND_COMMIT="${BACKEND_COMMIT:-2e0f93a535285de881a3e5fa77c607b6e4ca6bcb}"
BACKEND_TREE="${BACKEND_TREE:?set BACKEND_TREE to a detached checkout of $BACKEND_COMMIT}"
PYTHON="${PYTHON:-python3}"
KEY_FILE="${KEY_FILE:-$HOME/.config/unspoken-staging/key}"
BUNDLE="${BUNDLE:-/tmp/unspoken-p8-bundle-${BACKEND_COMMIT:0:7}}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"

[ "$(git -C "$BACKEND_TREE" rev-parse HEAD)" = "$BACKEND_COMMIT" ] || { echo "backend tree is not at $BACKEND_COMMIT"; exit 1; }
[ -z "$(git -C "$BACKEND_TREE" status --porcelain -- src)" ] || { echo "backend tree has uncommitted source changes"; exit 1; }
[ -s "$KEY_FILE" ] || { echo "missing reviewer key $KEY_FILE"; exit 1; }
command -v cloudflared >/dev/null || { echo "cloudflared not found (install it with Homebrew: brew install cloudflared)"; exit 1; }

[ -f "$BUNDLE/SHA256SUMS" ] || (cd "$BACKEND_TREE" && "$PYTHON" tests/v2/make_phase8_bundle.py "$BUNDLE" >/dev/null)
(cd "$BACKEND_TREE" && PYTHONPATH=src "$PYTHON" -m unspoken.http.server --bundle "$BUNDLE" --host 127.0.0.1 --port 8775 \
   --max-sessions 16 --ttl 3600 > /tmp/unspoken-staging-service.log 2>&1) &
ACCESS_KEY="$(cat "$KEY_FILE")" BACKEND=http://127.0.0.1:8775 PORT=4190 node "$HERE/staging/server.mjs" > /tmp/unspoken-staging-gateway.log 2>&1 &
sleep 3
curl -fsS http://127.0.0.1:8775/health && echo
cloudflared tunnel --no-autoupdate --url http://127.0.0.1:4190 2>&1 | tee /tmp/unspoken-staging-tunnel.log
