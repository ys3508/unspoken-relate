import json, sys
sys.argv = sys.argv[:1]; exec(open("/tmp/unsp-audit/g4p/http_probe.py").read().split("R = {}")[0])
t = sess(); call("POST", "/session/actor", t, {"actor_id": "analyst-1"})
st, m = call("GET", "/read/memory_objects", t, q=f"?scope={A}&request_id=synthetic:mem1:request:kc")
objs = m["data"]; objs = objs.get("objects", objs) if isinstance(objs, dict) else objs
vals = list(objs.values()) if isinstance(objs, dict) else objs
feat = sorted([o["id"] for o in vals if o.get("label") == "Feature"])
cr = [o["id"] for o in vals if o.get("label") == "ChangeRecord"][0]
B_OBS = "synthetic:mem1:observation:lounge-pir-01-00@1"
ops = {"lineage": {"version_id": cr}, "expand": {"version_id": cr, "rel": "DEPENDS_ON"}, "dependants": {"version_id": feat[0]},
       "shared_ancestry": {"version_ids": feat[:2]}, "version_history": {"version_id": cr}, "observability_path": {"version_id": feat[0]},
       "revision_compare": {"version_a": cr, "version_b": cr}, "historical_compare": {"version_id": cr, "as_of_a": "2026-03-17T00:00:00Z", "as_of_b": "2026-03-18T00:00:00Z"},
       "scientific_context": {"version_id": cr}, "hypothetical_diff": {"operation": {"kind": "baseline", "params": {}}}}
for op, b in ops.items():
    st, d = call("POST", "/graph/" + op, t, {"scope": A, **b}); x = d.get("data") or {}
    e = d.get("error") or {}
    print(f"{op:20} HTTP {st} nodes={len(x.get('nodes', []) or [])} edges={len(x.get('edges', []) or [])} complete={x.get('complete')} truncated={x.get('truncated')} err={e.get('code')}", flush=True)
for vid in (B_OBS, "synthetic:mem1:observation:does-not-exist@1"):
    st, d = call("POST", "/graph/lineage", t, {"scope": A, "version_id": vid}); print("foreign/missing", vid[-28:], st, (d.get("error") or {}).get("code"), (d.get("error") or {}).get("message"))
call("DELETE", "/session", t)
