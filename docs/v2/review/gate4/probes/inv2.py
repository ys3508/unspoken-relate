import json, sys
sys.argv = sys.argv[:1]; exec(open("/tmp/unsp-audit/g4p/http_probe.py").read().split("R = {}")[0])
t = sess()
out = {}
for actor in ("clin-1", "carer-3", "sci-1", "inst-2", "ops-1", "carer-b"):
    call("POST", "/session/actor", t, {"actor_id": actor})
    st, av = call("GET", "/capabilities/availability", t, q=f"?scope={A}")
    if st != 200: out[actor] = ("HTTP", st, (av.get("error") or {}).get("code")); continue
    items = av["data"].get("capabilities") or av["data"].get("availability")
    if actor == "analyst-1": print("one item:", json.dumps(items[0], default=str)[:600])
    k = [x for x in items[0] if x not in ("id", "kind", "title")]
    out[actor] = {i.get("id") or i.get("kind"): ("A" if i.get("authorized") else "-") + ("E" if i.get("eligible") else "-") + ("I" if i.get("implemented") else "-") for i in items}
for a, v in out.items(): print(a, json.dumps(v, default=str)[:700])
call("DELETE", "/session", t)
