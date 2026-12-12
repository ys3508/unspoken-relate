// Reviewable staging gateway for the Phase 8 product. One origin serves the frontend and proxies the
// real application service (unspoken.api/1), so the browser talks to the actual engine with no CORS
// opening and no fixture fallback. Access needs a shared reviewer key (never committed):
//   - open  https://<host>/?key=<KEY>  once: an HttpOnly cookie is set and the key leaves the URL;
//   - or send HTTP Basic auth with any user name and the key as password.
// Everything else gets 401. The service itself stays bound to localhost.
// Usage: ACCESS_KEY=<key> BACKEND=http://127.0.0.1:8775 PORT=4190 node staging/server.mjs
import {createServer, request as httpRequest} from "node:http";
import {readFile} from "node:fs/promises";
import {createHash, createHmac, randomBytes, timingSafeEqual} from "node:crypto";
import {extname, join, normalize} from "node:path";

// PUBLIC_DEMO=true: anyone may open the product without a key (a public competition demo). The
// service's own actor authorisation, session and household isolation are unchanged; this gateway
// still never exposes metrics or its own files, and rate-limits every visitor. Otherwise the
// reviewer key is required (protected reviewer staging).
const PUBLIC = /^(1|true|yes)$/i.test(process.env.PUBLIC_DEMO || "");
const KEY = process.env.ACCESS_KEY || "";
if (!PUBLIC && KEY.length < 16) { console.error("ACCESS_KEY (16+ characters) is required unless PUBLIC_DEMO=true"); process.exit(2); }
const num = (v, d) => { const n = Number(v); return Number.isFinite(n) && n > 0 ? n : d; };
// Per-visitor limits (all configurable): API requests per minute, new sessions per 10 minutes, and
// requests in flight across everyone (beyond it the gateway answers 503 instead of queueing).
const LIMIT_API = num(process.env.RATE_API_PER_MIN, 600), LIMIT_SESSIONS = num(process.env.RATE_SESSIONS_PER_10MIN, 10),
      MAX_INFLIGHT = num(process.env.MAX_INFLIGHT, 24);
const BACKEND = new URL(process.env.BACKEND || "http://127.0.0.1:8775");
const PORT = Number(process.env.PORT || 4190);
// Bind address: localhost by default; a container sets HOST=0.0.0.0 (the service stays on localhost).
const HOST = process.env.HOST || "127.0.0.1";
const ROOT = new URL("..", import.meta.url).pathname;
const START = process.env.START || "/workspace.html#guided";
// The access cookie is derived from the key, so it survives a restart (a free host suspends idle
// services) and stops working when the key is rotated. It never contains the key.
const cookieValue = KEY ? createHmac("sha256", KEY).update("unspoken-staging-access-cookie/1").digest("hex") : "";
// Every page served here says what it is: an unaccepted staging candidate on synthetic data. The strip
// does not take clicks (pointer-events: none) and the page keeps room for it.
const COMMIT = String(process.env.UNSPOKEN_ENGINE_COMMIT || "unknown").replace(/[^\w.-]/g, "").slice(0, 40) || "unknown";
const BANNER = `<style>body{padding-bottom:26px}@media(max-width:640px){body{padding-bottom:44px}[data-staging-banner]{white-space:normal!important;line-height:16px!important;padding:5px 10px}}</style><div data-staging-banner role="note" style="position:fixed;left:0;right:0;bottom:0;z-index:2147483647;pointer-events:none;background:#3b2f00;color:#fff7d6;font:12px/26px system-ui,sans-serif;text-align:center;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${PUBLIC ? "Public demo" : "Staging candidate"} · synthetic data only · not independently accepted · commit ${COMMIT.slice(0, 12)}</div>`;

// The visitor's address as the platform's edge reports it (Cloudflare in front of Render sets
// cf-connecting-ip itself); the socket address otherwise.
const clientIp = req => String(req.headers["cf-connecting-ip"] || req.headers["true-client-ip"]
  || String(req.headers["x-forwarded-for"] || "").split(",")[0] || req.socket.remoteAddress || "?").trim();
// F4-01: the service enforces session quotas per browser and per network. This gateway gives each
// browser an opaque visitor id (a random cookie, no personal data) and each client address an opaque
// network key (a salted hash; the address itself never reaches the service). A client without the
// cookie (a script, or a browser refusing cookies) is one visitor per network, so dropping or never
// keeping the cookie does not multiply the per-visitor quota.
const SALT = randomBytes(16);
const VISITOR_COOKIE = /(?:^|;\s*)unspoken_visitor=([A-Za-z0-9_-]{22})(?:;|$)/;
const visitorOf = req => VISITOR_COOKIE.exec(req.headers.cookie || "")?.[1] || null;
const newVisitor = () => randomBytes(16).toString("base64url");
const visitorCookie = (req, id) => `unspoken_visitor=${id}; Path=/; HttpOnly; SameSite=Lax; Max-Age=86400${secure(req) ? "; Secure" : ""}`;
const networkOf = req => createHash("sha256").update(SALT).update(clientIp(req)).digest("base64url").slice(0, 32);
const visitors = new Map();
setInterval(() => { const t = Date.now(); for (const [k, v] of visitors) if (t - v.seen > 15 * 60000) visitors.delete(k); }, 60000).unref();
function limited(req, url) {
  const t = Date.now(), ip = clientIp(req);
  const v = visitors.get(ip) || {api: [], sessions: [], seen: t}; v.seen = t; visitors.set(ip, v);
  v.api = v.api.filter(x => t - x < 60000);
  if (v.api.length >= LIMIT_API) return 60;
  v.api.push(t);
  if (req.method === "POST" && /^\/api\/1\/session\/?$/.test(url.pathname)) {
    v.sessions = v.sessions.filter(x => t - x < 600000);
    if (v.sessions.length >= LIMIT_SESSIONS) return Math.ceil((600000 - (t - v.sessions[0])) / 1000);
    v.sessions.push(t);
  }
  return 0;
}
let inflight = 0;
const TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".json": "application/json", ".png": "image/png", ".jpg": "image/jpeg", ".svg": "image/svg+xml", ".woff2": "font/woff2", ".mp4": "video/mp4", ".webm": "video/webm"};
const API = /^\/(api\/1\/|health$|ready$)/;
// Proxied API paths the product does not use and that report on other reviewers' sessions.
const BLOCKED = /^\/api\/1\/metrics\/?$/;

const same = (a, b) => { const x = Buffer.from(String(a)), y = Buffer.from(String(b)); return x.length === y.length && timingSafeEqual(x, y); };
// "cookie", "basic" or false. The workspace sends its own `Authorization: Bearer <session>` on API
// calls, which replaces the browser's Basic credentials, so a Basic sign-in also receives the
// session cookie (below); otherwise its first authenticated API call would be refused.
function allowed(req) {
  if (PUBLIC) return "public";
  const c = /(?:^|;\s*)unspoken_staging=([a-f0-9]{64})/.exec(req.headers.cookie || "");
  if (c && same(c[1], cookieValue)) return "cookie";
  const b = /^Basic\s+(.+)$/i.exec(req.headers.authorization || "");
  if (b) { const pass = Buffer.from(b[1], "base64").toString().split(":").slice(1).join(":"); if (same(pass, KEY)) return "basic"; }
  return false;
}
const sessionCookie = req => `unspoken_staging=${cookieValue}; Path=/; HttpOnly; SameSite=Lax; Max-Age=604800${secure(req) ? "; Secure" : ""}`;
const secure = req => req.headers["x-forwarded-proto"] === "https" || /trycloudflare|https/.test(req.headers["cf-visitor"] || "");
const headers = extra => ({"X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY", "X-Robots-Tag": "noindex, nofollow", ...extra});
const log = (req, status) => console.log(JSON.stringify({t: new Date().toISOString(), m: req.method, p: req.url.split("?")[0], s: status}));

const server = createServer(async (req, res) => {
  const url = new URL(req.url, "http://staging");
  if (url.pathname === "/healthz") { res.writeHead(200, headers({"Content-Type": "text/plain"})).end("ok"); return; }
  const key = url.searchParams.get("key");
  if (key !== null && PUBLIC) {        // an old reviewer link: no key is needed; drop it from the address
    res.writeHead(302, headers({Location: url.pathname === "/" ? START : url.pathname})); res.end(); return;
  }
  if (key !== null) {
    if (!same(key, KEY)) { log(req, 401); res.writeHead(401, headers({"Content-Type": "text/plain"})).end("Invalid reviewer key."); return; }
    log(req, 302);
    res.writeHead(302, headers({"Set-Cookie": sessionCookie(req), Location: url.pathname === "/" ? START : url.pathname}));
    res.end(); return;
  }
  const via = allowed(req);
  if (!via) {
    log(req, 401);
    res.writeHead(401, headers({"Content-Type": "text/html; charset=utf-8", "WWW-Authenticate": 'Basic realm="Unspoken Phase 8 staging (any user name, reviewer key as password)"'}));
    res.end(`<!doctype html><meta charset="utf-8"><title>Unspoken staging</title><body style="font:16px system-ui;max-width:40rem;margin:4rem auto;padding:0 1rem"><h1>Unspoken Phase 8 · reviewer staging</h1><p>This synthetic research preview needs a reviewer key. Open the link you were given (it ends in <code>?key=…</code>), or sign in with any user name and the key as password.</p></body>`);
    return;
  }
  if (BLOCKED.test(url.pathname)) { log(req, 404); res.writeHead(404, headers({"Content-Type": "application/json"})).end(JSON.stringify({error: {code: "not_found", message: "not available on staging"}})); return; }
  if (API.test(url.pathname)) {
    const wait = limited(req, url);
    if (wait) { log(req, 429); res.writeHead(429, headers({"Content-Type": "application/json", "Retry-After": String(wait)})).end(JSON.stringify({error: {code: "rate_limited", message: "too many requests from this browser; retry later"}})); return; }
    if (inflight >= MAX_INFLIGHT) { log(req, 503); res.writeHead(503, headers({"Content-Type": "application/json", "Retry-After": "10"})).end(JSON.stringify({error: {code: "busy", message: "the demo is busy; retry shortly"}})); return; }
    inflight++; let done = false; const release = () => { if (!done) { done = true; inflight--; } };
    res.on("close", release); res.on("finish", release);
    return proxy(req, res);
  }
  const cookies = [...(via === "basic" ? [sessionCookie(req)] : []), ...(visitorOf(req) ? [] : [visitorCookie(req, newVisitor())])];
  const viaBasic = cookies.length ? {"Set-Cookie": cookies} : {};
  if (url.pathname === "/") { res.writeHead(302, headers({Location: START, ...viaBasic})).end(); return; }
  const p = normalize(join(ROOT, decodeURIComponent(url.pathname)));
  if (!p.startsWith(ROOT) || /\/(node_modules|tests|staging|tools)\//.test(p)) { log(req, 404); res.writeHead(404, headers()).end(); return; }
  try {
    let body = await readFile(p);
    if (p.endsWith("workspace.html")) body = Buffer.from(body.toString().replace("<head>", '<head>\n  <meta name="unspoken-api" content="same-origin">'));
    if (p.endsWith(".html")) { const t = body.toString(); body = Buffer.from(t.includes("</body>") ? t.replace("</body>", BANNER + "</body>") : t + BANNER); }
    res.writeHead(200, headers({"Content-Type": TYPES[extname(p)] || "application/octet-stream", "Cache-Control": "no-store", ...viaBasic})).end(body);
  } catch { res.writeHead(404, headers()).end(); }
});

function proxy(req, res) {
  const out = httpRequest({hostname: BACKEND.hostname, port: BACKEND.port, method: req.method, path: req.url,
    // The reviewer key never reaches the service: cookies and HTTP Basic credentials stop here; only
    // the service's own Bearer session token is forwarded.
    // A client's own x-unspoken-* headers are dropped; the gateway sets the visitor and network keys.
    headers: {...Object.fromEntries(Object.entries(req.headers).filter(([k, v]) =>
      !["host", "cookie", "connection"].includes(k) && !k.startsWith("x-unspoken-") && !(k === "authorization" && !/^Bearer\s/i.test(String(v))))),
      "x-unspoken-visitor": visitorOf(req) || `n-${networkOf(req)}`, "x-unspoken-network": networkOf(req)}}, up => {
    log(req, up.statusCode);
    const h = {...up.headers}; delete h["access-control-allow-origin"];
    res.writeHead(up.statusCode, headers(h)); up.pipe(res);
  });
  out.setTimeout(240000, () => out.destroy(new Error("upstream timeout")));
  out.on("error", e => { log(req, 502); if (!res.headersSent) res.writeHead(502, headers({"Content-Type": "application/json"})); res.end(JSON.stringify({error: {code: "service_unavailable", message: "the application service is not reachable"}})); });
  req.pipe(out);
}
server.listen(PORT, HOST, () => console.log(JSON.stringify({event: "gateway_listening", port: PORT, mode: PUBLIC ? "public_demo" : "reviewer_key",
  rate_api_per_min: LIMIT_API, rate_sessions_per_10min: LIMIT_SESSIONS, max_inflight: MAX_INFLIGHT})));
