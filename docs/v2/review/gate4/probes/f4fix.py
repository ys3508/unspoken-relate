import json, sys, uuid, urllib.request, urllib.error
B = "http://127.0.0.1:8799/api/1"; A = "synthetic:mem1:household:home-a"
def call(method, path, tok=None, body=None, q="", hdr=None):
    h = {"Content-Type": "application/json", **({"Authorization": "Bearer " + tok} if tok else {}), **(hdr or {})}
    req = urllib.request.Request(B + path + q, method=method, data=None if body is None else json.dumps(body).encode(), headers=h)
    try:
        with urllib.request.urlopen(req, timeout=600) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read() or b"{}")
        except Exception: return e.code, {}
ready = lambda: json.load(urllib.request.urlopen("http://127.0.0.1:8799/ready"))
V = lambda v, n: {"X-Unspoken-Visitor": v, "X-Unspoken-Network": n}
# F4-01 quotas
toks, codes = [], []
for i in range(3):
    s, d = call("POST", "/session", body={}, hdr=V("visitor-AAAA", "network-1111")); codes.append((s, (d.get("error") or {}).get("code")))
    if s == 200: toks.append(d["data"]["token"])
print("[F4-01] visitor A x3 (per_visitor 2):", codes)
s, d = call("POST", "/session", body={}, hdr=V("visitor-BBBB", "network-1111")); print("[F4-01] visitor B same network (per_network 3):", s, (d.get("error") or {}).get("code")); toks += [d["data"]["token"]] if s == 200 else []
s, d = call("POST", "/session", body={}, hdr=V("visitor-CCCC", "network-1111")); print("[F4-01] visitor C same network (4th on net1):", s, (d.get("error") or {}).get("code"), d.get("error", {}).get("retry_after_seconds") if s != 200 else "")
if s == 200: toks.append(d["data"]["token"])
s, d = call("POST", "/session", body={}, hdr=V("visitor-DDDD", "network-2222")); print("[F4-01] visitor D other network:", s); toks += [d["data"]["token"]] if s == 200 else []
s, d = call("POST", "/session", body={"replace_own": True}, hdr=V("visitor-AAAA", "network-1111")); print("[F4-01] visitor A replace_own:", s, (d.get("error") or {}).get("code"), "| live sessions:", ready()["admission"]["sessions"])
if s == 200: toks.append(d["data"]["token"])
# F4-04 readiness at capacity
for n in ("net3", "net4", "net5"):
    s, d = call("POST", "/session", body={}, hdr=V("visitor-" + n + "xx", "network-" + n + "xx")); toks += [d["data"]["token"]] if s == 200 else []
r = ready(); print("[F4-04] /ready at/near capacity:", {k: r.get(k) for k in ("ready", "serving_existing_sessions")}, r["admission"])
s, d = call("POST", "/session", body={}, hdr=V("visitor-net9xx", "network-net9xx")); print("[F4-04] create when full:", s, (d.get("error") or {}).get("code"))
# F4-02/F4-03 effects + F4-11
t = toks[0]
call("POST", "/session/actor", t, {"actor_id": "carer-3"})
rec = {"contract": "unspoken.ingest/1", "origin": "SYNTHETIC_LAB", "dataset_id": "synthetic", "release": "mem1", "entity_type": "evidence_request", "source_key": "fx1",
       "subject_scope": {"kind": "household", "key": "home-a"}, "request_key": "rq-fx", "event": "request", "actor_id": "carer-3", "occurred_at": "2026-03-17T18:00:00Z",
       "available_at": "2026-03-17T18:00:00Z", "availability_basis": "fixture", "recommendation_id": ["synthetic:mem1:recommendation:nope@1"], "candidate_kind": "verify_device_coverage",
       "change_key": "synthetic:mem1:mem_change:nope", "family": "H5"}
s, d = call("POST", "/command", t, {"command_id": "fx-" + uuid.uuid4().hex[:8], "kind": "evidence_request_command", "record": rec}, q="?wait_ms=10000")
x = d.get("data", {}); print("[F4-02] bogus request:", s, {k: x.get(k) for k in ("outcome", "revision", "effect", "domain_outcome", "result")})
st, v = call("GET", "/version"); rel = v["data"]["bundle"]["scenarios"][0]["science_release"]
for actor in ("carer-1", "sci-1"):
    call("POST", "/session/actor", t, {"actor_id": actor})
    ad = {"contract": "unspoken.ingest/1", "origin": "SYNTHETIC_LAB", "dataset_id": "synthetic", "release": "mem1", "entity_type": "request", "source_key": "ad-" + actor,
          "subject_scope": {"kind": "household", "key": "home-a"}, "request_kind": "science_adoption", "state": "active", "rule_version": "science-adoption/0.1-synthetic",
          "registry_release": rel["release"], "registry_hash": rel["registry_hash"], "adopted_by": actor, "available_at": "2026-03-17T19:00:00Z", "availability_basis": "fixture"}
    s, d = call("POST", "/command", t, {"command_id": "fx-" + uuid.uuid4().hex[:8], "kind": "science_adoption", "record": ad}, q="?wait_ms=10000")
    x = d.get("data", {}); print(f"[F4-03] adoption by {actor}:", s, {k: x.get(k) for k in ("outcome", "revision", "effect")})
call("POST", "/session/actor", t, {"actor_id": "analyst-1"})
s, d = call("POST", "/graph/hypothetical_diff", t, {"scope": A, "operation": {"kind": "baseline", "params": {}}})
x = d.get("data") or d.get("error") or {}; print("[F4-11] hypothetical_diff:", s, {k: x.get(k) for k in ("operation", "status", "result_kind", "isolation", "code")})
for tk in toks: call("DELETE", "/session", tk)
print("after cleanup:", ready()["admission"]["sessions"])
