import json, sys, uuid, threading, urllib.request
sys.argv = sys.argv[:1]; exec(open("/tmp/unsp-audit/g4p/http_probe.py").read().split("R = {}")[0].replace('"http://127.0.0.1:8799/api/1"', '"http://127.0.0.1:8797/api/1"'))
je = lambda: sum(1 for _ in open("/tmp/unsp-audit/g4data2/household.journal", "rb"))
t = sess(); call("POST", "/session/actor", t, {"actor_id": "resident-a"})
n0 = je(); cid = "conc-" + uuid.uuid4().hex[:8]; out = []
def cmd(): out.append(call("POST", "/command", t, {"command_id": cid, "kind": "withdraw_consent", "scope": A}))
th = [threading.Thread(target=cmd) for _ in range(4)]; [x.start() for x in th]; [x.join() for x in th]
n1 = je()
print("same id x4 concurrent:", [(s, (d.get("data") or {}).get("outcome"), {k: v for k, v in (d.get("data") or {}).items() if "dup" in k or "repeat" in k}) for s, d in out], "| journal entries", n0, "->", n1)
cid2 = "seq-" + uuid.uuid4().hex[:8]
a = call("POST", "/command", t, {"command_id": cid2, "kind": "withdraw_consent", "scope": A}); n2 = je()
b = call("POST", "/command", t, {"command_id": cid2, "kind": "withdraw_consent", "scope": A}); n3 = je()
print("same id sequential:", [(r[0], {k: v for k, v in (r[1].get("data") or {}).items() if "dup" in k or "repeat" in k}) for r in (a, b)], "| journal", n1, "->", n2, "->", n3)
