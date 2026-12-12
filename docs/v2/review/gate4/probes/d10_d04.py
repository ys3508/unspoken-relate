import json, sys
sys.argv = sys.argv[:1]; exec(open("/tmp/unsp-audit/g4p/http_probe.py").read().split("R = {}")[0])
def change_key(t):
    st, m = call("GET", "/read/memory_objects", t, q=f"?scope={A}&request_id=synthetic:mem1:request:kc")
    o = m["data"]; o = o.get("objects", o) if isinstance(o, dict) else o; vals = o.values() if isinstance(o, dict) else o
    return sorted({(x.get("logical_id") or x["id"].split("@")[0]) for x in vals if x.get("label") == "ChangeRecord"})
for scen in ("judge", "retraction"):
    st, d = call("POST", "/session", body={"scenario": scen}); t = d["data"]["token"]; call("POST", "/session/actor", t, {"actor_id": "analyst-1"})
    ck = change_key(t)
    h = call("GET", "/read/hypotheses", t, q=f"?scope={A}&change_key={ck[0]}")[1].get("data", {})
    h5 = next((x for x in h.get("hypotheses", []) if x.get("family") == "H5"), {})
    sc = h5.get("science_context") or {}
    rec = h.get("recommendation") or {}
    print(f"[D-10 {scen}] H5 science status={sc.get('status')} boundaries={[b.get('ref', b)[-40:] if isinstance(b, dict) else b for b in (sc.get('boundary_details') or sc.get('boundaries') or [])][:3]} retracted={[r.get('ref', '')[-40:] for r in (sc.get('retracted_boundaries') or [])]} rec={rec.get('status')}")
    call("DELETE", "/session", t)
st, d = call("POST", "/session", body={"scenario": "investigations"}); t = d["data"]["token"]; call("POST", "/session/actor", t, {"actor_id": "analyst-1"})
ck = change_key(t)
h = call("GET", "/read/hypotheses", t, q=f"?scope={A}&change_key={ck[0]}") if ck else (0, {})
cands = (h[1].get("data", {}).get("recommendation") or {}).get("candidates", []) if ck else []
research = [(c.get("kind"), c.get("eligibility"), c.get("priority_class")) for c in cands if c.get("kind") in ("multi_week_trend_review", "seasonal_baseline_comparison", "sensor_health_review", "cross_sensor_consistency_check")]
print("[D-04 investigations] change keys:", len(ck), "| research candidates:", research)
call("DELETE", "/session", t)
