"""Thin HTTP transport for `unspoken.api/1` (Phase 8B). Routing, negotiation, serialisation and
error mapping only: every decision is the service's or the engine's.

    python -m unspoken.http.server --bundle <dir> [--mode ephemeral|persistent --data <dir>]
                                   [--host 127.0.0.1 --port 8765 --allow-origin <origin>]

Standard library only (`http.server`), so the engine's dependencies are unchanged. One request
thread per connection; store work runs on each store's owner thread.

Errors: `{"error": {"code", "message", ...}}` with 400 (bad parameter), 401 (session invalid or
expired), 403 (refused; the code never says whether another household exists), 404, 406 (an
unsupported contract major, with `supported`), 409 (command id conflict), 422 (record failed
validation, with the ingest refusal), 503 (capacity), 500 (with a request id only).
"""
from __future__ import annotations

import argparse
import json
import os
import logging
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from ..product import versions as V
from ..product.manifest import BASE, GQ, READS
from ..service.app import ServiceError, Service

log = logging.getLogger("unspoken.http")
MAX_BODY = 2 * 1024 * 1024


def _origins(allow_origin) -> frozenset[str]:
    """The configured browser origins: an explicit comma-separated allow-list, never a wildcard."""
    if not allow_origin:
        return frozenset()
    items = allow_origin.split(",") if isinstance(allow_origin, str) else list(allow_origin)
    out = frozenset(o.strip().rstrip("/") for o in items if o.strip())
    if "*" in out:
        raise ValueError("allow_origin_wildcard_refused")
    return out


EXPOSED = "X-Request-Id, X-Api-Contract"


VISITOR_HEADER, NETWORK_HEADER = "X-Unspoken-Visitor", "X-Unspoken-Network"


def make_handler(service: Service, *, allow_origin=None, trust_gateway: bool = False):
    """`trust_gateway`: read the visitor and network keys the staging gateway sets (F4-01). Only
    for a service reachable from that gateway alone (bound to localhost in the image): the gateway
    drops any such header a client sends."""
    origins = _origins(allow_origin)

    class Handler(BaseHTTPRequestHandler):
        server_version = "unspoken-api/1"
        sys_version = ""

        def log_message(self, fmt, *args):          # R45: no paths with query values in logs
            return

        # ------------------------------------------------------------ plumbing
        def _cors_origin(self) -> str | None:
            """The request's Origin if it is on the allow-list, else None (no CORS headers at all)."""
            o = (self.headers.get("Origin") or "").rstrip("/")
            return o if o and o in origins else None

        def _send(self, status: int, payload: dict, request_id: str) -> None:
            raw = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
            self.send_response(status)
            retry = (payload.get("error") or {}).get("retry_after_seconds") if isinstance(payload, dict) else None
            if status in (429, 503) and isinstance(retry, int):
                self.send_header("Retry-After", str(retry))
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Request-Id", request_id)
            self.send_header("X-Api-Contract", V.API)
            if origins:
                self.send_header("Vary", "Origin")
                o = self._cors_origin()
                if o:
                    self.send_header("Access-Control-Allow-Origin", o)
                    self.send_header("Access-Control-Expose-Headers", EXPOSED)
            self.end_headers()
            self.wfile.write(raw)

        def _error(self, status: int, code: str, message: str, request_id: str, **extra) -> None:
            self._send(status, {"error": {"code": code, "message": message, **extra}, "request_id": request_id},
                       request_id)

        def _key(self, name: str) -> str | None:
            v = (self.headers.get(name) or "").strip()
            return v if 8 <= len(v) <= 128 and v.replace("-", "").replace("_", "").isalnum() else None

        def _token(self) -> str | None:
            h = self.headers.get("Authorization", "")
            return h[7:].strip() if h.startswith("Bearer ") else None

        def _body(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                e = ServiceError("body_too_large")
                e.status = 413
                raise e
            if n == 0:
                return {}
            try:
                return json.loads(self.rfile.read(n).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                e = ServiceError("body_not_json")
                e.status = 400
                raise e from None

        def do_OPTIONS(self):                        # CORS preflight for an allow-listed origin only
            o = self._cors_origin()
            self.send_response(204 if o else (403 if origins else 405))
            if origins:
                self.send_header("Vary", "Origin")
            if o:
                self.send_header("Access-Control-Allow-Origin", o)
                self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE")
                self.send_header("Access-Control-Allow-Headers",
                                 "Authorization, Content-Type, Accept-Contract, X-Api-Contract")
                self.send_header("Access-Control-Max-Age", "600")
            self.end_headers()

        def do_GET(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

        def do_DELETE(self):
            self._dispatch("DELETE")

        # ------------------------------------------------------------ routing
        def _dispatch(self, method: str) -> None:
            rid = uuid.uuid4().hex[:16]
            url = urlparse(self.path)
            path = url.path.rstrip("/") or "/"
            # RFC 3986 query: "+" is a literal plus (a zone offset such as +01:00), not a space. Only
            # HTML form encoding reads it as a space, and this API is not form-encoded.
            q = {k: v[-1] for k, v in parse_qs(url.query.replace("+", "%2B"), keep_blank_values=False).items()}
            try:
                if path in ("/health", "/ready"):
                    out = service.health() if path == "/health" else service.ready()
                    return self._send(200 if out.get("ready", True) else 503, out, rid)
                ok, supported = V.accepts(self.headers.get("Accept-Contract"))
                api = self.headers.get("X-Api-Contract")
                if not ok or (api and V.major(api) != V.major(V.API)):
                    return self._error(406, "unsupported_contract", "contract major not supported", rid,
                                       supported=supported)
                out = self._route(method, path, q)
                out = {**out, "request_id": rid}
                return self._send(200, out, rid)
            except ServiceError as e:
                return self._error(getattr(e, "status", 500), e.code, e.message or e.code, rid,
                                   **{k: v for k, v in e.extra.items()})
            except Exception as e:                      # never leak internals
                log.error(json.dumps({"event": "internal_error", "request_id": rid, "type": type(e).__name__}))
                return self._error(500, "internal_error", "internal error", rid)

        def _route(self, method: str, path: str, q: dict) -> dict:
            t = self._token()
            s = service
            if not path.startswith(BASE):
                raise _nf()
            rel = path[len(BASE):]
            if method == "GET" and rel == "/version":
                return s.version()
            if method == "GET" and rel == "/capabilities":
                return s.capabilities()
            if method == "GET" and rel == "/capabilities/availability":
                return s.capability_availability(t, q.get("scope"), q.get("at"))
            if method == "GET" and rel == "/metrics":
                s.session(t)
                return s.envelope("metrics", s.metrics_view())
            if rel == "/session":
                if method == "POST":
                    b = self._body()
                    who = {"visitor": self._key(VISITOR_HEADER), "network": self._key(NETWORK_HEADER)} \
                        if trust_gateway else {}
                    return s.create_session(b.get("scenario"), replace_own=b.get("replace_own") is True, **who)
                if method == "DELETE":
                    return s.end(t)
                if method == "GET":
                    ss = s.session(t)
                    return s.envelope("session", s._session_view(ss), host=ss.host)
            if method == "POST" and rel == "/session/release":
                return s.release(t)
            if method == "POST" and rel == "/session/actor":
                return s.select_actor(t, self._body().get("actor_id"))
            if method == "POST" and rel == "/session/reset":
                return s.reset(t)
            if method == "POST" and rel == "/command":
                wait = q.get("wait_ms")
                return s.command(t, self._body(), wait_ms=None if wait is None else _int(wait))
            if method == "GET" and rel == "/command_status":
                return s.command_status(t, q.get("command_id"))
            if method == "GET" and rel == "/what_if/schemas":
                return s.read(t, "whatif_schemas", {})
            if method == "POST" and rel == "/what_if":
                return s.post(t, "what_if", self._body())
            if method == "POST" and rel == "/capability_plan":
                return s.post(t, "capability_plan", self._body())
            if method == "POST" and rel.startswith("/graph/") and rel[7:] in GQ.OPERATIONS:
                return s.post(t, "graph:" + rel[7:], self._body())
            if method == "GET" and rel.startswith("/read/") and rel[6:] in READS:
                return s.read(t, rel[6:], q)
            raise _nf()

    return Handler


def _nf():
    e = ServiceError("unknown_route")
    e.status = 404
    return e


def _int(v) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        e = ServiceError("invalid_wait_ms")
        e.status = 400
        raise e from None


def serve(service: Service, host: str = "127.0.0.1", port: int = 8765, *, allow_origin: str | None = None,
          trust_gateway: bool = False):
    httpd = ThreadingHTTPServer((host, port), make_handler(service, allow_origin=allow_origin,
                                                           trust_gateway=trust_gateway))
    httpd.daemon_threads = True
    return httpd


def parse_args(argv=None, env=None):
    """Command line first, then the environment (for hosted staging), then the defaults.
    UNSPOKEN_BUNDLE, UNSPOKEN_MODE, UNSPOKEN_DATA, UNSPOKEN_HOST, PORT or UNSPOKEN_PORT,
    UNSPOKEN_ALLOW_ORIGIN (comma-separated, no wildcard), UNSPOKEN_TTL, UNSPOKEN_MAX_SESSIONS."""
    env = os.environ if env is None else env
    ap = argparse.ArgumentParser(description="Unspoken application service, unspoken.api/1 (synthetic only)")
    ap.add_argument("--bundle", default=env.get("UNSPOKEN_BUNDLE"))
    ap.add_argument("--mode", default=env.get("UNSPOKEN_MODE", "ephemeral"), choices=("ephemeral", "persistent"))
    ap.add_argument("--data", default=env.get("UNSPOKEN_DATA"))
    ap.add_argument("--host", default=env.get("UNSPOKEN_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(env.get("PORT") or env.get("UNSPOKEN_PORT") or 8765))
    ap.add_argument("--allow-origin", default=env.get("UNSPOKEN_ALLOW_ORIGIN"))
    ap.add_argument("--ttl", type=int, default=int(env.get("UNSPOKEN_TTL") or 1800))
    ap.add_argument("--max-sessions", type=int, default=int(env.get("UNSPOKEN_MAX_SESSIONS") or 8))
    ap.add_argument("--per-visitor", type=int, default=int(env.get("UNSPOKEN_SESSIONS_PER_VISITOR") or 2))
    ap.add_argument("--per-network", type=int, default=int(env["UNSPOKEN_SESSIONS_PER_NETWORK"])
                    if env.get("UNSPOKEN_SESSIONS_PER_NETWORK") else None)
    ap.add_argument("--trust-gateway", action="store_true", default=env.get("UNSPOKEN_TRUST_GATEWAY") == "1")
    a = ap.parse_args(argv)
    if not a.bundle:
        ap.error("--bundle (or UNSPOKEN_BUNDLE) is required")
    if a.mode == "persistent" and not a.data:
        ap.error("persistent mode needs --data (or UNSPOKEN_DATA)")
    _origins(a.allow_origin)                          # refuse a wildcard before anything starts
    return a


def main(argv=None) -> int:
    a = parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if a.trust_gateway and a.host not in ("127.0.0.1", "::1", "localhost"):
        raise SystemExit("--trust-gateway needs a service bound to localhost (only the gateway may reach it)")
    svc = Service(a.bundle, mode=a.mode, data_dir=a.data, ttl_seconds=a.ttl, max_sessions=a.max_sessions,
                  per_visitor=a.per_visitor, per_network=a.per_network)
    svc.start_sweeper()
    httpd = serve(svc, a.host, a.port, allow_origin=a.allow_origin, trust_gateway=a.trust_gateway)
    log.info(json.dumps({"event": "listening", "host": a.host, "port": httpd.server_address[1], "mode": a.mode,
                         "allowed_origins": sorted(_origins(a.allow_origin))}))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        svc.close()                                    # checkpoint: stores and journals closed
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
