import json, uuid, sys
sys.argv = sys.argv[:1]; exec(open("/tmp/unsp-audit/g4p/http_probe.py").read().split("R = {}")[0])
R = {}
t1, t2 = sess(), sess()
call("POST", "/session/actor", t1, {"actor_id": "resident-a"}); call("POST", "/session/actor", t2, {"actor_id": "carer-1"})
st, sch = call("GET", "/what_if/schemas", t1); d = sch.get("data", {})
R["what_if kinds"] = (st, len(d.get("kinds", [])), d.get("kinds"), len(d.get("schemas", {})))
cid = "probe-" + uuid.uuid4().hex[:12]
b1 = {"command_id": cid, "kind": "withdraw_consent", "scope": A}
c1 = call("POST", "/command", t1, b1); c1b = call("POST", "/command", t1, b1); c2 = call("POST", "/command", t1, {**b1, "note": "different"})
R["withdraw (resident)"] = (c1[0], c1[1].get("data", {}).get("outcome"), c1[1].get("data", {}).get("revision"), (c1[1].get("error") or {}).get("code"))
R["same id same body"] = (c1b[0], c1b[1].get("data", {}).get("duplicate_request"))
R["same id different body"] = (c2[0], (c2[1].get("error") or {}).get("code"))
q = lambda scope: f"?scope={scope}&cutoff=2026-03-17T00:00:00Z"
call("POST", "/session/actor", t1, {"actor_id": "carer-1"})
R["after withdrawal: session 1 read (carer)"] = (lambda r: (r[0], (r[1].get("error") or {}).get("code")))(call("GET", "/read/self_audit", t1, q=q(A)))
R["other session unaffected (carer)"] = call("GET", "/read/self_audit", t2, q=q(A))[0]
for t in (t1, t2): call("DELETE", "/session", t)
for k, v in R.items(): print(k, "=>", json.dumps(v, default=str)[:420])
