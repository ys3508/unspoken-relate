import json, urllib.request, urllib.error, uuid, sys
B = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8799/api/1"
A, HB = "synthetic:mem1:household:home-a", "synthetic:mem1:household:home-b"
def call(method, path, tok=None, body=None, q=""):
    req = urllib.request.Request(B + path + q, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", **({"Authorization": "Bearer " + tok} if tok else {})})
    try:
        with urllib.request.urlopen(req, timeout=120) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read() or b"{}")
        except Exception: return e.code, {}
def sess():
    st, d = call("POST", "/session", body={}); return d["data"]["token"] if st == 200 else (st, d)
R = {}
t1, t2 = sess(), sess()
for t in (t1, t2): call("POST", "/session/actor", t, {"actor_id": "carer-1"})
q = lambda scope: f"?scope={scope}&cutoff=2026-03-17T00:00:00Z"
s_own = call("GET", "/read/self_audit", t1, q=q(A))
s_foreign = call("GET", "/read/self_audit", t1, q=q(HB))
s_none = call("GET", "/read/self_audit", t1, q=q("synthetic:mem1:household:home-zz"))
R["own household read"] = s_own[0]
R["foreign vs nonexistent household (carer-1)"] = {"foreign": (s_foreign[0], s_foreign[1].get("error")), "nonexistent": (s_none[0], s_none[1].get("error")),
                                                  "indistinguishable": (s_foreign[0], (s_foreign[1].get("error") or {}).get("code")) == (s_none[0], (s_none[1].get("error") or {}).get("code"))}
st, sch = call("GET", "/what_if/schemas", t1)
ops = sch.get("data", {}); ops = ops.get("operations", ops) if isinstance(ops, dict) else ops
R["what_if schemas"] = (st, len(ops), sorted(ops)[:11] if isinstance(ops, dict) else None)
# idempotency: same id, different body
cid = "probe-" + uuid.uuid4().hex[:12]
b1 = {"command_id": cid, "kind": "withdraw_consent", "scope": A}
c1 = call("POST", "/command", t1, b1); c2 = call("POST", "/command", t1, {**b1, "scope": HB})
R["idempotency: reuse id with different body"] = (c1[0], (c1[1].get("error") or {}).get("code") or c1[1].get("data", {}).get("outcome"), c2[0], (c2[1].get("error") or {}).get("code"))
# isolation: session 1 withdrew consent (if accepted); session 2 must still read
R["isolation: session 2 after session 1 withdrawal"] = {"s1_read_after": call("GET", "/read/self_audit", t1, q=q(A))[0], "s2_read_after": call("GET", "/read/self_audit", t2, q=q(A))[0]}
# capacity: fill to max and one more
extra, codes = [], []
for _ in range(4):
    st, d = call("POST", "/session", body={}); codes.append(st)
    if st == 200: extra.append(d["data"]["token"])
R["capacity (max 4, 2 open)"] = codes
for t in extra + [t1, t2]: call("DELETE", "/session", t)
R["after deleting all"] = call("GET", "/ready".replace("/ready", "/version"))[0]
for k, v in R.items(): print(k, "=>", json.dumps(v, default=str)[:400])
