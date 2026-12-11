import json, uuid, sys
sys.argv = sys.argv[:1]; exec(open("/tmp/unsp-audit/g4p/http_probe.py").read().split("R = {}")[0])
exec(open("/tmp/unsp-audit/g4p/d12.py").read().split("for actor in")[0].split("t = sess()")[1].replace("st, v = call", "st, v = call"), globals()) if False else None
st, v = call("GET", "/version"); rel = v["data"]["bundle"]["scenarios"][0]["science_release"]
def adoption(by, key):
    return {"contract": "unspoken.ingest/1", "origin": "SYNTHETIC_LAB", "dataset_id": "synthetic", "release": "mem1", "entity_type": "request",
            "source_key": key, "subject_scope": {"kind": "household", "key": "home-a"}, "request_kind": "science_adoption", "state": "active",
            "rule_version": "science-adoption/0.1-synthetic", "registry_release": rel["release"], "registry_hash": rel["registry_hash"],
            "adopted_by": by, "available_at": "2026-03-17T19:00:00Z", "availability_basis": "fixture"}
for actor in ("carer-1", "sci-1"):
    t = sess(); call("POST", "/session/actor", t, {"actor_id": "analyst-1"})
    st, m = call("GET", "/read/memory_objects", t, q=f"?scope={A}&request_id=synthetic:mem1:request:kc")
    if st != 200: print("memory read", st, m.get("error")); break
    data = m["data"]; objs = data.get("objects", data) if isinstance(data, dict) else data
    ck = sorted({o.get("logical_id") or o["id"].split("@")[0] for o in (objs.values() if isinstance(objs, dict) else objs) if o.get("label") == "ChangeRecord"})
    before = call("GET", "/read/hypotheses", t, q=f"?scope={A}&change_key={ck[0]}")
    h5b = next((h for h in before[1].get("data", {}).get("hypotheses", []) if h.get("family") == "H5"), {}).get("science_context", {}) if before[0] == 200 else before
    call("POST", "/session/actor", t, {"actor_id": actor})
    call("POST", "/command", t, {"command_id": "d12-" + uuid.uuid4().hex[:10], "kind": "science_adoption", "record": adoption(actor, "adopt-" + actor)}, q="?wait_ms=8000")
    call("POST", "/session/actor", t, {"actor_id": "analyst-1"})
    after = call("GET", "/read/hypotheses", t, q=f"?scope={A}&change_key={ck[0]}")
    h5 = next((h for h in after[1].get("data", {}).get("hypotheses", []) if h.get("family") == "H5"), {}).get("science_context", {}) if after[0] == 200 else after
    print(f"[D-12 {actor}] change={ck[0][-12:]} before={json.dumps(h5b.get('status') if isinstance(h5b, dict) else h5b, default=str)[:120]} after={json.dumps(h5.get('status') if isinstance(h5, dict) else h5, default=str)[:160]}")
    call("DELETE", "/session", t)
