import json, sys, uuid
step = sys.argv[1]; sys.argv = sys.argv[:1]
exec(open("/tmp/unsp-audit/g4p/http_probe.py").read().split("R = {}")[0].replace('B = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8799/api/1"', 'B = "http://127.0.0.1:8798/api/1"'))
t = sess(); q = f"?scope={A}&cutoff=2026-03-18T00:00:00Z"
call("POST", "/session/actor", t, {"actor_id": "carer-1"}); before = call("GET", "/read/self_audit", t, q=q)
if step == "write":
    call("POST", "/session/actor", t, {"actor_id": "resident-a"})
    c = call("POST", "/command", t, {"command_id": "persist-" + uuid.uuid4().hex[:8], "kind": "withdraw_consent", "scope": A})
    print("withdraw:", c[0], (c[1].get("data") or {}).get("outcome"))
    call("POST", "/session/actor", t, {"actor_id": "carer-1"})
print(step, "carer read before:", before[0], (before[1].get("error") or {}).get("code"), "| after:", (lambda r: (r[0], (r[1].get("error") or {}).get("code")))(call("GET", "/read/self_audit", t, q=q)))
st, v = call("GET", "/session", t); print("session mode:", (v.get("data") or {}).get("mode"))
