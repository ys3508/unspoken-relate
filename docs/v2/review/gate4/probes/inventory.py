import json, sys
sys.argv = sys.argv[:1]; exec(open("/tmp/unsp-audit/g4p/http_probe.py").read().split("R = {}")[0])
st, cap = call("GET", "/capabilities"); d = cap.get("data", {})
print("capabilities keys:", sorted(d)[:12])
caps = d.get("capabilities") or d.get("implemented") or d
print("implemented:", json.dumps(d.get("implemented"), default=str)[:700]); print("not_implemented:", d.get("not_implemented"))
t = sess()
for actor in ("analyst-1", "carer-1", "researcher-1", "scorer-1"):
    call("POST", "/session/actor", t, {"actor_id": actor})
    st, av = call("GET", "/capabilities/availability", t, q=f"?scope={A}")
    a = av.get("data", {}); items = a.get("capabilities") or a.get("availability") or a
    if isinstance(items, dict):
        summ = {k: (v.get("state") or v.get("available") or v.get("status")) if isinstance(v, dict) else v for k, v in items.items()}
    else:
        summ = [(i.get("id") or i.get("kind"), i.get("state") or i.get("available")) for i in items]
    print(f"[availability {actor}] HTTP {st}:", json.dumps(summ, default=str)[:900])
call("DELETE", "/session", t)
