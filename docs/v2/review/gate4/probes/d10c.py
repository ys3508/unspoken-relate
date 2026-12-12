import json, sys, uuid
sys.argv = sys.argv[:1]; exec(open("/tmp/unsp-audit/g4p/http_probe.py").read().split("R = {}")[0])
exec(open("/tmp/unsp-audit/g4p/d10_d04.py").read().split("for scen in")[0].split("exec(open")[0])
def change_key(t):
    st, m = call("GET", "/read/memory_objects", t, q=f"?scope={A}&request_id=synthetic:mem1:request:kc")
    o = m["data"]; o = o.get("objects", o) if isinstance(o, dict) else o; vals = o.values() if isinstance(o, dict) else o
    return sorted({(x.get("logical_id") or x["id"].split("@")[0]) for x in vals if x.get("label") == "ChangeRecord"})
st, v = call("GET", "/version")
for scen in ("judge", "retraction"):
    sc_info = next(s for s in v["data"]["bundle"]["scenarios"] if s["key"] == scen)["science_release"]
    st, d = call("POST", "/session", body={"scenario": scen}); t = d["data"]["token"]
    call("POST", "/session/actor", t, {"actor_id": "sci-1"})
    rec = {"contract": "unspoken.ingest/1", "origin": "SYNTHETIC_LAB", "dataset_id": "synthetic", "release": "mem1", "entity_type": "request",
           "source_key": "adopt-" + scen, "subject_scope": {"kind": "household", "key": "home-a"}, "request_kind": "science_adoption", "state": "active",
           "rule_version": "science-adoption/0.1-synthetic", "registry_release": sc_info["release"], "registry_hash": sc_info["registry_hash"],
           "adopted_by": "sci-1", "available_at": "2026-03-17T19:00:00Z", "availability_basis": "fixture"}
    c = call("POST", "/command", t, {"command_id": "d10-" + uuid.uuid4().hex[:8], "kind": "science_adoption", "record": rec}, q="?wait_ms=9000")
    call("POST", "/session/actor", t, {"actor_id": "analyst-1"})
    ck = change_key(t); h = call("GET", "/read/hypotheses", t, q=f"?scope={A}&change_key={ck[0]}")[1].get("data", {})
    h5 = next((x for x in h.get("hypotheses", []) if x.get("family") == "H5"), {}); sc = h5.get("science_context") or {}
    print(f"[D-10 {scen}] release={sc_info['release']} status={sc.get('status')} blocked={sc.get('blocked_promotions')} boundaries={[str(b)[-60:] for b in (sc.get('boundaries') or [])]} retracted={sc.get('retracted_boundaries')}")
    call("DELETE", "/session", t)
import sys as _s; _s.exit()
ck = change_key(t); cands = (call("GET", "/read/hypotheses", t, q=f"?scope={A}&change_key={ck[0]}")[1].get("data", {}).get("recommendation") or {}).get("candidates", [])
print("[D-04] all candidate kinds:", sorted({(c.get("kind"), c.get("eligibility")) for c in cands}))
call("DELETE", "/session", t)
